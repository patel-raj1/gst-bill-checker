import io
from datetime import date
from decimal import Decimal

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

from app.models import Bill

BILL_COLUMNS = [
    ("Supplier", "supplier_name"), ("Supplier GSTIN", "supplier_gstin"), ("Bill number", "bill_number"), ("Bill date", "bill_date"),
    ("Buyer GSTIN", "buyer_gstin"), ("Place of supply", "place_of_supply"), ("Taxable", "taxable"), ("CGST", "cgst"), ("SGST", "sgst"),
    ("IGST", "igst"), ("Round off", "round_off"), ("Total", "total"), ("Approved with a note", "approve_reason"),
]
LINE_COLUMNS = [
    ("Item", "description"), ("HSN", "hsn"), ("Quantity", "quantity"), ("Rate", "rate"), ("Discount", "discount"),
    ("Taxable", "taxable"), ("GST %", "tax_rate"),
]


def build_workbook(bills: list[Bill]) -> bytes:
    book = Workbook()
    sheet = book.active
    sheet.title = "Bills"
    _table(sheet, [h for h, _ in BILL_COLUMNS], [[getattr(b, name) for _, name in BILL_COLUMNS] for b in bills])
    _table(
        book.create_sheet("Lines"),
        ["Supplier", "Bill number", *(h for h, _ in LINE_COLUMNS)],
        [[b.supplier_name, b.bill_number, *(getattr(line, name) for _, name in LINE_COLUMNS)] for b in bills for line in b.lines],
    )
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def _table(sheet, headings: list[str], rows: list[list]) -> None:
    sheet.append(headings)
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    for values in rows:
        sheet.append(values)
        for cell, value in zip(sheet[sheet.max_row], values):
            if isinstance(value, str):
                cell.data_type = "s"  # "=1+1" from a bill must stay text, never run as a formula
            elif isinstance(value, Decimal):
                cell.number_format = "#,##0.00"
            elif isinstance(value, date):
                cell.number_format = "dd-mm-yyyy"
    for i, heading in enumerate(headings, 1):
        longest = max([len(heading), *(len(str(r[i - 1] or "")) for r in rows)])
        sheet.column_dimensions[get_column_letter(i)].width = min(longest + 3, 45)
    sheet.freeze_panes = "A2"
