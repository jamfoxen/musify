"""The app's state and everything the window can ask it to do. QML (musify/qml) draws it."""

import bisect
import math
import random
import subprocess
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor

from PyQt6.QtCore import QAbstractListModel, QModelIndex, QObject, Qt, QTimer, QUrl, pyqtProperty, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QDesktopServices, QGuiApplication

from . import cookies, discord, lyrics, stream, update
from .audio import Audio
from .library import LIKED_MUSIC, Collection, Cover, Library, count_songs, fnv, format_minutes, format_time, scan
from .paths import DATA, Problem
from .youtube import Client

VOLUME, LIKED, DISCORD = DATA / "volume.txt", DATA / "liked.txt", DATA / "discord.txt"
HOME, SONGS, LIKED_PAGE = ("home", 0), ("songs", 0), ("liked", 0)
SEARCH = ("search", 0)  # only a source of songs: a search shows over whatever page is open
AMBER = "#f4b03e"
RIBBON_SONGS, RIBBON_SECS = 12, 45 * 60
LEVELS = 56  # loudness samples in the Now playing trail


def _read(path):
    try:
        return path.read_text()
    except OSError:
        return ""


def _write(path, text):
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    except OSError as e:
        print(f"musify: couldn't save {path}: {e}")


class TrackModel(QAbstractListModel):
    """The songs on the open page."""

    ROLES = ["track", "title", "artist", "album", "length", "art", "seed", "liked"]

    def __init__(self, app):
        super().__init__(app)
        self._app = app
        self.ids = []

    def roleNames(self):
        return {Qt.ItemDataRole.UserRole + i: name.encode() for i, name in enumerate(self.ROLES)}

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.ids)

    def data(self, index, role):
        t = self.ids[index.row()]
        track = self._app.library.tracks[t]
        name = self.ROLES[role - Qt.ItemDataRole.UserRole] if role >= Qt.ItemDataRole.UserRole else None
        match name:
            case "track":
                return t
            case "length":
                return format_time(track.duration) if track.duration else ""
            case "art":
                return track.cover.url or ""
            case "seed":
                return track.cover.seed % 8
            case "liked":
                return self._app.is_liked(t)
            case "title" | "artist" | "album":
                return getattr(track, name)

    def show(self, ids):
        old = self.ids
        at = next((i for i, (a, b) in enumerate(zip(old, ids)) if a != b), min(len(old), len(ids)))
        # One song liked or unliked: keep the scroll position.
        if len(ids) == len(old) - 1 and old[at + 1 :] == ids[at:]:
            self.beginRemoveRows(QModelIndex(), at, at)
            self.ids = ids
            self.endRemoveRows()
        elif len(ids) == len(old) + 1 and ids[at + 1 :] == old[at:]:
            self.beginInsertRows(QModelIndex(), at, at)
            self.ids = ids
            self.endInsertRows()
        elif ids != old:
            self.beginResetModel()
            self.ids = ids
            self.endResetModel()
        if ids:
            self.dataChanged.emit(self.index(0), self.index(len(ids) - 1))


class App(QObject):
    libraryChanged = pyqtSignal()
    pageChanged = pyqtSignal()
    listChanged = pyqtSignal()
    songChanged = pyqtSignal()  # what's playing, the queue, shuffle, repeat
    positionChanged = pyqtSignal()
    statusChanged = pyqtSignal()  # YouTube, notices, updates
    volumeChanged = pyqtSignal()
    lyricsChanged = pyqtSignal()
    lyricLineChanged = pyqtSignal()
    sheetChanged = pyqtSignal()
    levelChanged = pyqtSignal()
    ribbonChanged = pyqtSignal()
    ready = pyqtSignal()
    songLeft = pyqtSignal(float, str)  # length and color of the song that just left the ribbon
    artReady = pyqtSignal(str, bool, str)  # url, large, file
    _finished = pyqtSignal(object, object)

    def __init__(self, root):
        super().__init__()
        self.library = Library()
        self._loading = True
        self._page = HOME
        self._query = ""
        self._back, self._forward = [], []
        self._sheet = False
        self.model = TrackModel(self)

        self.queue, self._original = [], []
        self.cursor = None
        self._queue_source = None
        self._playing_from = ""
        self._playing = False
        self._waiting = False  # the current song is still downloading
        self._position = 0  # ms
        self._shuffle = False
        self._repeat = 0  # 0 off, 1 all, 2 one
        self._failures = 0  # songs in a row that wouldn't play
        self._pending_play = None  # (page, row, shuffled) to play once its songs arrive

        self._notice = ""
        self._ytdlp = ""  # "", "stale" or "updating"
        self._yt, self._yt_error = "off", ""
        self._client = None
        self._yt_retries = 1
        self._found = ("", [], [])  # query, songs, collections
        self._searching, self._search_error = False, ""
        self._fetching, self._downloads, self._art = set(), set(), set()
        self._yt_likes = set()
        self._colors = {}

        self._lyrics, self._lyrics_loading, self._line = None, False, -1
        self._level, self._levels = 0.0, deque([0.0] * LEVELS, LEVELS)
        self._release, self._update = None, ""  # "", available, installing, ready, failed
        self._update_note = ""

        saved = _read(VOLUME).split()
        try:
            self._volume = min(max(float(saved[0]), 0.0), 1.0)
        except (IndexError, ValueError):
            self._volume = 0.8
        self._muted = saved[1:] == ["muted"]
        self._liked = {line for line in _read(LIKED).split("\n") if line}
        self._discord = discord.Discord() if _read(DISCORD).strip() == "on" else None
        self._discord_sent = None

        self.audio = Audio()
        self.audio.set_volume(0 if self._muted else self._volume)
        self.audio.started.connect(self._on_started)
        self.audio.ended.connect(lambda: self._advance(ended=True))
        self.audio.failed.connect(lambda why: self._skip(why))
        self.audio.moved.connect(self._on_moved)
        self.audio.outputChanged.connect(self.volumeChanged)

        self._work = ThreadPoolExecutor(8)
        self._art_work = ThreadPoolExecutor(8)
        self._finished.connect(lambda callback, args: callback(*args))

        self._search_timer = QTimer(self, singleShot=True, interval=350)
        self._search_timer.timeout.connect(self._search_online)
        self._level_timer = QTimer(self, interval=45)
        self._level_timer.timeout.connect(self._sample_level)
        # Covers arrive in bursts; recolor once per burst.
        self._color_timer = QTimer(self, singleShot=True, interval=60)
        self._color_timer.timeout.connect(self._recolor)

        self._run(scan, root, then=self._on_scanned)
        self._run(update.check, then=self._on_release)

    def _run(self, work, *args, then=None, failed=None, pool=None):
        """Runs `work` on a thread; `then(result)` or `failed(problem)` follows on this one."""

        def job():
            try:
                result = work(*args)
            except Problem as e:
                if failed:
                    self._finished.emit(failed, (e,))
            except Exception as e:  # a bug or odd data shouldn't leave the window waiting forever
                if failed:
                    self._finished.emit(failed, (Problem(f"Something went wrong ({type(e).__name__}: {e})"),))
            else:
                if then:
                    self._finished.emit(then, (result,))

        (pool or self._work).submit(job)

    def shutdown(self):
        if self._discord:
            self._discord.stop(wait=1)  # clears the status
        for p in list(stream.running):
            p.kill()

    # ---------- library ----------

    def _on_scanned(self, lib):
        self.library = lib
        self._loading = False
        self.libraryChanged.emit()
        self._refresh_list()
        self.ready.emit()
        # Reconnect if you were connected: Firefox's cookies first, since Google rotates
        # them and the saved copy goes stale. Never pops up a sign-in window.
        if cookies.load():
            self._connect(cookies.fresh_login)

    def _tile(self, kind, i):
        if kind == "song":
            t = self.library.tracks[i]
            return {"kind": kind, "id": i, "title": t.title, "detail": t.artist, "art": t.cover.url or "", "seed": t.cover.seed % 8}
        c = self.library.collections[i]
        detail = f"{c.subtitle}, {c.year}" if c.year else c.subtitle
        return {"kind": kind, "id": i, "title": c.title, "detail": detail, "art": c.cover.url or "", "seed": c.cover.seed % 8}

    @pyqtProperty("QVariantList", notify=libraryChanged)
    def shelf(self):
        """Your playlists and albums, for the rail."""
        out = []
        for i, c in enumerate(self.library.collections):
            if c.saved:
                out.append(self._tile("collection", i) | {"detail": c.detail, "group": "YouTube Music" if c.browse_id else "On this computer"})
        return sorted(out, key=lambda x: x["group"], reverse=True)

    @pyqtProperty("QVariantList", notify=libraryChanged)
    def homeShelves(self):
        return [{"title": title, "tiles": [self._tile(*item) for item in items]} for title, items in self.library.shelves]

    @pyqtProperty("QVariantList", notify=libraryChanged)
    def localAlbums(self):
        return [self._tile("collection", i) for i, _ in self.library.local_albums()]

    @pyqtProperty(bool, notify=libraryChanged)
    def loading(self):
        return self._loading

    @pyqtSlot(str, bool, result=str)
    def art(self, url, large):
        """The local file for a cover. Empty while it downloads; `artReady` follows."""
        if url.startswith("file:"):
            return url
        if url and (url, large) not in self._art:
            self._art.add((url, large))
            self._run(stream.artwork, url, large, then=lambda got: self._on_art(url, large, *got), failed=lambda _: self._art.discard((url, large)), pool=self._art_work)
        return ""

    def _on_art(self, url, large, file, color):
        self._art.discard((url, large))
        self._colors[url] = color
        self._color_timer.start()
        self.artReady.emit(url, large, QUrl.fromLocalFile(file).toString())

    def _color(self, cover):
        """The cover's color; a stand-in until it has been sampled."""
        url = cover.url
        if url and url not in self._colors:
            self._colors[url] = None  # asked for
            if url.startswith("file:"):
                file = QUrl(url).toLocalFile()
                self._run(stream.sample_color, file, then=lambda color: self._on_art(url, False, file, color), pool=self._art_work)
            else:
                self.art(url, False)
        return self._colors.get(url) or cover.fallback

    def _recolor(self):
        self.ribbonChanged.emit()

    # ---------- pages ----------

    @pyqtProperty("QVariantMap", notify=pageChanged)
    def page(self):
        return {"kind": "search" if self._query.strip() else self._page[0], "id": self._page[1]}

    @pyqtProperty(str, notify=pageChanged)
    def query(self):
        return self._query

    @pyqtProperty(bool, notify=pageChanged)
    def canGoBack(self):
        return bool(self._back)

    @pyqtProperty(bool, notify=pageChanged)
    def canGoForward(self):
        return bool(self._forward)

    @property
    def _source(self):
        """Where the songs on screen come from."""
        return SEARCH if self._query.strip() else self._page

    @pyqtProperty(QObject, constant=True)
    def tracks(self):
        return self.model

    @pyqtProperty("QVariantMap", notify=listChanged)
    def heading(self):
        """Title and details of the open page."""
        kind, i = self._source
        ids = self.model.ids
        secs = sum(self.library.tracks[t].duration for t in ids)
        summary = f"{count_songs(len(ids))}, {format_minutes(secs)}" if ids else ""
        if kind == "collection":
            c = self.library.collections[i]
            if c.year and summary:
                summary = f"{c.year}, {summary}"
            return {"title": c.title, "byline": c.subtitle, "summary": summary, "art": c.cover.url or "", "seed": c.cover.seed % 8, "loaded": c.loaded, "album": c.kind == "album"}
        title = {"songs": "All songs", "liked": "Liked songs", "search": f"Results for “{self._query.strip()}”"}.get(kind, "")
        return {"title": title, "summary": summary, "loaded": True, "album": False}

    @pyqtProperty("QVariantList", notify=listChanged)
    def foundCollections(self):
        query, _, collections = self._found
        return [self._tile("collection", i) for i in collections] if query == self._query.strip() else []

    def _songs(self, source):
        kind, i = source
        lib = self.library
        if kind == "collection":
            return list(lib.collections[i].tracks)
        everything = dict.fromkeys(t for c in lib.collections for t in c.tracks)
        if kind == "liked":
            return [t for t in everything if lib.tracks[t].path and lib.tracks[t].key in self._liked]
        if kind != "search":
            return list(everything)
        # Your own songs first, then everything YouTube Music found.
        words = self._query.strip()
        q = words.lower()
        out = [t for t in everything if any(q in s.lower() for s in (lib.tracks[t].title, lib.tracks[t].artist, lib.tracks[t].album))]
        if self._found[0] == words:
            # Skip songs you already have, even as a different upload of the same song.
            def same(t):
                return lib.tracks[t].title.lower(), lib.tracks[t].artist.lower()

            mine = {same(t) for t in out}
            for t in self._found[1]:
                if same(t) not in mine:
                    mine.add(same(t))
                    out.append(t)
        return out

    def _refresh_list(self):
        self.model.show([] if self._source == HOME else self._songs(self._source))
        self.listChanged.emit()

    def _go(self, page, query=""):
        self._page, self._query = page, query
        self._search_error = ""
        self._set_sheet(False)
        self._refresh_list()
        self.pageChanged.emit()
        if page[0] == "collection":
            self._ensure_songs(page[1])
        self._plan_search(0)

    @pyqtSlot(str)
    @pyqtSlot(str, int)
    def open(self, kind, i=0):
        page = (kind, i)
        if page != self._page or self._query:
            self._back.append((self._page, self._query))
            self._forward.clear()
            self._go(page)
        self._set_sheet(False)

    @pyqtSlot()
    def back(self):
        if self._back:
            self._forward.append((self._page, self._query))
            self._go(*self._back.pop())

    @pyqtSlot()
    def forward(self):
        if self._forward:
            self._back.append((self._page, self._query))
            self._go(*self._forward.pop())

    @pyqtSlot(str)
    def search(self, query):
        if query == self._query:
            return
        self._query = query
        self._search_error = ""
        self._set_sheet(False)
        self._refresh_list()
        self.pageChanged.emit()
        self._plan_search(350)  # wait for typing to pause

    def _plan_search(self, delay):
        words = self._query.strip()
        self._searching = bool(self._client and words and words != self._found[0])
        if self._searching:
            self._search_timer.start(delay)
        else:
            self._search_timer.stop()
        self.statusChanged.emit()

    def _search_online(self):
        words = self._query.strip()

        def found(results):
            if words != self._query.strip():
                return
            songs, collections = results
            lib = self.library
            self._found = (words, [lib.add_video(s) for s in songs], [lib.add_collection(c) for c in collections])
            self._searching = False
            self._refresh_list()
            self.statusChanged.emit()

        def failed(problem):
            if words == self._query.strip():
                self._searching, self._search_error = False, str(problem)
                self.statusChanged.emit()

        if self._client:
            self._run(self._client.search, words, then=found, failed=failed)

    @pyqtProperty(bool, notify=statusChanged)
    def searching(self):
        return self._searching

    @pyqtProperty(str, notify=statusChanged)
    def searchError(self):
        return self._search_error

    # ---------- the queue ----------

    @property
    def current(self):
        """Index of the current track, or None."""
        return None if self.cursor is None else self.queue[self.cursor]

    def _play_from(self, source, row, shuffled=False):
        kind, i = source
        if kind == "collection" and not self.library.collections[i].loaded:
            self._pending_play = (source, row, shuffled)
            self._ensure_songs(i)
            return
        songs = self._songs(source)
        if row >= len(songs):
            return
        self._original = songs
        self.queue = list(songs)
        self._queue_source = source
        titles = {"songs": "All songs", "liked": "Liked songs", "search": "your search"}
        self._playing_from = titles.get(kind) or self.library.collections[i].title
        if shuffled:
            first = random.randrange(len(songs))
            self.queue[0], self.queue[first] = self.queue[first], self.queue[0]
            self._shuffle = True
        self.cursor = row
        if self._shuffle:
            self._shuffle_upcoming()
        self._start()

    def _shuffle_upcoming(self):
        """Shuffle everything after the current song, leaving what's playing in place."""
        rest = self.queue[self.cursor + 1 :]
        random.shuffle(rest)
        self.queue[self.cursor + 1 :] = rest

    @pyqtSlot(int)
    def playRow(self, row):
        self._play_from(self._source, row)

    @pyqtSlot()
    def shufflePage(self):
        self._play_from(self._source, 0, shuffled=True)

    @pyqtSlot(int)
    def playSong(self, t):
        """A single song from a home shelf."""
        self.queue, self._original, self.cursor = [t], [t], 0
        self._queue_source = None
        self._playing_from = self.library.tracks[t].album or "Home"
        self._start()

    @pyqtSlot()
    def togglePlay(self):
        if self.cursor is None:
            self._play_from(self._page if self._page != HOME else SONGS, 0)
        elif self._playing:
            self.audio.pause()
            self._playing = False
            self._song_changed()
        elif self._waiting:
            pass
        elif not self.audio.loaded:  # it ended or failed
            self._start()
        else:
            self.audio.play()
            self._playing = True
            self._song_changed()

    @pyqtSlot()
    def next(self):
        self._advance()

    @pyqtSlot()
    def previous(self):
        if self.cursor is None:
            return
        if self._position > 3000 or self.cursor == 0:
            self.seek(0.0)
        else:
            self.cursor -= 1
            self._start()

    @pyqtSlot(int)
    def jump(self, ahead):
        """Play the song this many places further in the queue."""
        if self.cursor is not None and self.cursor + ahead < len(self.queue):
            self.cursor += ahead
            self._start()

    @pyqtSlot(float)
    def seek(self, fraction):
        if self.current is None or not self.audio.loaded:
            return
        ms = int(self.library.tracks[self.current].duration * 1000 * fraction)
        self.audio.seek(ms)
        self._on_moved(ms)
        self._sync_discord()

    @pyqtSlot()
    def toggleShuffle(self):
        self._shuffle = not self._shuffle
        if self.cursor is not None:
            if self._shuffle:
                self._shuffle_upcoming()
            else:
                current = self.current
                self.queue = list(self._original)
                self.cursor = self.queue.index(current)
        self._song_changed()

    @pyqtSlot()
    def cycleRepeat(self):
        self._repeat = (self._repeat + 1) % 3
        self._song_changed()

    def _start(self):
        """Plays the song at the cursor, downloading it first if it has to."""
        track = self.library.tracks[self.current]
        self._position = 0
        self._notice = ""
        if self._ytdlp == "stale":
            self._ytdlp = ""
        path = track.path or stream.cached(track.video_id)
        self._waiting = path is None
        self._playing = path is not None
        if path:
            self.audio.load(path)
        else:
            self.audio.stop()
            self._download(track.video_id)
        self._find_lyrics()
        self._prefetch()
        self.positionChanged.emit()
        self._song_changed()

    def _on_started(self, length):
        track = self.library.tracks[self.current]
        self._failures = 0
        if length and not track.duration:  # home page tiles come without one; the file knows it
            track.duration = length
            self._refresh_list()
        self._song_changed()
        if track.video_id and self._client:
            self._run(self._client.add_history, track.video_id)

    def _advance(self, ended=False):
        if self.cursor is None:
            return
        if ended and self._repeat == 2:
            self._start()
        elif self.cursor + 1 < len(self.queue):
            old = self.library.tracks[self.current]
            self.cursor += 1
            self.songLeft.emit(max(old.duration, 1), self._color(old.cover))
            self._start()
        elif self._repeat:
            self.cursor = 0
            self._start()
        else:
            self.audio.stop()
            self._playing = self._waiting = False
            self._position = 0
            self.positionChanged.emit()
            self._song_changed()

    def _skip(self, why):
        """The current song can't play: go on to the next, unless the whole queue failed in a row."""
        title = self.library.tracks[self.current].title
        self._failures += 1
        self._playing = self._waiting = False
        if self._failures < len(self.queue):
            self._advance()
        self._notice = f"Skipped {title}: {why}"  # after, since starting a song clears it
        self._song_changed()

    def _download(self, video_id):
        if video_id in self._downloads:
            return
        self._downloads.add(video_id)

        def wanted():
            self._downloads.discard(video_id)
            return self._waiting and self.library.tracks[self.current].video_id == video_id

        def done(path):
            if wanted():
                self._waiting, self._playing = False, True
                self.audio.load(path)
                self._song_changed()

        def failed(problem):
            if not wanted():
                return
            if isinstance(problem, stream.Outdated):
                # An old yt-dlp fails every song alike: stay and offer the update instead of skipping.
                self._waiting = False
                self._ytdlp = "stale"
                self._notice = f"Couldn't play {self.library.tracks[self.current].title}: {problem}"
                self._song_changed()
            else:
                self._skip(str(problem))

        self._run(stream.fetch, video_id, then=done, failed=failed)

    def _prefetch(self):
        """Fetch the next YouTube song while this one plays, so it starts instantly."""
        if self.cursor + 1 < len(self.queue):
            video_id = self.library.tracks[self.queue[self.cursor + 1]].video_id
            if video_id and not stream.cached(video_id):
                self._download(video_id)

    # ---------- what's playing ----------

    def _song_changed(self):
        self.songChanged.emit()
        self.ribbonChanged.emit()
        self._sync_discord()
        if self._sheet:
            self._level_timer.start()

    @pyqtProperty("QVariantMap", notify=songChanged)
    def song(self):
        """The current song; empty when nothing was picked yet."""
        if self.current is None:
            return {}
        t = self.library.tracks[self.current]
        return {
            "track": self.current,
            "title": t.title,
            "artist": t.artist,
            "album": t.album,
            "art": t.cover.url or "",
            "seed": t.cover.seed % 8,
            "duration": t.duration,
            "liked": self.is_liked(self.current),
            "from": self._playing_from,
        }

    @pyqtProperty(bool, notify=songChanged)
    def playing(self):
        return self._playing

    @pyqtProperty(bool, notify=songChanged)
    def waiting(self):
        return self._waiting

    @pyqtProperty(bool, notify=songChanged)
    def shuffle(self):
        return self._shuffle

    @pyqtProperty(int, notify=songChanged)
    def repeat(self):
        return self._repeat

    @pyqtProperty(str, notify=songChanged)
    def notice(self):
        return self._notice

    @pyqtProperty(str, notify=songChanged)
    def ytdlp(self):
        return self._ytdlp

    @pyqtSlot(str, int, result=bool)
    def isQueueFrom(self, kind, i):
        return self.cursor is not None and self._queue_source == (kind, i)

    @pyqtProperty("QVariantList", notify=ribbonChanged)
    def ribbon(self):
        """The current song and what follows, as far as the ribbon shows."""
        out, ahead = [], 0.0
        if self.cursor is not None:
            for t in self.queue[self.cursor : self.cursor + RIBBON_SONGS]:
                if ahead > RIBBON_SECS:
                    break
                track = self.library.tracks[t]
                out.append({"title": track.title, "artist": track.artist, "secs": max(track.duration, 1), "color": self._color(track.cover), "ahead": ahead})
                ahead += track.duration
        return out

    @pyqtProperty(float, notify=songChanged)
    def queueSeconds(self):
        """Length of the queue from the start of the current song."""
        return 0.0 if self.cursor is None else sum(self.library.tracks[t].duration for t in self.queue[self.cursor :])

    @pyqtProperty(float, notify=positionChanged)
    def position(self):
        return self._position / 1000

    def _on_moved(self, ms):
        if self.cursor is None or not self.audio.loaded:
            return
        self._position = ms
        self.positionChanged.emit()
        line = -1
        if self._lyrics and self._lyrics.synced:
            line = bisect.bisect_right(self._lyrics.lines, ms / 1000, key=lambda x: x[0]) - 1
        if line != self._line:
            self._line = line
            self.lyricLineChanged.emit()

    @pyqtSlot(float, result=str)
    def time(self, secs):
        return format_time(max(secs, 0))

    @pyqtSlot(float, result=str)
    def minutes(self, secs):
        return format_minutes(max(secs, 0))

    # ---------- Now playing ----------

    @pyqtProperty(bool, notify=sheetChanged)
    def sheet(self):
        return self._sheet

    def _set_sheet(self, on):
        if on != self._sheet:
            self._sheet = on
            self.sheetChanged.emit()
            if on:
                self._level_timer.start()

    @pyqtSlot()
    def toggleSheet(self):
        self._set_sheet(not self._sheet and self.cursor is not None)

    @pyqtProperty(str, notify=ribbonChanged)
    def songColor(self):
        return AMBER if self.current is None else self._color(self.library.tracks[self.current].cover)

    @pyqtProperty(float, notify=levelChanged)
    def level(self):
        return self._level

    @pyqtProperty("QVariantList", notify=levelChanged)
    def levels(self):
        return list(self._levels)

    def _sample_level(self):
        """Loudness as 0 to 1 on a dB scale, quick to rise and slow to fall so it reads as a pulse."""
        rms = self.audio.level if self._playing else 0
        target = min(max((20 * math.log10(rms) + 36) / 28, 0), 1) if rms > 0 else 0
        self._level += (target - self._level) * (0.8 if target > self._level else 0.22)
        self._levels.append(self._level)
        self.levelChanged.emit()
        if not self._sheet or (not self._playing and max(self._levels) < 0.01):
            self._level_timer.stop()

    def _find_lyrics(self):
        t = self.current
        self._lyrics, self._lyrics_loading, self._line = None, True, -1
        self.lyricsChanged.emit()
        self.lyricLineChanged.emit()

        def found(result):
            if self.current == t:
                self._lyrics, self._lyrics_loading = result, False
                self.lyricsChanged.emit()

        self._run(lyrics.fetch, self.library.tracks[t], self._client, then=found, failed=lambda _: found(None))

    @pyqtProperty("QVariantMap", notify=lyricsChanged)
    def lyrics(self):
        found = self._lyrics
        lines = [s for _, s in found.lines] if found else []
        return {"loading": self._lyrics_loading, "lines": lines, "synced": bool(found and found.synced), "source": found.source if found else ""}

    @pyqtProperty(int, notify=lyricLineChanged)
    def lyricLine(self):
        return self._line

    # ---------- volume ----------

    @pyqtProperty(float, notify=volumeChanged)
    def volume(self):
        return 0.0 if self._muted else self._volume

    @pyqtProperty(bool, notify=volumeChanged)
    def silent(self):
        return self.audio.silent

    def _set_volume(self, volume, muted):
        self._volume, self._muted = volume, muted
        self.audio.set_volume(0 if muted else volume)
        self.volumeChanged.emit()
        _write(VOLUME, f"{volume:.2f}{' muted' if muted else ''}")

    @pyqtSlot(float)
    def setVolume(self, volume):
        self._set_volume(volume, False)

    @pyqtSlot()
    def toggleMute(self):
        self._set_volume(self._volume, not self._muted)

    # ---------- likes ----------

    def is_liked(self, t):
        """Your YouTube likes for YouTube songs, Musify's own for files."""
        track = self.library.tracks[t]
        return track.video_id in self._yt_likes if track.video_id else track.key in self._liked

    @pyqtSlot(int)
    def toggleLike(self, t):
        track = self.library.tracks[t]
        like = not self.is_liked(t)
        if track.path:
            (self._liked.add if like else self._liked.discard)(track.key)
            _write(LIKED, "\n".join(sorted(self._liked)))
        elif not self._client:
            self._notice = "Connect YouTube Music to like songs."
        else:
            # Show it straight away; roll back if YouTube says no.
            def failed(problem):
                self._set_yt_like(t, not like)
                self._notice = f"Couldn't update the like on YouTube: {problem}"
                self._likes_changed()

            self._set_yt_like(t, like)
            self._run(self._client.rate, track.video_id, like, failed=failed)
        self._likes_changed()

    def _likes_changed(self):
        self._refresh_list()
        self.libraryChanged.emit()
        self.songChanged.emit()

    def _set_yt_like(self, t, like):
        (self._yt_likes.add if like else self._yt_likes.discard)(self.library.tracks[t].video_id)
        c = self.library.find_browse(LIKED_MUSIC)
        if c is not None and self.library.collections[c].loaded:
            songs = [x for x in self.library.collections[c].tracks if x != t]
            self.library.collections[c].tracks = [t] + songs if like else songs

    # ---------- YouTube Music ----------

    @pyqtProperty("QVariantMap", notify=statusChanged)
    def youtube(self):
        """state is off, connecting, signingIn, loading, ready or failed."""
        return {"state": self._yt, "error": self._yt_error}

    def _set_yt(self, state, error=""):
        self._yt, self._yt_error = state, error
        self.statusChanged.emit()

    def _yt_failed(self, problem):
        self._set_yt("failed", str(problem))

    @pyqtSlot()
    def connectYouTube(self):
        self._yt_retries = 1

        def sign_in(_):
            # No Firefox login found: open a Firefox window to sign in, and look again when it closes.
            self._set_yt("signingIn")
            self._run(cookies.sign_in, then=lambda _: self._connect(cookies.import_firefox, still_out), failed=self._yt_failed)

        def still_out(problem):
            self._yt_failed(f"{problem} Sign in to music.youtube.com in the window Musify opens, then close it.")

        self._connect(cookies.import_firefox, sign_in)

    def _connect(self, login, failed=None):
        self._set_yt("connecting")
        self._run(login, then=self._on_login, failed=failed or self._yt_failed)

    def _on_login(self, jar):
        self._client = Client(jar)
        self._set_yt("loading")
        self._run(self._client.overview, then=self._on_overview, failed=self._on_no_overview)

    def _on_no_overview(self, problem):
        if self._yt_retries:
            # Often the network isn't up yet right after login: wait and try once more.
            self._yt_retries -= 1
            QTimer.singleShot(4000, lambda: self._connect(cookies.fresh_login))
        else:
            self._yt_failed(problem)

    def _on_overview(self, overview):
        playlists, home = overview
        lib = self.library
        liked = lib.add_collection(Collection("Liked Music", "YouTube Music", "liked", Cover(fnv(LIKED_MUSIC)), browse_id=LIKED_MUSIC, loaded=False))
        for c in playlists:
            c.saved = True
            lib.add_collection(c)
        lib.shelves = [
            (title, [("collection", lib.add_collection(x)) if isinstance(x, Collection) else ("song", lib.add_video(x)) for x in items])
            for title, items in home
        ]
        self._set_yt("ready")
        self.libraryChanged.emit()
        self._ensure_songs(liked)
        self._plan_search(0)

    def _ensure_songs(self, i):
        """Fetch a YouTube collection's songs if they haven't been yet."""
        c = self.library.collections[i]
        if c.loaded or not self._client or i in self._fetching:
            return
        self._fetching.add(i)

        def done(songs):
            self._fetching.discard(i)
            if c.browse_id == LIKED_MUSIC:
                self._yt_likes = {s.video_id for s in songs}
                # Liked Music has no artwork of its own; borrow the newest song's.
                if songs:
                    c.cover.url = c.cover.url or songs[0].cover.url
            c.tracks = [self.library.add_video(s) for s in songs]
            c.loaded = True
            self._refresh_list()
            self.libraryChanged.emit()
            self.songChanged.emit()
            if self._pending_play and self._pending_play[0] == ("collection", i):
                pending, self._pending_play = self._pending_play, None
                self._play_from(*pending)

        def failed(problem):
            self._fetching.discard(i)
            self._pending_play = None
            self._notice = str(problem)
            self.songChanged.emit()

        self._run(self._client.songs, c.browse_id, then=done, failed=failed)

    @pyqtSlot()
    def updateYtdlp(self):
        def done(_):
            self._ytdlp, self._notice = "", ""
            # Try the song that failed again, unless something else started meanwhile.
            if self.cursor is not None and not self._playing and not self._waiting and not self.audio.loaded:
                self._start()
            self._song_changed()

        def failed(problem):
            self._ytdlp, self._notice = "stale", str(problem)
            self._song_changed()

        self._ytdlp = "updating"
        self.songChanged.emit()
        self._run(stream.update_ytdlp, then=done, failed=failed)

    # ---------- Discord ----------

    @pyqtProperty(bool, notify=statusChanged)
    def onDiscord(self):
        return self._discord is not None

    @pyqtSlot()
    def toggleDiscord(self):
        if self._discord:
            self._discord.stop()
            self._discord = None
        else:
            self._discord = discord.Discord()
        self._discord_sent = None
        _write(DISCORD, "on" if self._discord else "off")
        self.statusChanged.emit()
        self._sync_discord()

    def _sync_discord(self):
        """Sends Discord the current song when it, play/pause or the position (a seek) changed."""
        if not self._discord or self.current is None:
            return
        track = self.library.tracks[self.current]
        start = int(time.time() * 1000) - self._position
        span = (start, start + int(track.duration * 1000)) if self._playing else None
        now = (self.current, track.duration, start if span else None)
        sent = self._discord_sent
        same = sent and sent[:2] == now[:2] and (sent[2] == now[2] or (sent[2] and now[2] and abs(sent[2] - now[2]) < 2000))
        if not same:
            self._discord_sent = now
            self._discord.set(discord.activity(track, span))

    # ---------- updates ----------

    def _on_release(self, release):
        if release:
            self._release, self._update = release, "available"
            self.statusChanged.emit()

    @pyqtProperty("QVariantMap", notify=statusChanged)
    def update(self):
        r = self._release
        return {"state": self._update, "version": r.version if r else "", "installable": bool(r and r.asset), "error": self._update_note}

    @pyqtSlot()
    def installUpdate(self):
        def done(program):
            self._update, self._update_note = "ready", program
            self.statusChanged.emit()

        def failed(problem):
            self._update, self._update_note = "failed", str(problem)
            self.statusChanged.emit()

        if self._update == "ready":
            subprocess.Popen([self._update_note], start_new_session=True)
            QGuiApplication.quit()
        elif not self._release.asset:  # run from source: show the release page
            QDesktopServices.openUrl(QUrl(self._release.page))
        elif self._update != "installing":
            self._update = "installing"
            self.statusChanged.emit()
            self._run(update.apply, self._release, then=done, failed=failed)
