"""Draws an invented bill as a picture, in one of three layouts. Uses Windows fonts, so run it on Windows."""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from app.checks.bill import rupees
from app.schemas import BillData
from tools.invent import STATES

FONTS = Path("C:/Windows/Fonts")
BUYER = ("Demo Trading Co.", "12 Sample Street, Surat")
NOTICE = "SAMPLE FOR SOFTWARE TESTING - NOT A REAL BILL"
LAYOUTS = {
    1: dict(regular="arial.ttf", bold="arialbd.ttf", ink="#111111", band=None, lines="#111111", title="TAX INVOICE"),
    2: dict(regular="calibri.ttf", bold="calibrib.ttf", ink="#1c2733", band="#1f5f8b", lines="#c3ced8", title="Tax Invoice"),
    3: dict(regular="cour.ttf", bold="courbd.ttf", ink="#222222", band=None, lines="#777777", title="** TAX INVOICE **"),
}
COLUMNS = [("Item", 70, "l"), ("HSN", 510, "l"), ("Qty", 690, "r"), ("Rate", 830, "r"), ("Disc.", 930, "r"), ("GST %", 1020, "r"), ("Amount", 1170, "r")]


def draw_bill(b: BillData, layout: int) -> Image.Image:
    look = LAYOUTS[layout]
    page = Image.new("RGB", (1240, 1500), "white")
    pen = ImageDraw.Draw(page)

    def font(size, bold=False):
        return ImageFont.truetype(str(FONTS / look["bold" if bold else "regular"]), size)

    def text(x, y, value, size=24, bold=False, align="l", ink=None):
        pen.text((x, y), str(value), font=font(size, bold), fill=ink or look["ink"], anchor={"l": "la", "r": "ra", "m": "ma"}[align])

    def rule(y, width=2):
        pen.line((60, y, 1180, y), fill=look["lines"], width=width)

    head = "white" if look["band"] else None
    if look["band"]:
        pen.rectangle((0, 0, 1240, 190), fill=look["band"])
    if layout == 3:
        text(620, 40, look["title"], 30, True, "m")
        text(620, 90, b.supplier_name, 40, True, "m")
        text(620, 145, f"GSTIN: {b.supplier_gstin}", 26, False, "m")
    else:
        text(70, 50, b.supplier_name, 42, True, ink=head)
        text(70, 115, f"GSTIN: {b.supplier_gstin}", 26, ink=head)
        text(1170, 60, look["title"], 32, True, "r", ink=head)
    rule(200)

    text(70, 225, "Bill to", 22, True)
    text(70, 258, BUYER[0], 26, True)
    text(70, 294, BUYER[1], 22)
    if b.buyer_gstin:
        text(70, 328, f"GSTIN: {b.buyer_gstin}", 24)
    text(760, 225, f"Invoice No: {b.bill_number}", 26, True)
    text(760, 265, f"Date: {b.bill_date:{'%d/%m/%Y' if layout != 2 else '%d %b %Y'}}", 26)
    if b.place_of_supply:
        text(760, 305, f"Place of supply: {b.place_of_supply}", 22)
        text(760, 335, STATES[b.place_of_supply], 22)

    top = 390
    rule(top)
    for name, x, align in COLUMNS:
        text(x, top + 14, name, 22, True, align)
    rule(top + 54)
    y = top + 72
    for line in b.lines:
        cells = [line.description, line.hsn, f"{line.quantity.normalize():f}", rupees(line.rate),
                 rupees(line.discount) if line.discount else "-", f"{line.tax_rate.normalize():f}%", rupees(line.taxable)]
        for (_, x, align), value in zip(COLUMNS, cells):
            text(x, y, value, 21, align=align)
        y += 46
    rule(y + 6)

    y += 30
    rows = [("Taxable amount", b.taxable), ("CGST", b.cgst), ("SGST", b.sgst), ("IGST", b.igst), ("Round off", b.round_off)]
    for name, amount in rows:
        if amount is not None:
            text(760, y, name, 24)
            text(1170, y, rupees(amount), 24, align="r")
            y += 40
    pen.line((750, y + 4, 1180, y + 4), fill=look["lines"], width=2)
    text(760, y + 18, "TOTAL", 30, True)
    text(1170, y + 18, "Rs " + rupees(b.total), 30, True, "r")

    text(70, 1330, "Goods once sold will not be taken back. Subject to local jurisdiction.", 20)
    text(1170, 1370, f"For {b.supplier_name}", 22, align="r")
    text(620, 1455, NOTICE, 18, align="m", ink="#8a8a8a")
    return page
