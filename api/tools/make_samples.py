"""Writes the demo bills, 10 to check and 4 already decided: python -m tools.make_samples

samples.json holds exactly what is printed on each bill, mistakes included. It is what the saved reader returns.
The one exception is "decided-corrected", which holds a misread quantity, so the demo can show a correction.
"""

import json
from datetime import date
from decimal import Decimal as D
from pathlib import Path

from tools.draw import draw_bill
from tools.invent import bill, gstin

OUT = Path(__file__).parent.parent / "samples"

BUYER = gstin("24", "PQRST4321L")
TEXTILE = ("Shree Demo Textiles", gstin("24", "ABCDE1234F"))
HARDWARE = ("Sample Hardware Mart", gstin("24", "FGHIJ5678K"))
OFFICE = ("Example Office Supplies", gstin("27", "KLMNO2468P"))
FOODS = ("Test Kitchen Foods", gstin("24", "UVWXY1357Z"))
ELECTRIC = ("Dummy Electricals", gstin("08", "BCDEF9753G"))


def samples():
    clean = [
        ("textiles", 1, bill(*TEXTILE, BUYER, "ST/26-27/118", date(2026, 12, 2),
            [("Cotton shirting 58 in", "5208", 120, "145.00", None, 5), ("Poly-cotton lining", "5513", 80, "62.50", None, 5)])),
        ("hardware", 2, bill(*HARDWARE, BUYER, "SHM-0457", date(2026, 12, 4),
            [("Door hinge, steel 4 in", "8302", 60, "38.00", None, 18), ("Wood screws, box of 100", "7318", 25, "95.00", "75", 18), ("Hand drill bit set", "8207", 4, "640.00", None, 18)])),
        ("office", 3, bill(*OFFICE, BUYER, "EOS/2212", date(2026, 12, 7),
            [("Printer paper A4, ream", "4802", 40, "265.00", None, 18), ("Steel stapler", "8305", 12, "185.00", None, 18)])),
        ("foods", 1, bill(*FOODS, BUYER, "TK-901", date(2026, 12, 9),
            [("Roasted peanuts, 1 kg", "2008", 50, "168.00", None, 5), ("Mango pickle, 500 g", "2001", 36, "110.00", "160", 5)])),
        ("electricals", 2, bill(*ELECTRIC, BUYER, "DE-26-3391", date(2026, 12, 11),
            [("LED bulb 9 W", "8539", 100, "72.00", None, 18), ("Copper wire 1.5 sq mm, roll", "8544", 6, "1480.00", None, 18)])),
    ]
    wrong_total = bill(*HARDWARE, BUYER, "SHM-0461", date(2026, 12, 12), [("Paint brush 3 in", "9603", 50, "84.00", None, 18), ("Wall filler 5 kg", "3214", 10, "310.00", None, 18)])
    wrong_total.total += D("450.00")

    wrong_digit = bill(*FOODS, BUYER, "TK-917", date(2026, 12, 14), [("Khakhra, assorted 200 g", "1905", 90, "54.00", None, 5)])
    g = wrong_digit.supplier_gstin
    wrong_digit.supplier_gstin = g[:9] + ("1" if g[9] != "1" else "7") + g[10:]

    wrong_tax = bill(*OFFICE, BUYER, "EOS/2240", date(2026, 12, 15), [("Desk lamp", "9405", 8, "890.00", None, 18), ("Notebook, 200 pages", "4820", 60, "48.00", None, 18)])
    wrong_tax.cgst = wrong_tax.sgst = wrong_tax.igst / 2
    wrong_tax.igst = None

    old_rate = bill(*TEXTILE, BUYER, "ST/26-27/131", date(2026, 12, 17), [("Readymade kurta", "6205", 30, "720.00", None, 12)])
    repeat = clean[0][2].model_copy(update={"bill_number": "ST-26-27-118"})
    return [
        *clean,
        ("wrong-total", 1, wrong_total),
        ("wrong-gst-number", 3, wrong_digit),
        ("wrong-kind-of-tax", 2, wrong_tax),
        ("old-tax-rate", 1, old_rate),
        ("entered-twice", 3, repeat),
    ]


def decided():
    """(name, layout, printed on the bill, as it was read, what a person did)."""
    clean = bill(*TEXTILE, BUYER, "ST/26-27/094", date(2026, 11, 10), [("Bedsheet, double", "6304", 24, "410.00", None, 5), ("Pillow cover, pair", "6304", 40, "95.00", None, 5)])

    printed = bill(*OFFICE, BUYER, "EOS/2178", date(2026, 11, 16), [("File folder, box of 10", "4820", 45, "210.00", None, 18), ("Gel pen, pack of 5", "9608", 30, "60.00", None, 18)])
    misread = printed.model_copy(deep=True)
    misread.lines[0].quantity = D("48")

    short = bill(*ELECTRIC, BUYER, "DE-26-3274", date(2026, 11, 19), [("Ceiling fan 1200 mm", "8414", 5, "1650.00", None, 18)])
    short.total -= D("35.00")

    wrong_tax = bill(*FOODS, BUYER, "TK-862", date(2026, 11, 24), [("Dry fruit gift box", "2008", 20, "480.00", None, 5)])
    wrong_tax.igst, wrong_tax.cgst, wrong_tax.sgst = wrong_tax.cgst + wrong_tax.sgst, None, None
    return [
        ("decided-approved", 2, clean, clean, {"status": "approved"}),
        ("decided-corrected", 1, printed, misread, {"status": "approved", "corrections": {"lines.0.quantity": "45"}}),
        ("decided-with-reason", 3, short, short, {"status": "approved", "reason": "Supplier gave Rs 35 off and confirmed it by email"}),
        ("decided-rejected", 1, wrong_tax, wrong_tax, {"status": "rejected"}),
    ]


def main():
    OUT.mkdir(exist_ok=True)
    saved = []
    for name, layout, printed, read, decision in [*((n, x, b, b, None) for n, x, b in samples()), *decided()]:
        draw_bill(printed, layout).quantize(64).save(OUT / f"{name}.png", optimize=True)
        saved.append({"name": name, "data": read.model_dump(mode="json"), **({"decision": decision} if decision else {})})
    (OUT / "samples.json").write_text(json.dumps(saved, indent=1), encoding="utf-8", newline="\n")
    print(f"{len(saved)} bills written to {OUT}")


if __name__ == "__main__":
    main()
