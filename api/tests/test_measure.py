from decimal import Decimal as D

from tests.factories import good_bill
from tools.measure import report, score


def test_the_same_bill_is_all_right():
    assert all(score(good_bill(), good_bill()).values())


def test_equal_amounts_written_differently_match():
    assert score(good_bill(total=D("10500")), good_bill(total=D("10500.00")))["total"]


def test_names_ignore_case_and_extra_spaces():
    assert score(good_bill(), good_bill(supplier_name="SHREE  demo textiles "))["supplier_name"]


def test_an_empty_answer_is_wrong_and_so_is_an_invented_one():
    assert not score(good_bill(), good_bill(total=None))["total"]
    assert not score(good_bill(igst=None), good_bill(igst=D("5")))["igst"]


def test_missing_and_extra_lines_count():
    two = good_bill()
    two.lines = two.lines * 2
    missing = score(two, good_bill())
    assert not missing["line_count"]
    assert not missing["lines.1.taxable"]
    assert not score(good_bill(), two)["line_count"]


def test_a_bill_that_was_not_read_is_all_wrong():
    assert not any(score(good_bill(), None).values())


def test_report_shows_every_failure():
    text = report("some-model", "2026-12-23", {"clean-01": (good_bill(), good_bill(total=D("1"))), "tilted-01": (good_bill(), good_bill())})
    assert "2 bills" in text
    assert "| total | 1 of 2 |" in text
    assert "clean-01: total. Printed: 10500. Read: 1." in text
    assert "| tilted | 1 | 1 |" in text
