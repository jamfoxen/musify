# Musify

A music player for Linux, written in Python with [PyQt6](https://riverbankcomputing.com/software/pyqt/) and Qt Quick. It plays your YouTube
Music library and music from a folder on your computer.

## Install

Download the AppImage or the RPM from [Releases](https://github.com/jamfoxen/musify/releases):

- **AppImage:** `chmod +x Musify-*.AppImage` and run it.
- **RPM (Fedora):** `sudo dnf install ./musify-*.rpm`

When a newer version is out, an update button appears at the top right. It replaces the
AppImage in place, or installs the new RPM (asking for your password). Musify checks GitHub for new releases once each time it starts.

## Run from source

With [uv](https://docs.astral.sh/uv/):

```sh
uv run python -m musify             # reads your music folder
uv run python -m unittest           # tests
scripts/package.sh                  # builds the RPM and AppImage into dist/
```

Or on Fedora without uv: `sudo dnf install python3-pyqt6 python3-mutagen`, then `python3 -m musify`.

To add an AppImage to your app launcher, run `scripts/install-desktop.sh ~/path/to/Musify.AppImage`.

`musify/app.py` holds the state and everything the window can do; `musify/qml` draws it.

## YouTube Music

Press **Connect YouTube Music** in the sidebar. Musify looks for a Firefox profile that's signed
in to YouTube and copies its youtube.com cookies to `~/.local/share/musify/youtube-cookies.txt`
(readable only by you). If none is signed in, it opens a Firefox window; sign in there and
close it.

Musify then loads your playlists, Liked Music and the mixes from your home page. Liking a
song in Musify likes it on your YouTube account. Songs you play are added to your YouTube
history, so your mixes and recommendations follow what you listen to. Songs are downloaded with **yt-dlp** into
`~/.cache/musify/audio` when you play them.

yt-dlp needs a JavaScript runtime and YouTube's challenge solver:

```sh
sudo dnf install yt-dlp nodejs
pip install --user yt-dlp-ejs
```

This isn't an official YouTube integration and goes against YouTube's Terms of Service. It can
break when YouTube changes things; updating yt-dlp usually fixes it.

## Use

```sh
musify                 # reads your music folder (usually ~/Music)
musify ~/some/folder   # reads another folder
```

- Click a song to play it; the rest of that list becomes the queue.
- The window is frosted glass over the cover you're playing. On KDE
  (Wayland) the desktop shows through it too.
- The strip across the bottom is the queue, each song as wide as it is long. Click the
  current song to seek, or a later one to jump to it.
- Search looks through your library and all of YouTube Music: songs, albums and playlists.
- The broadcast button next to the volume shows what you're playing on your Discord profile
  ("Listening to …", with the cover and a link for YouTube songs). It's off by default and only
  talks to the Discord app running on your computer.
- Space plays and pauses, Ctrl+F searches, F11 (or double-clicking the top bar) goes fullscreen
  and Escape leaves Now playing.
- Lyrics come from an `.lrc` file next to a local song, otherwise from
  [LRCLIB](https://lrclib.net) or YouTube Music (this sends the song's title, artist, album
  and length). They're cached in `~/.cache/musify/lyrics`.

## Fonts

Onest and Bricolage Grotesque, bundled under the SIL Open Font License (see `assets/fonts`).

## License

Musify's own code is MIT. PyQt6 is GPL v3, so the AppImage, which contains it, is distributed
under the GPL v3 as a whole. It also contains KDE's KWindowSystem (LGPL).
