"""Measures how well the AI reads the bills in api/measure: python -m tools.measure --most 15

Answers are saved one by one, so a run that hits the free daily limit goes on where it stopped the next day.
Every failure is written into measure/results.md.
"""

import argparse
import time
from datetime import date
from decimal import Decimal
from pathlib import Path

from app.config import settings
from app.reader.base import NotABill, ReaderUnavailable
from app.schemas import BillData
from app.uploads import prepare
from app.values import BILL_FIELDS, LINE_FIELDS

HOME = Path(__file__).parent.parent / "measure"
Pairs = dict[str, tuple[BillData, BillData | None]]


def _values(b: BillData) -> dict:
    found = {name: getattr(b, name) for name in BILL_FIELDS}
    found["line_count"] = len(b.lines)
    for i, line in enumerate(b.lines):
        found.update({f"lines.{i}.{name}": getattr(line, name) for name in LINE_FIELDS})
    return found


def _same(a, b) -> bool:
    if isinstance(a, str) and isinstance(b, str):
        return " ".join(a.lower().split()) == " ".join(b.lower().split())
    return a == b


def score(truth: BillData, got: BillData | None) -> dict[str, bool]:
    if got is None:
        return dict.fromkeys(_values(truth), False)
    read = _values(got)
    return {name: name in read and _same(value, read[name]) for name, value in _values(truth).items()}


def _plain(value) -> str:
    if isinstance(value, Decimal):
        return f"{value.normalize():f}"
    return "nothing" if value is None else str(value)


def report(model: str, day: str, pairs: Pairs) -> str:
    fields: dict[str, list[bool]] = {}
    kinds: dict[str, list[bool]] = {}
    failures = []
    for name, (truth, got) in sorted(pairs.items()):
        marks = score(truth, got)
        kinds.setdefault(name.rsplit("-", 1)[0], []).append(all(marks.values()))
        printed, read = _values(truth), _values(got) if got else {}
        if got is None:
            failures.append(f"- {name}: the whole bill was refused or not read.")
        for field, right in marks.items():
            parts = field.split(".")
            fields.setdefault(parts[2] + " (items)" if len(parts) == 3 else field, []).append(right)
            if not right and got is not None:
                failures.append(f"- {name}: {field}. Printed: {_plain(printed[field])}. Read: {_plain(read.get(field))}.")
    marks = [m for v in fields.values() for m in v]
    return "\n".join(
        [
            "# How well the AI reads bills",
            "",
            f"Model {model}, {day}, {len(pairs)} bills. All bills are invented and have known answers.",
            f"{sum(marks)} of {len(marks)} values were read correctly ({100 * sum(marks) / len(marks):.1f}%).",
            "",
            "| Kind of bill | Bills | Read with no mistake |",
            "|---|---|---|",
            *(f"| {k} | {len(v)} | {sum(v)} |" for k, v in kinds.items()),
            "",
            "| Field | Read correctly |",
            "|---|---|",
            *(f"| {k} | {sum(v)} of {len(v)} |" for k, v in fields.items()),
            "",
            "## Every failure",
            "",
            *(failures or ["None."]),
            "",
        ]
    )


def main():
    options = argparse.ArgumentParser()
    options.add_argument("--most", type=int, default=15, help="most bills to send now")
    options.add_argument("--wait", type=float, default=7, help="seconds between bills")
    options = options.parse_args()
    if not settings.gemini_api_key:
        raise SystemExit("Put GEMINI_API_KEY in api/.env first.")

    from app.reader.gemini import GeminiReader

    reader = GeminiReader.from_key(settings.gemini_api_key, settings.gemini_model)
    answers = HOME / "answers" / settings.gemini_model
    answers.mkdir(parents=True, exist_ok=True)
    pairs: Pairs = {}
    sent = 0
    for truth_file in sorted((HOME / "truth").glob("*.json")):
        name = truth_file.stem
        saved = answers / f"{name}.json"
        if not saved.exists() and sent < options.most:
            if sent:
                time.sleep(options.wait)
            sent += 1
            picture = next((HOME / "bills").glob(f"{name}.*"))
            try:
                answer = reader.read(*prepare(picture.read_bytes())).model_dump_json(indent=1)
            except NotABill:
                answer = "null"
            except ReaderUnavailable as e:
                print(f"Stopped at {name}: {e.__cause__!r}. Run again later to go on.")
                sent = options.most
                continue
            saved.write_text(answer, encoding="utf-8", newline="\n")
        if saved.exists():
            text = saved.read_text(encoding="utf-8")
            got = None if text == "null" else BillData.model_validate_json(text)
            pairs[name] = (BillData.model_validate_json(truth_file.read_text(encoding="utf-8")), got)
    if pairs:
        (HOME / "results.md").write_text(report(settings.gemini_model, str(date.today()), pairs), encoding="utf-8", newline="\n")
    print(f"{len(pairs)} bills measured so far. See measure/results.md")


if __name__ == "__main__":
    main()
