"""Invented bills for tests. No real business is named here."""

from datetime import date
from decimal import Decimal as D

from app.schemas import BillData, BillLine

TODAY = date(2026, 12, 23)


def good_bill(**changes) -> BillData:
    line = changes.pop("line", {})
    values = dict(
        supplier_name="Shree Demo Textiles",
        supplier_gstin="24ABCDE1234F1Z6",
        buyer_gstin="24PQRST4321L1ZS",
        place_of_supply=None,
        bill_number="INV-001",
        bill_date=date(2026, 12, 10),
        lines=[
            BillLine(
                **{
                    **dict(description="Cotton cloth", hsn="5208", quantity=D("10"), rate=D("1000"),
                           discount=None, taxable=D("10000"), tax_rate=D("5")),
                    **line,
                }
            )
        ],
        taxable=D("10000"), cgst=D("250"), sgst=D("250"), igst=None, round_off=None, total=D("10500"),
    )
    return BillData(**{**values, **changes})
