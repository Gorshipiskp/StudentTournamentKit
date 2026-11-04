"""Nginx platform config: API prefix must reach FastAPI unchanged."""

from __future__ import annotations

from pathlib import Path


def _nginx_conf() -> str:
    repo = Path(__file__).resolve().parents[3]
    return (repo / "infra" / "platform" / "nginx" / "default.conf").read_text(encoding="utf-8")


def test_nginx_api_proxy_keeps_prefix() -> None:
    text = _nginx_conf()
    assert "location /api/ {" in text
    assert "proxy_pass http://api:8000;" in text
    assert "proxy_pass http://api:8000/;" not in text


def test_nginx_hides_version_and_does_not_frame_deny_overlay() -> None:
    text = _nginx_conf()
    assert "server_tokens off;" in text
    assert "X-Frame-Options" not in text


def test_nginx_pages_are_not_cached_and_assets_are() -> None:
    text = _nginx_conf()
    assert "location /overlay/ {" in text
    assert "alias /usr/share/nginx/html/overlay/;" not in text.split("location /watch/")[0]
    assert 'add_header Cache-Control "no-cache";' in text
    assert 'add_header Cache-Control "public, max-age=31536000, immutable";' in text
    assert "location /director/ {" in text
    assert "location /judge/ {" in text
