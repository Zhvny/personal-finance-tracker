"""Q3.1/Q3.2 deploy manifest parity guard: compose prod, k8s, and nginx contracts."""

from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[2]
REQUIRED_AUTH_ENVS = {"SECRET_KEY", "ALPHA_SERVICE_TOKEN", "FINANCE_TRACKER_API_KEY"}


def test_prod_compose_has_required_auth_and_web_proxy_envs():
    data = yaml.safe_load((ROOT / "docker-compose.prod.yml").read_text(encoding="utf-8"))
    gateway_env = data["services"]["gateway"]["environment"]
    web_env = data["services"]["web"]["environment"]
    for key in REQUIRED_AUTH_ENVS:
        assert key in gateway_env, f"missing {key} in prod gateway"
    assert "FINANCE_TRACKER_API_KEY" in web_env
    assert "ALPHA_API_INTERNAL_URL" in web_env


def test_k8s_gateway_and_domain_services_reference_required_secrets():
    for rel in ("k8s/gateway.yaml", "k8s/domain-services.yaml"):
        docs = [d for d in yaml.safe_load_all((ROOT / rel).read_text(encoding="utf-8")) if d and d.get("kind") == "Deployment"]
        assert docs, f"no Deployments found in {rel}"
        for dep in docs:
            envs = {e["name"] for e in dep["spec"]["template"]["spec"]["containers"][0]["env"]}
            missing = REQUIRED_AUTH_ENVS - envs
            assert not missing, f"{rel} {dep['metadata']['name']} missing {missing}"


def test_nginx_points_to_gateway_and_proxies_ws():
    conf = (ROOT / "docker/nginx/nginx.conf").read_text(encoding="utf-8")
    assert "server gateway:8444;" in conf
    assert "server api:8444;" not in conf
    assert "location ^~ /ws/" in conf
    assert "location ^~ /api/ws/" in conf


def test_dev_compose_forwards_auth_envs_and_config_parses_database_url(monkeypatch):
    data = yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))
    gw_env = data["services"]["gateway"]["environment"]
    for key in ("FINANCE_TRACKER_API_KEY", "FINANCE_TRACKER_HMAC_KEY", "ALLOWED_IP_WHITELIST"):
        assert key in gw_env

    from packages.core.infrastructure.config import Config

    for key in ("POSTGRES_DB", "POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_HOST", "POSTGRES_PORT"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("DATABASE_URL", "postgresql://pguser:p%40ss@postgres:5433/appdb?schema=public")
    assert Config._resolve_postgres_config() == {
        "db": "appdb",
        "user": "pguser",
        "password": "p@ss",
        "host": "postgres",
        "port": "5433",
    }
