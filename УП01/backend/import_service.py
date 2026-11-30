import pandas as pd
import psycopg2
from db import get_connection
from decimal import Decimal, InvalidOperation
from fastapi import UploadFile, File
from import_service import import_inventory_from_excel, ImportError_



class ImportError_(Exception):
    pass


def import_inventory_from_excel(file_content: bytes) -> dict:
    """Импорт инвентаря из Excel-файла в БД.
    Возвращает словарь с количеством импортированных записей и списком ошибок."""
    try:
        df = pd.read_excel(file_content)
    except Exception as e:
        raise ImportError_(f"Ошибка чтения файла: {e}")

    required_cols = [
        "name", "category", "inventory_number",
        "deposit_amount", "hourly_rate", "daily_rate"
    ]
    missing = [c for c in required_cols if c not in df.columns]
    if missing:
        raise ImportError_(f"Отсутствуют обязательные столбцы: {', '.join(missing)}")

    success_count = 0
    errors = []

    query = """
        INSERT INTO inventory (name, category, inventory_number,
                               deposit_amount, hourly_rate, daily_rate)
        VALUES (%s, %s, %s, %s, %s, %s)
    """

    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                for index, row in df.iterrows():
                    row_num = index + 2  # +1 за заголовок, +1 за нумерацию с 1
                    try:
                        # Валидация обязательных полей
                        if pd.isna(row["inventory_number"]) or str(row["inventory_number"]).strip() == "":
                            raise ValueError("Пустой инвентарный номер")
                        if pd.isna(row["name"]) or str(row["name"]).strip() == "":
                            raise ValueError("Пустое наименование")

                        # Преобразование числовых полей
                        try:
                            deposit = Decimal(str(row["deposit_amount"]))
                            hourly = Decimal(str(row["hourly_rate"]))
                            daily = Decimal(str(row["daily_rate"]))
                        except (InvalidOperation, ValueError) as e:
                            raise ValueError(f"Некорректные числовые данные: {e}")

                        if deposit < 0 or hourly < 0 or daily < 0:
                            raise ValueError("Стоимость не может быть отрицательной")

                        cur.execute(
                            query,
                            (
                                str(row["name"]).strip(),
                                str(row["category"]).strip(),
                                str(row["inventory_number"]).strip(),
                                deposit,
                                hourly,
                                daily,
                            ),
                        )
                        success_count += 1
                    except psycopg2.IntegrityError:
                        conn.rollback()
                        errors.append(
                            f"Строка {row_num}: Инвентарный номер "
                            f"{row['inventory_number']} уже существует"
                        )
                        # Пересоздаём курсор после отката
                        break
                    except ValueError as ve:
                        errors.append(f"Строка {row_num}: {str(ve)}")
                    except Exception as e:
                        errors.append(f"Строка {row_num}: Неизвестная ошибка — {e}")
                else:
                    # Цикл завершился без break — коммитим
                    conn.commit()

    except Exception as e:
        raise ImportError_(f"Ошибка работы с БД: {e}")

    return {"imported": success_count, "errors": errors}

