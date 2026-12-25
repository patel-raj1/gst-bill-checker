"""Checks an uploaded file by its content, never by its name, before anything else touches it."""

import io
from threading import Lock

from PIL import Image, ImageOps
from pypdf import PasswordType, PdfReader, PdfWriter

MAX_BYTES = 5 * 1024 * 1024
MAX_PAGES = 3
LONG_SIDE = 2000
# Stops a tiny file that unpacks into gigabytes. A JPEG can be opened at a smaller size, a PNG cannot.
MAX_PIXELS = {"JPEG": 60_000_000, "MPO": 60_000_000, "PNG": 25_000_000}  # MPO: a phone JPEG that holds a second picture
_one_at_a_time = Lock()  # the free server has little memory


class BadFile(Exception):
    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


def prepare(content: bytes) -> tuple[bytes, str]:
    if not content:
        raise BadFile("This file is empty")
    if len(content) > MAX_BYTES:
        raise BadFile("This file is larger than 5 MB")
    if content.startswith((b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n")):
        with _one_at_a_time:
            return _clean_picture(content), "image/jpeg"
    start = content.find(b"%PDF-", 0, 1024)  # some programs write an extra line before it
    if start >= 0:
        return _checked_pdf(content[start:]), "application/pdf"
    raise BadFile("Please choose a JPG, PNG or PDF file")


def _checked_pdf(content: bytes) -> bytes:
    try:
        reader = PdfReader(io.BytesIO(content))
        # Many PDFs open for everyone and only restrict printing or copying. Those open with an empty password.
        encrypted = reader.is_encrypted
        locked = encrypted and reader.decrypt("") == PasswordType.NOT_DECRYPTED
        pages = 0 if locked else len(reader.pages)
        if encrypted and 0 < pages <= MAX_PAGES:
            content = _without_lock(reader)
    except Exception:  # pypdf raises many kinds of errors for damaged files
        raise BadFile("This PDF could not be opened") from None
    if locked:
        raise BadFile("This PDF has a password. Please upload it without one.")
    if pages == 0:
        raise BadFile("This PDF could not be opened")
    if pages > MAX_PAGES:
        raise BadFile(f"This PDF has {pages} pages. The most is 3 pages.")
    return content


def _without_lock(reader: PdfReader) -> bytes:
    """So that the AI and the PDF report can open it too."""
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def _clean_picture(content: bytes) -> bytes:
    """Upright, at most 2000 px, and without the phone's hidden details such as location."""
    try:
        picture = Image.open(io.BytesIO(content), formats=("JPEG", "PNG"))
        if picture.width * picture.height > MAX_PIXELS[picture.format]:
            raise BadFile("This picture has too many pixels. Please use a smaller one.")
        picture.draft("RGB", (LONG_SIDE, LONG_SIDE))  # lets large JPEGs open with far less memory
        if picture.mode == "P":
            picture = picture.convert("RGBA")
        picture.thumbnail((LONG_SIDE, LONG_SIDE))  # shrink first, so turning it needs little memory
        ImageOps.exif_transpose(picture, in_place=True)
        if picture.mode.startswith("I"):  # 16-bit grey: bring 0 to 65535 down to 0 to 255, or it all turns white
            picture = picture.convert("I").point(lambda v: v * (1 / 257) + 0).convert("L")
        if picture.mode in ("RGBA", "LA", "P"):  # see-through parts become white, like paper
            picture = picture.convert("RGBA")
            paper = Image.new("RGBA", picture.size, "white")
            picture = Image.alpha_composite(paper, picture)
        out = io.BytesIO()
        clean = picture.convert("RGB")
        clean.info.clear()
        clean.save(out, "JPEG", quality=90)
        return out.getvalue()
    except BadFile:
        raise
    except Exception:
        raise BadFile("This picture could not be opened") from None
