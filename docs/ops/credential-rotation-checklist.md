# B3 Credential Rotation Checklist (Owner Action)

Target credentials (no secret values stored in repo):
1. **PostgreSQL (`POSTGRES_PASSWORD` / `DATABASE_URL`)**
2. **Client API + HMAC keys (`FINANCE_TRACKER_API_KEY`, `FINANCE_TRACKER_HMAC_KEY`, `SECRET_KEY`, `ALPHA_SERVICE_TOKEN`)**
3. **Telegram bot token** (`TELEGRAM_BOT_TOKEN` if enabled)
4. **Midtrans / payment webhook keys** (if enabled)

## Procedure (per credential)

1. Generate new cryptographically random secret (`openssl rand -hex 32` or `python -c "import secrets; print(secrets.token_urlsafe(32))"`).
2. Update secret store first:
   - Compose prod: `.env.prod`
   - K8s: `db-secret` and `app-secret` (see `k8s/app-secret.example.yaml`)
   - GitHub Actions / CI secrets (if used by deploy workflows)
3. Roll services in order (`deploy-rollback.md`): DB user password -> backend domain services -> gateway -> web.
4. Verify:
   - Gateway `/health` returns `200` (`status: ok`)
   - Authenticated API request with **new** key returns `200`; **old** key returns `401`
   - Mutation with HMAC passes; stale/old key fails `403`
5. Revoke/delete old credential at provider (Postgres old role/pass, BotFather `/revoke`, Midtrans dashboard).
6. Record rotation date in ops log (never commit secret values).
