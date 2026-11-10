"""Covers for the page: fetched from YouTube once and kept on disk.

The page pulls nothing from the outside network — it is served by the daemon,
and the tablet may be without one — so covers come from here. A cover is small
and never changes, so one trip to YouTube serves every later listing.
"""

from __future__ import annotations

import os
from pathlib import Path

import httpx

from helper.env import CACHE_DIR
from helper.sources.ytdlp import VIDEO_ID

THUMBS_DIR = CACHE_DIR / "thumbs"
COVER_URL = "https://i.ytimg.com/vi/{video_id}/mqdefault.jpg"
TIMEOUT = 10.0


def path_for(video_id: str) -> Path:
    return THUMBS_DIR / f"{video_id}.jpg"


def _download(video_id: str) -> bytes | None:
    try:
        response = httpx.get(
            COVER_URL.format(video_id=video_id), timeout=TIMEOUT, follow_redirects=True
        )
    except httpx.HTTPError:
        return None

    if response.status_code != 200 or not response.content:
        return None

    return response.content


def cover(video_id: str) -> Path | None:
    """The cover file, downloading it once; None when YouTube has no cover."""
    if not VIDEO_ID.match(video_id):
        return None

    path = path_for(video_id)

    if path.is_file():
        return path

    data = _download(video_id)

    if data is None:
        return None

    THUMBS_DIR.mkdir(parents=True, exist_ok=True)
    # A half-written file would be served as a cover forever: write beside it
    # and put it in place in one step.
    temporary = path.with_suffix(".jpg.part")
    temporary.write_bytes(data)
    os.replace(temporary, path)

    return path
