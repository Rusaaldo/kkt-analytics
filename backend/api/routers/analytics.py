from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from backend.api.database import engine
router = APIRouter(prefix="/analytics", tags=["Analytics"])
def execute_analytics_query(query: str, org_id: int | None):
    try:
        with engine.connect() as connection:
            result = connection.execute(
                text(query),
                {"org_id": org_id}
            )
            return [dict(row._mapping) for row in result]
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=500,
            detail=f"Ошибка получения аналитики: {str(error)}"
        )
@router.get("/daily-sales")
def get_daily_sales(
    org_id: int | None = Query(default=None, gt=0)
):
    query = """
        SELECT
            report_date,
            org_id,
            revenue,
            checks_count,
            average_check,
            unique_customers
        FROM mart_daily_sales
        WHERE (
            CAST(:org_id AS INTEGER) IS NULL
            OR org_id = :org_id
        )
        ORDER BY report_date, org_id
    """
    return execute_analytics_query(query, org_id)
@router.get("/categories")
def get_categories(
    org_id: int | None = Query(default=None, gt=0)
):
    query = """
        SELECT
            report_date,
            org_id,
            item_type,
            items_count,
            revenue
        FROM mart_categories
        WHERE (
            CAST(:org_id AS INTEGER) IS NULL
            OR org_id = :org_id
        )
        ORDER BY report_date, org_id, item_type
    """
    return execute_analytics_query(query, org_id)
@router.get("/payments")
def get_payments(
    org_id: int | None = Query(default=None, gt=0)
):
    query = """
        SELECT
            report_date,
            org_id,
            payment_type,
            revenue
        FROM mart_payments
        WHERE (
            CAST(:org_id AS INTEGER) IS NULL
            OR org_id = :org_id
        )
        ORDER BY report_date, org_id, payment_type
    """
    return execute_analytics_query(query, org_id)