import io
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal

import pytest
from PIL import Image
from pypdf import PdfReader, PdfWriter

from app.config import settings
from app.main import app
from app.reader.base import NotABill, ReaderUnavailable
from app.reader.choose import get_reader
from app.uploads import MAX_BYTES, BadFile, prepare
from tests.conftest import new_visitor
from tests.factories import good_bill


class FakeReader:
    def __init__(self, answer):
        self.answer, self.calls = answer, 0

    def read(self, content, mime):
        self.calls += 1
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


def use(answer) -> FakeReader:
    reader = FakeReader(answer)
    app.dependency_overrides[get_reader] = lambda: reader
    return reader


def picture(fmt="PNG", size=(300, 400), **options) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, "white").save(out, fmt, **options)
    return out.getvalue()


def pdf(pages=1, password=None) -> bytes:
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(300, 400)
    if password:
        writer.encrypt(password)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def send(visitor, content, name="bill.png"):
    return visitor.post("/api/bills", files={"file": (name, content)})


def test_upload_is_read_and_checked(visitor):
    use(good_bill(total=Decimal("99")))
    r = send(visitor, picture())
    assert r.status_code == 201
    assert (r.json()["status"], r.json()["data"]["supplier_name"]) == ("needs_review", "Shree Demo Textiles")
    assert "total" in {p["field"] for p in r.json()["problems"]}
    image = visitor.get(f"/api/bills/{r.json()['id']}/image")
    assert image.headers["content-type"] == "image/jpeg"


BAD_FILES = {
    "text": (b"hello, this is only text", "JPG, PNG or PDF"),
    "empty": (b"", "empty"),
    "too big": (b"\x89PNG\r\n\x1a\n" + b"0" * MAX_BYTES, "5 MB"),
    "broken picture": (picture()[:120], "could not be opened"),
    "four pages": (pdf(4), "3 pages"),
    "locked pdf": (pdf(1, "secret"), "password"),
    "broken pdf": (b"%PDF-1.7 broken", "could not be opened"),
}


@pytest.mark.parametrize("name", BAD_FILES)
def test_bad_files_get_a_clear_message_and_use_no_limit(visitor, name):
    content, words = BAD_FILES[name]
    reader = use(good_bill())
    r = send(visitor, content)
    assert r.status_code == 400
    assert words in r.json()["detail"]
    assert reader.calls == 0
    assert visitor.get("/api/limits").json() == {"left_for_you": 3, "left_today": 20}
    assert len(visitor.get("/api/bills").json()) == 14


def test_three_page_pdf_is_kept_as_it_is():
    content, mime = prepare(pdf(3))
    assert mime == "application/pdf"
    assert len(PdfReader(io.BytesIO(content)).pages) == 3


def test_sideways_photo_is_turned_upright():
    exif = Image.Exif()
    exif[0x0112] = 6  # camera was held sideways
    content, mime = prepare(picture("JPEG", (400, 300), exif=exif))
    result = Image.open(io.BytesIO(content))
    assert (mime, result.size) == ("image/jpeg", (300, 400))
    assert not result.getexif()  # location and phone details are removed too


def test_large_photo_is_made_smaller():
    content, _ = prepare(picture("JPEG", (4000, 3000)))
    assert Image.open(io.BytesIO(content)).size == (2000, 1500)


def test_huge_pixel_count_is_refused():
    with pytest.raises(BadFile):
        prepare(picture("PNG", (12000, 9000)))


def test_fourth_upload_is_refused(visitor):
    reader = use(good_bill())
    assert [send(visitor, picture()).status_code for _ in range(4)] == [201, 201, 201, 429]
    assert reader.calls == 3
    assert visitor.get("/api/limits").json()["left_for_you"] == 0


def test_daily_limit_covers_all_visitors(visitor, monkeypatch):
    monkeypatch.setattr(settings, "daily_upload_limit", 1)
    use(good_bill())
    assert send(visitor, picture()).status_code == 201
    other = new_visitor()
    assert send(other, picture()).status_code == 429
    assert other.get("/api/limits").json() == {"left_for_you": 3, "left_today": 0}


def test_two_uploads_at_once_for_the_last_place(monkeypatch):
    monkeypatch.setattr(settings, "daily_upload_limit", 1)
    use(good_bill())
    visitors = [new_visitor() for _ in range(4)]
    with ThreadPoolExecutor(4) as pool:
        codes = sorted(pool.map(lambda v: send(v, picture()).status_code, visitors))
    assert codes == [201, 429, 429, 429]


def test_unavailable_reader_keeps_the_bill_and_retry_works(visitor):
    use(ReaderUnavailable())
    bill = send(visitor, picture()).json()
    assert bill["status"] == "unreadable"
    assert visitor.post(f"/api/bills/{bill['id']}/approve", json={"reason": "x"}).status_code == 409
    use(good_bill(bill_date=date(2026, 12, 10)))
    again = visitor.post(f"/api/bills/{bill['id']}/retry").json()
    assert (again["status"], again["data"]["total"]) == ("needs_review", "10500.00")
    assert visitor.post(f"/api/bills/{bill['id']}/retry").status_code == 409


def test_retry_counts_towards_the_daily_limit(visitor, monkeypatch):
    use(ReaderUnavailable())
    bill = send(visitor, picture()).json()
    monkeypatch.setattr(settings, "daily_upload_limit", 1)
    assert visitor.post(f"/api/bills/{bill['id']}/retry").status_code == 429


def test_an_unread_bill_can_be_typed_in(visitor):
    use(ReaderUnavailable())
    bill = send(visitor, picture()).json()
    typed = visitor.patch(f"/api/bills/{bill['id']}", json={"changes": {"supplier_name": "Typed by hand"}}).json()
    assert (typed["status"], typed["data"]["supplier_name"]) == ("needs_review", "Typed by hand")


def test_a_picture_that_is_not_a_bill_is_not_kept(visitor):
    use(NotABill())
    r = send(visitor, picture())
    assert r.status_code == 422
    assert "does not look like a bill" in r.json()["detail"]
    assert len(visitor.get("/api/bills").json()) == 14


def test_very_large_request_is_stopped_early(visitor):
    r = visitor.post("/api/bills", content=b"x", headers={"Content-Length": "50000000", "Content-Type": "multipart/form-data; boundary=a"})
    assert r.status_code == 413


def test_without_a_key_only_samples_can_be_read(visitor):
    from pathlib import Path

    known = send(visitor, Path("samples/foods.png").read_bytes()).json()
    assert known["data"]["supplier_name"] == "Test Kitchen Foods"
    assert send(visitor, picture()).json()["status"] == "unreadable"


def test_a_note_about_an_unclear_value_is_stored_and_cleared(visitor):
    use(good_bill(unread={"round_off": "about 1"}))
    bill = send(visitor, picture()).json()
    assert [p["field"] for p in bill["problems"]] == ["round_off"]
    assert visitor.patch(f"/api/bills/{bill['id']}", json={"changes": {"round_off": "0"}}).json()["problems"] == []


def test_large_png_is_refused_before_it_fills_the_memory():
    with pytest.raises(BadFile):
        prepare(picture("PNG", (6000, 5000)))
    assert prepare(picture("JPEG", (6000, 5000)))[1] == "image/jpeg"
