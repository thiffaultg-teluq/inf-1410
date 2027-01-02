"""Seul endroit qui envoie des courriels. Les tests remplacent Mailer par un faux."""

import logging
import smtplib
import ssl
from email.message import EmailMessage
from typing import Annotated

from fastapi import Depends, HTTPException, status

from ventes_de_garage_api.config import get_settings

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 10


class Mailer:
    def check_configured(self) -> None:
        if get_settings().smtp_host is None:
            raise HTTPException(
                status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="L'envoi de courriels n'est pas configuré.",
            )

    def send(self, to: str, subject: str, body: str) -> None:
        """Envoie un courriel en texte brut.

        Appelé après la réponse HTTP : une panne est notée dans le journal, sans le
        contenu du courriel, qui peut contenir un lien secret.
        """
        settings = get_settings()
        if settings.smtp_host is None:
            raise RuntimeError("Appeler check_configured avant d'envoyer un courriel.")
        message = EmailMessage()
        message["From"] = settings.email_from
        message["To"] = to
        message["Subject"] = subject
        message.set_content(body)
        try:
            with smtplib.SMTP(
                settings.smtp_host, settings.smtp_port, timeout=TIMEOUT_SECONDS
            ) as smtp:
                if settings.smtp_starttls:
                    smtp.starttls(context=ssl.create_default_context())
                if settings.smtp_username and settings.smtp_password:
                    smtp.login(
                        settings.smtp_username,
                        settings.smtp_password.get_secret_value(),
                    )
                smtp.send_message(message)
        except (OSError, smtplib.SMTPException):
            logger.exception("Échec de l'envoi du courriel « %s ».", subject)


MailerDep = Annotated[Mailer, Depends(Mailer)]
