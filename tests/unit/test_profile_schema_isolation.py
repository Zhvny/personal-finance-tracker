"""A4: per-profile schema routing must not leak across profiles."""

from packages.core.infrastructure.persistence.database import Database


def test_financial_targets_route_to_active_profile(monkeypatch):
    monkeypatch.setattr(
        "packages.core.infrastructure.persistence.database.Config.get_active_profile",
        lambda: "personal",
    )
    for name in ["expense.db", "income.db", "portfolio.db", "goals.db", "budget.db", "finance.db"]:
        assert Database._get_schema(f"/tmp/{name}") == "personal"

    monkeypatch.setattr(
        "packages.core.infrastructure.persistence.database.Config.get_active_profile",
        lambda: "business",
    )
    for name in ["expense.db", "income.db", "portfolio.db", "goals.db", "budget.db", "finance.db"]:
        assert Database._get_schema(f"/tmp/{name}") == "business"


def test_global_targets_not_profile_scoped(monkeypatch):
    monkeypatch.setattr(
        "packages.core.infrastructure.persistence.database.Config.get_active_profile",
        lambda: "personal",
    )
    assert Database._get_schema("/tmp/market.db") == "market"
    assert Database._get_schema("/tmp/chat.db") == "public"
    assert Database._get_schema("/tmp/audit.db") == "audit"


def test_financial_targets_are_postgres_targets(monkeypatch):
    monkeypatch.delenv("ALPHA_FORCE_SQLITE", raising=False)
    for name in ["expense.db", "income.db", "portfolio.db", "goals.db", "budget.db", "finance.db", "market.db", "chat.db"]:
        assert Database._is_postgres_target(f"/tmp/{name}") is True
