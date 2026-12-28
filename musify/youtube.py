"""YouTube Music's private web API (the one music.youtube.com itself uses).

Shapes follow ytmusicapi's parsers; the walkers below are deliberately loose so small
layout changes on YouTube's side don't break everything.
"""

import hashlib
import json
import random
import string
import time
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from .library import Collection, Cover, Track, fnv
from .paths import Problem, request

ORIGIN = "https://music.youtube.com"
API = ORIGIN + "/youtubei/v1/"
FIREFOX = "Mozilla/5.0 (X11; Linux x86_64; rv:140.0) Gecko/20100101 Firefox/140.0"
SONGS_ONLY = "EgWKAQIIAWoMEA4QChADEAQQCRAF"  # the "Songs" filter chip, as the website sends it


class Client:
    def __init__(self, jar):
        self.jar = jar

    def _headers(self):
        ts = int(time.time())
        digest = hashlib.sha1(f"{ts} {self.jar.sapisid} {ORIGIN}".encode()).hexdigest()
        return {
            "User-Agent": FIREFOX,
            "Cookie": self.jar.header,
            "Authorization": f"SAPISIDHASH {ts}_{digest}",
            "X-Goog-AuthUser": "0",
            "X-Origin": ORIGIN,
            "Origin": ORIGIN,
        }

    def _post(self, endpoint, **body):
        version = datetime.now(timezone.utc).strftime("1.%Y%m%d.01.00")
        body["context"] = {"client": {"clientName": "WEB_REMIX", "clientVersion": version, "hl": "en"}, "user": {}}
        try:
            return json.loads(request(f"{API}{endpoint}?prettyPrint=false", body=body, headers=self._headers()))
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                raise Problem("YouTube Music signed you out. Connect again to refresh your login.") from e
            raise Problem(f"YouTube Music answered with an error ({e.code})") from e
        except OSError as e:
            raise Problem(f"Couldn't reach YouTube Music ({getattr(e, 'reason', e)})") from e
        except ValueError as e:
            raise Problem("YouTube Music sent something unexpected.") from e

    def _browse_all(self, browse_id, max_pages):
        pages = [self._post("browse", browseId=browse_id)]
        while len(pages) < max_pages and (token := continuation(pages[-1])):
            pages.append(self._post("browse", continuation=token))
        return pages

    def rate(self, video_id, like):
        """Likes or un-likes a song on the signed-in account."""
        self._post("like/like" if like else "like/removelike", target={"videoId": video_id})

    def add_history(self, video_id):
        """Records a play in your YouTube history (what the website does when a song starts),
        so mixes and recommendations learn from Musify too."""
        stamp = int(time.time() // 86_400) - 1
        player = self._post(
            "player", videoId=video_id, playbackContext={"contentPlaybackContext": {"signatureTimestamp": stamp}}
        )
        url = dig(player, "playbackTracking", "videostatsPlaybackUrl", "baseUrl")
        if url:
            nonce = "".join(random.choices(string.ascii_letters + string.digits + "-_", k=16))
            request(url, params={"ver": 2, "c": "WEB_REMIX", "cpn": nonce}, headers=self._headers())

    def lyrics(self, video_id):
        """Plain-text lyrics, via the "Lyrics" tab of the song's watch page."""
        page = self._post("next", videoId=video_id, isAudioOnly=True, enablePersistentPlaylistPanel=True)
        for tab in find_all(page, "tabRenderer"):
            nav = dig(tab, "endpoint", "browseEndpoint")
            if page_type(nav) == "MUSIC_PAGE_TYPE_TRACK_LYRICS" and dig(nav, "browseId"):
                shelf = find_all(self._post("browse", browseId=nav["browseId"]), "musicDescriptionShelfRenderer")
                return text(dig(shelf, 0, "description")) or None
        return None

    def overview(self):
        """Library playlists, and the home page as [(title, [Track | Collection])]."""
        library = self._browse_all("FEmusic_liked_playlists", 6)
        # Signed-out responses carry a sign-in prompt instead of the library grid.
        if not find_all(library[0], "musicTwoRowItemRenderer") and len(find_all(library[0], "gridRenderer")) != 1:
            raise Problem("YouTube Music doesn't see you as signed in. Connect again to refresh your login.")
        playlists = parse_all(library, "musicTwoRowItemRenderer", parse_card)
        try:
            home_pages = self._browse_all("FEmusic_home", 4)
        except Problem:
            home_pages = []
        home = []
        for shelf in find_all(home_pages, "musicCarouselShelfRenderer"):
            title = text(dig(shelf, "header", "musicCarouselShelfBasicHeaderRenderer", "title"))
            items = []
            for content in shelf.get("contents", []):
                if card := content.get("musicTwoRowItemRenderer"):
                    items.append(parse_card(card) or parse_song_card(card))
                elif row := content.get("musicResponsiveListItemRenderer"):
                    items.append(parse_song(row))
            items = [i for i in items if i]
            if title and items:
                home.append((title, items))
        return playlists, home

    def search(self, query):
        """(songs, albums and playlists) from all of YouTube Music."""
        with ThreadPoolExecutor(1) as pool:
            everything = pool.submit(self._post, "search", query=query)
            songs = parse_all(self._post("search", query=query, params=SONGS_ONLY), "musicResponsiveListItemRenderer", parse_song)
            try:
                cards = parse_all(everything.result(), "musicResponsiveListItemRenderer", parse_card_row)
            except Problem:
                cards = []
        return songs, cards

    def songs(self, browse_id):
        """Songs in a playlist, mix or album."""
        pages = self._browse_all(browse_id, 40)
        songs = parse_all(pages, "musicResponsiveListItemRenderer", parse_song)
        if not songs and browse_id.startswith("VLRD"):
            return self._mix(browse_id.removeprefix("VL"))
        # Album pages leave artist and art off each row; take them from the header.
        if header := find_all(pages[0], "musicResponsiveHeaderRenderer"):
            artist = text(header[0].get("straplineTextOne"))
            art = best_thumbnail(header[0].get("thumbnail"))
            for s in songs:
                s.artist = s.artist or artist
                s.cover.url = s.cover.url or art
        return songs

    def _mix(self, playlist_id):
        """Mixes made for you can have an empty page; their songs are in the queue that playing one gives."""
        pages = [self._post("next", playlistId=playlist_id, isAudioOnly=True, enablePersistentPlaylistPanel=True)]
        # shortcut: about 100 songs, follow more pages if mixes get longer (radios never end)
        if token := dig(find_all(pages[0], "nextRadioContinuationData"), 0, "continuation"):
            pages.append(self._post("next", continuation=token))
        return parse_all(pages, "playlistPanelVideoRenderer", parse_queue_song)


def dig(v, *path):
    """v[path[0]][path[1]]…, or None as soon as something is missing."""
    for key in path:
        try:
            v = v[key]
        except (KeyError, IndexError, TypeError):
            return None
    return v


def find_all(v, key):
    out = []
    if isinstance(v, dict):
        for k, child in v.items():
            if k == key:
                out.append(child)
            elif k not in ("menu", "frameworkUpdates", "counterpart"):  # counterpart: the same song as a video
                out += find_all(child, key)
    elif isinstance(v, list):
        for child in v:
            out += find_all(child, key)
    return out


def parse_all(pages, key, parse):
    """Everything `parse` accepts, without repeats."""
    found = {}
    for item in map(parse, find_all(pages, key)):
        if item:
            found.setdefault(item.video_id if isinstance(item, Track) else item.browse_id, item)
    return list(found.values())


def continuation(page):
    """The "load more" token, in the older ctoken style or the 2025 continuation command."""
    if old := find_all(page, "nextContinuationData"):
        return old[0].get("continuation")
    return next((c["token"] for c in find_all(page, "continuationCommand") if c.get("token")), None)


def text(v):
    return "".join(r.get("text", "") for r in dig(v, "runs") or [])


def page_type(nav):
    return dig(nav, "browseEndpointContextSupportedConfigs", "browseEndpointContextMusicConfig", "pageType")


def video_thumb_id(url):
    """https://i.ytimg.com/vi/<id>/hqdefault.jpg?… → <id>"""
    return url.partition("i.ytimg.com/vi/")[2].split("/")[0] or None


def _google_art(url):
    return "=" in url and ("googleusercontent.com" in url or "ggpht.com" in url)


def best_thumbnail(v):
    """Largest thumbnail, upsized for Google-hosted square art."""
    url = dig(find_all(v, "thumbnails"), 0, -1, "url")
    if not url:
        return None
    if _google_art(url):
        return url.split("=")[0] + "=w544-h544-l90-rj"
    # Video thumbnails: hqdefault has black bars baked in; hq720 is the clean 16:9 frame.
    video = video_thumb_id(url)
    return f"https://i.ytimg.com/vi/{video}/hq720.jpg" if video else url


def art_candidates(url, large):
    """URLs to try for a cover, best first. `large` is for the Now playing cover."""
    if video := video_thumb_id(url):
        names = ["maxresdefault", "hq720", "sddefault"] if large else ["hq720", "hqdefault"]
        return [f"https://i.ytimg.com/vi/{video}/{n}.jpg" for n in names]
    if large and _google_art(url):
        return [url.split("=")[0] + "=w1200-h1200-l90-rj", url]
    return [url]


def _collection(nav, title, subtitle, art):
    browse_id = dig(nav, "browseId")
    kind = {"MUSIC_PAGE_TYPE_ALBUM": "album", "MUSIC_PAGE_TYPE_PLAYLIST": "playlist"}.get(page_type(nav))
    if not browse_id or not kind or not title:
        return None  # artists, podcasts, etc.
    if kind == "playlist" and browse_id.startswith("VLRD"):
        kind = "mix"
    return Collection(title, subtitle, kind, Cover(fnv(browse_id), art), browse_id=browse_id, loaded=False, saved=False)


def parse_card(r):
    nav = dig(r, "navigationEndpoint", "browseEndpoint")
    return _collection(nav, text(r.get("title")), text(r.get("subtitle")), best_thumbnail(r.get("thumbnailRenderer")))


def parse_card_row(r):
    """Album and playlist rows in search results."""
    subtitle = text(column(r, 1))
    # "Album • Daft Punk • 2013": the kind says nothing the tile doesn't.
    kind, _, rest = subtitle.partition(" • ")
    if rest and kind in ("Album", "Playlist", "Single", "EP"):
        subtitle = rest
    nav = dig(r, "navigationEndpoint", "browseEndpoint")
    return _collection(nav, text(column(r, 0)), subtitle, best_thumbnail(r.get("thumbnail")))


def parse_song_card(r):
    """Song tiles on the home page ("Listen again" etc.)."""
    video_id = dig(r, "navigationEndpoint", "watchEndpoint", "videoId")
    if not video_id:
        return None
    artist = next((p for p in text(r.get("subtitle")).split(" • ") if p not in ("Song", "Video")), "")
    return Track(text(r.get("title")), artist, "", 0, Cover(fnv(video_id), best_thumbnail(r.get("thumbnailRenderer"))), video_id=video_id)


def column(r, i):
    return dig(r, "flexColumns", i, "musicResponsiveListItemFlexColumnRenderer", "text")


def parse_song(r):
    overlay = ("overlay", "musicItemThumbnailOverlayRenderer", "content", "musicPlayButtonRenderer", "playNavigationEndpoint")
    video_id = (
        dig(r, "playlistItemData", "videoId")
        or dig(column(r, 0), "runs", 0, "navigationEndpoint", "watchEndpoint", "videoId")
        or dig(r, *overlay, "watchEndpoint", "videoId")
    )
    title = text(column(r, 0))
    if not video_id or not title:
        return None
    # Column 1 is "Artist" or "Song • Artist • Album • 3:21" depending on the page.
    second = text(column(r, 1)).split(" • ")
    parts = [p for p in second if p not in ("Song", "Video", "Episode")] + ["", ""]
    album = text(column(r, 2))
    if not album or album.endswith((" plays", " views")):  # search results put the play count there
        album = parts[1]
    if parse_duration(album) is not None:
        album = ""
    fixed = dig(r, "fixedColumns", 0, "musicResponsiveListItemFixedColumnRenderer", "text", "runs", 0, "text")
    duration = parse_duration(fixed or second[-1]) or 0
    return Track(title, parts[0], album, duration, Cover(fnv(video_id), best_thumbnail(r.get("thumbnail"))), video_id=video_id)


def parse_queue_song(r):
    title = text(r.get("title"))
    if not r.get("videoId") or not title:
        return None
    # "Artist • Album • 2001", or "Artist • 145M views • 732K likes" for videos.
    parts = text(r.get("longBylineText")).split(" • ") + [""]
    album = "" if parts[1].endswith((" plays", " views")) else parts[1]
    duration = parse_duration(text(r.get("lengthText"))) or 0
    return Track(title, parts[0], album, duration, Cover(fnv(r["videoId"]), best_thumbnail(r.get("thumbnail"))), video_id=r["videoId"])


def parse_duration(s):
    secs = 0
    for part in s.strip().split(":"):
        if not part.isdecimal():
            return None
        secs = secs * 60 + int(part)
    return secs
