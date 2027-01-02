from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from ventes_de_garage_api.config import get_settings
from ventes_de_garage_api.mailer import Mailer
from ventes_de_garage_api.main import app
from ventes_de_garage_api.models import PasswordReset

COURRIEL = "alice@example.com"
ANCIEN = "correct-horse-battery"
NOUVEAU = "un-autre-secret"

Connecter = Callable[[str], TestClient]


class FauxMailer(Mailer):
    def __init__(self) -> None:
        self.envois: list[tuple[str, str]] = []

    def check_configured(self) -> None:
        pass

    def send(self, to: str, subject: str, body: str) -> None:
        self.envois.append((to, body))

    def dernier_jeton(self) -> str:
        return self.envois[-1][1].split("#token=")[1].split()[0]


@pytest.fixture
def mailer(client: TestClient) -> FauxMailer:
    faux = FauxMailer()
    app.dependency_overrides[Mailer] = lambda: faux
    return faux


def demander(client: TestClient, courriel: str = COURRIEL) -> None:
    response = client.post("/api/auth/password-reset", json={"email": courriel})
    assert response.status_code == 202, response.text
    assert response.json() is None


def confirmer(client: TestClient, jeton: str, mot_de_passe: str = NOUVEAU) -> int:
    return client.post(
        "/api/auth/password-reset/confirm",
        json={"token": jeton, "new_password": mot_de_passe},
    ).status_code


def connexion(client: TestClient, mot_de_passe: str) -> int:
    return client.post(
        "/api/auth/login", json={"email": COURRIEL, "password": mot_de_passe}
    ).status_code


def vieillir_les_demandes(session: Session, duree: timedelta) -> None:
    for demande in session.scalars(select(PasswordReset)):
        demande.created_at -= duree
        demande.expires_at -= duree
    session.commit()


def test_reinitialiser_change_le_mot_de_passe_et_deconnecte(
    client: TestClient, connecter: Connecter, mailer: FauxMailer
) -> None:
    alice = connecter("Alice")

    demander(client, "ALICE@example.com")

    assert mailer.envois[0][0] == COURRIEL
    assert confirmer(client, mailer.dernier_jeton()) == 204
    assert alice.get("/api/users/me").status_code == 401
    assert connexion(client, ANCIEN) == 401
    assert connexion(client, NOUVEAU) == 200


def test_le_jeton_n_est_pas_enregistre_en_clair(
    client: TestClient, connecter: Connecter, mailer: FauxMailer, session: Session
) -> None:
    connecter("Alice")
    demander(client)

    empreinte = session.scalars(select(PasswordReset.token_hash)).one()

    assert empreinte != mailer.dernier_jeton()
    assert confirmer(client, empreinte) == 400


def test_courriel_inconnu_meme_reponse_sans_envoi(
    client: TestClient, mailer: FauxMailer
) -> None:
    demander(client, "inconnu@example.com")

    assert mailer.envois == []


def test_lien_utilisable_une_seule_fois(
    client: TestClient, connecter: Connecter, mailer: FauxMailer, session: Session
) -> None:
    connecter("Alice")
    demander(client)
    jeton = mailer.dernier_jeton()
    assert confirmer(client, jeton) == 204
    # Écarte l'autre protection (la date du mot de passe) pour vérifier used_at seul.
    session.execute(
        update(PasswordReset).values(created_at=datetime.now(UTC) + timedelta(hours=1))
    )
    session.commit()

    assert confirmer(client, jeton, "encore-un-secret") == 400


def test_lien_expire(
    client: TestClient, connecter: Connecter, mailer: FauxMailer, session: Session
) -> None:
    connecter("Alice")
    demander(client)
    # Seulement l'échéance, pour ne pas dépendre de la date du mot de passe.
    session.execute(
        update(PasswordReset).values(expires_at=datetime.now(UTC) - timedelta(1))
    )
    session.commit()

    assert confirmer(client, mailer.dernier_jeton()) == 400
    assert connexion(client, ANCIEN) == 200


def test_changer_de_mot_de_passe_annule_les_liens(
    client: TestClient, connecter: Connecter, mailer: FauxMailer
) -> None:
    alice = connecter("Alice")
    demander(client)
    response = alice.put(
        "/api/users/me/password",
        json={"current_password": ANCIEN, "new_password": NOUVEAU},
    )
    assert response.status_code == 204

    assert confirmer(client, mailer.dernier_jeton(), "encore-un-secret") == 400


def test_mot_de_passe_trop_court_conserve_le_lien(
    client: TestClient, connecter: Connecter, mailer: FauxMailer
) -> None:
    connecter("Alice")
    demander(client)

    assert confirmer(client, mailer.dernier_jeton(), "court") == 422
    assert confirmer(client, mailer.dernier_jeton()) == 204


def test_demandes_repetees_un_seul_courriel_par_minute(
    client: TestClient, connecter: Connecter, mailer: FauxMailer, session: Session
) -> None:
    connecter("Alice")
    demander(client)
    demander(client)
    assert len(mailer.envois) == 1

    vieillir_les_demandes(session, timedelta(minutes=2))
    demander(client)

    assert len(mailer.envois) == 2


def test_sans_smtp_repond_503(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "smtp_host", None)

    response = client.post("/api/auth/password-reset", json={"email": COURRIEL})

    assert response.status_code == 503
