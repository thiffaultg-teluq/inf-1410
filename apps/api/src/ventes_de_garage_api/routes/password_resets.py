"""Mot de passe oublié : demande d'un lien par courriel, puis nouveau mot de passe."""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select

from ventes_de_garage_api.auth import password_hash
from ventes_de_garage_api.config import get_settings
from ventes_de_garage_api.db import SessionDep
from ventes_de_garage_api.mailer import MailerDep
from ventes_de_garage_api.models import PasswordReset, User
from ventes_de_garage_api.routes.users import Email, NewPassword

router = APIRouter(prefix="/auth/password-reset", tags=["comptes"])

RESET_DURATION = timedelta(hours=1)
# Empêche d'inonder quelqu'un de courriels en répétant la demande.
RESET_INTERVAL = timedelta(minutes=1)


class ResetRequestIn(BaseModel):
    email: Email


class ResetConfirmIn(BaseModel):
    token: Annotated[str, Field(max_length=128)]
    new_password: NewPassword


def _hash_token(token: str) -> str:
    # Un hachage rapide suffit : le jeton est aléatoire, donc impossible à deviner.
    return hashlib.sha256(token.encode()).hexdigest()


def _email_body(user: User, token: str) -> str:
    # Après le « # », le jeton n'est envoyé à aucun serveur, donc absent des journaux.
    link = (
        f"{get_settings().frontend_url.rstrip('/')}"
        f"/reinitialiser-mot-de-passe#token={token}"
    )
    return (
        f"Bonjour {user.first_name},\n\n"
        "Pour choisir un nouveau mot de passe, ouvrez ce lien. Il est valide une heure "
        "et ne fonctionne qu'une seule fois :\n\n"
        f"{link}\n\n"
        "Si vous n'avez pas fait cette demande, ignorez ce courriel : votre mot de "
        "passe reste le même.\n"
    )


@router.post(
    "",
    status_code=status.HTTP_202_ACCEPTED,
    responses={
        status.HTTP_503_SERVICE_UNAVAILABLE: {"description": "Courriel non configuré"}
    },
)
def request_password_reset(
    body: ResetRequestIn,
    session: SessionDep,
    mailer: MailerDep,
    background_tasks: BackgroundTasks,
) -> None:
    """Envoie un lien de réinitialisation, si le courriel correspond à un compte.

    La réponse est toujours la même, pour ne pas révéler quels courriels existent.
    """
    mailer.check_configured()
    # Verrouillé pour que deux demandes simultanées n'envoient qu'un seul courriel.
    user = session.scalar(
        select(User).where(User.email == body.email).with_for_update()
    )
    if user is None:
        return
    now = datetime.now(UTC)
    recent = session.scalar(
        select(PasswordReset.id)
        .where(
            PasswordReset.user_id == user.id,
            PasswordReset.created_at > now - RESET_INTERVAL,
        )
        .limit(1)
    )
    if recent is not None:
        return
    token = secrets.token_urlsafe(32)
    session.add(
        PasswordReset(
            user_id=user.id,
            token_hash=_hash_token(token),
            created_at=now,
            expires_at=now + RESET_DURATION,
        )
    )
    session.commit()
    # Après la réponse : le délai du serveur SMTP révélerait que le compte existe.
    background_tasks.add_task(
        mailer.send,
        user.email,
        "Réinitialisation de votre mot de passe",
        _email_body(user, token),
    )


@router.post(
    "/confirm",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={status.HTTP_400_BAD_REQUEST: {"description": "Lien invalide ou expiré"}},
)
def confirm_password_reset(body: ResetConfirmIn, session: SessionDep) -> None:
    """Change le mot de passe et déconnecte tous les appareils."""
    now = datetime.now(UTC)
    row = session.execute(
        select(PasswordReset, User)
        .join(User, User.id == PasswordReset.user_id)
        .where(
            PasswordReset.token_hash == _hash_token(body.token),
            PasswordReset.used_at.is_(None),
            PasswordReset.expires_at > now,
            # Changer de mot de passe annule les liens demandés avant.
            PasswordReset.created_at >= User.password_changed_on,
        )
        # Verrouillé : un lien ouvert deux fois en même temps ne sert qu'une fois.
        .with_for_update()
    ).one_or_none()
    if row is None:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail="Ce lien est invalide ou expiré. Faites une nouvelle demande.",
        )
    reset, user = row
    reset.used_at = now
    user.password = password_hash.hash(body.new_password)
    user.password_changed_on = datetime.now(UTC)
    session.commit()
