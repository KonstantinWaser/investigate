"""App icon and manifest: Edge installs the page as the app "Investigate" with its icon.

Intent source: the task ask (manifest and icons referenced from every page's head, served within
each page's content-security policy, nothing else about the interface changed).
"""

from __future__ import annotations

import json
import re
import struct
from datetime import UTC, datetime

import pytest

from investigate.config import Depth
from investigate.server import HistoryServer
from investigate.service import execute_run
from tests.fakes import FakeRunner
from tests.test_server import Client

PNG = b"\x89PNG\r\n\x1a\n"


@pytest.fixture
def client(home):
    srv = HistoryServer(home, FakeRunner(), port=0)
    srv.start()
    yield Client(srv)
    srv.stop()


def _png_size(data: bytes) -> tuple[int, int]:
    assert data.startswith(PNG)
    return struct.unpack(">II", data[16:24])


def test_manifest_names_the_app_and_its_icons_are_real_pngs_of_the_declared_size(client):
    status, headers, body = client.get("/manifest.webmanifest")
    assert status == 200 and headers["Content-Type"] == "application/manifest+json"
    manifest = json.loads(body)
    assert manifest["name"] == "Investigate" and manifest["display"] == "standalone"
    assert manifest["start_url"] == "/"
    declared = {(i["sizes"], i.get("purpose", "any")) for i in manifest["icons"]}
    assert ("192x192", "any") in declared and ("512x512", "any") in declared
    for icon in manifest["icons"]:
        status, headers, data = client.get(icon["src"])
        width = int(icon["sizes"].split("x")[0])
        assert status == 200 and headers["Content-Type"] == "image/png"
        assert _png_size(data) == (width, width)


def test_favicon_and_touch_icon_are_served(client):
    status, headers, ico = client.get("/favicon.ico")
    assert status == 200 and headers["Content-Type"] == "image/x-icon"
    assert ico[:4] == b"\0\0\1\0" and PNG in ico
    status, _, data = client.get("/icons/apple-touch-icon.png")
    assert status == 200 and _png_size(data) == (180, 180)


@pytest.mark.parametrize("path", ["/icons/nope.png", "/icons/..%2fserver.py", "/icons/x.txt"])
def test_unknown_icon_is_not_found(client, path):
    assert client.get(path)[0] == 404


def _pages(home, client):
    run = execute_run(
        "topic", Depth.QUICK, home=home, runner=FakeRunner(), now=datetime(2026, 2, 1, tzinfo=UTC)
    )
    return ["/", "/capture", "/settings", "/setup", f"/runs/{run.id}/"]


def test_every_page_links_manifest_and_icons_and_its_policy_allows_them(home, client):
    for path in _pages(home, client):
        status, headers, body = client.get(path)
        html = body.decode()
        assert status == 200, path
        for needle in (
            'rel="manifest" href="/manifest.webmanifest"',
            'rel="apple-touch-icon" href="/icons/apple-touch-icon.png"',
            'href="/icons/icon-192.png"',
            'href="/favicon.ico"',
        ):
            assert needle in html, (path, needle)
        csp = headers.get("Content-Security-Policy", "")
        if "default-src 'none'" in csp:
            assert "manifest-src 'self'" in csp, path
            assert re.search(r"img-src[^;]*'self'", csp), path
