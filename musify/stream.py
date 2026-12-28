"""Getting audio and artwork. yt-dlp downloads each song once into ~/.cache/musify/audio as
m4a, then Musify plays the file."""

import hashlib
import shutil
import subprocess

from . import cookies
from .library import sample_color
from .paths import CACHE, DATA, HOME, Problem, private_dir, request, write_private
from .youtube import art_candidates

AUDIO = CACHE / "audio"

running = set()  # yt-dlp processes, so quitting can stop them


class Outdated(Problem):
    """yt-dlp needs updating; the app offers a button for it."""


def cached(video_id):
    path = AUDIO / f"{video_id}.m4a"
    return str(path) if path.exists() else None


def _run(cmd, timeout):
    p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, errors="replace")
    running.add(p)
    try:
        err = p.communicate(timeout=timeout)[1]
        return p.returncode, err
    except subprocess.TimeoutExpired:
        p.kill()
        p.communicate()
        raise
    finally:
        running.discard(p)


def fetch(video_id):
    """Path of the song's audio, downloading it first if needed."""
    if path := cached(video_id):
        return path
    AUDIO.mkdir(parents=True, exist_ok=True)
    # pip's copy first: apps started from the menu often don't have ~/.local/bin on PATH.
    local = HOME / ".local/bin/yt-dlp"
    cmd = [str(local) if local.is_file() else "yt-dlp"]
    cmd += ["--format", "bestaudio[ext=m4a]/bestaudio", "--extract-audio", "--audio-format", "m4a"]
    cmd += ["--no-playlist", "--no-progress", "--quiet", "--no-warnings", "--output", str(AUDIO / "%(id)s.%(ext)s")]
    # YouTube's player challenges need a JavaScript runtime; yt-dlp only enables deno by default.
    if shutil.which("node"):
        cmd += ["--js-runtimes", "node"]
    # yt-dlp writes cookies back to the file it's given (and trims it), so it gets a throwaway copy.
    copy = None
    if cookies.JAR.exists():
        copy = private_dir(DATA / "tmp") / f"cookies-{video_id}.txt"
        write_private(copy, cookies.JAR.read_bytes())
        cmd += ["--cookies", str(copy)]
    try:
        _, err = _run(cmd + [f"https://music.youtube.com/watch?v={video_id}"], 180)
    except subprocess.TimeoutExpired:
        raise Problem("Downloading took too long.") from None
    except FileNotFoundError:
        raise Problem("yt-dlp isn't installed. Install it (sudo dnf install yt-dlp) to play YouTube songs.") from None
    finally:
        if copy:
            copy.unlink(missing_ok=True)
    if path := cached(video_id):
        return path
    # YouTube changes its player every few weeks; an old yt-dlp then finds no audio at all.
    if "challenge solving failed" in err or "Requested format is not available" in err:
        raise Outdated("yt-dlp is out of date for YouTube's latest change.")
    errors = [line for line in err.splitlines() if "ERROR" in line]
    raise Problem(errors[-1].removeprefix("ERROR: ")[:160] if errors else "yt-dlp couldn't get this song.")


def update_ytdlp():
    """Updates yt-dlp and its challenge solver for this user with pip."""
    # The system's Python: Musify's own may be a private one that yt-dlp doesn't run on.
    python = shutil.which("python3", path="/usr/bin:/usr/local/bin") or "python3"
    try:
        code, err = _run([python, "-m", "pip", "install", "--user", "--upgrade", "yt-dlp", "yt-dlp-ejs"], 300)
    except subprocess.TimeoutExpired:
        raise Problem("Updating yt-dlp took too long.") from None
    except OSError as e:
        raise Problem(f"Couldn't run pip ({e})") from e
    if code == 0:
        return
    # PEP 668: Debian, Ubuntu and Arch don't let pip install into the user's Python.
    if "externally-managed-environment" in err:
        raise Problem("Your system manages Python packages; update yt-dlp with your package manager.")
    raise Problem("pip couldn't update yt-dlp: " + (err.strip().splitlines() or ["unknown error"])[-1])


# shortcut: the artwork cache only grows, add pruning if ~/.cache/musify/art gets big.
def artwork(url, large=False):
    """(file, dominant color) for a cover, from the cache when it's there."""
    file = CACHE / "art" / (hashlib.sha1(f"{url}{large}".encode()).hexdigest() + ".img")
    if not file.exists():
        file.parent.mkdir(parents=True, exist_ok=True)
        for candidate in art_candidates(url, large):
            try:
                data = request(candidate)
            except OSError:
                continue
            # ytimg answers some misses with a tiny grey placeholder instead of a 404.
            if len(data) > 2_000:
                part = file.with_suffix(".large" if large else ".part")
                part.write_bytes(data)
                part.replace(file)
                break
        else:
            raise Problem("No artwork")
    return str(file), sample_color(file)
