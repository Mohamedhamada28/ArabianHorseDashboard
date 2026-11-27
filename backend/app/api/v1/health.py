from fastapi import APIRouter, HTTPException
from sqlalchemy import text

from app.db import DatabaseNotConfigured, get_engine

router = APIRouter(tags=["system"])


@router.get("/health", summary="Service liveness")
def liveness() -> dict[str, str]:
    return {"status": "ok", "service": "arabian-horse-api"}


@router.get("/health/ready", summary="Database readiness")
def readiness() -> dict[str, str]:
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
    except DatabaseNotConfigured as exc:
        raise HTTPException(status_code=503, detail="Database is not configured.") from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Database is unavailable.") from exc
    return {"status": "ready", "database": "postgresql"}
