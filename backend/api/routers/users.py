from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.api.database import SessionLocal

router = APIRouter(
    prefix="/api/users",
    tags=["Пользователи"],
)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Модель данных пользователя
class UserCreate(BaseModel):
    user_id: int
    full_name: str | None = None
    email: str

# Получение всех пользователей
@router.get("/")
def get_users(db: Session = Depends(get_db)):
    result = db.execute(
        text("""
            SELECT user_id, full_name, email, created_at
            FROM users
            ORDER BY user_id
        """)
    )

    return [dict(row) for row in result.mappings().all()]

# Получение пользователя по ID
@router.get("/{user_id}")
def get_user(user_id: int, db: Session = Depends(get_db)):
    result = db.execute(
        text("""
            SELECT user_id, full_name, email, created_at
            FROM users
            WHERE user_id = :user_id
        """),
        {"user_id": user_id},
    )

    user = result.mappings().first()

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="Пользователь не найден",
        )

    return dict(user)

# Создание пользователя
@router.post("/", status_code=201)
def create_user(user: UserCreate, db: Session = Depends(get_db)):
    try:
        result = db.execute(
            text("""
                INSERT INTO users (user_id, full_name, email)
                VALUES (:user_id, :full_name, :email)
                RETURNING user_id, full_name, email, created_at
            """),
            user.model_dump(),
        )

        db.commit()

        return dict(result.mappings().one())

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Пользователь с таким ID уже существует",
        )

# Изменение пользователя
@router.put("/{user_id}")
def update_user(
    user_id: int,
    user: UserCreate,
    db: Session = Depends(get_db),
):
    if user.user_id != user_id:
        raise HTTPException(
            status_code=400,
            detail="ID в адресе и теле запроса должны совпадать",
        )

    result = db.execute(
        text("""
            UPDATE users
            SET full_name = :full_name,
                email = :email
            WHERE user_id = :user_id
            RETURNING user_id, full_name, email, created_at
        """),
        user.model_dump(),
    )

    updated_user = result.mappings().first()

    if updated_user is None:
        db.rollback()

        raise HTTPException(
            status_code=404,
            detail="Пользователь не найден",
        )

    db.commit()

    return dict(updated_user)

# Удаление пользователя
@router.delete("/{user_id}")
def delete_user(user_id: int, db: Session = Depends(get_db)):
    result = db.execute(
        text("""
            DELETE FROM users
            WHERE user_id = :user_id
            RETURNING user_id
        """),
        {"user_id": user_id},
    )

    deleted_user = result.mappings().first()

    if deleted_user is None:
        db.rollback()

        raise HTTPException(
            status_code=404,
            detail="Пользователь не найден",
        )

    db.commit()

    return {
        "message": "Пользователь успешно удалён",
        "user_id": user_id,
    }