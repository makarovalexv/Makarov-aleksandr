from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field
from typing import List, Optional, Any
from decimal import Decimal
from datetime import datetime, date
from db import get_cursor
import psycopg
from psycopg import errors as pg_errors

router = APIRouter(prefix="/api/contracts", tags=["Договоры"])


# ===== Модели для ВХОДЯЩИХ данных =====
class ContractCreate(BaseModel):
    client_id: int
    inventory_id: int
    issue_datetime: str
    planned_return_datetime: str
    notes: Optional[str] = None


class ContractReturn(BaseModel):
    actual_return_datetime: str
    damage_amount: float = Field(default=0, ge=0)
    notes: Optional[str] = None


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


# ===== GET: Список договоров =====
@router.get("/")
def get_contracts(status: Optional[str] = None, client_id: Optional[int] = None):
    try:
        query = """
            SELECT rc.*, 
                   c.full_name as client_name, 
                   c.phone as client_phone,
                   i.name as inventory_name, 
                   i.inventory_number,
                   i.hourly_rate as inventory_hourly_rate,
                   i.daily_rate as inventory_daily_rate
            FROM rental_contract rc
            JOIN client c ON c.id = rc.client_id
            JOIN inventory i ON i.id = rc.inventory_id
            WHERE 1=1
        """
        params = []
        if status:
            query += " AND rc.status = %s"
            params.append(status)
        if client_id:
            query += " AND rc.client_id = %s"
            params.append(client_id)
        query += " ORDER BY rc.issue_datetime DESC"

        with get_cursor() as cur:
            cur.execute(query, params)
            rows = cur.fetchall()
            return [serialize_row(r) for r in rows]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка загрузки договоров: {str(e)}")


# ===== GET: Один договор =====
@router.get("/{contract_id}")
def get_contract_by_id(contract_id: int):
    try:
        with get_cursor() as cur:
            cur.execute("""
                SELECT rc.*, 
                       c.full_name as client_name, 
                       c.phone as client_phone,
                       i.name as inventory_name, 
                       i.inventory_number,
                       i.hourly_rate as inventory_hourly_rate,
                       i.daily_rate as inventory_daily_rate
                FROM rental_contract rc
                JOIN client c ON c.id = rc.client_id
                JOIN inventory i ON i.id = rc.inventory_id
                WHERE rc.id = %s
            """, (contract_id,))
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Договор не найден")
            return serialize_row(row)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ===== POST: Создать договор =====
@router.post("/", status_code=status.HTTP_201_CREATED)
def create_contract(contract: ContractCreate):
    try:
        # Получаем данные клиента и инвентаря
        with get_cursor() as cur:
            cur.execute("SELECT * FROM client WHERE id = %s", (contract.client_id,))
            client = cur.fetchone()
            if not client:
                raise HTTPException(status_code=404, detail="Клиент не найден")

            cur.execute("SELECT * FROM inventory WHERE id = %s", (contract.inventory_id,))
            inventory = cur.fetchone()
            if not inventory:
                raise HTTPException(status_code=404, detail="Инвентарь не найден")
            if inventory["current_status"] != "AVAILABLE":
                raise HTTPException(status_code=400, detail="Инвентарь недоступен для аренды")

        # Парсим даты
        issue_dt = datetime.fromisoformat(contract.issue_datetime.replace("Z", "+00:00"))
        planned_dt = datetime.fromisoformat(contract.planned_return_datetime.replace("Z", "+00:00"))

        # Рассчитываем стоимость
        from rental_models import PricingService, Client, Inventory

        client_obj = Client(
            id=client["id"],
            full_name=client["full_name"],
            phone=client["phone"],
            passport_data=client["passport_data"],
            is_regular=client["is_regular"],
            discount_percent=client["discount_percent"]
        )
        inventory_obj = Inventory(
            id=inventory["id"],
            name=inventory["name"],
            category=inventory["category"],
            inventory_number=inventory["inventory_number"],
            deposit_amount=inventory["deposit_amount"],
            hourly_rate=inventory["hourly_rate"],
            daily_rate=inventory["daily_rate"]
        )

        pricing = PricingService()
        base_amount = pricing.calculate_base_cost(inventory_obj, issue_dt, planned_dt)
        discount_amount = pricing.calculate_discount(base_amount, client_obj)
        total_amount = base_amount - discount_amount

        # Создаём договор
        contract_number = f"RC-{int(issue_dt.timestamp())}"
        query = """
            INSERT INTO rental_contract (
                contract_number, client_id, inventory_id,
                issue_datetime, planned_return_datetime,
                deposit_amount, base_amount, discount_amount, total_amount,
                status, notes
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id;
        """
        with get_cursor(commit=True) as cur:
            cur.execute(
                query,
                (
                    contract_number,
                    contract.client_id,
                    contract.inventory_id,
                    issue_dt,
                    planned_dt,
                    inventory["deposit_amount"],
                    base_amount,
                    discount_amount,
                    total_amount,
                    "ACTIVE",
                    contract.notes,
                ),
            )
            new_id = cur.fetchone()["id"]
            # Обновляем статус инвентаря
            cur.execute(
                "UPDATE inventory SET current_status = 'RENTED' WHERE id = %s",
                (contract.inventory_id,),
            )
            return {"id": new_id, "contract_number": contract_number, "message": "Договор создан"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ===== PUT: Вернуть инвентарь =====
@router.put("/{contract_id}/return")
def return_contract(contract_id: int, return_data: ContractReturn):
    try:
        with get_cursor() as cur:
            cur.execute("""
                SELECT rc.*, i.hourly_rate, i.daily_rate, c.is_regular, c.discount_percent
                FROM rental_contract rc
                JOIN inventory i ON i.id = rc.inventory_id
                JOIN client c ON c.id = rc.client_id
                WHERE rc.id = %s
            """, (contract_id,))
            contract = cur.fetchone()
            if not contract:
                raise HTTPException(status_code=404, detail="Договор не найден")
            if contract["status"] not in ("ACTIVE", "EXTENDED", "OVERDUE"):
                raise HTTPException(status_code=400, detail="Договор не активен")

        # Рассчитываем штрафы
        from rental_models import PricingService, Inventory, Client

        actual_dt = datetime.fromisoformat(return_data.actual_return_datetime.replace("Z", "+00:00"))
        planned_dt = contract["planned_return_datetime"]
        issue_dt = contract["issue_datetime"]

        inventory_obj = Inventory(
            id=contract["inventory_id"],
            name="",
            category="",
            inventory_number="",
            deposit_amount=contract["deposit_amount"],
            hourly_rate=contract["hourly_rate"],
            daily_rate=contract["daily_rate"]
        )
        client_obj = Client(
            id=contract["client_id"],
            full_name="",
            phone="",
            passport_data="",
            is_regular=contract["is_regular"],
            discount_percent=contract["discount_percent"]
        )

        pricing = PricingService()
        base_amount = pricing.calculate_base_cost(inventory_obj, issue_dt, actual_dt)
        discount_amount = pricing.calculate_discount(base_amount, client_obj)
        fine_amount = pricing.calculate_fine(inventory_obj, planned_dt, actual_dt)
        total_amount = base_amount - discount_amount + fine_amount + return_data.damage_amount
        deposit_return = pricing.calculate_deposit_return(
            contract["deposit_amount"],
            fine_amount,
            return_data.damage_amount
        )

        # Обновляем договор
        query = """
            UPDATE rental_contract SET
                actual_return_datetime = %s,
                base_amount = %s,
                discount_amount = %s,
                fine_amount = %s,
                total_amount = %s,
                deposit_return_amount = %s,
                status = 'RETURNED',
                notes = %s
            WHERE id = %s;
        """
        with get_cursor(commit=True) as cur:
            cur.execute(
                query,
                (
                    actual_dt,
                    base_amount,
                    discount_amount,
                    fine_amount,
                    total_amount,
                    deposit_return,
                    return_data.notes or contract["notes"],
                    contract_id,
                ),
            )
            # Возвращаем инвентарь в доступный статус
            cur.execute(
                "UPDATE inventory SET current_status = 'AVAILABLE' WHERE id = %s",
                (contract["inventory_id"],),
            )
        return {"message": "Возврат оформлен", "total_amount": str(total_amount)}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ===== DELETE: Отменить договор =====
@router.delete("/{contract_id}")
def cancel_contract(contract_id: int):
    try:
        query = """
            UPDATE rental_contract SET status = 'CANCELLED'
            WHERE id = %s AND status IN ('DRAFT', 'ACTIVE');
        """
        with get_cursor(commit=True) as cur:
            cur.execute(query, (contract_id,))
            if cur.rowcount == 0:
                raise HTTPException(status_code=400, detail="Невозможно отменить договор")
        return {"message": "Договор отменён"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))