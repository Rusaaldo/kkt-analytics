from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.api.database import SessionLocal

router = APIRouter(
    prefix="/api/organizations",
    tags=["Организации"],
)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Модель данных организации
class OrganizationCreate(BaseModel):
    org_id: int | None = None
    org_name: str = Field(min_length=1, max_length=255)
    legal_form: str = Field(min_length=1, max_length=10)

# Получение всех организаций
@router.get("/")
def get_organizations(db: Session = Depends(get_db)):
    result = db.execute(
        text("""
            SELECT org_id, org_name, legal_form
            FROM organizations
            ORDER BY org_id
        """)
    )

    return [dict(row) for row in result.mappings().all()]

# Получение организации по ID
@router.get("/{org_id}")
def get_organization(
    org_id: int,
    db: Session = Depends(get_db),
):
    result = db.execute(
        text("""
            SELECT org_id, org_name, legal_form
            FROM organizations
            WHERE org_id = :org_id
        """),
        {"org_id": org_id},
    )

    organization = result.mappings().first()

    if organization is None:
        raise HTTPException(
            status_code=404,
            detail="Организация не найдена",
        )

    return dict(organization)

# Создание организации
@router.post("/", status_code=201)
def create_organization(
    organization: OrganizationCreate,
    db: Session = Depends(get_db),
):
    try:
        # Блокируем таблицу на время определения и записи ID
        db.execute(
            text("LOCK TABLE organizations IN EXCLUSIVE MODE")
        )

        # Определяем следующий свободный ID
        next_id = db.execute(
            text("""
                SELECT COALESCE(MAX(org_id), 0) + 1
                FROM organizations
            """)
        ).scalar_one()

        # Если ID передан вручную, используем его
        org_id = (
            organization.org_id
            if organization.org_id is not None
            else next_id
        )

        result = db.execute(
            text("""
                INSERT INTO organizations (
                    org_id,
                    org_name,
                    legal_form
                )
                VALUES (
                    :org_id,
                    :org_name,
                    :legal_form
                )
                RETURNING org_id, org_name, legal_form
            """),
            {
                "org_id": org_id,
                "org_name": organization.org_name,
                "legal_form": organization.legal_form,
            },
        )

        db.commit()

        return dict(result.mappings().one())

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Организация с таким ID уже существует",
        )

    except Exception:
        db.rollback()
        raise

# Изменение организации
@router.put("/{org_id}")
def update_organization(
    org_id: int,
    organization: OrganizationCreate,
    db: Session = Depends(get_db),
):
    if (
        organization.org_id is not None
        and organization.org_id != org_id
    ):
        raise HTTPException(
            status_code=400,
            detail="ID в адресе и теле запроса должны совпадать",
        )

    result = db.execute(
        text("""
            UPDATE organizations
            SET org_name = :org_name,
                legal_form = :legal_form
            WHERE org_id = :org_id
            RETURNING org_id, org_name, legal_form
        """),
        {
            "org_id": org_id,
            "org_name": organization.org_name,
            "legal_form": organization.legal_form,
        },
    )

    updated_organization = result.mappings().first()

    if updated_organization is None:
        db.rollback()

        raise HTTPException(

status_code=404,
            detail="Организация не найдена",
        )

    db.commit()

    return dict(updated_organization)

# Удаление организации
@router.delete("/{org_id}")
def delete_organization(
    org_id: int,
    db: Session = Depends(get_db),
):
    result = db.execute(
        text("""
            DELETE FROM organizations
            WHERE org_id = :org_id
            RETURNING org_id
        """),
        {"org_id": org_id},
    )

    deleted_organization = result.mappings().first()

    if deleted_organization is None:
        db.rollback()

        raise HTTPException(
            status_code=404,
            detail="Организация не найдена",
        )

    db.commit()

    return {
        "message": "Организация успешно удалена",
        "org_id": org_id,
    }