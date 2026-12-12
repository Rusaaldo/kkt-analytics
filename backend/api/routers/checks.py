from decimal import Decimal
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from backend.api.database import SessionLocal


router = APIRouter(
    prefix="/api/checks",
    tags=["Чеки"],
)


class CheckCreate(BaseModel):
    check_id: int
    created_at: datetime
    check_sum: Decimal = Field(
        ge=0,
        max_digits=10,
        decimal_places=2,
    )
    user_id: int
    org_id: int
    invoice_id: int
    payment_type: str = Field(
        min_length=1,
        max_length=20,
    )


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.post("/", status_code=201)
def create_check(
    check: CheckCreate,
    db: Session = Depends(get_db),
):
    query = text("""
        INSERT INTO checks (
            check_id,
            created_at,
            check_sum,
            user_id,
            org_id,
            invoice_id,
            payment_type
        )
        VALUES (
            :check_id,
            :created_at,
            :check_sum,
            :user_id,
            :org_id,
            :invoice_id,
            :payment_type
        )
        RETURNING
            check_id,
            created_at,
            check_sum,
            user_id,
            org_id,
            invoice_id,
            payment_type
    """)

    try:
        result = db.execute(query, check.model_dump())
        db.commit()
        return dict(result.mappings().one())

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Чек с таким ID уже существует или нарушена связь с другой таблицей",
        )

    except SQLAlchemyError as error:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Ошибка базы данных при создании чека: {str(error)}",
        )


@router.get("/")
def get_checks(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    org_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
):
    query = text("""
        SELECT
            c.check_id,
            c.created_at,
            c.check_sum,
            c.user_id,
            c.org_id,
            o.org_name,
            c.invoice_id,
            c.payment_type
        FROM checks AS c
        JOIN organizations AS o
            ON o.org_id = c.org_id
        WHERE (
            CAST(:org_id AS INTEGER) IS NULL
            OR c.org_id = :org_id
        )
        ORDER BY c.created_at DESC
        LIMIT :limit
        OFFSET :offset
    """)

    try:
        result = db.execute(
            query,
            {
                "limit": limit,
                "offset": offset,
                "org_id": org_id,
            },
        )

        checks = result.mappings().all()

        return {
            "total_on_page": len(checks),
            "limit": limit,
            "offset": offset,
            "org_id": org_id,
            "data": [dict(check) for check in checks],
        }

    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=500,
            detail=f"Ошибка получения списка чеков: {str(error)}",
        )


@router.get("/{check_id}")
def get_check(
    check_id: int,
    db: Session = Depends(get_db),
):
    check_query = text("""
        SELECT
            c.check_id,
            c.created_at,
            c.check_sum,
            c.user_id,
            c.org_id,
            o.org_name,
            c.invoice_id,
            c.payment_type
        FROM checks AS c
        JOIN organizations AS o
            ON o.org_id = c.org_id
        WHERE c.check_id = :check_id
    """)

    try:
        result = db.execute(
            check_query,
            {"check_id": check_id},
        )

        check = result.mappings().first()

        if check is None:
            raise HTTPException(
                status_code=404,
                detail="Чек с указанным ID не найден",
            )

        items_query = text("""
            SELECT
                item_id,
                item_name,
                item_price,
                item_type,
                item_quantity,
                item_sum,
                check_id
            FROM items
            WHERE check_id = :check_id
            ORDER BY item_id
        """)

        items_result = db.execute(
            items_query,
            {"check_id": check_id},
        )

        return {
            **dict(check),
            "items": [
                dict(item)
                for item in items_result.mappings().all()
            ],
        }

    except HTTPException:
        raise

    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=500,
            detail=f"Ошибка получения чека: {str(error)}",
        )

