"""Turns text into clean values. Used for what people type and for what the AI returns."""

import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from app.checks.gstin import STATE_CODES, clean_gstin

JOINERS = "\u200c\u200d"


def one_line(text: str) -> str:
    """Line breaks, tabs and special spaces become one space; other hidden characters go. The joiners that shape Indian letters stay."""
    text = re.sub(r"\s+", " ", text)
    text = "".join(c for c in text if c.isprintable() or c in JOINERS)
    return re.sub(f"(?<![\u0900-\u0dff])[{JOINERS}]+", "", text).strip()


class BadValue(Exception):
    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


def _text(limit: int):
    def clean(value: str) -> str:
        if len(value) > limit:
            raise BadValue(f"Use at most {limit} characters")
        return value

    return clean


def _number(places: int, largest: int, ending: str = r"/-|/=|inr"):
    """Reads numbers the way Indian bills print them: Rs. 1,250/-  .50  (-)0.40  (0.40)  and, with their own ending, 5 kg or 18%."""

    def clean(value: str) -> Decimal:
        plain = re.sub(r"^(rs\.?|inr|₹)|\s", "", value.strip(), flags=re.IGNORECASE)
        if "," in plain.partition(".")[2] or "," in plain and not re.search(r"(^|[^0-9.,])[0-9]{1,3}(,[0-9]{2,3})*,[0-9]{3}(?![0-9,])", plain):
            raise BadValue("Check the commas. Type a number like 1,250.50")  # 1.250,50 must not become 1.25
        plain = plain.replace(",", "")
        plain = re.sub(rf"({ending})$", "", plain, flags=re.IGNORECASE)
        plain = re.sub(r"^\(-\)", "-", plain)
        plain = re.sub(r"^\(([0-9.]+)\)$", r"-\1", plain)
        if not re.fullmatch(r"-?([0-9]{1,20}(\.[0-9]{0,10})?|\.[0-9]{1,10})", plain):
            raise BadValue("Type a number, for example 1,250.50")
        number = Decimal(plain).quantize(Decimal(1).scaleb(-places), ROUND_HALF_UP)
        if abs(number) > largest:
            raise BadValue("This number is too large")
        return number

    return clean


def _date(value: str) -> date:
    try:
        d = date.fromisoformat(value)
    except ValueError:
        raise BadValue("Type a date as year-month-day, for example 2026-12-09") from None
    if not 2017 <= d.year <= 2100:  # GST began in July 2017
        raise BadValue("This date is outside the years of GST")
    return d


def _state(value: str) -> str:
    if value not in STATE_CODES:
        raise BadValue("Type a two-digit state code, for example 24 for Gujarat")
    return value


def _gstin(value: str) -> str:
    return _text(20)(clean_gstin(value))


_money = _number(2, 10**11)
_MANY = r"k|lakhs?|lacs?|cr|crores?|thousand|hundred|million|mn|billion|bn"  # these change the amount, so they are not units
_UNIT = rf"/-|/?(?!(?:{_MANY})\.?$)[a-z]{{1,10}}\.?"  # 10 Nos, 2.5 kg, 84.00/kg

BILL_FIELDS = {
    "supplier_name": _text(200),
    "supplier_gstin": _gstin,
    "buyer_gstin": _gstin,
    "place_of_supply": _state,
    "bill_number": _text(60),
    "bill_date": _date,
    "taxable": _money,
    "cgst": _money,
    "sgst": _money,
    "igst": _money,
    "round_off": _money,
    "total": _money,
}
LINE_FIELDS = {
    "description": _text(200),
    "hsn": _text(20),
    "quantity": _number(3, 10**10, _UNIT),
    "rate": _number(4, 10**9, _UNIT),
    "discount": _money,
    "taxable": _money,
    "tax_rate": _number(2, 100, "%"),
}


def clean_value(cleaner, value: str | None) -> Any:
    """None for an empty field, a clean value, or BadValue with words for the person."""
    text = one_line(value or "")
    return cleaner(text) if text else None
