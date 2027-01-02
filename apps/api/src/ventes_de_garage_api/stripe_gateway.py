"""Seul endroit qui appelle Stripe. Les tests remplacent StripeGateway par un faux."""

import json
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Annotated, Any

import stripe
from fastapi import Depends, HTTPException, status

from ventes_de_garage_api.config import get_settings
from ventes_de_garage_api.models import User

CURRENCY = "cad"


@dataclass(frozen=True)
class CheckoutLine:
    name: str
    # En cents.
    amount: int


@dataclass(frozen=True)
class Checkout:
    session_id: str
    # Page de paiement de Stripe, où rediriger l'utilisateur.
    url: str


@contextmanager
def _stripe_errors() -> Iterator[None]:
    try:
        yield
    except stripe.StripeError as error:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY,
            detail="Le service de paiement ne répond pas correctement. "
            "Réessayez plus tard.",
        ) from error


class StripeGateway:
    @property
    def _client(self) -> stripe.StripeClient:
        # Vérifié à l'utilisation : une vente gratuite n'a pas besoin de Stripe.
        key = get_settings().stripe_secret_key
        if key is None:
            raise HTTPException(
                status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Les paiements ne sont pas configurés.",
            )
        return stripe.StripeClient(key.get_secret_value(), max_network_retries=2)

    def create_checkout(
        self, user: User, payment_id: int, lines: list[CheckoutLine], expires_at: int
    ) -> Checkout:
        frontend_url = get_settings().frontend_url.rstrip("/")
        params: stripe.params.checkout.SessionCreateParams = {
            "mode": "payment",
            "allowed_payment_method_types": ["card"],
            "locale": "fr-CA",
            "line_items": [
                {
                    "quantity": 1,
                    "price_data": {
                        "currency": CURRENCY,
                        "unit_amount": line.amount,
                        "product_data": {"name": line.name},
                    },
                }
                for line in lines
                if line.amount > 0
            ],
            "metadata": {"payment_id": str(payment_id)},
            "expires_at": expires_at,
            "success_url": f"{frontend_url}/paiement/{payment_id}/succes",
            "cancel_url": f"{frontend_url}/paiement/{payment_id}/annule",
        }
        if user.stripe_customer_id is not None:
            params["customer"] = user.stripe_customer_id
        else:
            params["customer_email"] = user.email
            params["customer_creation"] = "always"
        with _stripe_errors():
            session = self._client.v1.checkout.sessions.create(params)
        if session.url is None:
            raise RuntimeError("Stripe n'a pas fourni de page de paiement.")
        return Checkout(session_id=session.id, url=session.url)

    def close_checkout(self, session_id: str) -> bool:
        """Empêche de payer cette session. Faux si elle est déjà payée."""
        sessions = self._client.v1.checkout.sessions
        with _stripe_errors():
            session = sessions.retrieve(session_id)
            if session.status == "open":
                try:
                    session = sessions.expire(session_id)
                except stripe.InvalidRequestError:
                    # Payée ou expirée entre les deux appels.
                    session = sessions.retrieve(session_id)
        return session.status != "complete"

    def refund(self, payment_intent_id: str, amount: int, idempotency_key: str) -> str:
        """Rembourse et renvoie l'id Stripe. Même clé : aucun second remboursement."""
        with _stripe_errors():
            refund = self._client.v1.refunds.create(
                {"payment_intent": payment_intent_id, "amount": amount},
                {"idempotency_key": idempotency_key},
            )
        return refund.id

    def read_event(self, payload: bytes, signature: str) -> dict[str, Any]:
        """Vérifie que le webhook vient bien de Stripe et renvoie son contenu."""
        secret = get_settings().stripe_webhook_secret
        if secret is None:
            raise HTTPException(
                status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Les webhooks ne sont pas configurés.",
            )
        try:
            stripe.WebhookSignature.verify_header(
                payload.decode(),
                signature,
                secret.get_secret_value(),
                stripe.Webhook.DEFAULT_TOLERANCE,
            )
            event: dict[str, Any] = json.loads(payload)
        except (stripe.SignatureVerificationError, ValueError) as error:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST, detail="Signature invalide."
            ) from error
        return event


StripeDep = Annotated[StripeGateway, Depends(StripeGateway)]
