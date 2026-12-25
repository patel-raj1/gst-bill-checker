import io
from decimal import Decimal

import pytest
from pypdf import PdfReader

from app.report import field_name, history, money, plain
from tests.conftest import new_visitor
from tests.test_bills import bill_id
from tests.test_uploads import pdf as pdf_file
from tests.test_uploads import picture


def report(visitor, i):
    r = visitor.get(f"/api/bills/{i}/report.pdf")
    assert (r.status_code, r.headers["content-type"]) == (200, "application/pdf")
    pdf = PdfReader(io.BytesIO(r.content))
    return pdf, " ".join(" ".join(p.extract_text() for p in pdf.pages).split())


def change(visitor, i, **changes):
    assert visitor.patch(f"/api/bills/{i}", json={"changes": changes}).status_code == 200


def uploaded(visitor, db, content, mime):
    from app.models import Bill

    i = bill_id(visitor, "textiles")
    bill = db.get(Bill, i)
    bill.sample, bill.image, bill.image_type = None, content, mime
    db.commit()
    return i


def test_clean_bill_is_one_page_and_its_picture(visitor):
    pdf, text = report(visitor, bill_id(visitor, "textiles"))
    assert [len(p.images) for p in pdf.pages] == [0, 1]
    assert "Original bill" in pdf.pages[1].extract_text()
    for words in ("Shree Demo Textiles", "02-12-2026", "23,520.00", "Not decided yet", "Every check passed"):
        assert words in text


def test_problems_corrections_and_reason_are_shown(visitor):
    i = bill_id(visitor, "wrong-total")
    change(visitor, i, total="1,23,456.50")
    assert visitor.post(f"/api/bills/{i}/approve", json={"reason": "Supplier confirmed"}).status_code == 200
    _, text = report(visitor, i)
    for words in ("Approved", "Reason given: Supplier confirmed", "Error Total", "9,064.00 1,23,456.50"):
        assert words in text


def test_every_kind_of_correction(visitor):
    i = bill_id(visitor, "textiles")
    change(visitor, i, bill_date="2026-12-03", bill_number=None, cgst=None, **{"lines.0.quantity": "7", "lines.0.description": "Blue cloth"})
    visitor.delete(f"/api/bills/{i}/lines/1")
    _, text = report(visitor, i)
    for words in ("02-12-2026 03-12-2026", "Item 1 quantity", "Removed item", "Poly-cotton lining, quantity 80, rate 62.5, amount 5,000.00", "Blue cloth"):
        assert words in text


def test_only_the_taxes_on_the_bill_are_listed(visitor):
    _, text = report(visitor, bill_id(visitor, "textiles"))
    assert "CGST 560.00 SGST 560.00 Total 23,520.00" in text
    assert "IGST" not in text


def test_rejected_bill(visitor):
    i = bill_id(visitor, "foods")
    visitor.post(f"/api/bills/{i}/reject")
    assert "Rejected" in report(visitor, i)[1]


def test_long_and_indian_language_text_and_many_items(visitor):
    i = bill_id(visitor, "textiles")
    change(visitor, i, supplier_name="શ્રી ગણેશ ટેક્સટાઇલ श्री गणेश ₹ " + "x" * 150, **{"lines.0.description": "word " * 35})
    for _ in range(60):
        visitor.post(f"/api/bills/{i}/lines")
    pdf, text = report(visitor, i)
    assert len(pdf.pages) > 1
    assert f"Report page 1 of {len(pdf.pages)}" in text


def test_uploaded_pdf_pages_are_added_at_the_end(visitor, db):
    pdf, text = report(visitor, uploaded(visitor, db, pdf_file(3), "application/pdf"))
    assert len(pdf.pages) == 4
    assert "Report page 1 of 1" in text


def test_uploaded_photo_is_added(visitor, db):
    pdf, _ = report(visitor, uploaded(visitor, db, picture("JPEG", size=(300, 2000)), "image/jpeg"))
    assert [len(p.images) for p in pdf.pages] == [0, 1]


def test_a_damaged_pdf_does_not_stop_the_report(visitor, db):
    _, text = report(visitor, uploaded(visitor, db, b"%PDF-1.7 broken", "application/pdf"))
    assert "could not be added" in text


def test_another_visitor_cannot_get_it(visitor):
    i = bill_id(visitor, "textiles")
    assert new_visitor().get(f"/api/bills/{i}/report.pdf").status_code == 404


def test_unread_bill_has_no_report(visitor, db):
    from app.models import Bill

    i = bill_id(visitor, "textiles")
    db.get(Bill, i).status = "unreadable"
    db.commit()
    assert visitor.get(f"/api/bills/{i}/report.pdf").status_code == 409


@pytest.mark.parametrize("value,shown", [("0", "0.00"), ("999.5", "999.50"), ("1234567.5", "12,34,567.50"), ("-0.4", "-0.40"), ("100000", "1,00,000.00")])
def test_money(value, shown):
    assert money(Decimal(value)) == shown


def test_plain_numbers_and_field_names():
    assert [plain(Decimal(v)) for v in ("10.000", "100", "2.50", "0.00")] == ["10", "100", "2.5", "0"]
    assert [field_name(p) for p in ("total", "lines.0.taxable", "lines.2", "lines")] == ["Total", "Item 1 amount", "Item 3", "Items"]


def test_history_names_each_item_as_it_is_numbered_now():
    from app.models import Correction

    def c(field, old, new):
        return Correction(field=field, old_value=old, new_value=new)

    rows = history([
        c("lines.2.rate", "1", "2"),  # C, will be item 1
        c("lines.0.rate", "3", "4"),  # A, removed later
        c("lines.0", "A", None),
        c("lines.1.rate", "2", "5"),  # C again, one place up
        c("lines.2", None, "Added"),  # D
        c("lines.0", "B", None),
        c("total", "10.00", "20.00"),
    ])
    assert [row[0] for row in rows] == ["Item 1 rate", "Removed item rate", "Removed item", "Item 1 rate", "Item 2", "Removed item", "Total"]
    assert rows[4] == ["Item 2", "-", "Added"]


def test_an_added_item_is_in_the_history(visitor):
    i = bill_id(visitor, "textiles")
    visitor.post(f"/api/bills/{i}/lines")
    assert "Item 3 - Added" in report(visitor, i)[1]
