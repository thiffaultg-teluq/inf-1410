"""Vrai Mailer, avec un faux serveur SMTP."""

import logging
from email.message import EmailMessage
from typing import Any, Self

import pytest
from pydantic import SecretStr
from ventes_de_garage_api import mailer
from ventes_de_garage_api.config import get_settings


class FauxSmtp:
    def __init__(self) -> None:
        self.appels: list[Any] = []
        self.messages: list[EmailMessage] = []
        self.en_panne = False

    def __call__(self, host: str, port: int, timeout: float) -> Self:
        if self.en_panne:
            raise ConnectionRefusedError
        self.appels.append((host, port))
        return self

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        pass

    def starttls(self, context: object) -> None:
        self.appels.append("starttls")

    def login(self, username: str, password: str) -> None:
        self.appels.append((username, password))

    def send_message(self, message: EmailMessage) -> None:
        self.messages.append(message)


@pytest.fixture
def smtp(monkeypatch: pytest.MonkeyPatch) -> FauxSmtp:
    faux = FauxSmtp()
    monkeypatch.setattr(mailer.smtplib, "SMTP", faux)
    for nom, valeur in {
        "smtp_host": "smtp.test",
        "smtp_port": 587,
        "smtp_username": "api",
        "smtp_password": SecretStr("secret"),
        "smtp_starttls": True,
    }.items():
        monkeypatch.setattr(get_settings(), nom, valeur)
    return faux


def test_chiffre_la_connexion_avant_de_s_identifier(smtp: FauxSmtp) -> None:
    mailer.Mailer().send("alice@example.com", "Réinitialisation", "Bonjour")

    assert smtp.appels == [("smtp.test", 587), "starttls", ("api", "secret")]
    [message] = smtp.messages
    assert message["To"] == "alice@example.com"
    assert message["Subject"] == "Réinitialisation"
    assert message.get_content() == "Bonjour\n"


def test_sans_chiffrement_ni_identifiants(
    smtp: FauxSmtp, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "smtp_starttls", False)
    monkeypatch.setattr(get_settings(), "smtp_username", None)

    mailer.Mailer().send("alice@example.com", "Sujet", "Bonjour")

    assert smtp.appels == [("smtp.test", 587)]
    assert len(smtp.messages) == 1


def test_panne_notee_sans_le_contenu(
    smtp: FauxSmtp, caplog: pytest.LogCaptureFixture
) -> None:
    smtp.en_panne = True

    with caplog.at_level(logging.ERROR):
        mailer.Mailer().send("alice@example.com", "Sujet", "lien-secret")

    assert "Échec de l'envoi" in caplog.text
    assert "lien-secret" not in caplog.text
