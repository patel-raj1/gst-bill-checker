import pytest

from app.checks.gstin import gstin_problem, state_code


@pytest.mark.parametrize("g", ["24ABCDE1234F1Z6", "27FGHIJ5678K1Z1", "24PQRST4321L1ZS"])
def test_good_numbers(g):
    assert gstin_problem(g) is None


def test_small_letters_and_spaces_are_fine():
    assert gstin_problem(" 24abcde1234f1z6 ") is None


@pytest.mark.parametrize(
    "g,words",
    [
        (None, "GST number is missing"),
        ("", "GST number is missing"),
        ("24ABCDE1234F1Z", "should have 15 characters"),
        ("24ABCDE1234F1Z7", "check digit is wrong"),
        ("00ABCDE1234F1Z6", "state code 00 does not exist"),
        ("2412CDE1234F1Z6", "layout is wrong"),
        ("२४ABCDE1234F1Z6", "layout is wrong"),
    ],
)
def test_bad_numbers(g, words):
    assert words in gstin_problem(g)


def test_state_code():
    assert state_code(" 27fghij5678k1z1") == "27"
