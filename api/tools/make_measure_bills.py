"""Invents 45 bills with known answers for measuring the AI: python -m tools.make_measure_bills

20 clean, 10 tilted, 10 blurred or dark and 5 with planted mistakes. Raj adds 5 handwritten ones by hand.
The same seed always gives the same bills. Runs on Windows, because of the fonts.
"""

import random
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from PIL import Image, ImageEnhance, ImageFilter

from app.schemas import BillData
from tools.draw import draw_bill
from tools.invent import STATES, bill, gstin

OUT = Path(__file__).parent.parent / "measure"
WORDS = ("Practice", "Mock", "Trial", "Invented", "Pretend", "Specimen")
TRADES = ("Fabrics", "Tools", "Stationers", "Grocers", "Lighting", "Packaging", "Plastics", "Paints")
ITEMS = [
    ("Cotton bedsheet", "6304", 5), ("Silk thread reel", "5204", 5), ("Tea leaves, 1 kg", "0902", 5), ("Turmeric powder", "0910", 5),
    ("Steel wrench 12 mm", "8204", 18), ("PVC pipe 2 in", "3917", 18), ("Ball pen, box", "9608", 18), ("Packing tape", "3919", 18),
    ("Emulsion paint 4 L", "3209", 18), ("Ceiling fan", "8414", 18), ("Carton box, large", "4819", 5), ("Plastic crate", "3923", 18),
]
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def invent(r: random.Random) -> BillData:
    def pan() -> str:
        return "".join(r.choices(LETTERS, k=5)) + f"{r.randrange(10000):04d}" + r.choice(LETTERS)

    items = [
        (name, hsn, r.choice([1, 3, 12, 25, 60, 144, 2.5]), Decimal(r.randrange(1500, 250000)) / 100, r.choice([None, None, None, 25, 110]), rate)
        for name, hsn, rate in r.sample(ITEMS, r.randint(1, 7))
    ]
    items = [(n, h, q if rate == 5 else int(q) or 1, p + 100, d, rate) for n, h, q, p, d, rate in items]
    number = r.choice(["{0}", "INV-{0}", "A/{0}/26-27", "GST{0}"]).format(r.randrange(1, 9999))
    return bill(
        f"{r.choice(WORDS)} {r.choice(TRADES)}", gstin(r.choice(["24", "24", *STATES]), pan()), gstin("24", pan()), number,
        date(2026, 4, 1) + timedelta(days=r.randrange(250)), items, round_total=r.random() < 0.7,
    )


def tilt(page: Image.Image, r: random.Random) -> Image.Image:
    return page.rotate(r.choice([-1, 1]) * r.uniform(2, 9), Image.Resampling.BICUBIC, expand=True, fillcolor="#6d6a64")


def spoil(page: Image.Image, r: random.Random) -> Image.Image:
    if r.random() < 0.5:
        return page.filter(ImageFilter.GaussianBlur(r.uniform(1.2, 2.2)))
    return ImageEnhance.Contrast(ImageEnhance.Brightness(page).enhance(r.uniform(0.3, 0.5))).enhance(0.6)


def plant(b: BillData, r: random.Random) -> None:
    """A mistake printed on the bill. The AI must copy it, not repair it."""
    if r.random() < 0.5:
        b.total += Decimal("100")
    else:
        b.lines[0].taxable += Decimal("90")


def main():
    r = random.Random(2026)
    (OUT / "truth").mkdir(parents=True, exist_ok=True)
    (OUT / "bills").mkdir(exist_ok=True)
    for kind, count in (("clean", 20), ("tilted", 10), ("unclear", 10), ("mistake", 5)):
        for n in range(1, count + 1):
            data = invent(r)
            if kind == "mistake":
                plant(data, r)
            page = draw_bill(data, r.choice([1, 2, 3]))
            page = tilt(page, r) if kind == "tilted" else spoil(page, r) if kind == "unclear" else page
            page.save(OUT / "bills" / f"{kind}-{n:02d}.jpg", quality=70)
            (OUT / "truth" / f"{kind}-{n:02d}.json").write_text(data.model_dump_json(indent=1), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
