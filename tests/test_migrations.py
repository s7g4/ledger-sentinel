import os

from alembic import command
from alembic.config import Config

_ALEMBIC_INI = os.path.join(os.path.dirname(os.path.dirname(__file__)), "alembic.ini")


def test_migrations_upgrade_and_downgrade_round_trip(tmp_path, monkeypatch):
    db_path = tmp_path / "migration_test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path}")

    config = Config(_ALEMBIC_INI)

    command.upgrade(config, "head")
    assert db_path.exists()

    command.downgrade(config, "base")
    command.upgrade(config, "head")
