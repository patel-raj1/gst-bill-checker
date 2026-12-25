"""Checks a new AI key with one picture and one PDF: python -m tools.try_ai"""

import io
import time

from PIL import Image

from app.config import settings
from app.reader.gemini import GeminiReader
from app.uploads import prepare
from app.workspaces import SAMPLES, sample_bills
from tools.measure import score


def main():
    if not settings.gemini_api_key:
        raise SystemExit("Put GEMINI_API_KEY in api/.env first.")
    reader = GeminiReader.from_key(settings.gemini_api_key, settings.gemini_model)
    name, truth = sample_bills()[1]
    picture = (SAMPLES / f"{name}.png").read_bytes()
    pdf = io.BytesIO()
    Image.open(io.BytesIO(picture)).convert("RGB").save(pdf, "PDF")
    for kind, content in (("picture", picture), ("PDF", pdf.getvalue())):
        start = time.monotonic()
        try:
            marks = score(truth, reader.read(*prepare(content)))
        except Exception as e:
            print(f"{kind}: failed, {e.__cause__ or e!r}")
            continue
        wrong = [field for field, right in marks.items() if not right]
        print(f"{kind}: {len(marks) - len(wrong)} of {len(marks)} values right in {time.monotonic() - start:.1f} s. Wrong: {wrong or 'none'}")


if __name__ == "__main__":
    main()
