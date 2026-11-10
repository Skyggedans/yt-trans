"""Covers: the page pulls nothing from the network, so the daemon fetches them.

A cover is small and never changes, so it is kept on disk and given from there:
a repeated list costs YouTube nothing.
"""

from helper import thumbs


def cover_stub(monkeypatch, data=b"\xff\xd8jpeg"):
    calls = []

    def download(video_id):
        calls.append(video_id)

        return data

    monkeypatch.setattr(thumbs, "_download", download)

    return calls


def test_a_cover_comes_from_youtube_once(tmp_path, monkeypatch):
    monkeypatch.setattr(thumbs, "THUMBS_DIR", tmp_path)
    calls = cover_stub(monkeypatch)

    first = thumbs.cover("abcdefghijk")
    second = thumbs.cover("abcdefghijk")

    assert first == second == tmp_path / "abcdefghijk.jpg"
    assert first.read_bytes() == b"\xff\xd8jpeg"
    # The second time the cover lies on the disk: YouTube is not asked again.
    assert calls == ["abcdefghijk"]


def test_a_missing_cover_is_not_stored(tmp_path, monkeypatch):
    monkeypatch.setattr(thumbs, "THUMBS_DIR", tmp_path)
    monkeypatch.setattr(thumbs, "_download", lambda video_id: None)

    assert thumbs.cover("abcdefghijk") is None
    assert not (tmp_path / "abcdefghijk.jpg").exists()


def test_a_foreign_identifier_never_reaches_youtube(tmp_path, monkeypatch):
    monkeypatch.setattr(thumbs, "THUMBS_DIR", tmp_path)

    def explode(video_id):
        raise AssertionError("YouTube must not be asked for a foreign identifier")

    monkeypatch.setattr(thumbs, "_download", explode)

    assert thumbs.cover("../../etc/passwd") is None


async def test_the_page_gets_the_cover(client, tmp_path, monkeypatch):
    monkeypatch.setattr(thumbs, "THUMBS_DIR", tmp_path)
    cover_stub(monkeypatch)

    response = await client.get("/v1/thumbs/abcdefghijk")

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/jpeg"
    assert response.content == b"\xff\xd8jpeg"
    # Covers never change: the browser may keep one for a week.
    assert "max-age" in response.headers.get("cache-control", "")


async def test_an_unknown_cover_is_a_404(client, tmp_path, monkeypatch):
    monkeypatch.setattr(thumbs, "THUMBS_DIR", tmp_path)
    monkeypatch.setattr(thumbs, "_download", lambda video_id: None)

    assert (await client.get("/v1/thumbs/abcdefghijk")).status_code == 404


async def test_a_broken_identifier_is_a_400(client):
    assert (await client.get("/v1/thumbs/not-an-id")).status_code == 400
