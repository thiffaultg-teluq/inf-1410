"""Configuration de l'application, lue dans les variables d'environnement (ou un fichier .env)."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # Valeur par défaut : la base PostgreSQL du docker-compose.yml de développement.
    # 127.0.0.1 et non localhost : sous Windows, localhost essaie d'abord l'IPv6 (::1),
    # où PostgreSQL n'écoute pas, ce qui ajoute 2 s à chaque nouvelle connexion.
    database_url: str = (
        "postgresql+psycopg://ventes:ventes@127.0.0.1:5432/ventes_de_garage"
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
