"""The shape of a bill. Any field can be None, which means "not on the bill" or "could not be read"."""

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel


class BillLine(BaseModel):
    description: str | None = None
    hsn: str | None = None
    quantity: Decimal | None = None
    rate: Decimal | None = None
    discount: Decimal | None = None
    taxable: Decimal | None = None
    tax_rate: Decimal | None = None
    unread: dict[str, str] = {}  # field -> text the AI saw but our code could not understand


class BillData(BaseModel):
    supplier_name: str | None = None
    supplier_gstin: str | None = None
    buyer_gstin: str | None = None
    place_of_supply: str | None = None  # two-digit state code
    bill_number: str | None = None
    bill_date: date | None = None
    lines: list[BillLine] = []
    taxable: Decimal | None = None
    cgst: Decimal | None = None
    sgst: Decimal | None = None
    igst: Decimal | None = None
    round_off: Decimal | None = None
    total: Decimal | None = None
    unread: dict[str, str] = {}


class Problem(BaseModel):
    field: str  # for example "total" or "lines.0.taxable"
    level: Literal["error", "warning"]
    message: str
