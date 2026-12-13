# Roadmap Execution Plan (Granular) — Alpha / Personal Finance Tracker

**Date:** 2026-12-13  
**Status:** Draft (approved in chat, pending written-spec review)  
**Scope target:** Fase A+B (`ROADMAP.md`) + PRD §8 Q3 2026 “Stabilize Core”, in sequence, with operational safety (definition #2).

## 1. Context (baseline)

- Repo: `Zhvny/personal-finance-tracker` (main). CI/E2E/Docker green at `a2e5730`.
- Shipped recently: rewards redesign + weekly rotation + halal toggle + full ID/EN i18n (merged).
- Architecture: stage-1 microservice transition (`services/*` + gateway) while legacy monolith (`apps/api/main.py`) still exists.
- Known open gaps (from `ROADMAP.md` / `STATE.md`, stale 2026-09-18): `/stocks/*`, `/ml-stocks` 502/circuit-open; `/merchant-map` 400/502; `/goals/undefined` 422; partial SQLite→Postgres read migration; profile-isolation not stress-proven; compose/k8s not smoke-validated; security hardening items incomplete; monolith not deprecated.
- Operational gaps: 1000× point-scale mismatch (backend 1pt/100k vs frontend `SAVE_PER_100K=1000`) uncalibrated; 4 real credentials not rotated; old repo delete blocked by token scope; visual checklist pending.
- Docs drift: `STATE.md`/`ROADMAP.md` stale vs actual progress; root `/*.md` intentionally untracked (only `README*.md` tracked).

## 2. Constraints

- Docker available locally; **prod/staging exists with real data**. Every step must be migration-safe and rollbackable.
- No destructive actions without explicit confirmation/backup. No secret values in repo/chat/logs.
- Definition of done = technical Q3 closure + operational safety (prod migrations verified, backup/restore drill, credential rotation, point-scale calibration with real data, runbooks).

## 3. Chosen approach

**A — Stabilize → Gate → Align (risk-first, vertical slices).**

Order: (1) correctness/data (Fase A), (2) safety gates (backup/rollback/migration/creds/calibration), (3) runtime alignment Compose+K8s+gateway+WS+smoke, (4) security hardening, (5) monolith deprecation after stability. Each step has exit criteria and rollback.

Rejected: **B (infra-first)** — high risk for real data; hides bugs behind migration noise. **C (two parallel tracks)** — coordination/merge risk; easy to violate migration-safety.

## 4. Granular execution plan

### Phase 0 — Baseline & safety rails (before any prod/data change)

1. **Freeze baseline**
   - Record: `git rev-parse HEAD`, image tags, schema version per profile, env/secret inventory (names/locations only).
   - Artifact: `docs/ops/baseline-YYYY-MM-DD.md` (facts only, no secrets).
   - Exit: baseline reproducible from one doc.
2. **Environment inventory (local/staging/prod)**
   - Map gateway/service endpoints, DB hosts, active profile schemas, backup volume/bucket, secret locations (GH secrets/cluster secret manager).
   - Confirm local Docker, cluster/kubectl access, read-only prod DB access for verification.
   - Exit: env matrix filled.
3. **Backup + restore drill (hard gate)**
   - Backup Postgres per DB/profile schema (`pg_dump`) + volume snapshot; store checksums.
   - **Restore drill** on staging/local from that backup; verify row counts/checksums for key tables.
   - Runbook: `docs/ops/backup-restore.md` (commands, RPO/RTO, owner).
   - Exit: restore drill passes; rollback path written.
4. **Migration safety contract**
   - Additive/forward-safe only (`ADD COLUMN IF NOT EXISTS`, safe indexes); no destructive drop/rename without window+backup.
   - Each migration has: precheck SQL, apply, verify SQL, rollback note.
   - CI: migration dry-run on empty DB + seeded sample DB.
   - Exit: migration template agreed/enforced.
5. **Minimum observability**
   - `/health` for gateway + each service; 5xx/error-rate logs; basic alert.
   - Post-deploy smoke checklist.
   - Exit: “is this deploy healthy?” answerable in <5 minutes.

**Gate:** backup restored, env matrix clear, migration contract active.

### Phase A — Correctness & Fase A closure

**A1. Reproduce before fix**
- Repro each issue locally (Docker) with logs + request/response: `/stocks/*`, `/ml-stocks` (502/circuit-open), `/merchant-map` (400/502), `/goals/undefined` (422).
- Classify: frontend state / gateway routing / service error / missing data / schema mismatch.
- Exit: each issue has root-cause note + failing repro/test.

**A2. Fix broken endpoints (one PR/commit per root cause)**
- `/goals/undefined` (422): trace undefined id source in frontend state/route param; guard API call when id falsy; component/hook test.
- `/merchant-map` (400/502): validate frontend↔backend↔DB contract; profile-scoped query; return clear 4xx for invalid input.
- `/stocks/*` + `/ml-stocks` (502/circuit-open): inspect market-service health/deps/timeout/circuit-breaker; fix root cause (no blind timeout bump); UI degraded fallback (not crash).
- Exit per endpoint: repro green + regression test + no 5xx in smoke.

**A3. Complete SQLite-legacy → Postgres profile-scoped reads**
- Audit read paths still using SQLite/`alpha_ledger.`/legacy bridge for active domains.
- Migrate remaining reads to profile-scoped `DatabaseManager`; remove hardcoded schema prefixes.
- Exit: no active-domain read bypasses profile scope (proven by grep + test).

**A4. Profile-isolation verification (data gate)**
- Automated test: create data in profile A, assert absent in profile B for each entity (income/expense/investment/reward/goal/merchant-map).
- Manual staging smoke: switch profile, verify dashboard/balances/analytics numbers.
- Exit: isolation test passes in CI; 0 leaks.

**A5. Reward/point scale consistency (instrument, do not recalibrate prod blindly)**
- Audit flow: `income_service.py` (1pt/100k) vs frontend `SAVE_PER_100K=1000` vs reward catalog.
- Choose single source of truth (one constant/config), add invariant test; **no production scale change without real data**.
- Output: small ADR + migration/backfill plan (executed in Phase A2 with real data).
- Exit: mismatch documented, one constant chosen, guarded by test.

**A6. Runtime hygiene**
- `alpha-cli-1` restart-loop: root cause + fix or disable unused service with recorded decision.
- Exit: `docker compose ps` stable, no restart loop.

**Gate:** 4 endpoints green, isolation test green, no scope-bypass reads, point scale has single source of truth (final calibration waits for A2).

### Phase A2 — Ops: prod-safe migration, credentials, calibration

**B1. Prod/staging migration status audit (read-only first)**
- Compare code migrations (`migrations/`) vs actual schema per env (tables/columns/indexes, incl. `user_id` on incomes/expenses/investments, 021/022 reward).
- Produce matrix: applied / missing / unknown per env.
- Exit: no migration assumed.

**B2. Apply prod/staging migrations (additive, scheduled)**
- Pre-step: fresh backup + restore drill passed (Phase 0).
- Apply missing migrations in order; additive only (`ADD COLUMN IF NOT EXISTS`, indexes).
- Post-verify: column structure query + smoke read/write 1 row per affected table.
- Rollback: additive => roll back app to prior version that does not require new column; leave column (no drop).
- Exit: migration matrix = applied for staging & prod.

**B3. Rotate 4 real credentials (manual checklist)**
- Inventory 4 credentials (name/location/owner) — never record values in repo/chat.
- Rotate one-by-one: generate in secret manager → deploy staging → verify → deploy prod → revoke old.
- Verify per credential type: auth/login, DB connect, CI secrets, image pull.
- Exit: 4 new credentials active, old revoked, no secrets in git history/logs.

**B4. Calibrate 1000× point scale (requires real user data)**
- Prereq: constant source of truth chosen (A5) + invariant test.
- Input needed from owner: real finance-data sample/rule (income/expense ranges + “reasonable points” expectation) — no sensitive dump in public chat.
- Set final formula (1pt/100k or 1000/100k etc.) + idempotent backfill script (dry-run first, backup first).
- Verify: before/after per-profile sample report; UI and backend match.
- Exit: one active scale, history consistent, tests pass.

**B5. Operational runbooks**
- `docs/ops/deploy-rollback.md`: deploy, health gate, image/tag rollback, DB restore point.
- `docs/ops/incident.md`: 5xx spike, DB lock/migration fail, market circuit-open.
- Exit: deploy/rollback doable by runbook alone.

**Gate:** prod migrations verified, 4 credentials rotated, point scale calibrated with real data, runbooks exist. (B3/B4 require owner action; we provide checklist/scripts.)

### Phase B — Hygiene/docs + Q3.1/Q3.2 runtime alignment

**B0. Doc reconciliation (drift control)**
- Update `STATE.md` (or make it a pointer to `docs/STATUS.md`) to reflect reality: repo migration, rewards/i18n/halal merged, CI green, remaining gaps.
- Update `ROADMAP.md`: mark A/B items done/open; record deliberate deviation “root `/*.md` untracked, `README*.md` tracked”.
- Regenerate/check `docs/PROJECT_MAP.md`, `docs/STATUS.md`.
- Exit: status docs do not claim “not done” for green items (or vice versa).

**B1. Repo hygiene (reversible)**
- Keep quarantine/archive policy consistent (`docs/_archive/**`, `_quarantine/root/**`); no destructive delete.
- Ensure 42 per-service docs exist/not empty stubs (or explicitly marked).
- Keep secrets/env untracked; `.gitignore` clean.
- Exit: clean `git status`; structure matches map.

**Q3.1 — Docker Compose alignment + smoke (local/staging)**
- Audit compose files to match target topology (gateway + 6 services + deps), not one monolith image for all.
- Align env/ports/healthchecks with `docs/PORTS.md`; consistent network/service names.
- `docker compose up -d --build` local → all healthchecks green.
- Cross-service smoke via gateway: auth, profile switch, income/expense, rewards, analytics, stocks (degraded OK, not 502), merchant-map, goals.
- Run E2E/CI-equivalent locally.
- Exit: compose clean; smoke PASS; no restart loop.

**Q3.2 — Kubernetes alignment + smoke (staging then prod)**
- Audit `k8s/` manifests: Deployment/Service/Ingress/ConfigMap/Secret refs per service+gateway; pin image tags (no `latest` in prod).
- Secrets via secret manager/SealedSecret (no plain secret yaml); config parity with compose.
- Apply to staging: rollout in order (deps/DB, services, gateway); health/readiness gates.
- Staging smoke same as Q3.1 + profile-scope + migration verification.
- Promote to prod with window + backup + rollback ready.
- Exit: staging & prod K8s aligned with compose; gateway `/health` green; smoke PASS.

**Gate:** compose and k8s both run and smoke-tested; status docs accurate.

### Q3.3–Q3.5 — WS, security hardening, monolith deprecation

**Q3.3 — WebSocket proxy + cross-service contract**
- Map current WS endpoints (gateway vs direct service); define WS auth contract (token/scope/origin).
- Implement/configure WS proxy at gateway (Compose + K8s ingress) — upgrade headers, timeout, keepalive.
- Dev/loopback gate per policy; no public WS without auth.
- Smoke: connect/disconnect/reconnect, auth fail, real event message.
- Exit: WS through gateway in staging/prod; tests PASS.

**Q3.4 — Security hardening closure (PRD Q3 + STATE blockers)**
- Anti-replay: HMAC sign `method|path|timestamp|body` (time window + nonce/idempotency) for sensitive endpoints.
- Rate limiter XFF-aware (trusted proxy list), not spoofable raw header IP.
- IP policy: default-deny for admin/internal routes (explicit allowlist).
- Remove default credentials/config; startup fail-fast if default secret detected.
- Fix `postgres_manager` duplicate schema-kwarg validation (single validation path).
- Credential rotation proven (B3) + audit log/HMAC path remains valid.
- Tests: unit/integration per control; negative tests (replay rejected, rate-limited, default cred rejected).
- Exit: every item has test/evidence; security checklist PASS.

**Q3.5 — Monolith deprecation (debt #6, trigger-aware)**
- Route 100% through gateway; `apps/api/main.py` / `packages/api/api_server.py` isolated fallback only.
- Short shadow/compare period (staging): gateway vs monolith for critical endpoints.
- Remove monolith from deploy entrypoint; keep one-version rollback toggle.
- Observe 2 weeks stable in prod (debt #6 trigger) before deleting legacy code.
- Exit: gateway is sole prod entrypoint; monolith unused in prod.

## 5. Definition of Done (exit matrix)

| Area | DoD |
|---|---|
| Fase A | 4 broken endpoints fixed + regression tests; profile-scoped read paths; cross-profile isolation proven by test+smoke |
| Data/prod | Prod/staging migrations applied+verified; backup+restore drill passed; rollback runbook usable |
| Ops/security | 4 credentials rotated+revoked; anti-replay/XFF rate-limit/IP policy/default-cred guard active+tested |
| Point-scale | One constant source of truth; backfill (if needed) dry-run+apply verified with real data; UI=backend |
| Q3 runtime | Compose + K8s aligned; gateway+services `/health` green; cross-service smoke PASS; WS via gateway PASS |
| Monolith | Routed via gateway; monolith deprecated; stable 2 weeks prod before delete |
| Docs | STATE/ROADMAP/STATUS accurate; deploy/rollback/incident runbooks exist |
| CI | CI/E2E green on main; migration+isolation gates active |

## 6. Risks / notes

- **Prod data risk:** mitigate with Phase 0 backup/restore drill and additive-only migrations.
- **Point-scale calibration** blocks on owner-provided real data/rule; do not guess.
- **Credential rotation** is manual and must be coordinated with secret manager/CI/cluster.
- **K8s parity** may surface env/secret drift vs compose; treat compose as reference, then converge.
- **Monolith deletion** is gated by 2-week production stability (debt #6), not by code merge alone.
- This document is an execution plan/spec; implementation starts only after explicit approval and via the normal implementation workflow (writing-plans next per brainstorming process).
