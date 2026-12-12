import logging

from fastapi import FastAPI, HTTPException
from sqlalchemy.exc import SQLAlchemyError
from backend.api.routers.checks import router as checks_router
from backend.api.database import check_database_connection
from backend.api.routers.users import router as users_router
from backend.api.routers.organizations import router as organizations_router
from backend.api.routers.invoices import router as invoices_router
from backend.api.routers.items import router as items_router
from backend.api.routers.analytics import router as analytics_router


from backend.api.middleware import request_timing_middleware
from backend.api.exceptions import register_exception_handlers
app = FastAPI(
    title="KKT-Analytics API",
    description="REST API аналитической системы обработки данных ККТ",
    version="1.0.0",
)

logging.basicConfig(level=logging.INFO)

app.middleware("http")(request_timing_middleware)
register_exception_handlers(app)
app.include_router(checks_router)
app.include_router(users_router)
app.include_router(organizations_router)
app.include_router(invoices_router)
app.include_router(items_router)
app.include_router(analytics_router)


@app.get("/")
def root():
    return {
        "message": "KKT-Analytics API работает!",
        "status": "success",
    }

@app.get("/health")
def health():
    return {
        "status": "healthy",
        "service": "KKT-Analytics API",
    }

@app.get("/health/db")
def database_health():
    try:
        check_database_connection()

        return {
            "status": "connected",
            "database": "PostgreSQL",
        }

    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=503,
            detail={
                "status": "error",
                "message": str(error),
            },
        )