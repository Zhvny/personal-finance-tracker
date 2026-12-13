# Backup & Restore Runbook (Template)

Status: template — fill env-specific values before production use. No secrets.

## Scope
- Postgres (per DB + per profile schema)
- Docker volumes / K8s PVC snapshots
- App config/secrets inventory (names only)

## Backup (pre-migration / scheduled)

```sh
# Postgres full
pg_dump -Fc -h "$PGHOST" -U "$PGUSER" -d "$PGDATABASE" -f backup-$(date +%F).dump

# Per profile schema (repeat per schema)
pg_dump -Fc -h "$PGHOST" -U "$PGUSER" -d "$PGDATABASE" -n personal -f backup-personal-$(date +%F).dump
```

- Store checksum: `sha256sum backup-*.dump > backup-$(date +%F).sha256`
- Store location: <fill>
- Retention: <fill>

## Restore drill (required before prod migration)

```sh
# Restore to staging/local
pg_restore --clean --if-exists -h "$PGHOST" -U "$PGUSER" -d "$PGDATABASE_STAGING" backup-YYYY-MM-DD.dump
```

Verify:
- row counts for key tables (incomes, expenses, investments, rewards, goals, merchant_map)
- checksum / spot-check latest records
- app smoke: login, profile switch, balances, rewards

## Rollback

- App rollback: redeploy previous image/tag.
- DB: additive migrations => no column drop; restore from dump only if data corruption.
- Decision owner: <fill>
- RPO/RTO: <fill>
