from fastapi import APIRouter

from app.domain.health import Health

router = APIRouter()


@router.get("/health")
async def health() -> Health:
    """Indique que l’API répond ; aucun service externe n’est encore vérifié."""
    return Health()
