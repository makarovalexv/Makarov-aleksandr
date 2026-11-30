from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from datetime import datetime
import tempfile


def generate_journal_xlsx(contracts_list: list) -> str:
    wb = Workbook()
    ws = wb.active
    ws.title = "Журнал проката"

    ws.merge_cells('A1:G1')
    title_cell = ws['A1']
    title_cell.value = "ЖУРНАЛ ВЫДАЧИ И ВОЗВРАТА ИНВЕНТАРЯ"
    title_cell.font = Font(name='Arial', bold=True, size=14, color="FFFFFF")
    title_cell.fill = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
    title_cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 30

    ws.merge_cells('A2:G2')
    subtitle_cell = ws['A2']
    subtitle_cell.value = f"Дата формирования: {datetime.now().strftime('%d.%m.%Y %H:%M')}"
    subtitle_cell.font = Font(name='Arial', italic=True, size=10, color="666666")
    subtitle_cell.alignment = Alignment(horizontal="right")

    headers = ["№ п/п", "№ Договора", "Клиент (ФИО)", "Инвентарь", "Дата выдачи", "Дата возврата", "Сумма, руб.", "Статус"]
    header_row = 4
    header_font = Font(name='Arial', bold=True, color="FFFFFF", size=11)
    header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    header_alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    thin_border = Border(
        left=Side(style='thin'), right=Side(style='thin'),
        top=Side(style='thin'), bottom=Side(style='thin')
    )

    for col_idx, header in enumerate(headers, start=1):
        cell = ws.cell(row=header_row, column=col_idx, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment
        cell.border = thin_border
    ws.row_dimensions[header_row].height = 25

    status_labels = {
        "ACTIVE": "Активен", "EXTENDED": "Продлён", "RETURNED": "Возвращён",
        "CLOSED": "Закрыт", "OVERDUE": "Просрочен", "CANCELLED": "Отменён", "DRAFT": "Черновик",
    }

    data_start_row = header_row + 1
    for row_idx, c in enumerate(contracts_list, start=data_start_row):
        return_date = c["actual_return_datetime"].strftime("%d.%m.%Y %H:%M") if c.get("actual_return_datetime") else "В аренде"
        row_data = [
            row_idx - data_start_row + 1, c["contract_number"],
            c.get("client_name", "—"), c.get("inventory_name", "—"),
            c["issue_datetime"].strftime("%d.%m.%Y %H:%M"), return_date,
            float(c["total_amount"]), status_labels.get(c["status"], c["status"]),
        ]

        for col_idx, value in enumerate(row_data, start=1):
            cell = ws.cell(row=row_idx, column=col_idx, value=value)
            cell.font = Font(name='Arial', size=10)
            cell.border = thin_border
            cell.alignment = Alignment(vertical="center", wrap_text=True)
            if col_idx in (1, 2, 5, 6, 8):
                cell.alignment = Alignment(horizontal="center", vertical="center")
            elif col_idx == 7:
                cell.alignment = Alignment(horizontal="right", vertical="center")
                cell.number_format = '#,##0.00 "руб."'
            if c["status"] == "OVERDUE":
                cell.fill = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")
                cell.font = Font(name='Arial', size=10, color="9C0006", bold=True)

    column_widths = [6, 15, 30, 30, 18, 18, 14, 12]
    for col_idx, width in enumerate(column_widths, start=1):
        ws.column_dimensions[get_column_letter(col_idx)].width = width

    total_row = data_start_row + len(contracts_list)
    ws.merge_cells(f'A{total_row}:F{total_row}')
    total_cell = ws.cell(row=total_row, column=1, value="ИТОГО:")
    total_cell.font = Font(name='Arial', bold=True, size=11)
    total_cell.alignment = Alignment(horizontal="right")

    total_sum = sum(float(c["total_amount"]) for c in contracts_list)
    sum_cell = ws.cell(row=total_row, column=7, value=total_sum)
    sum_cell.font = Font(name='Arial', bold=True, size=11)
    sum_cell.number_format = '#,##0.00 "руб."'
    sum_cell.alignment = Alignment(horizontal="right")

    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx", prefix="journal_")
    tmp.close()
    wb.save(tmp.name)
    return tmp.name