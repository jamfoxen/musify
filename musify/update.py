"""Update check against the GitHub releases page. Musify asks GitHub once at startup for the newest
release. The AppImage can download it and swap itself, and the RPM installs the new one with `pkexec dnf`
(asks for your password); run from source, it offers the release page.
"""

import json
import os
import platform
import re
import subprocess
from pathlib import Path
from typing import NamedTuple

from . import __version__
from .paths import CACHE, Problem, request

REPO = "jamfoxen/musify"


class Release(NamedTuple):
    version: str
    page: str
    asset: str | None  # download for how this copy was installed, if the release has one


def installed_as():
    if os.environ.get("APPIMAGE"):
        return "AppImage"
    here = Path(__file__)
    if here.is_relative_to("/usr/share") and subprocess.run(["rpm", "-qf", here], capture_output=True).returncode == 0:
        return "rpm"
    return None


def _parse(v):
    return [int(n) for n in re.match(r"v?([\d.]*)", v)[1].split(".") if n]


def newer(remote, local):
    return _parse(remote) > _parse(local)


def check():
    """The newest release if it's newer than this one, else None."""
    try:
        r = json.loads(request(f"https://api.github.com/repos/{REPO}/releases/latest", timeout=15))
    except (OSError, ValueError):
        return None
    if r.get("draft") or r.get("prerelease") or not newer(r["tag_name"], __version__):
        return None
    kind = installed_as()
    suffix = f"{platform.machine()}.{kind}"
    asset = next((a["browser_download_url"] for a in r["assets"] if kind and a["name"].endswith(suffix)), None)
    return Release(r["tag_name"].removeprefix("v"), r["html_url"], asset)


def apply(release):
    """Installs the release. Returns the program to start for the new version."""
    try:
        return _swap_appimage(release) if installed_as() == "AppImage" else _install_rpm(release)
    except OSError as e:
        raise Problem(f"Couldn't install the update ({e})") from e


def _swap_appimage(release):
    current = Path(os.environ["APPIMAGE"])
    # Download next to the old one, then swap: a rename is atomic, and the running
    # copy keeps working from the old (now unlinked) file until it exits.
    fresh = current.with_name(current.name + ".new")
    fresh.write_bytes(request(release.asset, timeout=60))
    fresh.chmod(0o755)
    fresh.replace(current)
    return str(current)


def _install_rpm(release):
    rpm = CACHE / f"musify-{release.version}.rpm"
    rpm.parent.mkdir(parents=True, exist_ok=True)
    try:
        rpm.write_bytes(request(release.asset, timeout=60))
        # pkexec shows the system's password prompt.
        if subprocess.run(["pkexec", "dnf", "install", "-y", str(rpm)]).returncode:
            raise Problem("The update wasn't installed (password prompt cancelled or dnf failed).")
    finally:
        rpm.unlink(missing_ok=True)
    return "/usr/bin/musify"
