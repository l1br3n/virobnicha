from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from config import COMPANY_NAME

_THIN = Side(style="thin", color="BFBFBF")
_BORDER = Border(left=_THIN, right=_THIN, top=_THIN, bottom=_THIN)
_HEADER_FILL = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
_HEADER_FONT = Font(bold=True, color="FFFFFF")
_BOLD_FONT = Font(bold=True)


def _setup_sheet(ws, title_lines, headers, start_row=4):
    """Записує шапку документа, заголовки таблиці та повертає індекс першого рядка даних."""
    for idx, text in enumerate(title_lines, start=1):
        ws.cell(row=idx, column=1, value=text).font = Font(bold=True, size=12 if idx == 1 else 10)
        ws.merge_cells(start_row=idx, start_column=1, end_row=idx, end_column=len(headers))
        ws.cell(row=idx, column=1).alignment = Alignment(horizontal="center")

    header_row = start_row
    for col_idx, title in enumerate(headers, start=1):
        cell = ws.cell(row=header_row, column=col_idx, value=title)
        cell.font = _HEADER_FONT
        cell.fill = _HEADER_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = _BORDER
    return header_row + 1


def _write_row(ws, row_idx, values, bold=False):
    """Записує рядок таблиці з рамками."""
    for col_idx, val in enumerate(values, start=1):
        cell = ws.cell(row=row_idx, column=col_idx, value=val)
        cell.border = _BORDER
        if bold:
            cell.font = _BOLD_FONT


def _autofit_columns(ws):
    """Підганяє ширину колонок під вміст."""
    for idx, col in enumerate(ws.columns, start=1):
        col_letter = get_column_letter(idx)
        max_len = max((len(str(c.value or "")) for c in col if c.row >= 4), default=10)
        ws.column_dimensions[col_letter].width = min(max(max_len + 4, 12), 45)


def export_stock_balance_xlsx(filepath, report_data):
    """Звіт 1 (табл. 3.2): Відомість поточних складських залишків."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Складські залишки"

    headers = ["Артикул", "Найменування", "Категорія", "Од.", "Залишок", "Закуп. ціна", "Роздр. ціна", "Вартість (закуп.)", "Вартість (роздр.)"]
    row_idx = _setup_sheet(ws, [COMPANY_NAME, "ВІДОМІСТЬ ПОТОЧНИХ СКЛАДСЬКИХ ЗАЛИШКІВ"], headers, start_row=4)

    for item in report_data["items"]:
        _write_row(ws, row_idx, [
            item["sku"], item["name"], item["category_name"], item["unit"],
            item["stock_qty"], item["purchase_price"], item["retail_price"],
            item["purchase_value"], item["retail_value"],
        ])
        row_idx += 1

    _write_row(ws, row_idx, [
        "РАЗОМ ПО СКЛАДУ:", "", "", "", "", "", "",
        report_data["total_purchase_value"], report_data["total_retail_value"],
    ], bold=True)
    _autofit_columns(ws)
    wb.save(filepath)


def export_critical_stocks_xlsx(filepath, rows):
    """Звіт 2 (табл. 3.2): Критичні залишки та рекомендоване замовлення."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Критичні залишки"

    headers = ["Артикул", "Найменування", "Постачальник", "Доставка (дн.)", "Залишок", "Точка замовл. (Zc)", "До замовлення", "Орієнт. сума, грн"]
    row_idx = _setup_sheet(ws, [COMPANY_NAME, "ЗВІТ ПРО КРИТИЧНІ ЗАЛИШКИ ТА РЕКОМЕНДОВАНЕ ЗАМОВЛЕННЯ"], headers, start_row=4)

    total_sum = 0.0
    for r in rows:
        total_sum = round(total_sum + float(r["estimated_cost"]), 2)
        _write_row(ws, row_idx, [
            r["sku"], r["name"], r["supplier_name"], r["avg_delivery_days"],
            r["stock_qty"], r["reorder_point"], r["recommended_qty"], r["estimated_cost"],
        ])
        row_idx += 1

    _write_row(ws, row_idx, ["ОРІЄНТОВНА СУМА ЗАМОВЛЕННЯ:", "", "", "", "", "", "", total_sum], bold=True)
    _autofit_columns(ws)
    wb.save(filepath)


def export_abc_analysis_xlsx(filepath, abc_data, date_from, date_to):
    """Звіт 3 (табл. 3.2, рис. 3.1): Звіт за результатами ABC-аналізу асортименту."""
    wb = Workbook()
    ws = wb.active
    ws.title = "ABC-аналіз"

    headers = ["№ з/п", "Артикул", "Найменування товару", "Виторг, грн", "Частка, % (Wi)", "Накопич. частка, %", "Група ABC"]
    titles = [COMPANY_NAME, "ЗВІТ ЗА РЕЗУЛЬТАТАМИ ABC-АНАЛІЗУ АСОРТИМЕНТУ", f"Період аналізу: з {date_from} по {date_to}"]
    row_idx = _setup_sheet(ws, titles, headers, start_row=5)

    for item in abc_data["items"]:
        _write_row(ws, row_idx, [
            item["pos"], item["sku"], item["name"],
            item["revenue"], item["share"], item["cumulative_share"], item["abc_group"],
        ])
        row_idx += 1

    labels = {
        "A": "Підсумок за групою A (пріоритетні товари):",
        "B": "Підсумок за групою B (середня важливість):",
        "C": "Підсумок за групою C (другорядний асортим.):",
    }
    for grp in ("A", "B", "C"):
        g = abc_data["groups"][grp]
        _write_row(ws, row_idx, ["", "", labels[grp], g["revenue"], g["share"], "-", grp], bold=True)
        row_idx += 1

    _write_row(ws, row_idx, ["", "", "РАЗОМ ЗА ПЕРІОД:", abc_data["total_revenue"], 100.00, "-", "-"], bold=True)
    _autofit_columns(ws)
    wb.save(filepath)


def export_sales_profit_xlsx(filepath, report_data, date_from, date_to):
    """Звіт 4 (табл. 3.2): Динаміка продажів та валовий прибуток."""
    wb = Workbook()
    ws1 = wb.active
    ws1.title = "Прибуток за категоріями"

    headers1 = ["Категорія", "Чеків", "Кількість", "Виторг, грн", "Собівартість, грн", "Валовий прибуток, грн"]
    r1 = _setup_sheet(ws1, [COMPANY_NAME, f"ФІНАНСОВІ РЕЗУЛЬТАТИ ({date_from} — {date_to})"], headers1, start_row=4)
    for row in report_data["by_category"]:
        _write_row(ws1, r1, [
            row["category_name"], row["receipts_count"], float(row["total_qty"]),
            float(row["total_revenue"]), float(row["total_cost"]), float(row["gross_profit"]),
        ])
        r1 += 1
    _write_row(ws1, r1, [
        "РАЗОМ:", "", "", report_data["total_revenue"], report_data["total_cost"], report_data["total_profit"],
    ], bold=True)
    _autofit_columns(ws1)

    ws2 = wb.create_sheet("Динаміка продажів")
    headers2 = ["Період", "Кількість чеків", "Виторг, грн", "Валовий прибуток, грн"]
    r2 = _setup_sheet(ws2, [COMPANY_NAME, f"ДИНАМІКА ПРОДАЖІВ ({date_from} — {date_to})"], headers2, start_row=4)
    for row in report_data["dynamics"]:
        _write_row(ws2, r2, [
            row["period_label"], row["receipts_count"],
            float(row["total_revenue"]), float(row["gross_profit"]),
        ])
        r2 += 1
    _autofit_columns(ws2)

    wb.save(filepath)


def export_illiquid_xlsx(filepath, report_data):
    """Звіт 5 (табл. 3.2): Відомість неліквідних («мертвих») залишків."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Неліквідні залишки"

    headers = ["Артикул", "Найменування", "Категорія", "Од.", "Залишок", "Закуп. ціна", "Заморожено, грн", "Останній продаж", "Днів без руху"]
    row_idx = _setup_sheet(ws, [COMPANY_NAME, "ВІДОМІСТЬ НЕЛІКВІДНИХ («МЕРТВИХ») ЗАЛИШКІВ"], headers, start_row=4)

    for item in report_data["items"]:
        _write_row(ws, row_idx, [
            item["sku"], item["name"], item["category_name"], item["unit"],
            float(item["stock_qty"]), float(item["purchase_price"]),
            float(item["frozen_amount"]), str(item["last_sale_date"]), item["days_without_sale"],
        ])
        row_idx += 1

    _write_row(ws, row_idx, ["ЗАГАЛОМ ЗАМОРОЖЕНО КОШТІВ:", "", "", "", "", "", report_data["total_frozen"], "", ""], bold=True)
    _autofit_columns(ws)
    wb.save(filepath)
