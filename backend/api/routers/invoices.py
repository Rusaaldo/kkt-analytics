from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.api.database import SessionLocal

router = APIRouter(
    prefix="/api/invoices",
    tags=["Накладные"]
)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

class InvoiceCreate(BaseModel):
    invoice_id: int
    invoice_type: int = Field(ge=-32768, le=32767)
    invoice_sum: Decimal = Field(ge=0)

@router.get("/")
def get_invoices(db: Session = Depends(get_db)):
    result = db.execute(text("""
        SELECT invoice_id, invoice_type, invoice_sum, created_at
        FROM invoices
        ORDER BY invoice_id
    """))

    return [dict(row) for row in result.mappings().all()]

@router.get("/{invoice_id}")
def get_invoice(invoice_id: int, db: Session = Depends(get_db)):
    result = db.execute(text("""
        SELECT invoice_id, invoice_type, invoice_sum, created_at
        FROM invoices
        WHERE invoice_id = :invoice_id
    """), {"invoice_id": invoice_id})

    invoice = result.mappings().first()

    if invoice is None:
        raise HTTPException(
            status_code=404,
            detail="Накладная не найдена"
        )

    return dict(invoice)

@router.post("/", status_code=201)
def create_invoice(
    invoice: InvoiceCreate,
    db: Session = Depends(get_db)
):
    try:
        result = db.execute(text("""
            INSERT INTO invoices (
                invoice_id,
                invoice_type,
                invoice_sum
            )
            VALUES (
                :invoice_id,
                :invoice_type,
                :invoice_sum
            )
            RETURNING invoice_id, invoice_type, invoice_sum, created_at
        """), invoice.model_dump())

        db.commit()

        return dict(result.mappings().one())

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Накладная с таким ID уже существует или нарушено ограничение базы данных"
        )

@router.put("/{invoice_id}")
def update_invoice(
    invoice_id: int,
    invoice: InvoiceCreate,
    db: Session = Depends(get_db)
):
    if invoice.invoice_id != invoice_id:
        raise HTTPException(
            status_code=400,
            detail="ID в адресе и теле запроса должны совпадать"
        )

    result = db.execute(text("""
        UPDATE invoices
        SET
            invoice_type = :invoice_type,
            invoice_sum = :invoice_sum
        WHERE invoice_id = :invoice_id
        RETURNING invoice_id, invoice_type, invoice_sum, created_at
    """), invoice.model_dump())

    updated_invoice = result.mappings().first()

    if updated_invoice is None:
        db.rollback()
        raise HTTPException(
            status_code=404,
            detail="Накладная не найдена"
        )

    db.commit()

    return dict(updated_invoice)

@router.delete("/{invoice_id}")
def delete_invoice(
    invoice_id: int,
    db: Session = Depends(get_db)
):
    try:
        result = db.execute(text("""
            DELETE FROM invoices
            WHERE invoice_id = :invoice_id
            RETURNING invoice_id
        """), {"invoice_id": invoice_id})

        deleted_invoice = result.mappings().first()

        if deleted_invoice is None:
            db.rollback()
            raise HTTPException(
                status_code=404,
                detail="Накладная не найдена"
            )

        db.commit()

        return {
            "message": "Накладная успешно удалена",
            "invoice_id": invoice_id
        }

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Нельзя удалить накладную: с ней связаны чеки"
        )