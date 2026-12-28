"""Signing in to YouTube Music by reusing a Firefox session.

Cookies are read from Firefox's cookies.sqlite, filtered to youtube.com, and kept in
~/.local/share/musify/youtube-cookies.txt (mode 0600, Netscape format so yt-dlp can use
the same file). Nothing is written anywhere else.
"""

import shutil
import sqlite3
import subprocess
import tempfile
import time
from pathlib import Path
from typing import NamedTuple

from .paths import DATA, HOME, Problem, private_dir, write_private

JAR = DATA / "youtube-cookies.txt"
SIGNIN_PROFILE = DATA / "firefox-signin"
SIGNIN_URL = "https://accounts.google.com/ServiceLogin?service=youtube&continue=https%3A%2F%2Fmusic.youtube.com%2F"


class Cookie(NamedTuple):
    host: str
    path: str
    secure: bool
    expiry: int  # 0 for session cookies
    name: str
    value: str


class Jar:
    def __init__(self, cookies):
        now = time.time()
        # ST-… cookies are per-page navigation state; Firefox keeps dozens of them and
        # together they push requests past YouTube's size limit (413).
        self.cookies = [c for c in cookies if (c.expiry == 0 or c.expiry > now) and not c.name.startswith("ST-")]

    def __repr__(self):  # never print cookie values
        return f"Jar({len(self.cookies)} cookies)"

    @property
    def sapisid(self):
        """The value YouTube's private API signs requests with."""
        for name in ("__Secure-3PAPISID", "SAPISID"):
            for c in self.cookies:
                if c.name == name:
                    return c.value
        return None

    @property
    def header(self):
        first = {}
        for c in self.cookies:
            first.setdefault(c.name, c.value)
        return "; ".join(f"{k}={v}" for k, v in first.items())

    def save(self):
        private_dir(DATA)
        flag = {True: "TRUE", False: "FALSE"}
        lines = ["# Netscape HTTP Cookie File", "# Written by Musify. Contains your YouTube login; keep it private."]
        for c in self.cookies:
            lines.append("\t".join([c.host, flag[c.host.startswith(".")], c.path, flag[c.secure], str(c.expiry), c.name, c.value]))
        write_private(JAR, ("\n".join(lines) + "\n").encode())


def load():
    """The saved login, or None."""
    try:
        text = JAR.read_text()
    except OSError:
        return None
    cookies = []
    for line in text.splitlines():
        f = line.split("\t")
        if not line.startswith("#") and len(f) == 7:
            cookies.append(Cookie(f[0], f[2], f[3] == "TRUE", int(f[4]) if f[4].isdigit() else 0, f[5], f[6]))
    jar = Jar(cookies)
    return jar if jar.sapisid else None


def _profiles():
    """Firefox profile folders that hold cookies, Musify's own sign-in profile last."""
    roots = [
        ".config/mozilla/firefox",
        ".mozilla/firefox",
        ".var/app/org.mozilla.firefox/.mozilla/firefox",
        ".var/app/org.mozilla.firefox/config/mozilla/firefox",
    ]
    return [db.parent for r in roots for db in (HOME / r).glob("*/cookies.sqlite")] + [SIGNIN_PROFILE]


def _read_profile(profile):
    # Firefox keeps the database locked and recent writes in the -wal file; read a private copy.
    with tempfile.TemporaryDirectory(dir=private_dir(DATA)) as tmp:
        for name in ("cookies.sqlite", "cookies.sqlite-wal", "cookies.sqlite-shm"):
            if (profile / name).exists():
                shutil.copyfile(profile / name, Path(tmp, name))
        db = sqlite3.connect(Path(tmp, "cookies.sqlite"))
        try:
            rows = db.execute(
                "SELECT host, path, isSecure, expiry, name, value FROM moz_cookies"
                " WHERE host = 'youtube.com' OR host LIKE '%.youtube.com'"
            ).fetchall()
        finally:
            db.close()
    # Newer Firefox stores expiry in milliseconds.
    return [Cookie(h, p, bool(s), e // 1000 if e > 100_000_000_000 else e, n, v) for h, p, s, e, n, v in rows]


def import_firefox():
    """Finds a Firefox profile signed in to YouTube and saves its YouTube cookies."""
    for profile in _profiles():
        try:
            jar = Jar(_read_profile(profile))
        except (OSError, sqlite3.Error):
            continue
        if jar.sapisid:
            try:
                jar.save()
            except OSError as e:
                raise Problem(f"Couldn't save your login: {e}") from e
            return jar
    raise Problem("No Firefox profile is signed in to YouTube.")


def fresh_login():
    """Firefox's current login, falling back to the saved one."""
    try:
        return import_firefox()
    except Problem:
        jar = load()
        if jar is None:
            raise
        return jar


def sign_in():
    """Opens Firefox with Musify's own profile on the sign-in page and waits until it closes."""
    private_dir(SIGNIN_PROFILE)
    cmd = ["firefox", "--no-remote", "--profile", str(SIGNIN_PROFILE), "--new-window", SIGNIN_URL]
    try:
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as e:
        raise Problem(f"Couldn't open Firefox: {e}") from e
