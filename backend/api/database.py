from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

import os

# Находим корневую папку проекта
BASE_DIR = Path(__file__).resolve().parents[2]

# Загружаем настройки из .env
load_dotenv(BASE_DIR / ".env")

# Получаем адрес базы данных
DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL не найден в файле .env")

# Создаем подключение к PostgreSQL
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
)

# Фабрика сессий для работы с БД
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
)

# Проверяем соединение с базой
def check_database_connection():
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))

    return True