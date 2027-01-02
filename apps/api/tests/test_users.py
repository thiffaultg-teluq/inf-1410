from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session
from ventes_de_garage_api.config import get_settings
from ventes_de_garage_api.models import User

MOT_DE_PASSE = "correct-horse-battery"
INSCRIPTION = {
    "first_name": " Alice ",
    "last_name": "Tremblay",
    "email": "Alice@Example.com",
    "password": MOT_DE_PASSE,
}

Connecter = Callable[[str], TestClient]


def test_inscription_connecte_et_normalise(
    client: TestClient, session: Session
) -> None:
    response = client.post("/api/auth/register", json=INSCRIPTION)

    assert response.status_code == 201
    profil = response.json()
    assert set(profil) == {"id", "first_name", "last_name", "email"}
    assert (profil["first_name"], profil["email"]) == ("Alice", "alice@example.com")
    assert client.get("/api/users/me").json() == profil
    # Le mot de passe n'est jamais enregistré en clair.
    hache = session.scalars(select(User.password)).one()
    assert hache.startswith("$argon2")


def test_cookie_protege(client: TestClient) -> None:
    response = client.post("/api/auth/register", json=INSCRIPTION)

    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "secure" in cookie
    assert "samesite=lax" in cookie


def test_courriel_deja_utilise_peu_importe_la_casse(client: TestClient) -> None:
    client.post("/api/auth/register", json=INSCRIPTION)

    response = client.post(
        "/api/auth/register", json=INSCRIPTION | {"email": "ALICE@example.com"}
    )

    assert response.status_code == 409


@pytest.mark.parametrize(
    "champs", [{"password": "trop-court"}, {"email": "pas-un-courriel"}]
)
def test_inscription_invalide(client: TestClient, champs: dict[str, str]) -> None:
    response = client.post("/api/auth/register", json=INSCRIPTION | champs)

    assert response.status_code == 422


def test_connexion_et_deconnexion(client: TestClient) -> None:
    client.post("/api/auth/register", json=INSCRIPTION)
    client.post("/api/auth/logout")
    assert client.get("/api/users/me").status_code == 401

    response = client.post(
        "/api/auth/login",
        json={"email": "alice@EXAMPLE.com", "password": MOT_DE_PASSE},
    )

    assert response.status_code == 200
    assert client.get("/api/users/me").status_code == 200


def test_connexion_refusee_sans_reveler_la_raison(client: TestClient) -> None:
    client.post("/api/auth/register", json=INSCRIPTION)

    reponses = [
        client.post("/api/auth/login", json={"email": courriel, "password": "mauvais"})
        for courriel in ("alice@example.com", "inconnu@example.com")
    ]

    assert [reponse.status_code for reponse in reponses] == [401, 401]
    assert reponses[0].json() == reponses[1].json()


def test_modifier_son_profil(connecter: Connecter) -> None:
    alice = connecter("Alice")

    response = alice.put(
        "/api/users/me", json={"first_name": "Alicia", "last_name": "Roy"}
    )

    assert response.status_code == 200
    assert alice.get("/api/users/me").json()["first_name"] == "Alicia"


def test_changer_de_mot_de_passe_invalide_les_autres_sessions(
    client: TestClient, connecter: Connecter
) -> None:
    alice = connecter("Alice")
    identifiants = {"email": "alice@example.com", "password": MOT_DE_PASSE}
    client.post("/api/auth/login", json=identifiants)

    response = alice.put(
        "/api/users/me/password",
        json={"current_password": MOT_DE_PASSE, "new_password": "un-autre-secret"},
    )

    assert response.status_code == 204
    assert alice.get("/api/users/me").status_code == 200
    assert client.get("/api/users/me").status_code == 401
    assert client.post("/api/auth/login", json=identifiants).status_code == 401


def test_changer_de_mot_de_passe_exige_l_actuel(connecter: Connecter) -> None:
    response = connecter("Alice").put(
        "/api/users/me/password",
        json={"current_password": "mauvais", "new_password": "un-autre-secret"},
    )

    assert response.status_code == 403


@pytest.mark.parametrize(
    ("cle", "duree"),
    [("x" * 32, timedelta(hours=1)), (None, timedelta(hours=-1))],
    ids=["mauvaise signature", "expiré"],
)
def test_jeton_refuse(
    client: TestClient, session: Session, cle: str | None, duree: timedelta
) -> None:
    client.post("/api/auth/register", json=INSCRIPTION)
    user = session.scalars(select(User)).one()
    jeton = jwt.encode(
        {
            "sub": str(user.id),
            "pwd": round(user.password_changed_on.timestamp() * 1_000_000),
            "exp": datetime.now(UTC) + duree,
        },
        cle or get_settings().secret_key.get_secret_value(),
    )
    client.cookies.clear()

    response = client.get("/api/users/me", headers={"Cookie": f"session={jeton}"})

    assert response.status_code == 401
