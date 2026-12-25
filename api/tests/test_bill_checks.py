from datetime import date
from decimal import Decimal as D

from app.checks.bill import duplicate_key, financial_year, run_checks
from app.checks.rates import allowed_rates
from tests.factories import TODAY, good_bill


def problems(bill, seen=frozenset()):
    return {(p.field, p.level): p.message for p in run_checks(bill, TODAY, set(seen))}


def test_good_bill():
    assert run_checks(good_bill(), TODAY, set()) == []


def test_total():
    found = problems(good_bill(total=D("10600")))
    assert found == {("total", "error"): "Total should be 10,500.00, the bill says 10,600.00"}


def test_big_amounts_use_indian_commas():
    bill = good_bill(line=dict(rate=D("20000"), taxable=D("200000")), taxable=D("200000"),
                     cgst=D("5000"), sgst=D("5000"), total=D("200000"))
    assert problems(bill)[("total", "error")] == "Total should be 2,10,000.00, the bill says 2,00,000.00"


def test_rounding():
    assert problems(good_bill(total=D("10500.60"))) == {}


def test_round_off_counts():
    bill = good_bill(line=dict(rate=D("999.94"), taxable=D("9999.40")), taxable=D("9999.40"),
                     cgst=D("249.99"), sgst=D("249.99"), round_off=D("0.62"), total=D("10500"))
    assert problems(bill) == {}


def test_line_math():
    assert ("lines.0.taxable", "error") in problems(good_bill(line=dict(taxable=D("9000"))))


def test_lines_must_add_up_to_the_taxable_amount():
    bill = good_bill(taxable=D("12000"), cgst=D("300"), sgst=D("300"), total=D("12600"))
    assert list(problems(bill)) == [("taxable", "warning")]


def test_tax_amount_must_match_the_rate():
    bill = good_bill(cgst=D("900"), sgst=D("900"), total=D("11800"))
    assert ("cgst", "error") in problems(bill)


def test_discount():
    bill = good_bill(line=dict(discount=D("500"), taxable=D("9500")), taxable=D("9500"),
                     cgst=D("237.50"), sgst=D("237.50"), total=D("9975"))
    assert problems(bill) == {}


def test_wrong_tax_type_between_states():
    found = problems(good_bill(supplier_gstin="27FGHIJ5678K1Z1"))
    assert list(found) == [("igst", "error")]


def test_igst_inside_one_state():
    found = problems(good_bill(cgst=None, sgst=None, igst=D("500")))
    assert list(found) == [("igst", "error")]


def test_igst_between_states_is_fine():
    bill = good_bill(supplier_gstin="27FGHIJ5678K1Z1", cgst=None, sgst=None, igst=D("500"))
    assert problems(bill) == {}


def test_place_of_supply_wins_over_buyer_state():
    bill = good_bill(place_of_supply="27", cgst=None, sgst=None, igst=D("500"))
    assert problems(bill) == {}


def test_unequal_halves():
    found = problems(good_bill(cgst=D("300"), sgst=D("200")))
    assert list(found) == [("cgst", "error")]


def test_no_buyer_gstin():
    assert set(problems(good_bill(buyer_gstin=None))) == {("buyer_gstin", "warning"), ("place_of_supply", "warning")}


def test_old_rate():
    bill = good_bill(line=dict(tax_rate=D("12")), cgst=D("600"), sgst=D("600"), total=D("11200"))
    assert list(problems(bill)) == [("lines.0.tax_rate", "warning")]


def bill_at_28_percent(on):
    return good_bill(bill_date=on, line=dict(tax_rate=D("28")), cgst=D("1400"), sgst=D("1400"), total=D("12800"))


def test_28_percent_was_only_for_tobacco_until_january_2026():
    message = problems(bill_at_28_percent(date(2026, 1, 31)))[("lines.0.tax_rate", "warning")]
    assert message == "On this date 28% applied only to a few goods such as tobacco"


def test_28_percent_ended_on_1_february_2026():
    message = problems(bill_at_28_percent(date(2026, 2, 1)))[("lines.0.tax_rate", "warning")]
    assert message == "28% is not a GST rate on 01-02-2026"


def test_rates_change_on_22_september_2025():
    assert D("12") in allowed_rates(date(2025, 9, 21))
    assert D("12") not in allowed_rates(date(2025, 9, 22))
    assert D("40") in allowed_rates(date(2025, 9, 22))


def test_duplicate_even_when_typed_differently():
    key = duplicate_key(good_bill(bill_number="inv 001"))
    assert list(problems(good_bill(), {key})) == [("bill_number", "error")]


def test_same_number_next_financial_year_is_not_a_duplicate():
    assert duplicate_key(good_bill()) != duplicate_key(good_bill(bill_date=date(2027, 4, 1)))


def test_future_date():
    assert list(problems(good_bill(bill_date=date(2026, 12, 24)))) == [("bill_date", "warning")]


def test_last_year():
    assert list(problems(good_bill(bill_date=date(2026, 3, 31)))) == [("bill_date", "warning")]


def test_unread_total():
    assert problems(good_bill(total=None)) == {("total", "error"): "Could not read this"}


def test_unread_line_amount():
    found = problems(good_bill(line=dict(quantity=None)))
    assert found == {("lines.0.quantity", "error"): "Could not read this"}


def test_no_tax_amounts_at_all():
    found = problems(good_bill(cgst=None, sgst=None, total=D("10000")))
    assert ("cgst", "error") in found


def test_tax_free_bill_is_fine():
    bill = good_bill(line=dict(tax_rate=D("0")), cgst=None, sgst=None, total=D("10000"))
    assert problems(bill) == {}


def test_no_lines():
    assert ("lines", "error") in problems(good_bill(lines=[]))


def test_everything_unread_does_not_crash():
    bill = good_bill(supplier_name=None, supplier_gstin=None, buyer_gstin=None, bill_number=None,
                     bill_date=None, lines=[], taxable=None, cgst=None, sgst=None, total=None)
    assert len(run_checks(bill, TODAY, set())) >= 6


def test_financial_year():
    assert financial_year(date(2026, 3, 31)) == "2025-26"
    assert financial_year(date(2026, 4, 1)) == "2026-27"


def test_whole_bill_discount_or_freight_is_only_a_warning():
    discount = good_bill(taxable=D("9000"), cgst=D("225"), sgst=D("225"), total=D("9450"))
    freight = good_bill(taxable=D("10800"), cgst=D("270"), sgst=D("270"), total=D("11340"))
    assert list(problems(discount)) == list(problems(freight)) == [("taxable", "warning")]


def test_wrong_tax_is_still_found_when_the_whole_bill_has_a_discount():
    bill = good_bill(taxable=D("9000"), cgst=D("900"), sgst=D("900"), total=D("10800"))
    assert ("cgst", "error") in problems(bill)


def test_service_line_with_only_an_amount():
    assert list(problems(good_bill(line=dict(quantity=None, rate=None)))) == [("lines.0.quantity", "warning")]


def test_item_without_a_printed_rate():
    assert list(problems(good_bill(line=dict(tax_rate=None)))) == [("lines.0.tax_rate", "warning")]


def test_different_bill_numbers_are_not_mixed_up():
    assert duplicate_key(good_bill(bill_number="1/12")) != duplicate_key(good_bill(bill_number="11/2"))
    assert duplicate_key(good_bill(bill_number="INV001")) == duplicate_key(good_bill(bill_number="inv-001"))


def test_a_value_that_was_not_understood_is_flagged_until_it_is_filled():
    unread = {"round_off": "about 1"}
    assert problems(good_bill(unread=unread))[("round_off", "warning")] == 'The bill shows "about 1", which was not understood'
    assert problems(good_bill(unread=unread, round_off=D("0"))) == {}


def test_a_large_round_off_does_not_hide_a_wrong_total():
    assert list(problems(good_bill(round_off=D("450"), total=D("10950")))) == [("round_off", "error")]
    assert list(problems(good_bill(round_off=D("-450"), total=D("10050")))) == [("round_off", "error")]
    assert problems(good_bill(round_off=D("-1"), total=D("10499"))) == {}


def test_a_duplicate_is_found_without_a_date():
    seen, no_date = {duplicate_key(good_bill())}, good_bill(bill_date=None)
    assert "year was not compared" in problems(no_date, seen)[("bill_number", "error")]
    assert "year was not compared" in problems(good_bill(), {duplicate_key(no_date)})[("bill_number", "error")]
    assert ("bill_number", "error") not in problems(good_bill(bill_number="INV-002", bill_date=None), seen)


def test_bill_numbers_in_indian_letters_are_compared():
    key = lambda number: duplicate_key(good_bill(bill_number=number))  # noqa: E731
    assert key("बिल १२") == key("बिल-12")
    assert key("बिल 12") != key("बोल 12")
    assert key("બિલ") is not None


def test_a_credit_note_is_not_passed_as_a_bill():
    bill = good_bill(line=dict(quantity=D(-10), taxable=D(-10000)), taxable=D(-10000), cgst=D(-250), sgst=D(-250), total=D(-10500))
    found = problems(bill)
    assert "credit note" in found[("total", "error")]
    assert ("lines.0.quantity", "error") in found


def test_a_zero_bill_and_a_negative_discount():
    zero = good_bill(line=dict(quantity=D(0), rate=D(0), taxable=D(0)), taxable=D(0), cgst=D(0), sgst=D(0), total=D(0))
    assert list(problems(zero)) == [("total", "error")]
    assert list(problems(good_bill(line=dict(rate=D(900), discount=D(-1000))))) == [("lines.0.discount", "error")]


def test_supplier_and_buyer_cannot_be_the_same():
    assert list(problems(good_bill(buyer_gstin="24abcde1234f1z6"))) == [("buyer_gstin", "error")]
