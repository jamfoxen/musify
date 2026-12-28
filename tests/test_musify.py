"""python -m unittest (no sound, window, network or login needed)"""

import os
import subprocess
import sys
import tempfile
import time
import tomllib
import unittest
from pathlib import Path
from unittest import mock
from urllib.parse import quote

TMP = tempfile.mkdtemp(prefix="musify-test-")
os.environ |= {"XDG_DATA_HOME": TMP + "/data", "XDG_CACHE_HOME": TMP + "/cache", "QT_QPA_PLATFORM": "offscreen"}

from PyQt6.QtCore import QObject, QSize, QUrl, pyqtSignal
from PyQt6.QtGui import QGuiApplication, QImage
from PyQt6.QtQml import QQmlApplicationEngine

from musify import __version__, cookies, discord, library, lyrics, paths, stream, update, youtube
from musify import app as app_module
from musify.covers import Covers
from musify.icons import Icons
from musify.library import Collection, Cover, Library, Track

qt = QGuiApplication(sys.argv[:1])


class Parsing(unittest.TestCase):
    def test_durations(self):
        self.assertEqual([youtube.parse_duration(s) for s in ("3:21", "1:02:03", "Song", "")], [201, 3723, None, None])

    def test_mix_songs_come_from_the_queue_when_its_page_is_empty(self):
        def song(video_id, byline):
            runs = lambda s: {"runs": [{"text": s}]}
            return {"playlistPanelVideoRenderer": {"videoId": video_id, "title": runs("Song " + video_id), "longBylineText": runs(byline), "lengthText": runs("3:22")}}

        class Fake(youtube.Client):
            def _post(self, endpoint, **body):
                asked.append(body.get("playlistId"))
                if endpoint == "browse":
                    return {"contents": {}}
                if "continuation" in body:
                    return {"contents": [song("b", "Olivia Dean • 145M views • 732K likes")]}
                pair = {"primaryRenderer": song("a", "Daft Punk • Discovery • 2001"), "counterpart": [{"counterpartRenderer": song("video", "Daft Punk")}]}
                return {"contents": [{"playlistPanelVideoWrapperRenderer": pair}], "continuations": [{"nextRadioContinuationData": {"continuation": "more"}}]}

        asked = []
        songs = Fake(None).songs("VLRDTMAK5uy_x")
        self.assertEqual([(s.video_id, s.artist, s.album, s.duration) for s in songs], [("a", "Daft Punk", "Discovery", 202), ("b", "Olivia Dean", "", 202)])
        self.assertIn("RDTMAK5uy_x", asked)
        asked.clear()
        self.assertEqual(Fake(None).songs("VLPLempty"), [])
        self.assertEqual(asked, [None])

    def test_playlist_row(self):
        def flex(text, **extra):
            return {"musicResponsiveListItemFlexColumnRenderer": {"text": {"runs": [{"text": text} | extra]}}}

        row = {
            "flexColumns": [
                flex("Harbour Lights", navigationEndpoint={"watchEndpoint": {"videoId": "abc123"}}),
                flex("Maren Holt"),
                flex("Low Tide Choir"),
            ],
            "fixedColumns": [{"musicResponsiveListItemFixedColumnRenderer": {"text": {"runs": [{"text": "3:42"}]}}}],
            "thumbnail": {"musicThumbnailRenderer": {"thumbnail": {"thumbnails": [{"url": "https://lh3.googleusercontent.com/x=w60-h60"}]}}},
        }
        s = youtube.parse_song(row)
        self.assertEqual((s.video_id, s.title, s.artist, s.album, s.duration), ("abc123", "Harbour Lights", "Maren Holt", "Low Tide Choir", 222))
        self.assertEqual(s.cover.url, "https://lh3.googleusercontent.com/x=w544-h544-l90-rj")
        # Search results: everything in column 1, a play count in column 2.
        row["flexColumns"][1:] = [flex("Song • Maren Holt • Low Tide Choir • 3:42"), flex("12M plays")]
        del row["fixedColumns"]
        s = youtube.parse_song(row)
        self.assertEqual((s.artist, s.album, s.duration), ("Maren Holt", "Low Tide Choir", 222))

    def test_lyrics(self):
        self.assertEqual(lyrics.clean_title("Rick Astley - Never Gonna Give You Up (Official Video)"), "Never Gonna Give You Up")
        self.assertEqual(lyrics.clean_title("Starboy (feat. Daft Punk)"), "Starboy")
        found = lyrics.parse_lrc("[ar:x]\n[01:02.00]world\n[00:12.50][00:20.00]hello")
        self.assertEqual(found.lines, [(12.5, "hello"), (20.0, "hello"), (62.0, "world")])
        lyrics._to_cache("k", lyrics.Lyrics(found.lines, True, "LRCLIB"))
        self.assertEqual(lyrics._from_cache("k"), (True, lyrics.Lyrics(found.lines, True, "LRCLIB")))

    def test_being_offline_is_not_remembered_as_no_lyrics(self):
        track = Track("a", "b", "", 100, Cover(0), video_id="offline")
        with mock.patch.object(lyrics, "request", side_effect=OSError):
            self.assertIsNone(lyrics.fetch(track, None))
        self.assertEqual(lyrics._from_cache("offline"), (False, None))

    def test_versions(self):
        self.assertTrue(update.newer("v0.2.0", "0.1.0") and update.newer("0.1.10", "0.1.9"))
        self.assertFalse(update.newer("v0.1.0", "0.1.0") or update.newer("0.0.9", "0.1.0"))

    def test_one_version(self):
        project = tomllib.loads(Path(__file__).parents[1].joinpath("pyproject.toml").read_text())
        self.assertEqual(project["project"]["version"], __version__)

    def test_backdrop_keeps_text_readable(self):
        white = QImage(200, 200, QImage.Format.Format_RGB32)
        white.fill(0xFFFFFFFF)
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder, "a b#c%20é.png")
            white.save(str(file))
            url = bytes(QUrl.fromLocalFile(str(file)).toEncoded()).decode()
            for id in (f"backdrop/0/{url}", f"backdrop/0/{quote(url, safe='')}"):
                img, _ = Covers().requestImage(id, QSize())
                self.assertAlmostEqual(img.pixelColor(30, 30).lightness(), 72, delta=3)
            cover, _ = Covers().requestImage(f"0.1/0/{url}", QSize(40, 40))
            self.assertEqual((cover.pixelColor(20, 20).name(), cover.pixelColor(0, 0).alpha()), ("#ffffff", 0))

    def test_update_swaps_the_appimage(self):
        with tempfile.TemporaryDirectory() as folder:
            app = Path(folder, "musify.appimage")
            app.write_bytes(b"old")
            release = update.Release("9.0", "", "https://example.com/new")
            with mock.patch.dict(os.environ, APPIMAGE=str(app)):
                with mock.patch.object(update, "request", side_effect=OSError("offline")), self.assertRaises(paths.Problem):
                    update.apply(release)
                self.assertEqual(app.read_bytes(), b"old")
                with mock.patch.object(update, "request", return_value=b"new"):
                    self.assertEqual(update.apply(release), str(app))
            self.assertEqual(app.read_bytes(), b"new")
            self.assertTrue(os.access(app, os.X_OK))
            self.assertEqual(os.listdir(folder), ["musify.appimage"])

    def test_discord_catches_up_after_fast_skips(self):
        shown = []
        with mock.patch.object(discord, "GAP", 0.3), mock.patch.object(discord, "sockets", return_value=["discord"]), \
                mock.patch.object(discord, "Pipe") as pipe:
            pipe.return_value.show = lambda song: shown.append((time.monotonic(), song))
            status = discord.Discord()
            for song in range(1, 11):
                status.set(song)
                time.sleep(0.02)
            time.sleep(0.5)
            status.stop(wait=1)
        self.assertEqual(shown[-2][1], 10)
        self.assertLessEqual(len(shown), 4)  # the first, the last, and None on quitting (plus one if the machine is slow)
        self.assertGreater(shown[-2][0] - shown[-3][0], 0.29)

    def test_update_installs_the_rpm(self):
        release = update.Release("9.0", "", "https://example.com/new")
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(update, "CACHE", Path(folder)), \
                mock.patch.object(update, "installed_as", return_value="rpm"), mock.patch.object(update, "request", return_value=b"rpm"), \
                mock.patch.object(update.subprocess, "run") as run:
            run.return_value.returncode = 0
            self.assertEqual(update.apply(release), "/usr/bin/musify")
            self.assertEqual(run.call_args.args[0][:4], ["pkexec", "dnf", "install", "-y"])
            run.return_value.returncode = 126
            with self.assertRaises(paths.Problem):
                update.apply(release)
            self.assertEqual(os.listdir(folder), [])

    def test_jar(self):
        def cookie(name, expiry):
            return cookies.Cookie(".youtube.com", "/", True, expiry, name, "v")

        cookies.Jar([cookie("SAPISID", 0), cookie("old", 1), cookie("ST-1", 0), cookie("new", int(time.time()) + 99)]).save()
        self.assertEqual(cookies.JAR.stat().st_mode & 0o777, 0o600)
        jar = cookies.load()
        self.assertEqual(jar.header, "SAPISID=v; new=v")
        self.assertNotIn("=v", repr(jar))
        cookies.JAR.unlink()

    def test_login_stays_on_its_host(self):
        req = paths.urllib.request.Request("https://a.com/", headers={"Cookie": "x", "Authorization": "y", "User-Agent": "z"})
        for url, kept in (("https://b.com/", False), ("https://a.com/2", True)):
            new = paths._Redirects().redirect_request(req, None, 302, "", {}, url)
            self.assertEqual((new.has_header("Cookie"), new.has_header("Authorization")), (kept, kept))

    def test_scan(self):
        folder = Path(TMP, "music", "Osk", "Rooms")
        folder.mkdir(parents=True)
        art = QImage(50, 50, QImage.Format.Format_RGB32)
        art.fill(0xFFC03020)
        art.save(str(folder / "cover.png"))
        (folder / "loop").symlink_to(folder.parent)
        (folder / "broken.mp3").write_bytes(b"nope")
        for n, ext in ((2, "mp3"), (1, "m4a"), (3, "flac")):
            meta = ["-metadata", f"title=Song {n}", "-metadata", "artist=Osk", "-metadata", "album=Rooms", "-metadata", f"track={n}/3", "-metadata", "date=2020-01-02"]
            subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "sine=d=1", *meta, str(folder / f"{n}.{ext}")], check=True)
        lib = library.scan(folder.parent.parent)
        (album,) = lib.collections
        self.assertEqual((album.title, album.subtitle, album.year), ("Rooms", "Osk", 2020))
        self.assertEqual([lib.tracks[t].title for t in album.tracks], ["Song 1", "Song 2", "Song 3"])
        self.assertAlmostEqual(lib.tracks[0].duration, 1, delta=0.2)
        self.assertRegex(library.sample_color(QUrl(album.cover.url).toLocalFile()), "^#[0-9a-f]{6}$")


class FakeAudio(QObject):
    started, ended, failed = pyqtSignal(float), pyqtSignal(), pyqtSignal(str)
    moved, outputChanged = pyqtSignal("qint64"), pyqtSignal()
    silent, level, loaded = True, 0.0, False

    def load(self, path):
        self.path, self.loaded = path, True

    def stop(self):
        self.path, self.loaded = None, False

    def play(self): ...
    def pause(self): ...
    def seek(self, ms): ...
    def set_volume(self, v): ...

    def finish(self):
        self.loaded = False
        self.ended.emit()

    def fail(self):
        self.loaded = False
        self.failed.emit("broken")


def sample(root=None):
    lib = Library()
    for name, start, n in (("One", 0, 4), ("Two", 4, 2)):
        c = Collection(name, "Artist", "album", Cover(start))
        for i in range(start, start + n):
            c.tracks.append(len(lib.tracks))
            lib.tracks.append(Track(f"Song {i}", "Artist", name, 100, c.cover, path=f"/music/{i}.mp3"))
        lib.collections.append(c)
    return lib


class Player(unittest.TestCase):
    def setUp(self):
        for target, name, value in (
            (app_module, "scan", sample),
            (app_module, "Audio", FakeAudio),
            (update, "check", lambda: None),
            (lyrics, "fetch", lambda track, client: None),
            (cookies, "load", lambda: None),
            (stream, "fetch", mock.Mock(return_value="/cache/x.m4a")),
        ):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.app = app_module.App(None)
        self.until(lambda: not self.app.loading)
        self.app.open("collection", 0)

    def until(self, done):
        end = time.time() + 5
        while not done():
            self.assertLess(time.time(), end, "timed out")
            qt.processEvents()
            time.sleep(0.002)

    def test_queue(self):
        app = self.app
        app.playRow(1)
        self.assertEqual((app.queue, app.current, app.audio.path), ([0, 1, 2, 3], 1, "/music/1.mp3"))
        app.audio.finish()
        self.assertEqual(app.current, 2)
        app.jump(1)
        self.assertEqual(app.current, 3)
        app.audio.finish()  # end of the queue
        self.assertEqual((app.playing, app.current), (False, 3))
        app.togglePlay()  # plays the last song again
        self.assertTrue(app.playing and app.audio.loaded)
        app.cycleRepeat()
        app.audio.finish()
        self.assertEqual(app.current, 0)
        app.cycleRepeat()
        app.audio.finish()  # repeat one
        self.assertEqual((app.current, app.playing), (0, True))

    def test_shuffle_keeps_the_song_and_restores_the_order(self):
        app = self.app
        app.playRow(2)
        app.toggleShuffle()
        self.assertEqual((app.current, sorted(app.queue)), (2, [0, 1, 2, 3]))
        app.toggleShuffle()
        self.assertEqual((app.queue, app.cursor), ([0, 1, 2, 3], 2))
        app.shufflePage()
        self.assertEqual((app.cursor, sorted(app.queue)), (0, [0, 1, 2, 3]))

    def test_broken_songs_are_skipped_but_not_forever(self):
        app = self.app
        app.playRow(0)
        app.audio.fail()
        self.assertEqual(app.current, 1)
        self.assertIn("Skipped Song 0", app.notice)
        app.cycleRepeat()
        for _ in range(3):
            app.audio.fail()
        self.assertFalse(app.playing or app.audio.loaded)

    def test_history(self):
        app = self.app
        app.open("songs")
        app.search("song 4")
        self.assertEqual(app.model.ids, [4])
        app.open("collection", 1)
        app.back()
        self.assertEqual((app.query, app.page["kind"], app.model.ids), ("song 4", "search", [4]))
        app.forward()
        self.assertEqual((app.query, app.page), ("", {"kind": "collection", "id": 1}))

    def test_likes(self):
        app = self.app
        app.toggleLike(1)
        app.toggleLike(3)
        app.open("liked")
        self.assertEqual(app.model.ids, [1, 3])
        resets, removed = [], []
        app.model.modelReset.connect(lambda: resets.append(1))
        app.model.rowsRemoved.connect(lambda _, a, b: removed.append((a, b)))
        app.toggleLike(1)
        self.assertEqual((app.model.ids, resets, removed), ([3], [], [(0, 0)]))
        self.assertEqual(app_module.LIKED.read_text(), "/music/3.mp3")
        app.toggleLike(3)

    def test_youtube_playlist_waits_for_songs_and_download(self):
        app = self.app
        songs = [Track(f"V{i}", "A", "", 0, Cover(i), video_id=f"v{i}") for i in range(2)]
        app._client = mock.Mock(songs=lambda _: songs)
        c = app.library.add_collection(Collection("Mix", "", "mix", Cover(1), browse_id="VLRD1", loaded=False))
        app.open("collection", c)
        app.playRow(0)  # its songs aren't here yet
        self.until(lambda: app.playing)
        self.assertEqual((app.audio.path, app.waiting), ("/cache/x.m4a", False))
        app.audio.started.emit(200.0)
        self.assertEqual(app.song["duration"], 200)
        self.until(lambda: app._client.add_history.called)

    def test_outdated_ytdlp_stops_and_offers_the_update(self):
        app = self.app
        stream.fetch.side_effect = stream.Outdated("old")
        app.playSong(app.library.add_video(Track("V", "A", "", 0, Cover(1), video_id="v")))
        self.until(lambda: app.ytdlp == "stale")
        self.assertFalse(app.playing or app.waiting)

    def test_failed_like_is_rolled_back(self):
        app = self.app
        app._client = mock.Mock()
        app._client.rate.side_effect = paths.Problem("no")
        t = app.library.add_video(Track("V", "A", "", 0, Cover(1), video_id="v"))
        app.toggleLike(t)
        self.assertTrue(app.is_liked(t))
        self.until(lambda: app.notice)
        self.assertFalse(app.is_liked(t))

    def test_window_loads_without_warnings(self):
        warnings = []
        engine = QQmlApplicationEngine()
        engine.warnings.connect(lambda found: warnings.extend(w.toString() for w in found))
        engine.addImageProvider("icon", Icons())
        engine.addImageProvider("cover", Covers())
        engine.rootContext().setContextProperty("app", self.app)
        engine.load(QUrl.fromLocalFile(str(Path(app_module.__file__).parent / "qml/Main.qml")))
        self.assertTrue(engine.rootObjects(), warnings)
        for step in (lambda: self.app.playRow(0), self.app.toggleSheet, lambda: self.app.open("songs"), lambda: self.app.search("x"), lambda: self.app.open("home")):
            step()
            for _ in range(5):
                qt.processEvents()
        self.assertEqual(warnings, [])
        window = engine.rootObjects()[0]
        window.showMaximized()
        self.assertEqual(window.property("corner"), 0)
        window.showNormal()
        for leave in (window.showMinimized, window.close):
            leave()
            self.assertEqual(window.property("corner"), 28)
        del window, engine


if __name__ == "__main__":
    unittest.main()
