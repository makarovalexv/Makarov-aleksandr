from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from db import get_cursor
from reports.docx_report import generate_rental_contract_docx
from reports.xlsx_report import generate_journal_xlsx
from reports.pdf_report import generate_acceptance_act_pdf
from datetime import datetime

router = APIRouter(prefix="/api/reports", tags=["Отчёты"])


@router.get("/contract/{contract_id}")
def get_contract_docx(contract_id: int):
    """Скачивание договора проката в формате .docx"""
    with get_cursor() as cur:
        cur.execute("""
            SELECT rc.*, c.full_name, c.passport_data,
                   i.name as inv_name, i.inventory_number
            FROM rental_contract rc
            JOIN client c ON c.id = rc.client_id
            JOIN inventory i ON i.id = rc.inventory_id
            WHERE rc.id = %s
        """, (contract_id,))
        data = cur.fetchone()
        if not data:
            raise HTTPException(status_code=404, detail="Договор не найден")

    contract_data = {
        "contract_number": data["contract_number"],
        "date": data["issue_datetime"].strftime("%d.%m.%Y"),
        "client": {
            "full_name": data["full_name"],
            "passport_data": data["passport_data"]
        },
        "inventory": {
            "name": data["inv_name"],
            "inventory_number": data["inventory_number"]
        },
        "deposit_amount": data["deposit_amount"],
        "total_amount": data["total_amount"],
        "planned_return_datetime": data["planned_return_datetime"],
        "issue_datetime": data["issue_datetime"],
    }

    try:
        file_path = generate_rental_contract_docx(contract_data)
        return FileResponse(
            file_path,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            filename=f"Договор_{data['contract_number']}.docx",
        )
    except FileNotFoundError as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/journal")
def get_journal_xlsx():
    """Скачивание журнала выдачи и возврата в формате .xlsx"""
    with get_cursor() as cur:
        cur.execute("""
            SELECT rc.*, c.full_name as client_name, i.name as inventory_name
            FROM rental_contract rc
            JOIN client c ON c.id = rc.client_id
            JOIN inventory i ON i.id = rc.inventory_id
            ORDER BY rc.issue_datetime DESC
        """)
        contracts = cur.fetchall()

    if not contracts:
        raise HTTPException(status_code=404, detail="Нет данных для формирования журнала")

    try:
        file_path = generate_journal_xlsx(contracts)
        return FileResponse(
            file_path,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            filename=f"Журнал_проката_{datetime.now().strftime('%Y%m%d')}.xlsx",
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/act/{contract_id}")
def get_act_pdf(contract_id: int):
    """Скачивание акта приёма-передачи в формате .pdf"""
    with get_cursor() as cur:
        cur.execute("""
            SELECT rc.*, c.full_name, c.passport_data,
                   i.name as inv_name, i.inventory_number, i.condition_notes
            FROM rental_contract rc
            JOIN client c ON c.id = rc.client_id
            JOIN inventory i ON i.id = rc.inventory_id
            WHERE rc.id = %s
        """, (contract_id,))
        data = cur.fetchone()
        if not data:
            raise HTTPException(status_code=404, detail="Договор не найден")

    contract_data = {
        "contract_number": data["contract_number"],
        "date": data["issue_datetime"].strftime("%d.%m.%Y"),
        "client": {
            "full_name": data["full_name"],
            "passport_data": data["passport_data"]
        },
        "inventory": {
            "name": data["inv_name"],
            "inventory_number": data["inventory_number"],
            "condition_notes": data.get("condition_notes", "")
        },
        "deposit_amount": data["deposit_amount"],
        "total_amount": data["total_amount"],
    }

    try:
        file_path = generate_acceptance_act_pdf(contract_data)
        return FileResponse(
            file_path,
            media_type="application/pdf",
            filename=f"Акт_{data['contract_number']}.pdf",
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))