"""Q3.4 security hardening: anti-replay HMAC, rate limit, XFF/whitelist."""

import hashlib
import hmac
import time
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from packages.api.backend.security import core


def _req(method="POST", path="/api/expenses", headers=None, client_ip="127.0.0.1"):
    return SimpleNamespace(
        method=method,
        url=SimpleNamespace(path=path),
        headers=headers or {},
        client=SimpleNamespace(host=client_ip),
    )


def _sig(key: str, method: str, path: str, ts: int, body: bytes) -> str:
    canonical = f"{method}|{path}|{ts}|".encode() + body
    return "sha256=" + hmac.new(key.encode(), canonical, hashlib.sha256).hexdigest()


def test_hmac_accepts_valid_signature(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("FINANCE_TRACKER_API_KEY", "k")
    monkeypatch.setenv("FINANCE_TRACKER_HMAC_KEY", "hk")
    ts = int(time.time())
    body = b'{"amount":1}'
    req = _req(headers={
        "X-Request-Signature": _sig("hk", "POST", "/api/expenses", ts, body),
        "X-Request-Timestamp": str(ts),
    })
    core._verify_hmac(req, body)  # no raise


def test_hmac_rejects_tampered_body(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("FINANCE_TRACKER_API_KEY", "k")
    monkeypatch.setenv("FINANCE_TRACKER_HMAC_KEY", "hk")
    ts = int(time.time())
    req = _req(headers={
        "X-Request-Signature": _sig("hk", "POST", "/api/expenses", ts, b"original"),
        "X-Request-Timestamp": str(ts),
    })
    with pytest.raises(HTTPException) as e:
        core._verify_hmac(req, b"tampered")
    assert e.value.status_code == 403


def test_hmac_rejects_stale_timestamp_replay(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("FINANCE_TRACKER_API_KEY", "k")
    monkeypatch.setenv("FINANCE_TRACKER_HMAC_KEY", "hk")
    ts = int(time.time()) - 301
    body = b"{}"
    req = _req(headers={
        "X-Request-Signature": _sig("hk", "POST", "/api/expenses", ts, body),
        "X-Request-Timestamp": str(ts),
    })
    with pytest.raises(HTTPException) as e:
        core._verify_hmac(req, body)
    assert e.value.status_code == 403


def test_hmac_requires_signature_in_production(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("FINANCE_TRACKER_API_KEY", "k")
    req = _req(headers={})
    with pytest.raises(HTTPException) as e:
        core._verify_hmac(req, b"{}")
    assert e.value.status_code == 400


def test_hmac_optional_in_dev(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.delenv("FINANCE_TRACKER_HMAC_KEY", raising=False)
    req = _req(headers={})
    core._verify_hmac(req, b"{}")  # no raise


def test_rate_limit_blocks_after_limit(monkeypatch):
    monkeypatch.setenv("FINANCE_TRACKER_RATE_LIMIT", "2")
    core._rate_window.clear()
    core._check_rate_limit("1.2.3.4")
    core._check_rate_limit("1.2.3.4")
    with pytest.raises(HTTPException) as e:
        core._check_rate_limit("1.2.3.4")
    assert e.value.status_code == 429
    core._rate_window.clear()


def test_xff_ignored_for_untrusted_direct_ip():
    req = _req(client_ip="8.8.8.8", headers={"x-forwarded-for": "1.2.3.4"})
    assert core._effective_client_ip(req) == "8.8.8.8"


def test_xff_trusted_for_private_proxy():
    req = _req(client_ip="172.17.0.1", headers={"x-forwarded-for": "203.0.113.9, 172.17.0.1"})
    assert core._effective_client_ip(req) == "203.0.113.9"


@pytest.mark.asyncio
async def test_ip_whitelist_default_deny_blocks_public_ip(monkeypatch):
    monkeypatch.delenv("ALLOWED_IP_WHITELIST", raising=False)
    req = _req(method="GET", client_ip="8.8.8.8", headers={})

    async def _next(_):
        raise AssertionError("should not reach handler")

    resp = await core.audit_middleware(req, _next)
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_ip_whitelist_allows_valid_service_token(monkeypatch):
    monkeypatch.delenv("ALLOWED_IP_WHITELIST", raising=False)
    monkeypatch.setenv("ALPHA_SERVICE_TOKEN", "svc-secret")
    monkeypatch.setenv("FINANCE_TRACKER_RATE_LIMIT", "0")
    monkeypatch.setattr(core, "_write_audit", lambda **_: None)
    req = _req(method="GET", client_ip="8.8.8.8", headers={"x-service-token": "svc-secret"})

    async def _next(_):
        return SimpleNamespace(status_code=200, headers={})

    resp = await core.audit_middleware(req, _next)
    assert resp.status_code == 200
    assert resp.headers["X-Request-ID"]
