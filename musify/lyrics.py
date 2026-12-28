"""Lyrics. In order of preference:

1. an .lrc file next to a local song,
2. synced lyrics from LRCLIB (lrclib.net, an open lyrics database),
3. YouTube Music's own lyrics (plain text; its timed lyrics need the Android app client),
4. plain lyrics from LRCLIB.

Results, including "none found", are cached in ~/.cache/musify/lyrics.
"""

import json
import re
from dataclasses import dataclass
from pathlib import Path

from .library import fnv
from .paths import CACHE, Problem, request

DIR = CACHE / "lyrics"
STAMPS = re.compile(r"\[([^\]]*)\]")


@dataclass
class Lyrics:
    lines: list  # (seconds, text)
    synced: bool  # plain lyrics are shown as a static page
    source: str = ""


def parse_lrc(text, source=""):
    lines = []
    for raw in text.splitlines():
        stamps = []
        while m := STAMPS.match(raw):
            minutes, _, secs = m[1].partition(":")
            try:
                stamps.append(int(minutes) * 60 + float(secs))
            except ValueError:
                pass  # a header such as [ar:…]
            raw = raw[m.end() :]
        lines += [(t, raw.strip()) for t in stamps]
    return Lyrics(sorted(lines, key=lambda x: x[0]), True, source) if lines else None


def plain(text, source=""):
    lines = [(0, s.strip()) for s in text.splitlines()]
    return Lyrics(lines, False, source) if any(s for _, s in lines) else None


def clean_title(title):
    """Strips video-title noise so lyric databases can match: "(Official Video)", "[Lyrics]", "feat." parts."""
    title = re.sub(r"\([^)]*\)?|\[[^\]]*\]?", "", title)
    return re.split(r" ft\.| feat\.", title.split(" - ")[-1])[0].strip()


def _from_cache(key):
    """(hit, lyrics)"""
    if (DIR / f"{key}.none").exists():
        return True, None
    for ext, parse in ((".lrc", parse_lrc), (".txt", plain)):
        try:
            source, _, body = (DIR / (key + ext)).read_text().partition("\n")
        except OSError:
            continue
        return True, parse(body, source.removeprefix("# "))
    return False, None


def _to_cache(key, found):
    if found is None:
        name, body = f"{key}.none", ""
    else:
        fmt = (lambda t, s: f"[{int(t) // 60:02}:{t % 60:05.2f}]{s}") if found.synced else (lambda t, s: s)
        name = key + (".lrc" if found.synced else ".txt")
        body = "\n".join([f"# {found.source}"] + [fmt(t, s) for t, s in found.lines])
    try:
        DIR.mkdir(parents=True, exist_ok=True)
        (DIR / name).write_text(body)
    except OSError:
        pass


def _lrclib(track):
    """LRCLIB's entry for the song, {} if it has none, or None if it couldn't be asked."""
    q = {"track_name": clean_title(track.title), "artist_name": re.split("[,&]", track.artist)[0].strip()}
    secs = int(track.duration)
    exact = q | ({"album_name": track.album} if track.album else {}) | ({"duration": secs} if secs else {})
    try:
        return json.loads(request("https://lrclib.net/api/get", params=exact, timeout=15))
    except (OSError, ValueError):
        pass
    # Looser search: the closest-length result with lyrics.
    try:
        hits = json.loads(request("https://lrclib.net/api/search", params=q, timeout=15))
    except (OSError, ValueError):
        return None
    hits = [h for h in hits if h.get("syncedLyrics") or h.get("plainLyrics")]
    hits = [h for h in hits if not secs or not h.get("duration") or abs(h["duration"] - secs) <= 4]
    return min(hits, key=lambda h: not h.get("syncedLyrics"), default={})


def fetch(track, client):
    """Lyrics for a track, or None. `client` is the YouTube client when connected."""
    if track.path:
        try:
            if local := parse_lrc(Path(track.path).with_suffix(".lrc").read_text(errors="replace")):
                return local
        except OSError:
            pass
    key = track.video_id or f"file-{fnv(track.path):016x}"
    hit, found = _from_cache(key)
    if hit:
        return found
    answer = _lrclib(track)
    lib = answer or {}
    found = parse_lrc(lib.get("syncedLyrics") or "", "LRCLIB")
    if not found and client and track.video_id:
        try:
            found = plain(client.lyrics(track.video_id) or "", "YouTube Music")
        except Problem:
            pass
    found = found or plain(lib.get("plainLyrics") or "", "LRCLIB")
    if found or answer is not None:  # being offline doesn't mean there are no lyrics
        _to_cache(key, found)
    return found
