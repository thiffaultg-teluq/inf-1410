from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

Connecter = Callable[[str], TestClient]
Json = dict[str, Any]
CreerVente = Callable[..., Json]

INSCRIPTION: Json = {
    "address": "12, rue Champlain",
    "postal_code": "j6s 1a1",
    "hour_opening": "08:00:00",
    "hour_closing": "16:30:00",
    "description": "Jouets et livres",
}


def inscrire(client: TestClient, vente: Json, **champs: Any) -> Json:
    response = client.post(
        f"/api/garage-sales/{vente['id']}/participations", json=INSCRIPTION | champs
    )
    assert response.status_code == 201, response.text
    resultat: Json = response.json()
    return resultat


def test_inscription_fige_les_frais(
    admin: TestClient, connecter: Connecter, creer_vente: CreerVente
) -> None:
    vente = creer_vente()
    bob = connecter("Bob")

    inscription = inscrire(bob, vente)

    assert inscription["status"] == "en attente de paiement"
    assert inscription["postal_code"] == "J6S1A1"
    frais = {"fee_subtotal": 1500, "fee_gst": 75, "fee_qst": 150, "fee_total": 1725}
    assert frais.items() <= inscription.items()

    champs = ("title", "merchant_registration_fee", "date_start", "date_end")
    admin.put(
        f"/api/garage-sales/{vente['id']}",
        json={champ: vente[champ] for champ in champs} | {"registration_fee": 9900},
    )

    assert bob.get("/api/users/me/participations").json() == [inscription]


def test_carte_montre_seulement_les_inscriptions_approuvees(
    client: TestClient, connecter: Connecter, creer_vente: CreerVente
) -> None:
    payante = creer_vente()
    gratuite = creer_vente(registration_fee=0)
    bob = connecter("Bob")
    inscrire(bob, payante)
    approuvee = inscrire(bob, gratuite)

    assert approuvee["status"] == "approuvée"
    assert client.get(f"/api/garage-sales/{payante['id']}/participations").json() == []
    [publique] = client.get(f"/api/garage-sales/{gratuite['id']}/participations").json()
    assert publique["address"] == "12, rue Champlain"
    assert not {"user_id", "status", "fee_total"} & set(publique)


def test_toutes_les_inscriptions_pour_les_responsables(
    admin: TestClient, connecter: Connecter, creer_vente: CreerVente
) -> None:
    vente = creer_vente()
    bob = connecter("Bob")
    inscription = inscrire(bob, vente)
    url = f"/api/garage-sales/{vente['id']}/participations/all"

    assert admin.get(url).json() == [inscription]
    assert bob.get(url).status_code == 403


def test_une_seule_inscription_active(
    connecter: Connecter, creer_vente: CreerVente
) -> None:
    vente = creer_vente()
    bob = connecter("Bob")
    inscription = inscrire(bob, vente)
    url = f"/api/garage-sales/{vente['id']}/participations"

    assert bob.post(url, json=INSCRIPTION).status_code == 409

    response = bob.post(f"/api/participations/{inscription['id']}/cancel")
    assert response.json()["status"] == "annulée"
    assert bob.post(url, json=INSCRIPTION).status_code == 201


@pytest.mark.parametrize(
    "champs",
    [
        {"postal_code": "H2X 1Y4"},
        {"postal_code": "J6S"},
        {"hour_closing": "08:00:00"},
        {"hour_opening": "08:00:00Z"},
        {"address": " "},
    ],
    ids=["autre région", "code invalide", "heures", "fuseau", "sans adresse"],
)
def test_inscription_invalide(
    connecter: Connecter, creer_vente: CreerVente, champs: Json
) -> None:
    response = connecter("Bob").post(
        f"/api/garage-sales/{creer_vente()['id']}/participations",
        json=INSCRIPTION | champs,
    )

    assert response.status_code == 422


def test_vente_fermee_aux_inscriptions(
    admin: TestClient, connecter: Connecter, creer_vente: CreerVente
) -> None:
    vente = creer_vente()
    admin.put(f"/api/garage-sales/{vente['id']}/status", json={"status": "en cours"})

    response = connecter("Bob").post(
        f"/api/garage-sales/{vente['id']}/participations", json=INSCRIPTION
    )

    assert response.status_code == 409


def test_modifier_son_inscription(
    admin: TestClient, connecter: Connecter, creer_vente: CreerVente
) -> None:
    vente = creer_vente()
    bob = connecter("Bob")
    inscription = inscrire(bob, vente)
    url = f"/api/participations/{inscription['id']}"
    changement = INSCRIPTION | {"address": "14, rue Champlain"}

    response = bob.put(url, json=changement)
    assert response.json() == inscription | {"address": "14, rue Champlain"}
    assert bob.put(url, json=changement | {"postal_code": "H2X1Y4"}).status_code == 422

    admin.put(f"/api/garage-sales/{vente['id']}/status", json={"status": "annulé"})
    assert bob.put(url, json=changement).status_code == 409


def test_inscription_d_un_autre(
    admin: TestClient, connecter: Connecter, creer_vente: CreerVente
) -> None:
    inscription = inscrire(connecter("Bob"), creer_vente())
    eve = connecter("Eve")
    url = f"/api/participations/{inscription['id']}"

    assert eve.get(url).status_code == 404
    assert eve.put(url, json=INSCRIPTION).status_code == 404
    assert eve.post(f"{url}/cancel").status_code == 404
    # Un responsable peut lire, mais pas modifier à la place du vendeur.
    assert admin.get(url).json() == inscription
    assert admin.put(url, json=INSCRIPTION).status_code == 404


def test_annuler_une_inscription_approuvee(
    connecter: Connecter, creer_vente: CreerVente
) -> None:
    bob = connecter("Bob")
    inscription = inscrire(bob, creer_vente(registration_fee=0))

    response = bob.post(f"/api/participations/{inscription['id']}/cancel")

    assert response.status_code == 409
