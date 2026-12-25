from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select

from app.models import Bill, BillLine, Correction, Workspace
from app.workspaces import create_workspace, delete_expired
from tests.conftest import new_visitor

NOW = datetime(2026, 12, 23, 12, 0, tzinfo=timezone.utc)


def test_new_workspace_has_ten_bills_to_check_and_four_decided(visitor):
    bills = visitor.get("/api/bills").json()
    assert [b["status"] for b in bills] == ["needs_review"] * 10 + ["approved"] * 3 + ["rejected"]


def test_decided_samples_show_a_correction_and_a_reason(visitor, db):
    clean, corrected, reason, rejected = [visitor.get(f"/api/bills/{b['id']}").json() for b in visitor.get("/api/bills").json()[10:]]
    assert clean["problems"] == corrected["problems"] == []
    saved = db.scalars(select(Correction)).one()
    assert (saved.bill_id, saved.field, saved.old_value, saved.new_value) == (corrected["id"], "lines.0.quantity", "48", "45.000")
    assert "35 off" in reason["approve_reason"]
    assert [p["field"] for p in reason["problems"]] == ["total"]
    assert [p["field"] for p in rejected["problems"]] == ["igst"]


def test_unknown_or_missing_token(client):
    assert client.get("/api/bills").status_code == 401
    assert client.get("/api/bills", headers={"X-Workspace": "nope"}).status_code == 401


def test_other_visitors_cannot_see_my_bill():
    mine, other = new_visitor(), new_visitor()
    bill_id = mine.get("/api/bills").json()[0]["id"]
    assert mine.get(f"/api/bills/{bill_id}").status_code == 200
    for r in (
        other.get(f"/api/bills/{bill_id}"),
        other.get(f"/api/bills/{bill_id}/image"),
        other.patch(f"/api/bills/{bill_id}", json={"changes": {"total": "1"}}),
        other.post(f"/api/bills/{bill_id}/approve", json={}),
        other.post(f"/api/bills/{bill_id}/reject"),
        other.post(f"/api/bills/{bill_id}/retry"),
        other.post(f"/api/bills/{bill_id}/lines"),
        other.delete(f"/api/bills/{bill_id}/lines/0"),
    ):
        assert r.status_code == 404


def test_old_workspaces_are_deleted_with_their_bills(db):
    old, fresh = create_workspace(db), create_workspace(db)
    old.created_at = NOW - timedelta(hours=24, minutes=1)
    fresh.created_at = NOW - timedelta(hours=23)
    db.commit()
    fresh_id = fresh.id

    assert delete_expired(db, NOW) == 1

    assert db.scalars(select(Workspace.id)).all() == [fresh_id]
    assert db.scalar(select(func.count()).select_from(Bill)) == 14
    assert db.scalar(select(func.count()).select_from(BillLine).join(Bill)) == db.scalar(select(func.count()).select_from(BillLine))


def test_expired_token_stops_working_even_before_it_is_deleted(visitor, db):
    ws = db.scalars(select(Workspace)).one()
    ws.created_at = datetime.now(timezone.utc) - timedelta(hours=25)
    db.commit()
    assert visitor.get("/api/bills").status_code == 401
