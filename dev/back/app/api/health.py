import psycopg
from fastapi import APIRouter, Depends

from app.data.db import get_conn
from app.api.schemas import HealthDbOut, HealthOut
from app.domain.health import Health

router = APIRouter(tags=["santé"])


@router.get("/health", response_model=HealthOut)
def health() -> Health:
    """Indique que l'API répond, sans toucher la base : la base peut dormir (D27)."""
    return Health()


@router.get("/health/db", response_model=HealthDbOut)
def health_db(conn: psycopg.Connection = Depends(get_conn)) -> dict:
    """Vérifie que la base répond (réveille la base Neon)."""
    row = conn.execute("SELECT now() AS now, (SELECT COUNT(*) FROM zones) AS zones").fetchone()
    return {"status": "ok", "database_time": row["now"], "zones": row["zones"]}
