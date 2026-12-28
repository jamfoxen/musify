"""The library: songs from local files and YouTube Music, grouped into collections."""

import base64
import colorsys
import hashlib
import os
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import mutagen
from mutagen.flac import Picture
from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QImage

from .paths import CACHE, HOME

AUDIO_EXTS = {".mp3", ".flac", ".ogg", ".oga", ".opus", ".m4a", ".mp4", ".wav", ".aac"}
COVER_NAMES = ["cover.jpg", "cover.png", "folder.jpg", "folder.png", "front.jpg", "front.png"]
LIKED_MUSIC = "VLLM"  # YouTube Music's own Liked Music playlist

# Colors for covers without art to sample.
ALBUM_COLORS = ["#3e8e8a", "#c4607a", "#c9963a", "#6b5bc2", "#4a78b8", "#6e8b4e", "#a0479a", "#8f8aad"]


def fnv(s):
    h = 0xCBF29CE484222325
    for b in s.encode("utf-8", "surrogateescape"):
        h = ((h ^ b) * 0x100000001B3) & 0xFFFFFFFFFFFFFFFF
    return h


@dataclass
class Cover:
    seed: int
    url: str | None = None  # https:// for YouTube, file:// for local art

    @property
    def fallback(self):
        return ALBUM_COLORS[self.seed % len(ALBUM_COLORS)]


@dataclass
class Track:
    title: str
    artist: str
    album: str
    duration: float  # seconds; 0 when not known yet
    cover: Cover
    path: str | None = None
    video_id: str | None = None

    @property
    def key(self):
        """Stable key for likes: the path, as liked.txt has always stored it."""
        return self.path or f"yt:{self.video_id}"


@dataclass
class Collection:
    """Anything with a list of songs: a local album, or a YouTube playlist, mix or album."""

    title: str
    subtitle: str
    kind: str  # album, playlist, mix, liked
    cover: Cover
    tracks: list = field(default_factory=list)
    year: int | None = None
    browse_id: str | None = None  # None for local albums
    loaded: bool = True
    saved: bool = True  # on the shelf; home page tiles and search results aren't

    @property
    def detail(self):
        if self.browse_id is None:
            return self.subtitle
        if self.loaded:
            return count_songs(len(self.tracks))
        if self.kind == "liked":
            return "Your likes on YouTube"
        return "Mix" if self.kind == "mix" else self.subtitle.split(" • ")[-1] or "Playlist"


class Library:
    """Tracks and collections are only ever appended, so indices held elsewhere stay valid."""

    def __init__(self):
        self.tracks = []
        self.collections = []
        self.shelves = []  # (title, [("song" | "collection", index)])
        self._by_video = {}
        self._by_browse = {}

    def add_video(self, track):
        i = self._by_video.get(track.video_id)
        if i is None:
            i = self._by_video[track.video_id] = len(self.tracks)
            self.tracks.append(track)
        else:
            old = self.tracks[i]
            old.duration = old.duration or track.duration
            old.album = old.album or track.album
        return i

    def add_collection(self, c):
        i = self._by_browse.get(c.browse_id)
        if i is None:
            i = self._by_browse[c.browse_id] = len(self.collections)
            self.collections.append(c)
        else:
            old = self.collections[i]
            old.subtitle = old.subtitle or c.subtitle
            old.saved |= c.saved
        return i

    def find_browse(self, browse_id):
        return self._by_browse.get(browse_id)

    def local_albums(self):
        return [(i, c) for i, c in enumerate(self.collections) if c.browse_id is None]


def default_root():
    try:
        out = subprocess.run(["xdg-user-dir", "MUSIC"], capture_output=True, text=True).stdout.strip()
    except OSError:
        out = ""
    # xdg-user-dir answers with the home folder when no music folder is set.
    return Path(out) if out and Path(out) != HOME else HOME / "Music"


def _walk(root):
    seen = set()
    for folder, dirs, files in os.walk(root, followlinks=True):
        real = os.path.realpath(folder)
        if real in seen:  # a link back up the tree
            dirs.clear()
            continue
        seen.add(real)
        for name in files:
            if os.path.splitext(name)[1].lower() in AUDIO_EXTS:
                yield Path(folder, name)


def _number(text):
    digits = str(text or "").split("/")[0].strip()
    return int(digits) if digits.isdigit() else None


def _tag(tags, name, id3):
    """One text tag from an easy-mode file, or from raw ID3 frames (WAV has no easy mode)."""
    for key in (name, id3):
        try:
            text = str(tags[key][0]).strip()
        except (KeyError, IndexError, TypeError, ValueError):
            continue
        if text:
            return text
    return None


def _embedded_art(path):
    try:
        f = mutagen.File(path)
        if getattr(f, "pictures", None):
            return f.pictures[0].data
        tags = f.tags or {}
        if "covr" in tags:
            return bytes(tags["covr"][0])
        if "metadata_block_picture" in tags:
            return Picture(base64.b64decode(tags["metadata_block_picture"][0])).data
        return next((v.data for k, v in tags.items() if k.startswith("APIC")), None)
    except Exception:  # a broken picture is only a missing cover
        return None


def _find_art(path):
    """A file:// URL for the song's artwork: embedded art is copied to the cache first."""
    data = _embedded_art(path)
    if data:
        file = CACHE / "art" / (hashlib.sha1(data).hexdigest() + ".img")
        if not file.exists():
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(data)
        return QUrl.fromLocalFile(str(file)).toString()
    for name in COVER_NAMES:
        if (path.parent / name).is_file():
            return QUrl.fromLocalFile(str(path.parent / name)).toString()
    return None


def scan(root):
    lib = Library()
    albums = {}
    order = {}
    for path in _walk(root):
        try:
            f = mutagen.File(path, easy=True)
        except Exception:  # mutagen raises many types on damaged files
            continue
        if f is None:
            continue
        tags = f.tags or {}
        artist = _tag(tags, "artist", "TPE1") or path.parent.parent.name or "Unknown artist"
        album = _tag(tags, "album", "TALB") or path.parent.name or "Unknown album"
        album_artist = _tag(tags, "albumartist", "TPE2") or artist
        year = _number((_tag(tags, "date", "TDRC") or "")[:4])

        key = (album_artist.lower(), album.lower())
        c = albums.get(key)
        if c is None:
            c = albums[key] = Collection(album, album_artist, "album", Cover(fnv(album) ^ fnv(album_artist)))
        c.cover.url = c.cover.url or _find_art(path)
        c.year = c.year or year
        t = len(lib.tracks)
        c.tracks.append(t)
        number, disc = (_number(_tag(tags, *k)) for k in (("tracknumber", "TRCK"), ("discnumber", "TPOS")))
        order[t] = (disc or 1, number or 1 << 32, str(path))
        # Songs share their album's cover object.
        lib.tracks.append(Track(_tag(tags, "title", "TIT2") or path.stem, artist, album, f.info.length, c.cover, path=str(path)))
    for c in albums.values():
        c.tracks.sort(key=order.get)
    lib.collections = sorted(albums.values(), key=lambda c: (c.subtitle.lower(), c.year or 0, c.title.lower()))
    return lib


def sample_color(file):
    """The cover's dominant color, pulled into a range that reads well on ink."""
    img = QImage(str(file))
    if img.isNull():
        return None
    img = img.scaled(24, 24, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    r = g = b = w = 0.0
    for y in range(img.height()):
        for x in range(img.width()):
            pr, pg, pb, _ = img.pixelColor(x, y).getRgbF()
            weight = 0.05 + max(pr, pg, pb) - min(pr, pg, pb)  # favour saturated pixels
            r, g, b, w = r + pr * weight, g + pg * weight, b + pb * weight, w + weight
    h, l, s = colorsys.rgb_to_hls(r / w, g / w, b / w)
    rgb = colorsys.hls_to_rgb(h, min(max(l, 0.38), 0.55), min(max(s, 0.3), 0.6))
    return "#" + "".join(f"{round(c * 255):02x}" for c in rgb)


def count_songs(n):
    return "1 song" if n == 1 else f"{n} songs"


def format_time(secs):
    s = int(secs)
    return f"{s // 3600}:{s // 60 % 60:02}:{s % 60:02}" if s >= 3600 else f"{s // 60}:{s % 60:02}"


def format_minutes(secs):
    m = int(secs + 30) // 60
    return f"{m // 60} h {m % 60} min" if m >= 60 else f"{m} min"
