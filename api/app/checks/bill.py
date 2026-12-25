"""Checks on one bill. Pure functions: the same bill always gives the same answer.

The AI only reads the bill. Everything that decides whether the bill is right is here.
"""

import re
import unicodedata
from datetime import date
from decimal import Decimal

from app.checks.gstin import STATE_CODES, clean_gstin, gstin_problem, state_code
from app.checks.rates import NEW_RATES_FROM, TOBACCO_28_ENDED, allowed_rates
from app.schemas import BillData, Problem

RUPEE = Decimal("1.00")  # bills are often rounded to a whole rupee
HALVES = Decimal("0.05")  # CGST and SGST may differ by a rounding paisa or two
ZERO = Decimal("0")
UNREAD = "Could not read this"

DuplicateKey = tuple[str, str, str]


def rupees(amount: Decimal) -> str:
    """1234567.5 -> 12,34,567.50 (Indian commas)."""
    whole, paise = f"{abs(amount):.2f}".split(".")
    head, tail = whole[:-3], whole[-3:]
    groups = []
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return ("-" if amount < 0 else "") + ",".join([*groups, tail]) + "." + paise


def financial_year(d: date) -> str:
    """The Indian financial year runs from April to March."""
    start = d.year if d.month >= 4 else d.year - 1
    return f"{start}-{(start + 1) % 100:02d}"


def duplicate_key(b: BillData) -> DuplicateKey | None:
    """Same supplier, bill number and year means the same bill, however the number was typed."""
    number = _plain_number(b.bill_number or "")
    if not (b.supplier_gstin and number):
        return None
    return clean_gstin(b.supplier_gstin), number, financial_year(b.bill_date) if b.bill_date else ""


def _plain_number(number: str) -> str:
    """INV-001, inv 001 and INV001 become the same, while 1/12 and 11/2 stay different. Works in any script."""
    plain = ""
    for c in unicodedata.normalize("NFKC", number).upper():
        kind = unicodedata.category(c)[0]  # L letter, M a mark on a letter such as a Hindi vowel sign, N digit
        plain += str(unicodedata.decimal(c, c)) if kind == "N" else c if kind in "LM" else " "
    return "-".join(re.findall(r"[0-9]+|[^0-9 ]+", plain))


def run_checks(b: BillData, today: date, seen: set[DuplicateKey]) -> list[Problem]:
    found = [
        *_supplier(b),
        *_number_and_date(b, today, seen),
        *_lines(b),
        *_tax(b),
        *_total(b),
        *_below_zero(b),
    ]
    return found + _not_understood(b, {p.field for p in found})


def _error(field: str, message: str) -> Problem:
    return Problem(field=field, level="error", message=message)


def _warning(field: str, message: str) -> Problem:
    return Problem(field=field, level="warning", message=message)


def _not_understood(b: BillData, already: set[str]) -> list[Problem]:
    """Something is printed there, so an empty field must not pass in silence."""
    rows = [("", b), *((f"lines.{i}.", line) for i, line in enumerate(b.lines))]
    return [
        _warning(at + name, f'The bill shows "{text}", which was not understood')
        for at, row in rows
        for name, text in row.unread.items()
        if getattr(row, name) is None and at + name not in already
    ]


def _supplier(b: BillData) -> list[Problem]:
    found = []
    if not b.supplier_name:
        found.append(_error("supplier_name", UNREAD))
    if message := gstin_problem(b.supplier_gstin):
        found.append(_error("supplier_gstin", message))
    if b.buyer_gstin and (message := gstin_problem(b.buyer_gstin)):
        found.append(_warning("buyer_gstin", message))
    elif not b.buyer_gstin:
        found.append(_warning("buyer_gstin", "Buyer's GST number is not on the bill. It is normally needed to claim the tax credit"))
    elif clean_gstin(b.buyer_gstin) == clean_gstin(b.supplier_gstin or ""):
        found.append(_error("buyer_gstin", "Supplier and buyer have the same GST number, so one of them is wrong"))
    return found


def _number_and_date(b: BillData, today: date, seen: set[DuplicateKey]) -> list[Problem]:
    found = []
    if not b.bill_number:
        found.append(_error("bill_number", UNREAD))
    elif message := _duplicate(duplicate_key(b), seen):
        found.append(_error("bill_number", message))

    if b.bill_date is None:
        found.append(_warning("bill_date", "Date is missing or could not be read"))
    elif b.bill_date > today:
        found.append(_warning("bill_date", "Date is in the future"))
    elif financial_year(b.bill_date) < financial_year(today):
        found.append(_warning("bill_date", f"Date is in an earlier financial year ({financial_year(b.bill_date)})"))
    return found


def _duplicate(key: DuplicateKey | None, seen: set[DuplicateKey]) -> str | None:
    if key is None:
        return None
    if key in seen and key[2]:
        return "This bill from this supplier has already been added"
    if any(key[:2] == other[:2] and "" in (key[2], other[2]) for other in seen):  # without a date the year is not known
        return "A bill with this number from this supplier has already been added. A date is missing, so the year was not compared"
    return None


def _lines(b: BillData) -> list[Problem]:
    if not b.lines:
        return [_error("lines", "No items could be read")]
    found = []
    for i, line in enumerate(b.lines):
        at = f"lines.{i}"
        unread = [n for n in ("quantity", "rate", "taxable") if getattr(line, n) is None]
        if unread == ["quantity", "rate"]:  # normal for services and freight
            found.append(_warning(f"{at}.quantity", "Quantity and rate are not shown, so the amount was not checked"))
        else:
            found += [_error(f"{at}.{name}", UNREAD) for name in unread]
        if line.tax_rate is None:
            found.append(_warning(f"{at}.tax_rate", "GST rate is not shown, so the tax was not checked"))

        if not unread:
            should_be = line.quantity * line.rate - (line.discount or ZERO)
            if abs(should_be - line.taxable) > RUPEE:
                found.append(_error(f"{at}.taxable", f"Should be {rupees(should_be)}, the bill says {rupees(line.taxable)}"))

        if line.tax_rate is not None and b.bill_date and line.tax_rate not in allowed_rates(b.bill_date):
            found.append(_warning(f"{at}.tax_rate", _rate_message(line.tax_rate, b.bill_date)))
    return found


def _rate_message(rate: Decimal, on: date) -> str:
    if rate == 28 and NEW_RATES_FROM <= on < TOBACCO_28_ENDED:
        return "On this date 28% applied only to a few goods such as tobacco"
    return f"{rate.normalize():f}% is not a GST rate on {on:%d-%m-%Y}"


def _customer_state(b: BillData) -> str | None:
    """Where the goods go decides the kind of tax. Without it, use the buyer's own state."""
    for value in (b.place_of_supply, b.buyer_gstin):
        code = clean_gstin(value or "")[:2]
        if code in STATE_CODES:
            return code
    return None


def _tax(b: BillData) -> list[Problem]:
    found = []
    split, single = (b.cgst or ZERO) + (b.sgst or ZERO), b.igst or ZERO
    field = "igst" if single and not split else "cgst"

    if split and single:
        found.append(_error("igst", "A bill has either CGST and SGST, or IGST, not both"))
    elif split or single:
        customer = _customer_state(b)
        if customer is None:
            found.append(_warning("place_of_supply", "Customer's state is not on the bill, so the kind of tax was not checked"))
        elif gstin_problem(b.supplier_gstin) is None:
            same_state = state_code(b.supplier_gstin) == customer
            if split and not same_state:
                found.append(_error("igst", "Supplier and customer are in different states, so this should be IGST"))
            elif single and same_state:
                found.append(_error("igst", "Supplier and customer are in the same state, so this should be CGST and SGST"))

    if (b.cgst is None) != (b.sgst is None):
        found.append(_error("cgst" if b.cgst is None else "sgst", UNREAD))
    elif split and abs((b.cgst or ZERO) - (b.sgst or ZERO)) > HALVES:
        found.append(_error("cgst", "CGST and SGST should be equal"))
    else:
        should_be = _expected_tax(b)
        if should_be is not None and abs(should_be - split - single) > RUPEE:
            found.append(_error(field, f"Tax should be {rupees(should_be)}, the bill says {rupees(split + single)}"))
    return found


def _items_total(b: BillData) -> Decimal | None:
    if not b.lines or any(line.taxable is None for line in b.lines):
        return None
    return sum((line.taxable for line in b.lines), ZERO)


def _expected_tax(b: BillData) -> Decimal | None:
    """None when the bill does not show enough to work it out."""
    items = _items_total(b)
    rates = {line.tax_rate for line in b.lines}
    if items is None or None in rates:
        return None
    if b.taxable is None or abs(items - b.taxable) <= RUPEE:
        return sum((line.taxable * line.tax_rate / 100 for line in b.lines), ZERO)
    # A discount or charge on the whole bill: with one rate the tax is still clear, with several it is not.
    return b.taxable * rates.pop() / 100 if len(rates) == 1 else None


def _total(b: BillData) -> list[Problem]:
    found = []
    if b.taxable is None:
        found.append(_error("taxable", UNREAD))
    elif (items := _items_total(b)) is not None and abs(items - b.taxable) > RUPEE:
        message = f"The items add up to {rupees(items)}. Check for a discount or charge on the whole bill, or a misread item"
        found.append(_warning("taxable", message))

    if abs(b.round_off or ZERO) > RUPEE:
        found.append(_error("round_off", f"A round off is at most 1 rupee, this is {rupees(b.round_off)}. The total or another amount may be wrong"))

    if b.total is None:
        found.append(_error("total", UNREAD))
    elif b.total == 0:
        found.append(_error("total", "The total is zero"))
    elif b.taxable is not None:
        should_be = sum((v or ZERO for v in (b.taxable, b.cgst, b.sgst, b.igst, b.round_off)), ZERO)
        if abs(should_be - b.total) > RUPEE:
            found.append(_error("total", f"Total should be {rupees(should_be)}, the bill says {rupees(b.total)}"))
    return found


def _below_zero(b: BillData) -> list[Problem]:
    """Sums can be right on a credit note too, so the sums alone do not catch it."""
    credit = "This is below zero. That is normal on a credit note, which this tool does not check"
    found = [_error(name, credit) for name in ("taxable", "cgst", "sgst", "igst", "total") if (getattr(b, name) or ZERO) < 0]
    for i, line in enumerate(b.lines):
        found += [_error(f"lines.{i}.{name}", "This should not be below zero") for name in ("quantity", "rate", "discount") if (getattr(line, name) or ZERO) < 0]
        if (line.taxable or ZERO) < 0 and (line.quantity or ZERO) >= 0 and (line.rate or ZERO) >= 0:
            found.append(_warning(f"lines.{i}.taxable", "This item takes money off the bill. Check that it is a discount or a return"))
    return found
