import psycopg
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.catalog import router as catalog_router
from app.api.health import router as health_router
from app.api.me import router as me_router
from app.api.partners import admin_router, merchant_router
from app.domain.errors import ApiError

app = FastAPI(
    title="Riveo API",
    version="0.2.0",
    description="Backend du POC Riveo (ECOLOCAL). Règles et hypothèses : dev/back/docs/DECISIONS.md.",
)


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
