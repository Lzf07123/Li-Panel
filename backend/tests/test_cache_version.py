import gzip

from fastapi.testclient import TestClient

from app import main


def test_assets_long_cache(client):
    r = client.get("/assets/whatever.js")
    # SPA fallback 会返回 index（无该文件时），仅验证响应头存在
    assert r.headers["cache-control"] == "public, max-age=31536000, immutable"


def test_precompressed_asset_negotiation(app, tmp_path, monkeypatch):
    dist = tmp_path / "dist"
    assets = dist / "assets"
    assets.mkdir(parents=True)
    source = b"export const panel = true;\n" * 80
    packed = gzip.compress(source, mtime=0)
    (assets / "panel.js").write_bytes(source)
    (assets / "panel.js.gz").write_bytes(packed)
    (assets / "plain.js").write_bytes(source)
    monkeypatch.setattr(main, "FRONTEND_DIST", dist)
    with TestClient(main.create_app(app.state.settings)) as client:
        url = "/assets/panel.js"
        preferred = {"Accept-Encoding": "br, gzip"}
        response = client.get(url, headers=preferred)
        assert response.status_code == 200
        assert response.content == source
        assert response.headers["content-encoding"] == "gzip"
        assert response.headers["content-type"].endswith("javascript")
        assert response.headers["content-length"] == str(len(packed))
        assert response.headers["vary"] == "Accept-Encoding"

        head = client.head(url, headers=preferred)
        assert head.status_code == 200
        assert head.headers["content-encoding"] == "gzip"
        assert head.content == b""

        conditional = client.get(url, headers={**preferred, "If-None-Match": response.headers["etag"]})
        assert conditional.status_code == 304
        assert conditional.headers["vary"] == "Accept-Encoding"

        identity = client.get(url, headers={"Accept-Encoding": "gzip;q=0, *;q=1"})
        assert identity.content == source
        assert "content-encoding" not in identity.headers
        assert identity.headers["vary"] == "Accept-Encoding"
        assert identity.headers["etag"] != response.headers["etag"]

        partial = client.get(url, headers={**preferred, "Range": "bytes=0-7"})
        assert partial.status_code == 206
        assert partial.content == source[:8]
        assert "content-encoding" not in partial.headers

        plain = client.get("/assets/plain.js", headers=preferred)
        assert plain.content == source
        assert "content-encoding" not in plain.headers


def test_api_no_store(client):
    r = client.get("/api/health")
    assert r.headers["cache-control"] == "no-store"
    assert r.headers["x-panel-version"] == "0.1.0"
    assert r.json()["version"] == "0.1.0"


def test_index_html_no_cache(client):
    """上线前修复：SPA 入口 index.html 不缓存，发版后立即生效。"""
    r = client.get("/")
    assert "text/html" in r.headers["content-type"]
    assert r.headers["cache-control"] == "no-cache"
