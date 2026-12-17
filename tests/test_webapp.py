"""移动端网页服务测试。"""

from __future__ import annotations

import json
import threading
import urllib.request

import pytest

from picbatch.webapp import _is_usable_lan, create_server, lan_ip, web_dir


@pytest.fixture()
def server():
    srv = create_server("127.0.0.1", 0)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    try:
        yield srv, f"http://127.0.0.1:{srv.server_address[1]}"
    finally:
        srv.shutdown()
        srv.server_close()


def _get(url: str) -> tuple[int, str, bytes]:
    with urllib.request.urlopen(url, timeout=5) as resp:
        return resp.status, resp.headers.get("Content-Type", ""), resp.read()


def test_web_dir_contains_app_files() -> None:
    d = web_dir()
    for name in (
        "index.html",
        "app.css",
        "app.js",
        "manifest.json",
        "sw.js",
        "icon-192.png",
        "icon-512.png",
    ):
        assert (d / name).is_file(), name


def test_serve_index_page(server) -> None:
    _, base = server
    status, ctype, body = _get(base + "/")
    assert status == 200
    assert "text/html" in ctype
    assert "PicBatch".encode() in body


def test_serve_static_assets(server) -> None:
    _, base = server
    for path in ("/app.js", "/app.css", "/manifest.json", "/sw.js", "/icon-192.png"):
        status, _, body = _get(base + path)
        assert status == 200 and body, path
    _, _, body = _get(base + "/manifest.json")
    manifest = json.loads(body.decode("utf-8"))
    assert manifest["short_name"] == "PicBatch"
    assert len(manifest["icons"]) == 2


def test_is_usable_lan() -> None:
    assert _is_usable_lan("192.168.1.5")
    assert _is_usable_lan("10.0.0.8")
    assert _is_usable_lan("172.16.3.4")
    assert _is_usable_lan("172.31.0.1")
    assert not _is_usable_lan("172.32.0.1")
    assert not _is_usable_lan("198.18.0.1")
    assert not _is_usable_lan("127.0.0.1")
    assert not _is_usable_lan("169.254.1.1")
    assert not _is_usable_lan("8.8.8.8")


def test_lan_ip_returns_string() -> None:
    ip = lan_ip()
    assert isinstance(ip, str) and ip.count(".") == 3


def test_index_references_assets(server) -> None:
    _, base = server
    _, _, body = _get(base + "/")
    html = body.decode("utf-8")
    for ref in ("app.css", "app.js", "manifest.json"):
        assert ref in html
    # 七个功能面板都应存在
    for key in ("compress", "convert", "watermark", "resize", "rename", "info", "collage"):
        assert f'id="panel-{key}"' in html
