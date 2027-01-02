"""Point d'entrée de l'API.

Toutes les routes sont sous le préfixe /api : en production, le reverse proxy
envoie /api/* à FastAPI et le reste au frontend React (même domaine, pas de CORS).
En développement, le serveur Vite fait la même chose avec son proxy.
"""

from fastapi import FastAPI

from ventes_de_garage_api.routes import (
    cart,
    garage_sales,
    health,
    items,
    merchants,
    orders,
    participations,
    password_resets,
    payments,
    regions,
    roles,
    seller_account,
    users,
)

app = FastAPI(
    title="Ventes de garage",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)
app.include_router(health.router, prefix="/api")
app.include_router(regions.router, prefix="/api")
app.include_router(garage_sales.router, prefix="/api")
app.include_router(participations.router, prefix="/api")
app.include_router(items.router, prefix="/api")
app.include_router(merchants.router, prefix="/api")
app.include_router(payments.router, prefix="/api")
app.include_router(seller_account.router, prefix="/api")
app.include_router(cart.router, prefix="/api")
app.include_router(orders.router, prefix="/api")
app.include_router(users.router, prefix="/api")
app.include_router(password_resets.router, prefix="/api")
app.include_router(roles.router, prefix="/api")
