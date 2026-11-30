from fastapi import APIRouter, HTTPException, status, UploadFile, File
from pydantic import BaseModel, Field
from typing import List, Optional, Any
from decimal import Decimal
from datetime import datetime, date
from db import get_cursor
import psycopg
from psycopg import errors as pg_errors
from dotenv import load_dotenv
load_dotenv()

router = APIRouter(prefix="/api/clients", tags=["Клиенты"])


# ===== Модели для ВХОДЯЩИХ данных =====
class ClientCreate(BaseModel):
    full_name: str = Field(..., min_length=1)
    phone: str = Field(..., min_length=1)
    passport_data: str = Field(..., min_length=1)
    is_regular: bool = False
    discount_percent: float = Field(default=0, ge=0, le=100)


class ClientUpdate(BaseModel):
    full_name: str
    phone: str
    passport_data: str
    is_regular: bool
    discount_percent: float


# ===== Вспомогательная функция сериализации =====
def serialize_row(row: dict) -> dict:
    """Преобразует строку из БД в JSON-совместимый формат."""
    result = {}
    for key, value in row.items():
        if isinstance(value, Decimal):
            result[key] = float(value)
        elif isinstance(value, (datetime, date)):
            result[key] = value.isoformat()
        elif isinstance(value, bytes):
            result[key] = value.decode('utf-8', errors='replace')
        else:
            result[key] = value
    return result


# ===== GET: Список всех клиентов =====
@router.get("/")
def get_clients(search: Optional[str] = None):
    try:
        if search:
            query = """
                SELECT * FROM client 
                WHERE full_name ILIKE %s OR phone ILIKE %s OR passport_data ILIKE %s
                ORDER BY full_name
            """
            params = [f"%{search}%", f"%{search}%", f"%{search}%"]
        else:
            query = "SELECT * FROM client ORDER BY full_name"
            params = []

        with get_cursor() as cur:
            cur.execute(query, params)
            rows = cur.fetchall()
            return [serialize_row(r) for r in rows]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка загрузки клиентов: {str(e)}")


# ===== GET: Один клиент по ID =====
@router.get("/{client_id}")
def get_client_by_id(client_id: int):
    try:
        with get_cursor() as cur:
            cur.execute("SELECT * FROM client WHERE id = %s", (client_id,))
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Клиент не найден")
            return serialize_row(row)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ===== POST: Создать клиента =====
@router.post("/", status_code=status.HTTP_201_CREATED)
def create_client(client: ClientCreate):
    try:
        query = """
            INSERT INTO client (full_name, phone, passport_data, is_regular, discount_percent)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING id;
        """
        with get_cursor(commit=True) as cur:
            cur.execute(
                query,
                (
                    client.full_name,
                    client.phone,
                    client.passport_data,
                    client.is_regular,
                    client.discount_percent,
                ),
            )
            new_id = cur.fetchone()["id"]
            return {"id": new_id, "message": "Клиент успешно добавлен"}
    except pg_errors.UniqueViolation:
        raise HTTPException(status_code=400, detail="Клиент с таким телефоном уже существует")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ===== PUT: Обновить клиента =====
@router.put("/{client_id}")
def update_client(client_id: int, client: ClientUpdate):
    try:
        query = """
            UPDATE client 
            SET full_name=%s, phone=%s, passport_data=%s,
                is_regular=%s, discount_percent=%s 
            WHERE id=%s;
        """
        with get_cursor(commit=True) as cur:
            cur.execute(
                query,
                (
                    client.full_name,
                    client.phone,
                    client.passport_data,
                    client.is_regular,
                    client.discount_percent,
                    client_id,
                ),
            )
            if cur.rowcount == 0:
                raise HTTPException(status_code=404, detail="Клиент не найден")
        return {"message": "Данные клиента обновлены"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ===== DELETE: Удалить клиента =====
@router.delete("/{client_id}")
def delete_client(client_id: int):
    try:
        # Проверяем активные договоры
        with get_cursor() as cur:
            cur.execute("""
                SELECT COUNT(*) as cnt FROM rental_contract 
                WHERE client_id = %s AND status IN ('ACTIVE', 'EXTENDED')
            """, (client_id,))
            result = cur.fetchone()
            if result and result["cnt"] > 0:
                raise HTTPException(
                    status_code=400,
                    detail="Нельзя удалить клиента с активными договорами"
                )

        with get_cursor(commit=True) as cur:
            cur.execute("DELETE FROM client WHERE id = %s", (client_id,))
            if cur.rowcount == 0:
                raise HTTPException(status_code=404, detail="Клиент не найден")
        return {"message": "Клиент удалён"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))