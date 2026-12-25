"""Helpers to invent bills. Everything here is made up: no real business, person or GST number is used on purpose."""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from app.checks.gstin import check_digit
from app.schemas import BillData, BillLine

PAISA = Decimal("0.01")
STATES = {"24": "Gujarat", "27": "Maharashtra", "08": "Rajasthan", "29": "Karnataka", "33": "Tamil Nadu", "07": "Delhi"}


def paisa(amount: Decimal) -> Decimal:
    return amount.quantize(PAISA, ROUND_HALF_UP)


def gstin(state: str, pan: str) -> str:
    first14 = f"{state}{pan}1Z"
    return first14 + check_digit(first14)


def bill(supplier: str, supplier_gstin: str, buyer_gstin: str, number: str, on: date, items, round_total=True) -> BillData:
    """A bill with correct sums. items = (description, hsn, quantity, rate, discount or None, tax rate)."""
    lines = []
    for description, hsn, quantity, rate, discount, tax_rate in items:
        q, r = Decimal(str(quantity)), Decimal(str(rate))
        d = Decimal(str(discount)) if discount else None
        lines.append(BillLine(description=description, hsn=hsn, quantity=q, rate=r, discount=d,
                              taxable=paisa(q * r - (d or 0)), tax_rate=Decimal(str(tax_rate))))
    taxable = sum(line.taxable for line in lines)
    tax = sum(line.taxable * line.tax_rate / 100 for line in lines)
    place = buyer_gstin[:2]
    cgst = sgst = igst = None
    if supplier_gstin[:2] == place:
        cgst = sgst = paisa(tax / 2)
    else:
        igst = paisa(tax)
    exact = taxable + sum(t for t in (cgst, sgst, igst) if t)
    total = paisa(exact.quantize(Decimal("1"), ROUND_HALF_UP)) if round_total else exact
    return BillData(supplier_name=supplier, supplier_gstin=supplier_gstin, buyer_gstin=buyer_gstin, place_of_supply=place,
                    bill_number=number, bill_date=on, lines=lines, taxable=taxable, cgst=cgst, sgst=sgst, igst=igst,
                    round_off=(total - exact) or None, total=total)
