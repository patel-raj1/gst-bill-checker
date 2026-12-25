import io
from datetime import datetime

from openpyxl import load_workbook
from sqlalchemy import update

from app.models import Bill
from tests.test_bills import bill_id


def export(visitor):
    r = visitor.get("/api/export.xlsx")
    assert r.status_code == 200
    return load_workbook(io.BytesIO(r.content))


def test_nothing_approved_yet(visitor, db):
    db.execute(update(Bill).values(status="needs_review"))
    db.commit()
    r = visitor.get("/api/export.xlsx")
    assert (r.status_code, r.json()["detail"]) == (409, "Approve a bill first")


def test_only_approved_bills_with_real_numbers_and_dates(visitor):
    visitor.post(f"/api/bills/{bill_id(visitor, 'textiles')}/approve", json={})
    visitor.post(f"/api/bills/{bill_id(visitor, 'foods')}/reject")
    book = export(visitor)
    assert book.sheetnames == ["Bills", "Lines"]
    rows = [dict(zip([c.value for c in book["Bills"][1]], [c.value for c in row])) for row in book["Bills"].iter_rows(min_row=2)]
    assert [r["Bill number"] for r in rows] == ["ST/26-27/118", "ST/26-27/094", "EOS/2178", "DE-26-3274"]
    assert rows[0]["Supplier"] == "Shree Demo Textiles"
    assert rows[0]["Total"] == 23520
    assert rows[0]["Bill date"] == datetime(2026, 12, 2)
    assert book["Lines"].max_row == 1 + 2 + 2 + 2 + 1


def test_text_that_looks_like_a_formula_stays_text(visitor):
    i = bill_id(visitor, "textiles")
    visitor.patch(f"/api/bills/{i}", json={"changes": {"supplier_name": "=1+1"}})
    visitor.post(f"/api/bills/{i}/approve", json={})
    cell = export(visitor)["Bills"]["A2"]
    assert (cell.value, cell.data_type) == ("=1+1", "s")
