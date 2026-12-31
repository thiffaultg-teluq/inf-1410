from pathlib import Path

import pytest
from ventes_de_garage_api.config import ENV_FILE, Settings


def test_env_a_la_racine_du_depot() -> None:
    assert ENV_FILE.name == ".env"
    assert (ENV_FILE.parent / "docker-compose.yml").is_file()


def test_configuration_independante_du_dossier_courant(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    attendue = Settings().database_url
    (tmp_path / ".env").write_text("DATABASE_URL=sqlite:///mauvaise.db")

    monkeypatch.chdir(tmp_path)

    assert Settings().database_url == attendue
