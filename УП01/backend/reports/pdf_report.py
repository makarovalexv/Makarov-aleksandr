from fpdf import FPDF
import os
import tempfile
from datetime import datetime


class ActPDF(FPDF):
    """Класс PDF-документа с поддержкой кириллицы."""

    def __init__(self):
        super().__init__()
        # Регистрация шрифта с поддержкой кириллицы (встроенный в fpdf2)
        self.add_font("DejaVu", "", "DejaVuSans.ttf", uni=True)
        self.add_font("DejaVu", "B", "DejaVuSans-Bold.ttf", uni=True)
        self.add_font("DejaVu", "I", "DejaVuSans-Oblique.ttf", uni=True)

    def header(self):
        """Шапка документа на каждой странице."""
        self.set_font("DejaVu", "B", 14)
        self.cell(0, 10, "АКТ ПРИЁМА-ПЕРЕДАЧИ ИНВЕНТАРЯ", new_x="LMARGIN", new_y="NEXT", align="C")
        self.ln(3)

    def footer(self):
        """Подвал с номером страницы."""
        self.set_y(-15)
        self.set_font("DejaVu", "I", 8)
        self.set_text_color(128, 128, 128)
        self.cell(0, 10, f"Страница {self.page_no()}/{{nb}}", align="C")


def generate_acceptance_act_pdf(contract_data: dict) -> str:
    """
    Генерация акта приёма-передачи в формате PDF.
    Возвращает путь к сгенерированному файлу.
    """
    pdf = ActPDF()
    pdf.alias_nb_pages()
    pdf.add_page()

    # Реквизиты договора
    pdf.set_font("DejaVu", "", 11)
    pdf.cell(0, 8, f"К договору проката № {contract_data['contract_number']}", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 8, f"от {contract_data['date']}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(5)

    # Основной текст
    pdf.set_font("DejaVu", "", 11)
    pdf.multi_cell(0, 6, (
        "Мы, нижеподписавшиеся, представитель Арендодателя ООО «Спорт Прокат» "
        "с одной стороны, и Арендатор "
        f"{contract_data['client']['full_name']}, "
        f"паспорт: {contract_data['client']['passport_data']}, "
        "с другой стороны, составили настоящий акт о нижеследующем:"
    ))
    pdf.ln(4)

    # Таблица инвентаря
    pdf.set_font("DejaVu", "B", 11)
    pdf.cell(0, 8, "1. ПЕРЕДАВАЕМЫЙ ИНВЕНТАРЬ", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    pdf.set_font("DejaVu", "", 10)
    pdf.set_fill_color(240, 240, 240)

    col_widths = [80, 110]
    pdf.cell(col_widths[0], 8, "Наименование", border=1, fill=True)
    pdf.cell(col_widths[1], 8, "Инвентарный номер", border=1, fill=True, new_x="LMARGIN", new_y="NEXT")

    pdf.cell(col_widths[0], 8, contract_data["inventory"]["name"], border=1)
    pdf.cell(col_widths[1], 8, contract_data["inventory"]["inventory_number"], border=1, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(5)

    # Состояние инвентаря
    pdf.set_font("DejaVu", "B", 11)
    pdf.cell(0, 8, "2. СОСТОЯНИЕ ИНВЕНТАРЯ", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    pdf.set_font("DejaVu", "", 10)
    condition = contract_data.get("condition_notes", "Инвентарь передан в исправном состоянии, "
                                                    "видимых повреждений не обнаружено.")
    pdf.multi_cell(0, 6, f"Состояние при передаче: {condition}")
    pdf.ln(4)

    # Финансовые условия
    pdf.set_font("DejaVu", "B", 11)
    pdf.cell(0, 8, "3. ФИНАНСОВЫЕ УСЛОВИЯ", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    pdf.set_font("DejaVu", "", 10)
    pdf.cell(0, 6, f"Сумма залога: {float(contract_data['deposit_amount']):.2f} руб.", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 6, f"Итого к оплате: {float(contract_data['total_amount']):.2f} руб.", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(5)

    # Подписи
    pdf.ln(10)
    pdf.set_font("DejaVu", "", 10)
    pdf.cell(0, 6, "Акт составлен в двух экземплярах, по одному для каждой из сторон.", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(8)

    pdf.cell(90, 6, "От Арендодателя: _________________", new_x="RIGHT")
    pdf.cell(90, 6, "От Арендатора: _________________", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)
    pdf.cell(90, 6, "(подпись, расшифровка)", new_x="RIGHT")
    pdf.cell(90, 6, "(подпись, расшифровка)", new_x="LMARGIN", new_y="NEXT")

    # Сохранение во временный файл
    tmp = tempfile.NamedTemporaryFile(
        delete=False,
        suffix=".pdf",
        prefix=f"act_{contract_data['contract_number']}_"
    )
    tmp.close()
    pdf.output(tmp.name)
    return tmp.name