import io
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal

import pytest
from PIL import Image
from pypdf import PdfReader, PdfWriter

from app.config import settings
from app.main import app
from app.person import person_key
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
    assert other.get("/api/limits").json()["left_today"] == 0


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


def test_trying_again_cannot_use_up_the_limit_for_everyone(visitor):
    reader = use(ReaderUnavailable())
    bill = send(visitor, picture()).json()
    codes = [visitor.post(f"/api/bills/{bill['id']}/retry").status_code for _ in range(5)]
    assert codes == [200, 200, 200, 429, 429]
    assert reader.calls == 4
    assert visitor.get("/api/limits").json() == {"left_for_you": 2, "left_today": 16}
    typed = visitor.patch(f"/api/bills/{bill['id']}", json={"changes": {"supplier_name": "Typed"}})
    assert typed.status_code == 200


def test_a_new_copy_does_not_give_new_uploads():
    use(good_bill())
    assert [send(new_visitor(), picture()).status_code for _ in range(4)] == [201, 201, 201, 429]


def test_people_at_other_addresses_have_their_own_uploads(monkeypatch):
    monkeypatch.setattr(settings, "client_ip_header", "CF-Connecting-IP")
    use(good_bill())

    def one_upload(address):
        v = new_visitor()
        if address:
            v.headers["CF-Connecting-IP"] = address
        return send(v, picture()).status_code

    assert [one_upload("203.0.113.5") for _ in range(4)] == [201, 201, 201, 429]
    assert one_upload("203.0.113.6") == 201
    assert [one_upload(f"2001:db8:1:1::{n}") for n in range(1, 5)] == [201, 201, 201, 429]  # one phone, changing addresses
    assert one_upload("2001:db8:1:2::1") == 201
    assert [one_upload(None) for _ in range(4)] == [201] * 4  # no address: counted per copy, nobody is locked out by others


def test_the_address_is_not_stored_and_is_forgotten_after_the_day(visitor, db):
    from datetime import timedelta

    from sqlalchemy import select

    from app.models import PersonUsage

    use(good_bill())
    send(visitor, picture())
    row = db.scalars(select(PersonUsage)).one()
    assert "203.0.113.1" not in row.person and row.uploads == 1
    row.day -= timedelta(days=1)
    db.commit()
    new_visitor()
    db.expire_all()
    assert db.scalars(select(PersonUsage)).all() == []


def test_a_large_upload_without_a_size_is_stopped_early(visitor):
    sent = 0

    def body():
        nonlocal sent
        yield b'--a\r\nContent-Disposition: form-data; name="file"; filename="a.png"\r\n\r\n'
        for _ in range(60):
            sent += 1
            yield b"x" * 1024 * 1024

    r = visitor.post("/api/bills", content=body(), headers={"Content-Type": "multipart/form-data; boundary=a"})
    assert (r.status_code, r.json()["detail"]) == (413, "This file is larger than 5 MB")


def test_phone_photo_with_a_second_picture_inside():
    out, photo = io.BytesIO(), Image.new("RGB", (800, 1000), "white")
    photo.save(out, "MPO", save_all=True, append_images=[photo.copy()])
    content, mime = prepare(out.getvalue())
    assert (mime, Image.open(io.BytesIO(content)).format) == ("image/jpeg", "JPEG")


@pytest.mark.parametrize("size", [(100, 100), (4000, 3000)])
def test_16_bit_grey_picture_keeps_its_shades(size):
    out = io.BytesIO()
    Image.new("I;16", size, 30000).save(out, "PNG")
    shade = Image.open(io.BytesIO(prepare(out.getvalue())[0])).getpixel((50, 50))[0]
    assert 110 < shade < 124


@pytest.mark.parametrize("algorithm", ["RC4-128", "AES-256"])
def test_pdf_that_only_restricts_printing_is_accepted_and_unlocked(algorithm):
    writer = PdfWriter()
    writer.add_blank_page(300, 400)
    writer.encrypt("", "owner", algorithm=algorithm)
    out = io.BytesIO()
    writer.write(out)
    saved = PdfReader(io.BytesIO(prepare(out.getvalue())[0]))
    assert (saved.is_encrypted, len(saved.pages)) == (False, 1)


def test_pdf_with_an_extra_line_before_it():
    content, mime = prepare(b"\r\n" + pdf())
    assert mime == "application/pdf" and content.startswith(b"%PDF-")
    with pytest.raises(BadFile):
        prepare(b"<html>%PDF-1.7 not really</html>")


def test_an_ipv4_address_in_ipv6_form_is_the_same_person():
    assert person_key("::ffff:203.0.113.1") == person_key("203.0.113.1")
    assert person_key("::ffff:203.0.113.1") != person_key("::ffff:203.0.113.2")
    assert person_key("2001:db8::1") == person_key("2001:db8::2")  # one home, one /64 block
