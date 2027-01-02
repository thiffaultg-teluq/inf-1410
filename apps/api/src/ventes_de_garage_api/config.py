"""Configuration de l'application, lue dans les variables d'environnement (ou un fichier .env)."""

import secrets
from decimal import Decimal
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

    # Sans ces clés, l'API fonctionne, mais les routes de paiement répondent 503.
    stripe_secret_key: SecretStr | None = None
    stripe_webhook_secret: SecretStr | None = None
    # Les événements des comptes vendeurs (Connect) arrivent d'un webhook séparé, qui a
    # son propre secret. Inutile avec « stripe listen », qui n'en utilise qu'un.
    stripe_connect_webhook_secret: SecretStr | None = None

    # Pourcentages du prix des items vendus en ligne. Les frais de service (taxables)
    # sont payés par l'acheteur; la commission est retenue sur la part du vendeur.
    service_fee_percent: Decimal = Field(default=Decimal(0), ge=0, le=100)
    commission_percent: Decimal = Field(default=Decimal(0), ge=0, le=100)

    # Sans serveur SMTP, l'API fonctionne, mais « mot de passe oublié » répond 503.
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: SecretStr | None = None
    # À désactiver seulement avec le faux serveur de développement (Mailpit).
    smtp_starttls: bool = True
    email_from: str = "Ventes de garage <ne-pas-repondre@ventesdegarage.com>"

    # Adresse du frontend, utilisée dans les courriels et par Stripe, qui y renvoie
    # l'utilisateur après le paiement.
    frontend_url: str = "http://localhost:5173"


@lru_cache
def get_settings() -> Settings:
    return Settings()
