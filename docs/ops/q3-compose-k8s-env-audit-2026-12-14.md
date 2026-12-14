# Q3.1/Q3.2 Audit — Compose/K8s Env & Secret Parity (code-only)

**Date:** 2026-12-14  
**Scope:** `docker-compose.yml`, `docker-compose.prod.yml`, `docker-compose.override.yml`, `k8s/*.yaml`  
**Method:** static manifest audit (no cluster/prod access)

## Summary (high-signal)

| Finding | Severity | Compose dev | Compose prod | K8s |
|---|---|---|---|---|
| `ALPHA_SERVICE_TOKEN` missing/optional | High | required (`:?`) | **missing** | **missing** in gateway+all services |
| `FINANCE_TRACKER_API_KEY` missing/optional | High | optional empty (`:-`) | **missing** | **missing** |
| `SECRET_KEY` missing for services | High | required for python-common | set (api only) | **missing** in gateway+services |
| `ALPHA_GATEWAY_TARGETS`/service wiring | Med | present | present (api/web shape differs) | present (gateway) |
| `ALLOWED_IP_WHITELIST` not configured | Med | missing | missing | missing (default-deny => may block legit ingress) |
| DB creds hardcoded in dev compose | Med (dev-only) | hardcoded `postgres:password` in yaml | uses `${POSTGRES_PASSWORD}` | uses secretKeyRef (ok) |
| Shared image `finance-tracker-api:latest` | Known debt #2 | shared build | shared build | `:latest` for all services |
| No redis service in compose | Low/info | missing | missing | `k8s/redis.yaml` exists |
| Health probes | OK | python-common liveness; gateway/pg/web probes | present | liveness+readiness present |

## Evidence

- `docker-compose.yml`: requires `ALPHA_SERVICE_TOKEN` and `SECRET_KEY`; sets `FINANCE_TRACKER_API_KEY` as optional empty; hardcodes `DATABASE_URL`/`POSTGRES_PASSWORD` for dev.
- `docker-compose.prod.yml`: sets `POSTGRES_PASSWORD` and `SECRET_KEY`; **no** `ALPHA_SERVICE_TOKEN`, **no** `FINANCE_TRACKER_API_KEY`.
- `k8s/gateway.yaml`: sets only `ALPHA_GATEWAY_PORT` + `ALPHA_GATEWAY_TARGETS`; no auth/secret envs.
- `k8s/domain-services.yaml`: sets `ALPHA_SERVICE_PORT` + `DATABASE_URL` secretRef only; no `SECRET_KEY`/`ALPHA_SERVICE_TOKEN`/`FINANCE_TRACKER_API_KEY`.
- Code behavior: missing API key => `503 Server is not configured for authentication` (observed in gateway smoke); missing service token breaks gateway->downstream trust path.

## Risks

- Prod/K8s can boot but reject authenticated traffic (503) or run with unintended auth posture.
- Service-to-service calls may fail closed/open depending on path when `ALPHA_SERVICE_TOKEN` absent.
- Default-deny IP whitelist without explicit allowlist can block real ingress/gateway paths unless service-token bypass applies.

## Recommended fixes (small, explicit)

1. **Define required env contract** (single list): `SECRET_KEY`, `ALPHA_SERVICE_TOKEN`, `FINANCE_TRACKER_API_KEY`, `DATABASE_URL`, `ALLOWED_IP_WHITELIST` (or explicit `*` decision), `FINANCE_TRACKER_HMAC_KEY`.
2. **Compose prod:** add `ALPHA_SERVICE_TOKEN`, `FINANCE_TRACKER_API_KEY`, `ALLOWED_IP_WHITELIST` as required (`:?`) / explicit.
3. **K8s:** add envs via Secret/ConfigMap refs in `gateway.yaml` + `domain-services.yaml`; do not inline secrets.
4. **Dev compose:** keep dev defaults but document; consider `${FINANCE_TRACKER_API_KEY:?}` for parity.
5. **Add CI check:** render manifests and assert required env keys present (code-only gate).
6. **Before prod apply:** confirm secret manager keys exist and values rotated (B3).

## Status (this pass)

- [x] (1/2/3 partial) Prod compose + k8s gateway/domain-services patched to reference required env/secret keys; `.env.example` + `.env.prod.example` updated.
- [ ] Secret manager / cluster `app-secret` keys must be created with real values before prod/k8s apply (B3, owner action).
- [ ] Decide `ALLOWED_IP_WHITELIST` value for real ingress path (default-deny blocks non-loopback when empty).
- [x] CI manifest/env-contract check added (`tests/unit/test_deploy_env_contract.py`).
- [ ] Dev compose still allows empty `FINANCE_TRACKER_API_KEY` (friction vs convenience tradeoff).

## Not audited (needs access)

- Actual cluster secret values / secret manager bindings
- K8s ingress/Tailscale network path vs `ALLOWED_IP_WHITELIST`
- Live prod/staging env parity
