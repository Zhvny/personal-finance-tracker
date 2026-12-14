"""Q3.3 WS proxy contract: auth gate, upstream resolution, and /ws + /api/ws routes."""

from types import SimpleNamespace

import pytest

from services.gateway.main import _check_ws_auth, _resolve_ws_upstream, _ws_routes, create_app


def test_ws_routes_empty_when_unset(monkeypatch):
    monkeypatch.delenv("ALPHA_WS_ROUTES", raising=False)
    assert _ws_routes() == []


def test_resolve_ws_upstream_default(monkeypatch):
    monkeypatch.delenv("ALPHA_WS_ROUTES", raising=False)
    assert _resolve_ws_upstream("notifications/abc") == "http://localhost:8450"


def test_resolve_ws_upstream_prefixed(monkeypatch):
    monkeypatch.setenv("ALPHA_WS_ROUTES", "notifications=http://platform:8450,market=http://market:8453")
    assert _resolve_ws_upstream("market/ticks") == "http://market:8453"
    assert _resolve_ws_upstream("notifications/x") == "http://platform:8450"
    assert _resolve_ws_upstream("unknown/x") == "http://localhost:8450"


def test_gateway_registers_both_ws_and_api_ws_routes():
    app = create_app()
    ws_paths = {r.path for r in app.routes if getattr(r, "path", "").endswith("/{path:path}") and "ws" in r.path}
    assert "/ws/{path:path}" in ws_paths
    assert "/api/ws/{path:path}" in ws_paths


@pytest.mark.asyncio
async def test_ws_auth_rejects_missing_token(monkeypatch):
    monkeypatch.setenv("FINANCE_TRACKER_DEV_MODE", "0")
    monkeypatch.setenv("FINANCE_TRACKER_API_KEY", "secret")
    ws = SimpleNamespace(
        headers={},
        query_params={},
        client=SimpleNamespace(host="8.8.8.8"),
    )
    assert await _check_ws_auth(ws) is None


@pytest.mark.asyncio
async def test_ws_auth_accepts_query_token(monkeypatch):
    monkeypatch.setenv("FINANCE_TRACKER_DEV_MODE", "0")
    monkeypatch.setenv("FINANCE_TRACKER_API_KEY", "secret")
    ws = SimpleNamespace(
        headers={},
        query_params={"token": "secret"},
        client=SimpleNamespace(host="8.8.8.8"),
    )
    assert await _check_ws_auth(ws) == "secret"


@pytest.mark.asyncio
async def test_ws_auth_accepts_bearer_header(monkeypatch):
    monkeypatch.setenv("FINANCE_TRACKER_DEV_MODE", "0")
    monkeypatch.setenv("FINANCE_TRACKER_API_KEY", "secret")
    ws = SimpleNamespace(
        headers={"authorization": "Bearer secret"},
        query_params={},
        client=SimpleNamespace(host="8.8.8.8"),
    )
    assert await _check_ws_auth(ws) == "secret"


@pytest.mark.asyncio
async def test_ws_auth_dev_mode_loopback_only(monkeypatch):
    monkeypatch.setenv("FINANCE_TRACKER_DEV_MODE", "1")
    monkeypatch.delenv("FINANCE_TRACKER_API_KEY", raising=False)
    non_loopback = SimpleNamespace(headers={}, query_params={}, client=SimpleNamespace(host="8.8.8.8"))
    loopback = SimpleNamespace(headers={}, query_params={}, client=SimpleNamespace(host="127.0.0.1"))
    assert await _check_ws_auth(non_loopback) is None
    assert await _check_ws_auth(loopback) == "dev"
