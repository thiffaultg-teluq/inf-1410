"""Connexion des utilisateurs : mots de passe et jeton de session.

Le jeton est un JWT placé dans un cookie. Le frontend et l'API partagent le même
domaine, donc le navigateur l'envoie tout seul :
  - HttpOnly : illisible en JavaScript, donc à l'abri d'un vol par XSS;
  - SameSite=Lax : pas envoyé avec un POST venant d'un autre site (CSRF);
  - Secure : HTTPS seulement (les navigateurs font une exception pour localhost).
"""

from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from fastapi import Cookie, Depends, HTTPException, Response, status
from pwdlib import PasswordHash

from ventes_de_garage_api.config import get_settings
from ventes_de_garage_api.db import SessionDep
from ventes_de_garage_api.models import User

COOKIE_NAME = "session"
SESSION_DURATION = timedelta(days=7)
ALGORITHM = "HS256"

password_hash = PasswordHash.recommended()
# Vérifié quand le courriel est inconnu, pour que la réponse prenne le même temps.
_DUMMY_HASH = password_hash.hash("mot de passe inexistant")


def normalize_email(email: str) -> str:
    return email.strip().lower()


def verify_password(password: str, user: User | None) -> bool:
    valid = password_hash.verify(password, user.password if user else _DUMMY_HASH)
    return valid and user is not None


def _password_version(user: User) -> int:
    """Change avec le mot de passe, ce qui invalide les jetons déjà émis."""
    return round(user.password_changed_on.timestamp() * 1_000_000)


def start_session(response: Response, user: User) -> None:
    token = jwt.encode(
        {
            "sub": str(user.id),
            "pwd": _password_version(user),
            "exp": datetime.now(UTC) + SESSION_DURATION,
        },
        get_settings().secret_key.get_secret_value(),
        algorithm=ALGORITHM,
    )
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=int(SESSION_DURATION.total_seconds()),
        httponly=True,
        secure=True,
        samesite="lax",
    )


def end_session(response: Response) -> None:
    response.delete_cookie(COOKIE_NAME, httponly=True, secure=True, samesite="lax")


def get_optional_user(
    session: SessionDep,
    token: Annotated[str | None, Cookie(alias=COOKIE_NAME)] = None,
) -> User | None:
    """Utilisateur connecté, ou None pour un visiteur."""
    if token is None:
        return None
    try:
        claims = jwt.decode(
            token,
            get_settings().secret_key.get_secret_value(),
            algorithms=[ALGORITHM],
            options={"require": ["sub", "pwd", "exp"]},
        )
    except jwt.InvalidTokenError:
        return None
    user = session.get(User, int(claims["sub"]))
    if user is None or claims["pwd"] != _password_version(user):
        return None
    return user


OptionalUser = Annotated[User | None, Depends(get_optional_user)]


def get_current_user(user: OptionalUser) -> User:
    if user is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, detail="Vous devez être connecté."
        )
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
