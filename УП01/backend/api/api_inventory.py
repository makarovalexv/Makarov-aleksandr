from fastapi import APIRouter, HTTPException, status, Query, UploadFile, File
from pydantic import BaseModel, Field
from typing import List, Optional, Any
from decimal import Decimal
from datetime import datetime, date
from db import get_cursor
import psycopg
from psycopg import errors as pg_errors

router = APIRouter(prefix="/api/inventory", tags=["Инвентарь"])


class InventoryCreate(BaseModel):
    name: str = Field(..., min_length=1)
    category: str = Field(..., min_length=1)
    inventory_number: str = Field(..., min_length=1)
    deposit_amount: float = Field(..., ge=0)
    hourly_rate: float = Field(..., ge=0)
    daily_rate: float = Field(..., ge=0)


class InventoryUpdate(BaseModel):
    name: str
    category: str
    inventory_number: str
    deposit_amount: float
    hourly_rate: float
    daily_rate: float
    current_status: str = "AVAILABLE"
    condition_notes: Optional[str] = None


def serialize_row(row: dict) -> dict:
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


@router.get("/")
def get_inventory(status: Optional[str] = None, category: Optional[str] = None, search: Optional[str] = None):
    try:
        query = "SELECT * FROM inventory WHERE is_active = TRUE"
        params = []
        if status:
            query += " AND current_status = %s"
            params.append(status)
        if category:
            query += " AND category = %s"
            params.append(category)
        if search:
            query += " AND name ILIKE %s"
            params.append(f"%{search}%")
        query += " ORDER BY name"

        with get_cursor() as cur:
            cur.execute(query, params)
            rows = cur.fetchall()
            return [serialize_row(r) for r in rows]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{inventory_id}")
def get_inventory_by_id(inventory_id: int):
    try:
        with get_cursor() as cur:
            cur.execute("SELECT * FROM inventory WHERE id = %s", (inventory_id,))
            item = cur.fetchone()
            if not item:
                raise HTTPException(status_code=404, detail="Инвентарь не найден")
            return serialize_row(item)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_inventory(item: InventoryCreate):
    try:
        query = """
            INSERT INTO inventory (name, category, inventory_number,
                                   deposit_amount, hourly_rate, daily_rate)
            VALUES (%s, %s, %s, %s, %s, %s) RETURNING id;
        """
        with get_cursor(commit=True) as cur:
            cur.execute(
                query,
                (item.name, item.category, item.inventory_number,
                 item.deposit_amount, item.hourly_rate, item.daily_rate),
            )
            new_id = cur.fetchone()["id"]
            return {"id": new_id, "message": "Инвентарь успешно добавлен"}
    except pg_errors.UniqueViolation:
        raise HTTPException(status_code=400, detail="Инвентарный номер должен быть уникальным")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/{inventory_id}")
def update_inventory(inventory_id: int, item: InventoryUpdate):
    try:
        query = """
            UPDATE inventory SET name=%s, category=%s, inventory_number=%s,
            deposit_amount=%s, hourly_rate=%s, daily_rate=%s,
            current_status=%s, condition_notes=%s WHERE id=%s;
        """
        with get_cursor(commit=True) as cur:
            cur.execute(
                query,
                (item.name, item.category, item.inventory_number,
                 item.deposit_amount, item.hourly_rate, item.daily_rate,
                 item.current_status, item.condition_notes, inventory_id),
            )
            if cur.rowcount == 0:
                raise HTTPException(status_code=404, detail="Инвентарь не найден")
        return {"message": "Данные обновлены"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{inventory_id}")
def delete_inventory(inventory_id: int):
    try:
        query = "UPDATE inventory SET is_active = FALSE, current_status = 'RETIRED' WHERE id = %s;"
        with get_cursor(commit=True) as cur:
            cur.execute(query, (inventory_id,))
            if cur.rowcount == 0:
                raise HTTPException(status_code=404, detail="Инвентарь не найден")
        return {"message": "Инвентарь списан"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    from fastapi import UploadFile, File, HTTPException
import pandas as pd
import io
import tempfile
import os


@router.post("/import")
async def import_inventory_from_excel(file: UploadFile = File(...)):
    """Импорт инвентаря из Excel-файла"""
    # Проверяем расширение
    if not file.filename or not file.filename.lower().endswith(('.xlsx', '.xls')):
        raise HTTPException(status_code=400, detail="Поддерживаются только файлы .xlsx и .xls")
    
    # Читаем содержимое файла
    content = await file.read()
    
    try:
        df = pd.read_excel(io.BytesIO(content))
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Ошибка чтения файла: {str(e)}")
    
    # Проверяем обязательные столбцы
    required_cols = ['name', 'category', 'inventory_number', 'deposit_amount', 'hourly_rate', 'daily_rate']
    missing_cols = [col for col in required_cols if col not in df.columns]
    if missing_cols:
        raise HTTPException(
            status_code=400, 
            detail=f"Отсутствуют обязательные столбцы: {', '.join(missing_cols)}"
        )
    
    success_count = 0
    errors = []
    
    # Вставляем данные
    for index, row in df.iterrows():
        row_num = index + 2  # +2 потому что первая строка — заголовок, нумерация с 1
        
        try:
            # Валидация
            name = str(row.get('name', '')).strip()
            category = str(row.get('category', '')).strip()
            inv_number = str(row.get('inventory_number', '')).strip()
            
            if not name:
                raise ValueError("Пустое наименование")
            if not inv_number:
                raise ValueError("Пустой инвентарный номер")
            
            # Преобразуем числовые значения
            try:
                deposit = float(row.get('deposit_amount', 0))
                hourly = float(row.get('hourly_rate', 0))
                daily = float(row.get('daily_rate', 0))
            except (ValueError, TypeError):
                raise ValueError("Некорректные числовые значения")
            
            if deposit < 0 or hourly < 0 or daily < 0:
                raise ValueError("Отрицательные значения не допускаются")
            
            # Вставка в БД
            query = """
                INSERT INTO inventory (name, category, inventory_number, deposit_amount, hourly_rate, daily_rate)
                VALUES (%s, %s, %s, %s, %s, %s)
            """
            with get_cursor(commit=True) as cur:
                cur.execute(query, (name, category, inv_number, deposit, hourly, daily))
            
            success_count += 1
            
        except pg_errors.UniqueViolation:
            errors.append(f"Строка {row_num}: Инвентарный номер '{inv_number}' уже существует")
        except ValueError as ve:
            errors.append(f"Строка {row_num}: {str(ve)}")
        except Exception as e:
            errors.append(f"Строка {row_num}: {str(e)}")
    
    return {
        "imported": success_count,
        "total": len(df),
        "errors": errors
    }