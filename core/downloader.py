"""Resumable, checksum-verifying downloader (stdlib only)."""

from __future__ import annotations

import hashlib
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Callable

ProgressCb = Callable[[int, int], None]  # (bytes_done, bytes_total) -> None
StatusCb = Callable[[str], None]

CHUNK = 256 * 1024
USER_AGENT = "PenguWin/0.1 python-urllib"


class DownloadError(RuntimeError):
    pass


def _existing_size(path: Path) -> int:
    return path.stat().st_size if path.exists() else 0


def download(
    url: str,
    dest: str | Path,
    *,
    sha256: str = "",
    progress: ProgressCb | None = None,
    status: StatusCb | None = None,
) -> Path:
    """
    Download `url` to `dest`, resuming a partial file if present.

    If `sha256` is given, the finished file must match or DownloadError is raised
    (the bad file is deleted so a retry starts clean).
    """
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(dest.suffix + ".part")

    already = _existing_size(part)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    if already:
        req.add_header("Range", f"bytes={already}-")
        if status:
            status(f"Resuming at {already / 1e6:.1f} MB")

    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            # If the server ignored our Range header we must start over.
            if already and resp.status != 206:
                already = 0
                mode = "wb"
            else:
                mode = "ab" if already else "wb"

            total = 0
            length = resp.headers.get("Content-Length")
            if length is not None:
                total = int(length) + already

            with open(part, mode) as f:
                done = already
                while True:
                    chunk = resp.read(CHUNK)
                    if not chunk:
                        break
                    f.write(chunk)
                    done += len(chunk)
                    if progress:
                        progress(done, total)

        # A dropped connection must NOT look like success: keep the .part file
        # so the next attempt resumes, and fail loudly.
        if total and done < total:
            raise DownloadError(
                f"Connection closed early: got {done} of {total} bytes "
                f"({done * 100 // total}%). Run again to resume."
            )
    except urllib.error.HTTPError as e:
        raise DownloadError(f"Server returned {e.code} for {url}") from e
    except urllib.error.URLError as e:
        raise DownloadError(f"Network error: {e.reason}") from e

    if sha256:
        if status:
            status("Verifying checksum…")
        actual = sha256_file(part)
        if actual.lower() != sha256.lower():
            part.unlink(missing_ok=True)
            raise DownloadError(
                "Checksum mismatch - the download may be corrupted or tampered with.\n"
                f"expected {sha256}\nactual   {actual}\nThe file was deleted; try again."
            )

    os.replace(part, dest)
    return dest


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()
