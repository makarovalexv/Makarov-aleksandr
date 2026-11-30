from docxtpl import DocxTemplate
from datetime import datetime
import os
import tempfile


def generate_rental_contract_docx(contract_data: dict) -> str:
    template_path = os.path.join(
        os.path.dirname(__file__),
        "..", "..", "frontend", "templates",
        "contract_template.docx"
    )
    template_path = os.path.abspath(template_path)

    if not os.path.exists(template_path):
        raise FileNotFoundError(f"Шаблон договора не найден: {template_path}")

    tpl = DocxTemplate(template_path)
    context = {
        "contract_number": contract_data["contract_number"],
        "date": contract_data.get("date", datetime.now().strftime("%d.%m.%Y")),
        "client_full_name": contract_data["client"]["full_name"],
        "client_passport": contract_data["client"]["passport_data"],
        "inventory_name": contract_data["inventory"]["name"],
        "inventory_number": contract_data["inventory"]["inventory_number"],
        "deposit": f"{float(contract_data['deposit_amount']):.2f}",
        "total_amount": f"{float(contract_data['total_amount']):.2f}",
        "planned_return": contract_data["planned_return_datetime"].strftime("%d.%m.%Y %H:%M"),
        "issue_date": contract_data["issue_datetime"].strftime("%d.%m.%Y %H:%M"),
    }

    tpl.render(context)

    tmp = tempfile.NamedTemporaryFile(
        delete=False,
        suffix=".docx",
        prefix=f"contract_{contract_data['contract_number']}_"
    )
    tmp.close()
    tpl.save(tmp.name)
    return tmp.name