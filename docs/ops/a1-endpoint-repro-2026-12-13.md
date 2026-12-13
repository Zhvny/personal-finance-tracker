# A1 — Broken Endpoint Repro/Root-Cause

**Date:** 2026-12-13  
**Env:** local code/import/TestClient repro. Full Docker compose build failed (xgboost/scikit-learn compile exhausted Docker Desktop; EOF). Monolith+TestClient repro ran locally (read-only GETs + one invalid PATCH).

## Status

| Endpoint | Symptom (STATE) | Root cause | Fix landed | Repro |
|---|---|---|---|---|
| `PATCH/DELETE /api/goals/{id}` via legacy UI | 422 (`/goals/undefined`) | `goals_service._parse_row()` returned `goal_id` but no `id`; legacy `advanced.jsx` used `g.id` -> `undefined` URL | `b8c26f2` adds `id` alias + frontend guard/fallback | PASS: `_parse_row` returns `id==goal_id`; `GET /api/goals` 200 with `id`+`goal_id` present; `PATCH /api/goals/undefined` 422 int_parsing (expected for bad id) |
| `/api/merchant-map*` | 400/502 | GET endpoints required `write` scope (router-level); `receipt_reader.jsx` used raw `fetch` without auth token/base helper; `allocation/simulate` lost auth during refactor | `1be404c` splits read/write scopes + uses `apiFetch`; `2135288` restores auth on simulate | PASS: route deps show `require_scope` on all 6 routes; `GET /api/merchant-map` 200 |
| `/api/stocks/*`, `/api/ml-stocks/*` | 502 + circuit-open | `stocks` router initialized config/repo/service at import time; init failure crashed market service boot -> gateway upstream failure/circuit open | `3d0c937` lazy-init stocks service (503 clear error instead of boot crash) | PASS: `stocks`/`ml_stocks` import clean; `GET /api/stocks/macro` 200; `GET /api/ml-stocks/summary` 200 (empty, graceful) |

## Evidence

- `packages/api/backend/finance/goals_service.py`: response includes `id` and `goal_id`.
- `packages/web/src/pages/advanced.jsx`: guards falsy id; uses `goal.id ?? goal.goal_id`.
- `packages/api/backend/routers/merchant.py`: all routes have explicit auth deps (simulate fixed in `2135288`).
- `packages/web/src/pages/receipt_reader.jsx`: uses `apiFetch` (adds Bearer token).
- Import checks: `stocks`, `ml_stocks`, `merchant`, `goals_service` OK.
- `pytest tests/unit/test_goals_service.py tests/unit/test_goal_patch.py -q` => 22 passed.

## Blocker for full compose/gateway smoke

- `docker compose up -d --build` (alpine) failed during image build (`xgboost`/`scikit-learn` source compile, Docker engine EOF). 
- Fix applied: `5f90202` switched Dockerfile to `python:3.12-slim` (prebuilt wheels). Image built OK (`pf-tracker-gateway:latest`).
- Container smoke: `market` service booted on slim image (uvicorn up, prisma connected). `/health/live` 200. Auth-protected endpoints returned structured 503 (auth not configured in isolated run), not 502/crash.
- Remaining for full compose smoke: host port 5432 conflict with existing local Postgres prevents default compose postgres bind; run compose with override or point services to host.docker.internal.

## Next commands (when image available)

```powershell
docker compose up -d --build
Invoke-WebRequest http://localhost:8444/health
# with auth token:
# GET /api/goals
# PATCH /api/goals/{id} (valid id)
# GET /api/merchant-map
# GET /api/stocks/...
# GET /api/ml-stocks/...
docker compose logs --tail=200 gateway market insights ledger
```
