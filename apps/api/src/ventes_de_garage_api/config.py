"""Configuration de l'application, lue dans les variables d'environnement (ou un fichier .env)."""

import secrets
from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# Chemin absolu : l'API se lance depuis la racine du dépôt et Alembic depuis apps/api,
# mais les deux doivent lire le même fichier. Si le fichier n'existe pas (ex. en
# production), seules les variables d'environnement comptent.
ENV_FILE = Path(__file__).resolve().parents[4] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE, env_file_encoding="utf-8", extra="ignore"
    )

    # Valeur par défaut : la base PostgreSQL du docker-compose.yml de développement.
    # 127.0.0.1 et non localhost : sous Windows, localhost essaie d'abord l'IPv6 (::1),
    # où PostgreSQL n'écoute pas, ce qui ajoute 2 s à chaque nouvelle connexion.
    database_url: str = (
        "postgresql+psycopg://ventes:ventes@127.0.0.1:5432/ventes_de_garage"
    )

    # Signe les jetons de connexion. Sans valeur configurée, une clé aléatoire est
    # créée à chaque démarrage : c'est sécuritaire, mais un redémarrage déconnecte
    # tout le monde. À définir en production.
    secret_key: SecretStr = Field(
        default_factory=lambda: SecretStr(secrets.token_urlsafe(32)), min_length=32
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
