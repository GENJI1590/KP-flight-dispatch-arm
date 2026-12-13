"""Экспорт отчётов в Excel и CSV."""
import csv
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter


def export_to_excel(path, title, headers, rows, period=""):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Отчёт"

    last_column = get_column_letter(max(len(headers), 1))
    sheet.merge_cells(f"A1:{last_column}1")
    cell = sheet["A1"]
    cell.value = title
    cell.font = Font(name="Times New Roman", size=14, bold=True)
    cell.alignment = Alignment(horizontal="center", vertical="center")
    sheet.row_dimensions[1].height = 26

    if period:
        sheet.merge_cells(f"A2:{last_column}2")
        period_cell = sheet["A2"]
        period_cell.value = period
        period_cell.font = Font(name="Times New Roman", size=11, italic=True)
        period_cell.alignment = Alignment(horizontal="center")
        header_row = 4
    else:
        header_row = 3

    header_fill = PatternFill("solid", fgColor="2F6FED")
    thin = Side(style="thin", color="B8C4D6")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    for column, header in enumerate(headers, start=1):
        cell = sheet.cell(row=header_row, column=column, value=header)
        cell.font = Font(name="Times New Roman", size=11, bold=True, color="FFFFFF")
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border

    for row_index, row in enumerate(rows, start=header_row + 1):
        for column, value in enumerate(row, start=1):
            cell = sheet.cell(row=row_index, column=column, value=value)
            cell.font = Font(name="Times New Roman", size=11)
            cell.border = border
            cell.alignment = Alignment(vertical="center", wrap_text=isinstance(value, str))

    for column, header in enumerate(headers, start=1):
        width = len(str(header)) + 4
        for row in rows:
            if column <= len(row):
                width = max(width, len(str(row[column - 1])) + 3)
        sheet.column_dimensions[get_column_letter(column)].width = min(width, 45)

    sheet.freeze_panes = sheet.cell(row=header_row + 1, column=1)
    workbook.save(path)
    return path


def export_to_csv(path, headers, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file, delimiter=";")
        writer.writerow(headers)
        for row in rows:
            writer.writerow(row)
    return path
