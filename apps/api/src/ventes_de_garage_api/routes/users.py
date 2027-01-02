"""Comptes : inscription, connexion et profil."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Response, status
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
)
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ventes_de_garage_api.auth import (
    CurrentUser,
    end_session,
    normalize_email,
    password_hash,
    start_session,
    verify_password,
)
from ventes_de_garage_api.db import SessionDep
from ventes_de_garage_api.models import User

router = APIRouter(tags=["comptes"])

Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=96)
]
Email = Annotated[EmailStr, Field(max_length=160), AfterValidator(normalize_email)]
# La longueur maximale évite de hacher un texte énorme.
NewPassword = Annotated[str, Field(min_length=12, max_length=128)]
Password = Annotated[str, Field(max_length=128)]


class RegisterIn(BaseModel):
    first_name: Name
    last_name: Name
    email: Email
    password: NewPassword


class LoginIn(BaseModel):
    email: Email
    password: Password


class ProfileIn(BaseModel):
    first_name: Name
    last_name: Name


class PasswordIn(BaseModel):
    current_password: Password
    new_password: NewPassword


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    first_name: str
    last_name: str
    email: str


@router.post(
    "/auth/register",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    responses={status.HTTP_409_CONFLICT: {"description": "Courriel déjà utilisé"}},
)
def register(body: RegisterIn, response: Response, session: SessionDep) -> User:
    """Crée le compte et connecte l'utilisateur."""
    now = datetime.now(UTC)
    user = User(
        first_name=body.first_name,
        last_name=body.last_name,
        email=body.email,
        password=password_hash.hash(body.password),
        password_changed_on=now,
        date_creation=now,
    )
    session.add(user)
    try:
        session.commit()
    except IntegrityError as error:
        raise HTTPException(
            status.HTTP_409_CONFLICT, detail="Ce courriel est déjà utilisé."
        ) from error
    start_session(response, user)
    return user


@router.post(
    "/auth/login",
    response_model=UserOut,
    responses={status.HTTP_401_UNAUTHORIZED: {"description": "Connexion refusée"}},
)
def login(body: LoginIn, response: Response, session: SessionDep) -> User:
    user = session.scalar(select(User).where(User.email == body.email))
    # Même message dans les deux cas, pour ne pas révéler quels courriels existent.
    if not verify_password(body.password, user) or user is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, detail="Courriel ou mot de passe incorrect."
        )
    start_session(response, user)
    return user


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response) -> None:
    end_session(response)


@router.get("/users/me", response_model=UserOut)
def get_me(user: CurrentUser) -> User:
    return user


@router.put("/users/me", response_model=UserOut)
def update_me(body: ProfileIn, user: CurrentUser, session: SessionDep) -> User:
    user.first_name = body.first_name
    user.last_name = body.last_name
    session.commit()
    return user


@router.put("/users/me/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    body: PasswordIn, response: Response, user: CurrentUser, session: SessionDep
) -> None:
    """Change le mot de passe et déconnecte les autres appareils."""
    if not verify_password(body.current_password, user):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, detail="Le mot de passe actuel est incorrect."
        )
    user.password = password_hash.hash(body.new_password)
    user.password_changed_on = datetime.now(UTC)
    session.commit()
    start_session(response, user)
