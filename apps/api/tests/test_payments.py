"""Paiement, refus et remboursement des inscriptions."""

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from ventes_de_garage_api.models import Payment, Refund, StripeEvent, User

Json = dict[str, Any]
Connecter = Callable[[str], TestClient]
CreerVente = Callable[..., Json]
EnvoyerWebhook = Callable[..., Any]
Inscrit = tuple[TestClient, str]


@pytest.fixture
def vente(creer_vente: CreerVente) -> Json:
    return creer_vente()


@pytest.fixture(params=["participations", "merchant-participations"])
def inscrit(request: Any, connecter: Connecter, vente: Json) -> Inscrit:
    """Client et adresse de son inscription, pour un vendeur puis un marchand."""
    client = connecter("Bob")
    lieu = {"address": "1, rue A", "postal_code": "J6S1A1"}
    if request.param == "participations":
        corps: Json = lieu | {"hour_opening": "08:00", "hour_closing": "16:00"}
    else:
        commerce = client.post(
            "/api/merchants", json=lieu | {"merchant_type_id": 1, "name": "Resto"}
        ).json()
        corps = {"merchant_id": commerce["id"]}
    response = client.post(
        f"/api/garage-sales/{vente['id']}/{request.param}", json=corps
    )
    assert response.status_code == 201, response.text
    return client, f"/api/{request.param}/{response.json()['id']}"


def statut(inscrit: Inscrit) -> str:
    client, url = inscrit
    liste = client.get(f"/api/users/me/{url.split('/')[2]}").json()
    resultat: str = liste[0]["status"]
    return resultat


def paiements(client: TestClient) -> list[tuple[str, int]]:
    return [
        (paiement["status"], paiement["refunded_amount"])
        for paiement in client.get("/api/users/me/payments").json()
    ]


def ouvrir(inscrit: Inscrit) -> str:
    client, url = inscrit
    response = client.post(f"{url}/checkout")
    assert response.status_code == 200, response.text
    page: str = response.json()["url"]
    return page


def test_payer_approuve_l_inscription(
    inscrit: Inscrit, stripe: Any, envoyer_webhook: EnvoyerWebhook, session: Session
) -> None:
    client, url = inscrit
    checkout = stripe.payer(ouvrir(inscrit))
    assert statut(inscrit) == "en attente de paiement"
    montant = {"participations": 1725, "merchant-participations": 5749}
    assert checkout["amount_total"] == montant[url.split("/")[2]]

    assert envoyer_webhook(checkout).status_code == 204

    assert statut(inscrit) == "approuvée"
    assert paiements(client) == [("réussi", 0)]
    user = session.scalars(select(User).where(User.first_name == "Bob")).one()
    assert user.stripe_customer_id == checkout["customer"]
    # Déjà payée.
    assert client.post(f"{url}/checkout").status_code == 409


def test_meme_evenement_recu_deux_fois(
    inscrit: Inscrit, stripe: Any, envoyer_webhook: EnvoyerWebhook, session: Session
) -> None:
    checkout = stripe.payer(ouvrir(inscrit))

    assert envoyer_webhook(checkout).status_code == 204
    assert envoyer_webhook(checkout).status_code == 204
    # Un autre événement pour le même paiement ne change rien non plus.
    assert envoyer_webhook(checkout, id_="evt_autre").status_code == 204

    assert statut(inscrit) == "approuvée"
    assert stripe.remboursements == {}
    assert session.scalar(select(func.count()).select_from(StripeEvent)) == 2


def test_rouvrir_ferme_la_page_precedente(inscrit: Inscrit, stripe: Any) -> None:
    ouvrir(inscrit)
    ouvrir(inscrit)

    assert [s["status"] for s in stripe.sessions.values()] == ["expired", "open"]
    assert paiements(inscrit[0]) == [("en attente", 0), ("expiré", 0)]


def test_rouvrir_apres_avoir_paye(inscrit: Inscrit, stripe: Any) -> None:
    stripe.payer(ouvrir(inscrit))

    # Payé, mais le webhook n'est pas encore arrivé.
    assert inscrit[0].post(f"{inscrit[1]}/checkout").status_code == 409
    assert len(stripe.sessions) == 1


def test_annuler_pendant_le_paiement_rembourse(
    inscrit: Inscrit, stripe: Any, envoyer_webhook: EnvoyerWebhook
) -> None:
    client, url = inscrit
    checkout = stripe.payer(ouvrir(inscrit))
    assert client.post(f"{url}/cancel").status_code == 200

    assert envoyer_webhook(checkout).status_code == 204

    assert statut(inscrit) == "annulée"
    assert paiements(client) == [("remboursé", checkout["amount_total"])]
    assert list(stripe.remboursements.values()) == [checkout["amount_total"]]


def test_annuler_ferme_la_page_de_paiement(inscrit: Inscrit, stripe: Any) -> None:
    ouvrir(inscrit)

    inscrit[0].post(f"{inscrit[1]}/cancel")

    assert [s["status"] for s in stripe.sessions.values()] == ["expired"]


def test_paiement_expire(
    inscrit: Inscrit, stripe: Any, envoyer_webhook: EnvoyerWebhook
) -> None:
    ouvrir(inscrit)
    [checkout] = stripe.sessions.values()

    envoyer_webhook(checkout, "checkout.session.expired")

    assert paiements(inscrit[0]) == [("expiré", 0)]
    # L'inscription reste en attente : il est possible de réessayer.
    ouvrir(inscrit)


def test_refuser_rembourse(
    inscrit: Inscrit,
    admin: TestClient,
    stripe: Any,
    envoyer_webhook: EnvoyerWebhook,
    session: Session,
) -> None:
    client, url = inscrit
    checkout = stripe.payer(ouvrir(inscrit))
    envoyer_webhook(checkout)
    refus = {"reason": "Adresse inexistante"}
    assert client.post(f"{url}/refuse", json=refus).status_code == 403

    response = admin.post(f"{url}/refuse", json=refus)

    assert response.status_code == 200
    assert response.json()["status"] == "refusée"
    assert paiements(client) == [("remboursé", checkout["amount_total"])]
    assert session.scalars(select(Refund.reason)).all() == ["Adresse inexistante"]
    assert admin.post(f"{url}/refuse", json=refus).status_code == 409


def test_refus_annule_si_stripe_est_en_panne(
    inscrit: Inscrit, admin: TestClient, stripe: Any, envoyer_webhook: EnvoyerWebhook
) -> None:
    envoyer_webhook(stripe.payer(ouvrir(inscrit)))
    stripe.en_panne = True

    response = admin.post(f"{inscrit[1]}/refuse", json={"reason": "x"})

    assert response.status_code == 502
    assert statut(inscrit) == "approuvée"


def test_annuler_la_vente_rembourse_et_peut_reprendre(
    inscrit: Inscrit,
    admin: TestClient,
    vente: Json,
    stripe: Any,
    envoyer_webhook: EnvoyerWebhook,
) -> None:
    envoyer_webhook(stripe.payer(ouvrir(inscrit)))
    url = f"/api/garage-sales/{vente['id']}/status"
    stripe.en_panne = True
    assert admin.put(url, json={"status": "annulé"}).status_code == 502
    assert statut(inscrit) == "approuvée"
    stripe.en_panne = False

    assert admin.put(url, json={"status": "annulé"}).status_code == 200

    assert statut(inscrit) == "annulée"
    assert paiements(inscrit[0])[0][0] == "remboursé"
    # Une troisième fois ne rembourse rien de plus.
    admin.put(url, json={"status": "annulé"})
    assert len(stripe.remboursements) == 1


def test_webhook_en_erreur_est_traite_au_prochain_envoi(
    inscrit: Inscrit, stripe: Any, envoyer_webhook: EnvoyerWebhook, session: Session
) -> None:
    checkout = stripe.payer(ouvrir(inscrit))
    inscrit[0].post(f"{inscrit[1]}/cancel")
    stripe.en_panne = True
    assert envoyer_webhook(checkout).status_code == 502
    assert session.scalars(select(StripeEvent.date_processed)).all() == [None]
    session.rollback()
    stripe.en_panne = False

    assert envoyer_webhook(checkout).status_code == 204

    assert paiements(inscrit[0])[0][0] == "remboursé"


def test_webhook_refuse_une_mauvaise_signature(
    inscrit: Inscrit, stripe: Any, envoyer_webhook: EnvoyerWebhook
) -> None:
    checkout = stripe.payer(ouvrir(inscrit))

    assert envoyer_webhook(checkout, secret="whsec_faux").status_code == 400

    assert statut(inscrit) == "en attente de paiement"


def test_webhook_ignore_les_autres_evenements(envoyer_webhook: EnvoyerWebhook) -> None:
    assert envoyer_webhook({"id": "cus_1"}, "customer.created").status_code == 204
    assert envoyer_webhook({"id": "cs_x", "metadata": {}}).status_code == 204


def test_stripe_non_configure(inscrit: Inscrit) -> None:
    response = inscrit[0].post(f"{inscrit[1]}/checkout")

    assert response.status_code == 503


def test_la_base_refuse_deux_paiements_encaisses(
    inscrit: Inscrit, stripe: Any, envoyer_webhook: EnvoyerWebhook, session: Session
) -> None:
    envoyer_webhook(stripe.payer(ouvrir(inscrit)))
    paye = session.scalars(select(Payment)).one()
    session.add(
        Payment(
            user_id=paye.user_id,
            participation_id=paye.participation_id,
            merchant_participation_id=paye.merchant_participation_id,
            payment_status_id=paye.payment_status_id,
            amount=1,
            currency="cad",
            date_creation=paye.date_creation,
        )
    )

    with pytest.raises(IntegrityError):
        session.flush()
