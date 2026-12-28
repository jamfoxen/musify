"""Where Musify keeps things, plus the bits of HTTP every module shares."""

import gzip
import http.client
import json
import os
import urllib.parse
import urllib.request
from pathlib import Path

from . import __version__

HOME = Path.home()
DATA = Path(os.environ.get("XDG_DATA_HOME") or HOME / ".local/share") / "musify"
CACHE = Path(os.environ.get("XDG_CACHE_HOME") or HOME / ".cache") / "musify"
AGENT = f"Musify/{__version__} (Linux music player)"


class Problem(Exception):
    """Something went wrong that the user should read about."""


def private_dir(path):
    path.mkdir(parents=True, exist_ok=True)
    path.chmod(0o700)
    return path


def write_private(path, data):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "wb") as f:
        os.fchmod(f.fileno(), 0o600)
        f.write(data)


class _Redirects(urllib.request.HTTPRedirectHandler):
    """urllib resends every header after a redirect; the login must not follow to another host."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new and new.host != req.host:
            for name in ("Cookie", "Authorization"):
                new.remove_header(name)
        return new


_opener = urllib.request.build_opener(_Redirects)


def request(url, params=None, body=None, headers=None, timeout=20):
    """Bytes of a GET (or a JSON POST when `body` is given). Raises OSError on any failure."""
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    headers = {"User-Agent": AGENT, "Accept-Encoding": "gzip"} | (headers or {})
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    try:
        with _opener.open(urllib.request.Request(url, data, headers), timeout=timeout) as r:
            raw = r.read()
            return gzip.decompress(raw) if r.headers.get("Content-Encoding") == "gzip" else raw
    except (http.client.HTTPException, EOFError) as e:  # cut off halfway
        raise OSError(str(e)) from e
