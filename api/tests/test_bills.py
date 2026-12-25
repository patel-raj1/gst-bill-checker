import json
from pathlib import Path

import pytest
from sqlalchemy import select

from app.models import Correction

SAMPLES = [s["name"] for s in json.loads(Path("samples/samples.json").read_text(encoding="utf-8"))]


def bill_id(visitor, name):
    return visitor.get("/api/bills").json()[SAMPLES.index(name)]["id"]


def fields(bill):
    return {(p["field"], p["level"]) for p in bill["problems"]}


@pytest.mark.parametrize(
    "name,expected",
    [
        ("textiles", set()),
        ("hardware", set()),
        ("office", set()),
        ("foods", set()),
        ("electricals", set()),
        ("wrong-total", {("total", "error")}),
        ("wrong-gst-number", {("supplier_gstin", "error")}),
        ("wrong-kind-of-tax", {("igst", "error")}),
        ("old-tax-rate", {("lines.0.tax_rate", "warning")}),
        ("entered-twice", {("bill_number", "error")}),
    ],
)
def test_each_sample_shows_exactly_its_own_problem(visitor, name, expected):
    assert fields(visitor.get(f"/api/bills/{bill_id(visitor, name)}").json()) == expected


def test_samples_do_not_grow_old(visitor, monkeypatch):
    """Samples are checked as of the day they were made, so the demo stays the same next year."""
    from datetime import date

    import app.routes.bills as routes

    monkeypatch.setattr(routes, "today", lambda: date(2028, 1, 1))
    assert visitor.get(f"/api/bills/{bill_id(visitor, 'textiles')}").json()["problems"] == []


def test_money_is_sent_as_text(visitor):
    bill = visitor.get(f"/api/bills/{bill_id(visitor, 'textiles')}").json()
    assert bill["data"]["total"] == "23520.00"


def test_image(visitor):
    r = visitor.get(f"/api/bills/{bill_id(visitor, 'textiles')}/image")
    assert r.status_code == 200
    assert r.headers["content-type"] == "image/png"
    assert r.headers["x-content-type-options"] == "nosniff"


def test_correction_clears_the_problem_and_is_recorded(visitor, db):
    i = bill_id(visitor, "wrong-total")
    r = visitor.patch(f"/api/bills/{i}", json={"changes": {"total": "8,614"}})
    assert r.status_code == 200
    assert r.json()["problems"] == []
    saved = db.scalars(select(Correction).where(Correction.bill_id == i)).one()
    assert (saved.field, saved.old_value, saved.new_value) == ("total", "9064.00", "8614.00")


def test_saving_the_same_value_records_nothing(visitor, db):
    i = bill_id(visitor, "textiles")
    visitor.patch(f"/api/bills/{i}", json={"changes": {"total": "23,520"}})
    assert db.scalars(select(Correction).where(Correction.bill_id == i)).all() == []


@pytest.mark.parametrize("typed,saved", [("1,00,000.50", "100000.50"), ("Rs 500", "500.00"), ("₹ 1,200.5", "1200.50"), ("500/-", "500.00"), (".50", "0.50"), ("", None), (None, None)])
def test_amounts_as_people_type_them(visitor, typed, saved):
    r = visitor.patch(f"/api/bills/{bill_id(visitor, 'textiles')}", json={"changes": {"total": typed}})
    assert r.json()["data"]["total"] == saved


@pytest.mark.parametrize(
    "field,value",
    [
        ("total", "abc"), ("total", "NaN"), ("total", "1e9"), ("total", "9" * 20), ("total", "٣"), ("lines.0.quantity", "ten"),
        ("bill_date", "31/31/2026"), ("bill_date", "0001-01-01"), ("place_of_supply", "00"), ("lines.0.tax_rate", "5000"),
        ("bill_number", "x" * 500),
    ],
)
def test_bad_values_name_the_field(visitor, field, value):
    r = visitor.patch(f"/api/bills/{bill_id(visitor, 'textiles')}", json={"changes": {field: value}})
    assert r.status_code == 422
    assert r.json()["detail"]["field"] == field
    assert r.json()["detail"]["message"]


@pytest.mark.parametrize("field", ["status", "id", "workspace_id", "lines", "lines.9.taxable", "lines.x.taxable", "lines.0.id", "lines.-1.taxable"])
def test_only_bill_fields_can_be_changed(visitor, field):
    r = visitor.patch(f"/api/bills/{bill_id(visitor, 'textiles')}", json={"changes": {field: "1"}})
    assert r.status_code == 422


def test_one_bad_field_saves_nothing(visitor):
    i = bill_id(visitor, "textiles")
    visitor.patch(f"/api/bills/{i}", json={"changes": {"supplier_name": "Changed", "total": "abc"}})
    assert visitor.get(f"/api/bills/{i}").json()["data"]["supplier_name"] == "Shree Demo Textiles"


def test_control_characters_are_removed(visitor):
    r = visitor.patch(f"/api/bills/{bill_id(visitor, 'textiles')}", json={"changes": {"supplier_name": "A\u0000B\u0007C"}})
    assert r.json()["data"]["supplier_name"] == "ABC"


def test_add_and_remove_a_line(visitor):
    i = bill_id(visitor, "textiles")
    added = visitor.post(f"/api/bills/{i}/lines").json()
    assert len(added["data"]["lines"]) == 3
    assert ("lines.2.taxable", "error") in fields(added)
    removed = visitor.delete(f"/api/bills/{i}/lines/2").json()
    assert removed["problems"] == []
    assert visitor.delete(f"/api/bills/{i}/lines/7").status_code == 404


def test_removing_the_first_line_keeps_the_order(visitor):
    i = bill_id(visitor, "hardware")
    before = [line["description"] for line in visitor.get(f"/api/bills/{i}").json()["data"]["lines"]]
    after = visitor.delete(f"/api/bills/{i}/lines/0").json()["data"]["lines"]
    assert [line["description"] for line in after] == before[1:]


def test_approve_with_an_open_error_needs_a_reason(visitor):
    i = bill_id(visitor, "wrong-total")
    assert visitor.post(f"/api/bills/{i}/approve", json={}).status_code == 409
    assert visitor.post(f"/api/bills/{i}/approve", json={"reason": "   "}).status_code == 409
    r = visitor.post(f"/api/bills/{i}/approve", json={"reason": "Supplier confirmed by phone"})
    assert r.status_code == 200
    assert (r.json()["status"], r.json()["approve_reason"]) == ("approved", "Supplier confirmed by phone")


def test_a_warning_does_not_need_a_reason(visitor):
    assert visitor.post(f"/api/bills/{bill_id(visitor, 'old-tax-rate')}/approve", json={}).status_code == 200


def test_approving_twice_changes_nothing_the_second_time(visitor):
    i = bill_id(visitor, "wrong-total")
    first = visitor.post(f"/api/bills/{i}/approve", json={"reason": "first"})
    second = visitor.post(f"/api/bills/{i}/approve", json={"reason": "second"})
    assert (first.status_code, second.status_code) == (200, 200)
    assert second.json()["approve_reason"] == "first"


def test_a_decided_bill_cannot_change(visitor):
    i = bill_id(visitor, "textiles")
    visitor.post(f"/api/bills/{i}/approve", json={})
    assert visitor.patch(f"/api/bills/{i}", json={"changes": {"total": "1"}}).status_code == 409
    assert visitor.post(f"/api/bills/{i}/lines").status_code == 409
    assert visitor.post(f"/api/bills/{i}/reject").status_code == 409


def test_rejected_bills_do_not_count_as_duplicates(visitor):
    first, copy = bill_id(visitor, "textiles"), bill_id(visitor, "entered-twice")
    assert visitor.post(f"/api/bills/{first}/reject").status_code == 200
    assert visitor.get(f"/api/bills/{copy}").json()["problems"] == []


def test_the_first_copy_is_flagged_once_the_second_is_approved(visitor):
    first, copy = bill_id(visitor, "textiles"), bill_id(visitor, "entered-twice")
    visitor.post(f"/api/bills/{copy}/approve", json={"reason": "clearer copy"})
    assert fields(visitor.get(f"/api/bills/{first}").json()) == {("bill_number", "error")}


def test_list_counts_problems(visitor):
    row = visitor.get("/api/bills").json()[SAMPLES.index("wrong-total")]
    assert (row["supplier_name"], row["total"], row["errors"], row["warnings"]) == ("Sample Hardware Mart", "9064.00", 1, 0)


def test_percentage_as_an_amount_is_refused(visitor):
    r = visitor.patch(f"/api/bills/{bill_id(visitor, 'textiles')}", json={"changes": {"lines.0.discount": "10%"}})
    assert r.status_code == 422


def test_an_old_tab_cannot_change_the_wrong_item(visitor):
    i = bill_id(visitor, "hardware")
    old_tab = visitor.get(f"/api/bills/{i}").json()
    visitor.delete(f"/api/bills/{i}/lines/0", params={"version": old_tab["version"]})
    latest = visitor.get(f"/api/bills/{i}").json()
    seen = {"version": old_tab["version"]}
    for r in (
        visitor.patch(f"/api/bills/{i}", params=seen, json={"changes": {"lines.1.quantity": "99"}}),
        visitor.delete(f"/api/bills/{i}/lines/1", params=seen),
        visitor.post(f"/api/bills/{i}/lines", params=seen),
        visitor.post(f"/api/bills/{i}/approve", params=seen, json={"reason": "x"}),
        visitor.post(f"/api/bills/{i}/reject", params=seen),
    ):
        assert r.status_code == 409
        assert "another tab" in r.json()["detail"]
    assert visitor.get(f"/api/bills/{i}").json() == latest


def test_one_tab_can_make_many_changes(visitor):
    """The version in each answer fits the next request, whatever way a number was typed."""
    i = bill_id(visitor, "hardware")
    bill = visitor.get(f"/api/bills/{i}").json()
    for changes in ({"lines.0.quantity": "7"}, {"lines.0.rate": "38.5"}, {"total": "0"}, {"total": None}, {"bill_date": "2026-12-05"}, {"supplier_name": "श्री"}):
        r = visitor.patch(f"/api/bills/{i}", params={"version": bill["version"]}, json={"changes": changes})
        assert r.status_code == 200, r.text
        bill = r.json()
        assert visitor.get(f"/api/bills/{i}").json()["version"] == bill["version"]
    assert visitor.post(f"/api/bills/{i}/approve", params={"version": bill["version"]}, json={"reason": "ok"}).status_code == 200


def test_a_double_click_on_approve_is_not_an_error(visitor):
    i = bill_id(visitor, "textiles")
    seen = {"version": visitor.get(f"/api/bills/{i}").json()["version"]}
    assert [visitor.post(f"/api/bills/{i}/approve", params=seen, json={}).status_code for _ in range(2)] == [200, 200]


@pytest.mark.parametrize("i", ["0", "-1", "99999999999999999999"])
def test_an_impossible_bill_number_in_the_address(visitor, i):
    assert visitor.get(f"/api/bills/{i}").status_code == 422


@pytest.mark.parametrize("typed", ["1.250,50", "1,2,3", "12,34", "1,250,50", "1,250.50,1"])
def test_odd_commas_are_refused(visitor, typed):
    r = visitor.patch(f"/api/bills/{bill_id(visitor, 'textiles')}", json={"changes": {"total": typed}})
    assert r.status_code == 422
    assert "commas" in r.json()["detail"]["message"]


@pytest.mark.parametrize("typed,saved", [("12,34,567.50", "1234567.50"), ("1,234,567", "1234567.00"), ("(1,250.00)", "-1250.00"), ("Rs. 1,250/-", "1250.00")])
def test_good_commas_are_accepted(visitor, typed, saved):
    r = visitor.patch(f"/api/bills/{bill_id(visitor, 'textiles')}", json={"changes": {"total": typed}})
    assert r.json()["data"]["total"] == saved


@pytest.mark.parametrize("typed,code", [("100k", 422), ("2 lakh", 422), ("1.5 Cr.", 422), ("100 kg", 200), ("5 cm", 200), ("10 m", 200), ("84/ltr", 200)])
def test_words_that_change_the_amount_are_not_units(visitor, typed, code):
    r = visitor.patch(f"/api/bills/{bill_id(visitor, 'textiles')}", json={"changes": {"lines.0.rate": typed}})
    assert r.status_code == code


@pytest.mark.parametrize("typed,saved", [("Cotton\ncloth", "Cotton cloth"), ("Shree\u00a0Demo", "Shree Demo"), ("A \r\n\t B", "A B"), ("क्\u200dष", "क्\u200dष"), ("AB\u200dC\u200b", "ABC")])
def test_words_stay_apart_and_indian_letters_stay_joined(visitor, typed, saved):
    r = visitor.patch(f"/api/bills/{bill_id(visitor, 'textiles')}", json={"changes": {"supplier_name": typed}})
    assert r.json()["data"]["supplier_name"] == saved


def test_clearing_the_date_does_not_hide_a_duplicate(visitor):
    i = bill_id(visitor, "entered-twice")
    visitor.patch(f"/api/bills/{i}", json={"changes": {"bill_date": None}})
    assert visitor.post(f"/api/bills/{i}/approve", json={}).status_code == 409
