# Deploy & Rollback Runbook (Template)

Status: template — fill env-specific values before production use. No secrets.

## Pre-deploy gate
- [ ] CI green on commit
- [ ] Backup fresh + restore drill passed (if migration/data change)
- [ ] Migration matrix reviewed (Phase A2 B1)
- [ ] Image tag pinned (no `latest` in prod)
- [ ] Rollback target identified

## Deploy (Compose)

```sh
docker compose pull
docker compose up -d --build
docker compose ps
```

## Deploy (K8s)

```sh
kubectl apply -f k8s/        # or kustomize/helm as used
kubectl rollout status deploy/<name> -n <ns>
```

Order: deps/DB readiness -> services -> gateway.

## Health gate (must pass)

- `GET /health` gateway = 200
- `GET /health` each service = 200
- Smoke: auth, profile switch, balances, goals, merchant-map, rewards, stocks (degraded ok, not 502)

## Rollback

```sh
# Compose
docker compose up -d --force-recreate <service>  # previous tag

# K8s
kubectl rollout undo deploy/<name> -n <ns>
kubectl rollout status deploy/<name> -n <ns>
```

- DB rollback: additive migrations only; restore dump if corruption (see backup-restore.md).
- Record incident + root cause.
