from fastapi import FastAPI, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from enterprise_datahub.analytics import router as analytics_router
from enterprise_datahub.database import engine
from enterprise_datahub.operations import router as operations_router
from enterprise_datahub.quality_api import router

app = FastAPI(title="EnterpriseDataHub", version="0.1.0")
app.include_router(router)
app.include_router(operations_router)
app.include_router(analytics_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "alive"}


@app.get("/ready", responses={503: {"description": "Warehouse unavailable or migration pending"}})
def ready() -> dict[str, str]:
    try:
        with engine().connect() as connection:
            revision = connection.scalar(text("SELECT version_num FROM public.alembic_version"))
    except SQLAlchemyError:
        raise HTTPException(503, detail={"code": "warehouse_unavailable"}) from None
    if revision != "0013":
        raise HTTPException(503, detail={"code": "migration_pending"})
    return {"status": "ready", "revision": revision}
