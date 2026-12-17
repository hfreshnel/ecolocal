from pathlib import Path

import psycopg
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.api.catalog import router as catalog_router
from app.api.health import router as health_router
from app.api.me import router as me_router
from app.api.partners import admin_router, merchant_router
from app.domain.errors import ApiError

DESCRIPTION = """
Backend du POC **Riveo** (projet ECOLOCAL, Métropole Rouen Normandie). On gagne des points en se rendant dans une
zone en bus, en métro ou en Lovélo ; un multiplicateur s'applique selon l'affluence ; les points s'échangent contre
des bons d'achat dans des commerces partenaires.

**Parcours d'un passage**

1. `POST /users` une fois : garder le `token` et l'envoyer ensuite en `Authorization: Bearer <token>`.
2. `GET /zones` puis `GET /zones/{zone_id}` : choisir une zone (affluence, événements, arrêts proches).
3. `POST /passages {zone_id}` : le palier d'affluence est figé.
4. À l'arrêt de départ, lire le badge NFC → `POST /passages/{id}/transport {tag_id, counter, signature}`.
5. Dans la zone, scanner le QR de l'écran → `POST /passages/{id}/presence {qr, lat, lon}` : points crédités.
6. `GET /me/points`, `GET /offers`, `POST /me/vouchers {offer_id}` : échanger ses points.

**Erreurs** : `{"error": "<code stable>", "message": "<texte français à afficher>"}`, codes listés sous chaque route.
Une requête mal formée (champ manquant, mauvais type) répond 422 au format FastAPI `{"detail": [...]}`.

**Simulation** (clé `X-Admin-Key`) : `/admin/zones/{id}/display-code` donne le QR de l'écran,
`/admin/tags/{tag_id}/tap` la lecture d'un badge ; aucun écran ni badge physique n'existe encore.

Règles et hypothèses : `dev/back/docs/DECISIONS.md` ; contrat détaillé : `dev/back/docs/API.md`.
"""

TAGS = [
    {"name": "santé", "description": "Disponibilité de l'API et de la base."},
    {"name": "carte", "description": "Zones, événements (OpenAgenda), arrêts de bus et de métro, stations Lovélo."},
    {"name": "compte", "description": "Identité anonyme par jeton."},
    {"name": "passages", "description": "Ouverture, preuve de transport, preuve de présence, crédit."},
    {"name": "points", "description": "Solde et historique."},
    {"name": "bons", "description": "Offres des commerces et bons d'achat."},
    {"name": "commerces", "description": "Encaissement des bons (clé `X-Merchant-Key`)."},
    {"name": "administration", "description": "Simulation de l'écran et des badges, ajout de commerces (clé `X-Admin-Key`)."},
]

app = FastAPI(title="Riveo API", version="0.3.0", description=DESCRIPTION, openapi_tags=TAGS)


@app.exception_handler(ApiError)
def api_error(_: Request, exc: ApiError) -> JSONResponse:
    return JSONResponse(status_code=exc.status, content={"error": exc.code, "message": exc.message})


@app.exception_handler(psycopg.errors.UniqueViolation)
def unique_violation(_: Request, __: psycopg.errors.UniqueViolation) -> JSONResponse:
    # Two simultaneous identical requests: the database constraint decides, the second one is refused.
    return JSONResponse(status_code=409, content={"error": "conflict", "message": "Action déjà enregistrée."})


app.include_router(health_router)
app.include_router(catalog_router)
app.include_router(me_router)
app.include_router(merchant_router)
app.include_router(admin_router)


# Test console (dev/back/console): the mobile screens wired to this API, plus simulators. Static files only.
CONSOLE_DIR = Path(__file__).resolve().parent.parent / "console"

app.mount("/console", StaticFiles(directory=CONSOLE_DIR, html=True), name="console")


@app.get("/setup", include_in_schema=False)
@app.get("/setup/", include_in_schema=False)
def setup_page() -> RedirectResponse:
    """Page to plug the API into a database (D32); its calls need the admin key."""
    return RedirectResponse("/console/setup.html")
