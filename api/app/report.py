"""One bill as a PDF: its values, the problems found, what a person changed, the decision, and the original bill."""

import io
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from fpdf import FPDF
from fpdf.enums import XPos, YPos
from fpdf.fonts import FontFace
from PIL import Image
from pypdf import PdfReader, PdfWriter

from app.models import Bill, Correction
from app.schemas import Problem
from app.values import one_line

FONTS = Path(__file__).parent / "fonts"
LONGEST = 300  # letters in one table cell, so that a row always fits on a page

# The same colours as the website
INK, SOFT, LINE, WHITE = (27, 32, 64), (86, 93, 128), (197, 203, 226), (255, 255, 255)
CARBON, DESK, PINK, YELLOW = (38, 52, 139), (232, 235, 245), (251, 225, 230), (253, 243, 196)
GOOD, PENCIL, CAUTION = (23, 105, 63), (184, 31, 45), (122, 82, 0)
STATUS = {"needs_review": ("Not decided yet", CAUTION), "approved": ("Approved", GOOD), "rejected": ("Rejected", PENCIL)}
KIND = {"error": ("Error", FontFace(emphasis="BOLD", color=PENCIL, fill_color=PINK)), "warning": ("Warning", FontFace(emphasis="BOLD", color=CAUTION, fill_color=YELLOW))}

NAMES = {
    "supplier_name": "Supplier", "supplier_gstin": "Supplier's GST number", "bill_number": "Bill number", "bill_date": "Bill date",
    "buyer_gstin": "Buyer's GST number", "place_of_supply": "Customer's state code", "taxable": "Taxable amount", "cgst": "CGST", "sgst": "SGST",
    "igst": "IGST", "round_off": "Round off", "total": "Total", "lines": "Items",
}
LINE_NAMES = {
    "description": "name", "hsn": "HSN", "quantity": "quantity", "rate": "rate", "discount": "discount", "taxable": "amount", "tax_rate": "GST %",
}
DETAILS = ("supplier_name", "supplier_gstin", "bill_number", "bill_date", "buyer_gstin", "place_of_supply")
TOTALS = ("taxable", "cgst", "sgst", "igst", "round_off", "total")


ADDED = "Added"


def describe(line) -> str:
    """One removed item in words, so the report still says what it was."""
    parts = [f"{LINE_NAMES[name]} {shown}" for name, shown in (("quantity", plain(line.quantity)), ("rate", plain(line.rate)), ("taxable", money(line.taxable))) if shown]
    return ", ".join([line.description or "Item without a name", *parts])


def history(corrections: list[Correction]) -> list[list[str]]:
    """Items are saved by position, and positions move when an item is removed. So this names each item as it is numbered now."""
    rows = []
    removed_later: list[int] = []  # positions, the latest removal first
    for c in reversed(corrections):
        parts = c.field.split(".")
        if parts[0] != "lines":
            rows.append([field_name(c.field), corrected(c.field, c.old_value), corrected(c.field, c.new_value)])
            continue
        at, is_removal = int(parts[1]), len(parts) == 2 and c.new_value is None
        now: int | None = None if is_removal else at
        for gone in reversed(removed_later):  # in the order they happened
            if now is None or gone == now:
                now = None
                break
            now -= gone < now
        where = "Removed item" if now is None else f"Item {now + 1}"
        if is_removal:
            rows.append(["Removed item", text_of(c.old_value), "Removed"])
            removed_later.append(at)
        elif len(parts) == 2:
            rows.append([where, "-", ADDED])
        else:
            rows.append([f"{where} {LINE_NAMES.get(parts[2], parts[2])}", corrected(c.field, c.old_value), corrected(c.field, c.new_value)])
    return rows[::-1]


def field_name(path: str) -> str:
    """"lines.0.taxable" -> "Item 1 amount"."""
    first, *rest = path.split(".")
    if not rest:
        return NAMES.get(first, first)
    return " ".join([f"Item {int(rest[0]) + 1}", *(LINE_NAMES.get(part, part) for part in rest[1:])])


def money(value: Decimal | None) -> str:
    """Indian commas: 1234567.50 -> 12,34,567.50."""
    if value is None:
        return ""
    whole, paise = f"{abs(value):.2f}".split(".")
    head, tail = whole[:-3], whole[-3:]
    groups = []
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return ("-" if value < 0 else "") + ",".join([*groups, tail]) + "." + paise


def plain(value: Decimal | None) -> str:
    """Without zeros at the end: 10.000 -> 10."""
    if value is None:
        return ""
    text = f"{value:f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def text_of(value) -> str:
    if value is None or value == "":
        return "-"
    if isinstance(value, Decimal):
        return money(value)
    if isinstance(value, date):
        return value.strftime("%d-%m-%Y")
    clean = one_line(str(value))
    return clean if len(clean) <= LONGEST else clean[: LONGEST - 3] + "..."


def corrected(field: str, value: str | None) -> str:
    """Corrections are stored as text; show them like the rest of the report."""
    name = field.split(".")[-1]
    if value is None:
        return "-"
    if name == "bill_date":
        return text_of(date.fromisoformat(value))
    if name in ("quantity", "rate", "tax_rate"):
        return plain(Decimal(value))
    if name in (*TOTALS, "discount"):
        return money(Decimal(value))
    return text_of(value)


class Page(FPDF):
    def footer(self) -> None:
        self.set_y(-14)
        self.set_font("Noto", size=8)
        self.set_text_color(*SOFT)
        self.cell(0, 5, "Made by GST bill checker, a demo. Not tax advice.")
        self.set_x(self.l_margin)
        self.cell(0, 5, f"Report page {self.page_no()} of {{nb}}", align="R")


def build_report(bill: Bill, problems: list[Problem], corrections: list[Correction], made: datetime, original: bytes | None) -> bytes:
    is_pdf = bill.image_type == "application/pdf"
    attached = _open_pdf(original) if original and is_pdf else None
    pdf = Page()
    pdf.add_font("Noto", fname=FONTS / "NotoSans-Regular.ttf")
    pdf.add_font("Noto", style="B", fname=FONTS / "NotoSans-Bold.ttf")
    pdf.add_font("Hindi", fname=FONTS / "NotoSansDevanagari-Regular.ttf")
    pdf.add_font("Gujarati", fname=FONTS / "NotoSansGujarati-Regular.ttf")
    pdf.set_fallback_fonts(["Hindi", "Gujarati"], exact_match=False)
    pdf.set_text_shaping(True)  # joins Hindi and Gujarati letters correctly
    pdf.set_margins(16, 16)
    pdf.set_auto_page_break(True, margin=20)
    pdf.set_title("Bill report")
    pdf.set_creation_date(made)
    pdf.set_draw_color(*LINE)
    pdf.add_page()

    _band(pdf)
    words, colour = STATUS[bill.status]
    stamp = _stamp(pdf, words, colour)
    _say(pdf, text_of(bill.supplier_name or "Supplier not read"), 19, INK, bold=True, width=pdf.epw - stamp - 8)
    _say(pdf, f"Bill {text_of(bill.bill_number)}   |   Report made {made:%d-%m-%Y, %H:%M} India time", 10, SOFT, width=pdf.epw - stamp - 8)
    pdf.set_y(max(pdf.get_y(), 46) + 4)
    _summary(pdf, bill, problems, corrections)
    if bill.approve_reason:
        pdf.ln(3)
        _say(pdf, f"Reason given: {bill.approve_reason}", 10, INK)

    _heading(pdf, "Bill details")
    cells = [(NAMES[f], text_of(getattr(bill, f))) for f in DETAILS]
    _table(pdf, None, [[*left, *right] for left, right in zip(cells[::2], cells[1::2])], (23, 28, 24, 25), "LLLL")

    _heading(pdf, "Problems found")
    if problems:
        rows = [[KIND[p.level], field_name(p.field), text_of(p.message)] for p in problems]
        _table(pdf, ["Kind", "Where", "What is wrong"], rows, (14, 26, 60), "LLL")
    else:
        _say(pdf, "None. Every check passed.", 10, INK)

    _heading(pdf, "Items")
    if bill.lines:
        rows = [
            [text_of(x.description), text_of(x.hsn), plain(x.quantity) or "-", plain(x.rate) or "-", text_of(x.discount), text_of(x.taxable), plain(x.tax_rate) or "-"]
            for x in bill.lines
        ]
        _table(pdf, ["Item", "HSN", "Quantity", "Rate", "Discount", "Amount (Rs)", "GST %"], rows, (32, 12, 11, 12, 12, 14, 8), "LLRRRRR")
    else:
        _say(pdf, "No items.", 10, INK)

    _heading(pdf, "Tax and total (Rs)")
    used = [f for f in TOTALS if f in ("taxable", "total") or getattr(bill, f) is not None]  # a bill has CGST and SGST, or IGST
    _table(pdf, None, [[NAMES[f], text_of(getattr(bill, f))] for f in used], (60, 40), "LR", width=90, mark_last=True)

    _heading(pdf, "Corrections made by a person")
    if corrections:
        _table(pdf, ["Where", "Before", "After"], history(corrections), (30, 35, 35), "LLL")
    else:
        _say(pdf, "None.", 10, INK)

    if original and not is_pdf:
        _picture(pdf, original)
    elif original and attached is None:
        _heading(pdf, "Original bill")
        _say(pdf, "The uploaded PDF could not be added to this report.", 10, INK)
    report = bytes(pdf.output())
    return _join(report, attached) if attached else report


def _open_pdf(content: bytes) -> bytes | None:
    """The uploaded pages, saved again. None when they cannot be copied, so the report itself never fails."""
    try:
        return _join(content)
    except Exception:  # pypdf raises many kinds of errors for damaged files
        return None


def _join(*files: bytes) -> bytes:
    writer = PdfWriter()
    for content in files:
        for page in PdfReader(io.BytesIO(content)).pages:
            writer.add_page(page)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def _picture(pdf: FPDF, content: bytes) -> None:
    pdf.add_page()
    _say(pdf, "Original bill", 12, INK, bold=True)
    pdf.ln(2)
    with Image.open(io.BytesIO(content)) as picture:
        wide, high = picture.size
    scale = min(pdf.epw / wide, (pdf.page_break_trigger - pdf.get_y()) / high)
    box = {"x": pdf.l_margin, "y": pdf.get_y(), "w": wide * scale, "h": high * scale}
    pdf.image(io.BytesIO(content), **box)
    pdf.rect(**box)  # a thin edge, because most bills are white


def _band(pdf: FPDF) -> None:
    pdf.set_fill_color(*CARBON)
    pdf.rect(0, 0, pdf.w, 18, style="F")
    pdf.set_text_color(*WHITE)
    pdf.set_font("Noto", style="B", size=13)
    pdf.set_xy(pdf.l_margin, 0)
    pdf.cell(pdf.epw / 2, 18, "GST bill checker")
    pdf.set_font("Noto", size=10)
    pdf.cell(pdf.epw / 2, 18, "Bill report", align="R")
    pdf.set_xy(pdf.l_margin, 26)


def _stamp(pdf: FPDF, words: str, colour: tuple) -> float:
    """Drawn at the top right, a little tilted. Returns its width."""
    x, y = pdf.get_x(), pdf.get_y()
    pdf.set_font("Noto", style="B", size=15)
    width = pdf.get_string_width(words) + 10
    left = pdf.w - pdf.r_margin - width
    with pdf.local_context(draw_color=colour, text_color=colour, line_width=0.9), pdf.rotation(3, left + width / 2, y + 6):
        pdf.rect(left, y, width, 12, style="D", round_corners=True, corner_radius=1.5)
        pdf.set_xy(left, y)
        pdf.cell(width, 12, words, align="C")
    pdf.set_xy(x, y)
    return width


def _summary(pdf: FPDF, bill: Bill, problems: list[Problem], corrections: list[Correction]) -> None:
    errors = any(p.level == "error" for p in problems)
    boxes = [
        ("Total (Rs)", text_of(bill.total), INK),
        ("Problems", str(len(problems)), PENCIL if errors else CAUTION if problems else GOOD),
        ("Corrections", str(len(corrections)), INK),
    ]
    gap, top = 4, pdf.get_y()
    width = (pdf.epw - gap * 2) / 3
    pdf.set_fill_color(*DESK)
    for i, (label, value, colour) in enumerate(boxes):
        left = pdf.l_margin + i * (width + gap)
        pdf.rect(left, top, width, 18, style="F")
        pdf.set_font("Noto", size=9)
        pdf.set_text_color(*SOFT)
        pdf.set_xy(left + 3, top + 2.5)
        pdf.cell(width - 6, 5, label)
        pdf.set_font("Noto", style="B", size=15)
        pdf.set_text_color(*colour)
        pdf.set_xy(left + 3, top + 8)
        pdf.cell(width - 6, 8, value)
    pdf.set_xy(pdf.l_margin, top + 18)


def _say(pdf: FPDF, words: str, size: int, colour: tuple, bold: bool = False, width: float = 0) -> None:
    pdf.set_font("Noto", style="B" if bold else "", size=size)
    pdf.set_text_color(*colour)
    pdf.multi_cell(width, size * 0.5, words, align="L", new_x=XPos.LMARGIN, new_y=YPos.NEXT)


def _heading(pdf: FPDF, words: str) -> None:
    if pdf.will_page_break(28):  # never leave a heading alone at the bottom
        pdf.add_page()
    pdf.ln(4)
    _say(pdf, words, 12, INK, bold=True)
    pdf.ln(1)


def _table(pdf: FPDF, headings: list[str] | None, rows: list[list], widths: tuple, align: str, width: float | None = None, mark_last: bool = False) -> None:
    pdf.set_font("Noto", size=9)
    pdf.set_text_color(*INK)
    pdf.set_fill_color(*WHITE)
    bold, total = FontFace(emphasis="BOLD", color=INK), FontFace(emphasis="BOLD", color=INK, fill_color=DESK)
    sides = tuple({"L": "LEFT", "R": "RIGHT"}[a] for a in align)
    with pdf.table(
        col_widths=widths, text_align=sides, width=width or pdf.epw, align="LEFT", line_height=4.4, padding=(1.8, 1),
        borders_layout="HORIZONTAL_LINES", headings_style=bold, first_row_as_headings=headings is not None,
    ) as table:
        if headings:
            table.row(headings)
        for i, values in enumerate(rows):
            row = table.row(style=total if mark_last and i == len(rows) - 1 else None)
            for value in values:
                words, style = value if isinstance(value, tuple) else (value, None)
                row.cell(words, style=style)
