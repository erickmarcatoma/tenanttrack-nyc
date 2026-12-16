"""Installable app (manifest, icons) and offline support (service worker, offline page)."""

import re
import struct
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app

STATIC = Path(__file__).parent.parent / "app" / "static"


@pytest.fixture
def client():
    return TestClient(app)


def _png_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    return struct.unpack(">II", data[16:24])


def test_manifest_has_installable_icons(client):
    manifest = client.get("/static/manifest.json").json()
    assert manifest["display"] == "standalone"
    assert manifest["start_url"] == "/"
    sizes = {(i["sizes"], i.get("purpose", "any")) for i in manifest["icons"]}
    assert {("192x192", "any"), ("512x512", "any"), ("512x512", "maskable")} <= sizes
    for icon in manifest["icons"]:
        assert client.get(icon["src"]).status_code == 200
        w, h = _png_size(STATIC / icon["src"].removeprefix("/static/"))
        assert f"{w}x{h}" == icon["sizes"]


def test_pages_link_manifest_icons_and_local_htmx(client):
    html = client.get("/").text
    assert 'rel="manifest"' in html
    assert 'rel="apple-touch-icon" href="/static/icons/apple-touch-icon.png"' in html
    assert _png_size(STATIC / "icons" / "apple-touch-icon.png") == (180, 180)
    # htmx is served from our own origin so it's cached for offline use.
    assert 'src="/static/js/htmx.min.js"' in html
    assert "unpkg.com" not in html


def test_service_worker_served_from_root(client):
    res = client.get("/service-worker.js")
    assert res.status_code == 200
    assert "javascript" in res.headers["content-type"]


def test_service_worker_precaches_files_that_exist(client):
    sw = (STATIC / "service-worker.js").read_text()
    block = re.search(r"STATIC_FILES = \[(.*?)\]", sw, re.S).group(1)
    for path in re.findall(r'"([^"]+)"', block):
        assert client.get(path).status_code == 200, path
    for path in ("/offline?lang=en", "/offline?lang=es"):
        assert path in sw
        assert client.get(path).status_code == 200


@pytest.mark.parametrize(
    "lang,title,note",
    [
        ("en", "You&#39;re offline", "You&#39;re offline: showing saved data."),
        ("es", "Sin conexión", "Sin conexión: se muestran datos guardados."),
    ],
)
def test_offline_page_and_note_are_translated(client, lang, title, note):
    html = client.get("/offline", params={"lang": lang}).text
    assert f"<h1>{title}</h1>" in html
    assert 'id="saved-reports"' in html
    # Every page carries the (hidden) offline note for the service worker to reveal.
    assert note in client.get("/", params={"lang": lang}).text


def test_static_files_are_compressed(client):
    res = client.get("/static/js/htmx.min.js", headers={"Accept-Encoding": "gzip"})
    assert res.headers["content-encoding"] == "gzip"
