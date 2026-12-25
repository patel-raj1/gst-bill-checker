"""Rules for the GST number (GSTIN). Plain code: no AI, no network."""

import re

ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"

# State code, PAN (5 letters, 4 digits, 1 letter), registration number, the letter Z, check digit.
LAYOUT = re.compile(r"[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][0-9A-Z]Z[0-9A-Z]")
STATE_CODES = {f"{n:02d}" for n in range(1, 39)} | {"97", "99"}


def clean_gstin(value: str) -> str:
    return re.sub(r"\s", "", value).upper()


def state_code(gstin: str) -> str:
    return clean_gstin(gstin)[:2]


def check_digit(first14: str) -> str:
    """The 15th character. It catches almost every single-character typing mistake."""
    total = 0
    for i, c in enumerate(first14):
        value = ALPHABET.index(c) * (1 if i % 2 == 0 else 2)
        total += value // 36 + value % 36
    return ALPHABET[(36 - total % 36) % 36]


def gstin_problem(value: str | None) -> str | None:
    """What is wrong with a GST number in plain words, or None when it is well formed."""
    gstin = clean_gstin(value or "")
    if not gstin:
        return "GST number is missing"
    if len(gstin) != 15:
        return f"GST number should have 15 characters, this has {len(gstin)}"
    if not LAYOUT.fullmatch(gstin):
        return "GST number layout is wrong"
    if gstin[:2] not in STATE_CODES:
        return f"GST number state code {gstin[:2]} does not exist"
    if check_digit(gstin[:14]) != gstin[14]:
        return "GST number check digit is wrong, so at least one character is misread or mistyped"
    return None
