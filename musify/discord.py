""""Listening to …" on your Discord profile, through the desktop app's local IPC socket.
Off unless turned on; nothing is sent anywhere but the Discord app on this computer."""

import json
import os
import queue
import socket
import struct
import threading
import time
import uuid
from pathlib import Path

# The Discord application "Musify" (discord.com/developers). The id isn't a secret.
APP_ID = "1572922815102058528"
FOLDERS = [
    "",
    "app/com.discordapp.Discord",
    "app/dev.vencord.Vesktop",
    ".flatpak/com.discordapp.Discord/xdg-run",
    ".flatpak/dev.vencord.Vesktop/xdg-run",
    "snap.discord-canary",
    "snap.discord",
]
HANDSHAKE, FRAME, CLOSE = 0, 1, 2
QUIT = object()
# Seconds between updates: Discord ignores more than about 5 in 20 s, and then keeps showing an old song.
GAP = 5


class Pipe:
    """One running Discord client (Discord, Canary, Vesktop…)."""

    def __init__(self, path):
        self.sock = socket.socket(socket.AF_UNIX)
        self.sock.settimeout(3)  # a frozen client must not hang the thread that serves the others
        try:
            self.sock.connect(str(path))
            self._call(HANDSHAKE, {"v": 1, "client_id": APP_ID})
        except OSError:
            self.sock.close()
            raise

    def _send(self, op, body):
        data = json.dumps(body).encode()
        self.sock.sendall(struct.pack("<II", op, len(data)) + data)

    def _read(self, n):
        data = b""
        while len(data) < n:
            part = self.sock.recv(n - len(data))
            if not part:
                raise ConnectionError("Discord closed the connection")
            data += part
        return data

    def _call(self, op, body):
        self._send(op, body)
        answer, size = struct.unpack("<II", self._read(8))
        self._read(size)
        if answer == CLOSE:
            raise ConnectionError("Discord refused")

    def show(self, activity):
        args = {"pid": os.getpid(), "activity": activity}
        self._call(FRAME, {"cmd": "SET_ACTIVITY", "args": args, "nonce": str(uuid.uuid4())})

    def close(self):
        try:
            self._send(CLOSE, {})
        except OSError:
            pass
        self.sock.close()


def sockets():
    """Every Discord socket on this computer, without duplicates."""
    found = {}
    for key in ("XDG_RUNTIME_DIR", "TMPDIR", "TMP", "TEMP"):
        if base := os.environ.get(key):
            for sub in FOLDERS:
                for path in Path(base, sub).glob("discord-ipc-[0-9]"):
                    # Resolved: a client can show up under two names (a symlink, or TMPDIR = XDG_RUNTIME_DIR).
                    found[path.resolve()] = True
    return list(found)


class Discord:
    """Talks to Discord from its own thread, so a slow or missing Discord never blocks the UI."""

    def __init__(self):
        self._queue = queue.Queue()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def set(self, activity):
        """Show this song, or nothing when None."""
        self._queue.put(activity)

    def stop(self, wait=0):
        self._queue.put(QUIT)
        self._thread.join(wait)

    def _run(self):
        pipes = {}
        want, changed, ready = None, False, 0
        while True:
            # Wake for new songs, when a held back one may go out, or every 15 s to pick up
            # Discord clients started since.
            try:
                want, changed = self._queue.get(timeout=max(0, ready - time.monotonic()) if changed else 15), True
                while not self._queue.empty() and want is not QUIT:  # only the newest matters
                    want = self._queue.get()
            except queue.Empty:
                pass
            if want is QUIT:
                break
            if changed and time.monotonic() < ready:
                continue
            fresh = set()
            for path in sockets():
                if path not in pipes:
                    try:
                        pipes[path] = Pipe(path)
                        fresh.add(path)
                    except OSError:
                        pass
            for path in list(pipes):
                if changed or (path in fresh and want):
                    try:
                        pipes[path].show(want)
                    except OSError:  # that client quit; it's found again if it comes back
                        pipes.pop(path).close()
            if changed:
                changed, ready = False, time.monotonic() + GAP
        for pipe in pipes.values():
            try:
                pipe.show(None)
            except OSError:
                pass
            pipe.close()


def _fit(s):
    """Discord wants 2 to 128 characters per text field."""
    return s[:128] if len(s) >= 2 else s + "  "


def activity(track, span):
    """`span` is (start, end) in Unix milliseconds, or None while paused."""
    a = {
        "type": 2,  # Listening
        "status_display_type": 2,  # the song title in the member list
        "details": _fit(track.title),
        "state": _fit(track.artist if span else f"Paused · {track.artist}"),
        "assets": {"large_text": _fit(track.album or track.title)},
    }
    if (track.cover.url or "").startswith("https://"):
        a["assets"]["large_image"] = track.cover.url
    if span:
        start, end = span
        # Without a known length, Discord shows time elapsed instead of a bar.
        a["timestamps"] = {"start": start, "end": end} if end > start else {"start": start}
    if track.video_id:
        link = f"https://music.youtube.com/watch?v={track.video_id}"
        a["details_url"] = link
        a["buttons"] = [{"label": "Listen on YouTube Music", "url": link}]
    return a
