"""Exécute les vraies migrations sur un fichier SQLite temporaire."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from ventes_de_garage_api.config import get_settings

ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"


@pytest.fixture
def database_url(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    url = f"sqlite:///{(tmp_path / 'migrations.db').as_posix()}"
    # migrations/env.py lit l'adresse dans la configuration de l'API.
    monkeypatch.setenv("DATABASE_URL", url)
    get_settings.cache_clear()
    yield url
    get_settings.cache_clear()


def test_migrations_correspondent_aux_modeles(database_url: str) -> None:
    config = Config(ALEMBIC_INI)
    command.upgrade(config, "head")

    # Lève une erreur si un modèle a changé sans migration.
    command.check(config)


def test_statuts_ajoutes_par_la_migration(database_url: str) -> None:
    command.upgrade(Config(ALEMBIC_INI), "head")

    engine = create_engine(database_url)
    with engine.connect() as connection:
        noms = connection.scalars(
            text("SELECT name FROM garage_sale_status ORDER BY id")
        ).all()
    engine.dispose()

    assert noms == [
        "brouillon",
        "ouvert aux inscriptions",
        "en cours",
        "terminé",
        "annulé",
    ]


def test_migrations_reversibles(database_url: str) -> None:
    config = Config(ALEMBIC_INI)
    command.upgrade(config, "head")
    command.downgrade(config, "base")

    engine = create_engine(database_url)
    tables = inspect(engine).get_table_names()
    engine.dispose()

    assert tables == ["alembic_version"]
