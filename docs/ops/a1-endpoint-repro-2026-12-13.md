# A1 — Broken Endpoint Repro/Root-Cause (static)

**Date:** 2026-12-13  
**Env:** local code inspection + import checks (Docker daemon not running; live HTTP repro pending).

## Status

| Endpoint | Symptom (STATE) | Static root cause | Fix landed | Live repro |
|---|---|---|---|---|
| `PATCH/DELETE /api/goals/{id}` via legacy UI | 422 (`/goals/undefined`) | `goals_service._parse_row()` returned `goal_id` but no `id`; legacy `advanced.jsx` used `g.id` → `undefined` URL | `b8c26f2` adds `id` alias + frontend guard/fallback | pending (Docker) |
| `/api/merchant-map*` | 400/502 | GET endpoints required `write` scope (router-level); `receipt_reader.jsx` used raw `fetch` without auth token/base helper. 502 likely gateway/upstream unavailable; 503 possible when merchant_memory module unavailable | `1be404c` splits read/write scopes + uses `apiFetch` | pending (Docker) |
| `/api/stocks/*`, `/api/ml-stocks/*` | 502 + circuit-open | `stocks` router initialized config/repo/service at import time; any init failure crashed market service boot → gateway upstream failure/circuit open. `circuit_breaker.py` logs "circuit breaker open". | `3d0c937` lazy-init stocks service (503 clear error instead of boot crash) | pending (Docker) |

## Evidence

- `packages/api/backend/finance/goals_service.py`: response now includes `id` and `goal_id`.
- `packages/web/src/pages/advanced.jsx`: guards falsy id; uses `goal.id ?? goal.goal_id`.
- `packages/api/backend/routers/merchant.py`: GET `/api/merchant-map`, GET `/api/allocation/rules` = read; mutations = write.
- `packages/web/src/pages/receipt_reader.jsx`: uses `apiFetch` (adds Bearer token).
- Import checks (local): `packages.api.backend.routers.stocks`, `ml_stocks`, `merchant`, `goals_service` import OK.

## Next (when Docker daemon running)

```powershell
docker compose up -d --build
# capture health
Invoke-WebRequest http://localhost:8444/health
# repro (with auth token)
# GET /api/goals, PATCH /api/goals/{id}, DELETE /api/goals/{id}
# GET/POST /api/merchant-map...
# GET /api/stocks/*, /api/ml-stocks/*
docker compose logs --tail=200 gateway market insights ledger
```

Record request/response + logs in this file or a sibling log.
