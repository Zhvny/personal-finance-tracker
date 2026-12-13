# Incident Runbook (Template)

Status: template. No secrets.

## 5xx spike / gateway 502
1. Check gateway + target service health (`/health`), logs, restart count.
2. If circuit-open (market): confirm market service boot/import errors; return degraded response, not 502.
3. Roll back last deploy if correlated.

## Migration failure
1. Stop rollout.
2. Capture error + schema state (read-only).
3. Restore from backup only if corruption; otherwise fix forward with additive migration.

## DB lock / slow query
1. Identify blocking query / long transaction.
2. Cancel blocking session if safe.
3. Add index/migration (concurrent where supported) in next window.

## Auth/secret failure after rotation
1. Verify secret name/value presence in manager (not value in logs).
2. Redeploy with correct secret ref.
3. Revoke old secret only after new path verified.

## Profile data leak suspicion
1. Freeze writes for affected feature.
2. Run isolation test (profile A vs B) on staging snapshot.
3. Audit query paths for missing profile scope / hardcoded schema.
4. Fix + add regression test before re-enable.
