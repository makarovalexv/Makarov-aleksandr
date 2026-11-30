from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Optional
import math


# =====================================================
# Исключения
# =====================================================
class ValidationError(ValueError):
    """Ошибка проверки данных."""
    pass


class BusinessLogicError(Exception):
    """Ошибка бизнес-логики."""
    pass


class ServiceConnectionError(Exception):
    """Ошибка соединения с сервером."""
    pass


class FileImportError(Exception):
    """Ошибка импорта файла."""
    pass


# =====================================================
# Перечисления
# =====================================================
class InventoryStatus(str, Enum):
    AVAILABLE = "AVAILABLE"
    RENTED = "RENTED"
    MAINTENANCE = "MAINTENANCE"
    BROKEN = "BROKEN"
    RETIRED = "RETIRED"


class ContractStatus(str, Enum):
    DRAFT = "DRAFT"
    ACTIVE = "ACTIVE"
    EXTENDED = "EXTENDED"
    RETURNED = "RETURNED"
    CLOSED = "CLOSED"
    OVERDUE = "OVERDUE"
    CANCELLED = "CANCELLED"


# =====================================================
# Классы-сущности
# =====================================================
@dataclass
class Client:
    """Модель таблицы client"""
    id: Optional[int]
    full_name: str
    phone: str
    passport_data: str
    is_regular: bool = False
    discount_percent: Decimal = Decimal("0")
    created_at: Optional[datetime] = None

    def validate(self) -> None:
        if not self.full_name.strip():
            raise ValidationError("ФИО клиента обязательно для заполнения.")
        if len(self.phone) < 10:
            raise ValidationError("Некорректный формат телефона.")
        if not self.passport_data.strip():
            raise ValidationError("Паспортные данные обязательны.")
        if not (Decimal("0") <= self.discount_percent <= Decimal("100")):
            raise ValidationError("Скидка должна быть от 0 до 100%.")


@dataclass
class Inventory:
    """Модель таблицы inventory"""
    id: Optional[int]
    name: str
    category: str
    inventory_number: str
    deposit_amount: Decimal
    hourly_rate: Decimal
    daily_rate: Decimal
    current_status: InventoryStatus = InventoryStatus.AVAILABLE
    condition_notes: Optional[str] = None
    is_active: bool = True
    created_at: Optional[datetime] = None

    def validate(self) -> None:
        if not self.name.strip() or not self.inventory_number.strip():
            raise ValidationError("Наименование и инвентарный номер обязательны.")
        if self.deposit_amount < 0 or self.hourly_rate < 0 or self.daily_rate < 0:
            raise ValidationError("Стоимость залога и тарифы не могут быть отрицательными.")

    def is_available_for_rent(self) -> bool:
        return self.is_active and self.current_status == InventoryStatus.AVAILABLE


@dataclass
class RentalContract:
    """Модель таблицы rental_contract"""
    id: Optional[int]
    contract_number: str
    client_id: int
    inventory_id: int
    issue_datetime: datetime
    planned_return_datetime: datetime
    actual_return_datetime: Optional[datetime] = None
    deposit_amount: Decimal = Decimal("0")
    base_amount: Decimal = Decimal("0")
    discount_amount: Decimal = Decimal("0")
    fine_amount: Decimal = Decimal("0")
    total_amount: Decimal = Decimal("0")
    deposit_return_amount: Optional[Decimal] = None
    status: ContractStatus = ContractStatus.DRAFT
    notes: Optional[str] = None
    created_at: Optional[datetime] = None
    client: Optional[Client] = field(default=None, repr=False)
    inventory: Optional[Inventory] = field(default=None, repr=False)

    def validate(self) -> None:
        if self.planned_return_datetime <= self.issue_datetime:
            raise ValidationError("Плановая дата возврата должна быть позже даты выдачи.")
        if self.actual_return_datetime and self.actual_return_datetime < self.issue_datetime:
            raise ValidationError("Фактическая дата возврата не может быть раньше даты выдачи.")


# =====================================================
# Сервис расчётов
# =====================================================
class PricingService:
    """Сервис расчёта стоимости, штрафов и залога"""
    PENALTY_MULTIPLIER = Decimal("1.5")

    @staticmethod
    def calculate_base_cost(inventory: Inventory, start: datetime, end: datetime) -> Decimal:
        duration_seconds = (end - start).total_seconds()
        if duration_seconds <= 86400:
            hours = max(1, math.ceil(duration_seconds / 3600))
            return Decimal(hours) * inventory.hourly_rate
        days = max(1, math.ceil(duration_seconds / 86400))
        return Decimal(days) * inventory.daily_rate

    @staticmethod
    def calculate_discount(base_amount: Decimal, client: Client) -> Decimal:
        if client.is_regular and client.discount_percent > 0:
            return (base_amount * client.discount_percent / Decimal("100")).quantize(Decimal("0.01"))
        return Decimal("0")

    @classmethod
    def calculate_fine(
        cls,
        inventory: Inventory,
        planned_return_datetime: datetime,
        actual_return_datetime: datetime
    ) -> Decimal:
        if actual_return_datetime <= planned_return_datetime:
            return Decimal("0")
        overdue_seconds = (actual_return_datetime - planned_return_datetime).total_seconds()
        if overdue_seconds <= 86400:
            units = max(1, math.ceil(overdue_seconds / 3600))
            rate = inventory.hourly_rate
        else:
            units = max(1, math.ceil(overdue_seconds / 86400))
            rate = inventory.daily_rate
        return (Decimal(units) * rate * cls.PENALTY_MULTIPLIER).quantize(Decimal("0.01"))

    @staticmethod
    def calculate_deposit_return(
        deposit_amount: Decimal,
        fine_amount: Decimal,
        damage_amount: Decimal = Decimal("0")
    ) -> Decimal:
        deductions = fine_amount + damage_amount
        return max(Decimal("0"), deposit_amount - deductions)


# =====================================================
# Сервис аренды
# =====================================================
class RentalService:
    """Главный сервис управления процессами проката"""
    def __init__(self):
        self.pricing = PricingService()

    def create_contract(
        self,
        client: Client,
        inventory: Inventory,
        issue_datetime: datetime,
        planned_return_datetime: datetime
    ) -> RentalContract:
        client.validate()
        inventory.validate()
        if not inventory.is_available_for_rent():
            raise BusinessLogicError(
                f"Инвентарь {inventory.inventory_number} недоступен для выдачи. "
                f"Текущий статус: {inventory.current_status.value}"
            )
        contract = RentalContract(
            id=None,
            contract_number=f"RC-{int(issue_datetime.timestamp())}",
            client_id=client.id,
            inventory_id=inventory.id,
            issue_datetime=issue_datetime,
            planned_return_datetime=planned_return_datetime,
            deposit_amount=inventory.deposit_amount,
            status=ContractStatus.ACTIVE,
            client=client,
            inventory=inventory
        )
        contract.base_amount = self.pricing.calculate_base_cost(
            inventory,
            issue_datetime,
            planned_return_datetime
        )
        contract.discount_amount = self.pricing.calculate_discount(
            contract.base_amount,
            client
        )
        contract.total_amount = contract.base_amount - contract.discount_amount
        return contract

    def return_inventory(
        self,
        contract: RentalContract,
        actual_return_datetime: datetime,
        damage_amount: Decimal = Decimal("0")
    ) -> RentalContract:
        if contract.status not in (
            ContractStatus.ACTIVE,
            ContractStatus.EXTENDED,
            ContractStatus.OVERDUE
        ):
            raise BusinessLogicError("Невозможно вернуть инвентарь по неактивному договору.")
        contract.actual_return_datetime = actual_return_datetime
        contract.status = ContractStatus.RETURNED
        if contract.inventory:
            contract.inventory.current_status = InventoryStatus.AVAILABLE
        contract.base_amount = self.pricing.calculate_base_cost(
            contract.inventory,
            contract.issue_datetime,
            actual_return_datetime
        )
        contract.discount_amount = self.pricing.calculate_discount(
            contract.base_amount,
            contract.client
        )
        contract.fine_amount = self.pricing.calculate_fine(
            contract.inventory,
            contract.planned_return_datetime,
            actual_return_datetime
        )
        contract.total_amount = (
            contract.base_amount
            - contract.discount_amount
            + contract.fine_amount
            + damage_amount
        )
        contract.deposit_return_amount = self.pricing.calculate_deposit_return(
            contract.deposit_amount,
            contract.fine_amount,
            damage_amount
        )
        return contract

    def register_breakdown(self, inventory: Inventory, description: str) -> None:
        inventory.current_status = InventoryStatus.BROKEN
        inventory.condition_notes = f"{datetime.now().strftime('%Y-%m-%d')}: {description}"

    def send_to_maintenance(self, inventory: Inventory) -> None:
        inventory.current_status = InventoryStatus.MAINTENANCE