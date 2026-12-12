from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.api.database import SessionLocal

router = APIRouter(
    prefix="/api/items",
    tags=["Позиции чеков"]
)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

class ItemCreate(BaseModel):
    item_id: int
    item_name: str = Field(min_length=1, max_length=255)
    item_price: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    item_type: int = Field(ge=-32768, le=32767)
    item_quantity: Decimal = Field(gt=0, max_digits=8, decimal_places=3)
    item_sum: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    check_id: int

@router.get("/")
def get_items(db: Session = Depends(get_db)):
    result = db.execute(text("""
        SELECT item_id, item_name, item_price, item_type,
               item_quantity, item_sum, check_id
        FROM items
        ORDER BY item_id
    """))

    return [dict(row) for row in result.mappings().all()]

@router.get("/{item_id}")
def get_item(item_id: int, db: Session = Depends(get_db)):
    result = db.execute(text("""
        SELECT item_id, item_name, item_price, item_type,
               item_quantity, item_sum, check_id
        FROM items
        WHERE item_id = :item_id
    """), {"item_id": item_id})

    item = result.mappings().first()

    if item is None:
        raise HTTPException(
            status_code=404,
            detail="Позиция чека не найдена"
        )

    return dict(item)

@router.post("/", status_code=201)
def create_item(item: ItemCreate, db: Session = Depends(get_db)):
    try:
        result = db.execute(text("""
            INSERT INTO items (
                item_id, item_name, item_price, item_type,
                item_quantity, item_sum, check_id
            )
            VALUES (
                :item_id, :item_name, :item_price, :item_type,
                :item_quantity, :item_sum, :check_id
            )
            RETURNING item_id, item_name, item_price, item_type,
                      item_quantity, item_sum, check_id
        """), item.model_dump())

        db.commit()
        return dict(result.mappings().one())

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Позиция с таким ID уже существует или указан несуществующий чек"
        )

@router.put("/{item_id}")
def update_item(
    item_id: int,
    item: ItemCreate,
    db: Session = Depends(get_db)
):
    if item.item_id != item_id:
        raise HTTPException(
            status_code=400,
            detail="ID в адресе и теле запроса должны совпадать"
        )

    try:
        result = db.execute(text("""
            UPDATE items
            SET item_name = :item_name,
                item_price = :item_price,
                item_type = :item_type,
                item_quantity = :item_quantity,
                item_sum = :item_sum,
                check_id = :check_id
            WHERE item_id = :item_id
            RETURNING item_id, item_name, item_price, item_type,
                      item_quantity, item_sum, check_id
        """), item.model_dump())

        updated_item = result.mappings().first()

        if updated_item is None:
            db.rollback()
            raise HTTPException(
                status_code=404,
                detail="Позиция чека не найдена"
            )

        db.commit()
        return dict(updated_item)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Указан несуществующий чек или нарушено ограничение базы данных"
        )

@router.delete("/{item_id}")
def delete_item(item_id: int, db: Session = Depends(get_db)):
    result = db.execute(text("""
        DELETE FROM items
        WHERE item_id = :item_id
        RETURNING item_id
    """), {"item_id": item_id})

    deleted_item = result.mappings().first()

    if deleted_item is None:
        db.rollback()
        raise HTTPException(
            status_code=404,
            detail="Позиция чека не найдена"
        )

    db.commit()

    return {
        "message": "Позиция чека успешно удалена",
        "item_id": item_id
    }