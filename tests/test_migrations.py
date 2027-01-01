from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

EXPECTED = {"deliveries", "jobs", "audit_log", "proposals"}


def tables(url: str) -> set[str]:
    engine = create_engine(url)
    try:
        return set(inspect(engine).get_table_names()) - {"alembic_version"}
    finally:
        engine.dispose()


def test_upgrade_matches_models_and_downgrades(alembic_config: Config, database_url: str) -> None:
    command.downgrade(alembic_config, "base")
    command.upgrade(alembic_config, "head")
    assert tables(database_url) == EXPECTED
    # fails if the models changed without a new migration
    command.check(alembic_config)
    command.downgrade(alembic_config, "base")
    assert tables(database_url) == set()
    command.upgrade(alembic_config, "head")
