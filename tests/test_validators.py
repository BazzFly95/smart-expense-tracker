"""Tests for expense_tracker.validators."""

from datetime import date
from decimal import Decimal

import pytest

from expense_tracker.validators import (
    ValidationError,
    parse_amount,
    parse_category,
    parse_date,
    parse_description,
    parse_month,
)

TODAY = date(2026, 12, 14)


# ---------- parse_amount ----------

@pytest.mark.parametrize(
    "text, expected",
    [
        ("12", Decimal("12")),
        ("12.50", Decimal("12.50")),
        ("12,50", Decimal("12.50")),
        ("  7.5  ", Decimal("7.5")),
        ("1000000000", Decimal("1000000000")),
    ],
)
def test_parse_amount_valid(text, expected):
    assert parse_amount(text) == expected


@pytest.mark.parametrize("text, expected", [("12", "12.00"), ("7.5", "7.50"), ("3,25", "3.25")])
def test_parse_amount_always_has_two_decimals(text, expected):
    # Decimal("12") == Decimal("12.00") is True, so we compare the text form.
    assert str(parse_amount(text)) == expected


@pytest.mark.parametrize(
    "text",
    [
        "",          # empty
        "   ",       # only spaces
        "abc",       # not a number
        "-5",        # negative
        "0",         # zero
        "0.00",      # zero with decimals
        "12.345",    # too many decimals
        "1e3",       # scientific notation
        "NaN",       # special Decimal value
        "Infinity",  # special Decimal value
        "1.000,50",  # thousands separator
        "1000000001",  # above the maximum
    ],
)
def test_parse_amount_invalid(text):
    with pytest.raises(ValidationError):
        parse_amount(text)


# ---------- parse_category ----------

def test_parse_category_normalizes_text():
    assert parse_category("  Eating   Out ") == "eating out"


@pytest.mark.parametrize("text", ["", "    ", "x" * 31])
def test_parse_category_invalid(text):
    with pytest.raises(ValidationError):
        parse_category(text)


def test_parse_category_accepts_max_length():
    assert parse_category("x" * 30) == "x" * 30


# ---------- parse_description ----------

def test_parse_description_trims_and_allows_empty():
    assert parse_description("  lunch  ") == "lunch"
    assert parse_description("") == ""


def test_parse_description_too_long():
    with pytest.raises(ValidationError):
        parse_description("x" * 101)


# ---------- parse_date ----------

def test_parse_date_valid():
    assert parse_date("2026-12-01", today=TODAY) == date(2026, 12, 1)


def test_parse_date_empty_means_today():
    assert parse_date("", today=TODAY) == TODAY


def test_parse_date_today_is_allowed():
    assert parse_date("2026-12-14", today=TODAY) == TODAY


@pytest.mark.parametrize("text", ["01-12-2026", "2026/12/01", "2026-13-01", "2026-02-30", "hello"])
def test_parse_date_invalid_format(text):
    with pytest.raises(ValidationError, match="format"):
        parse_date(text, today=TODAY)


def test_parse_date_rejects_future():
    with pytest.raises(ValidationError, match="future"):
        parse_date("2026-12-15", today=TODAY)


# ---------- parse_month ----------

def test_parse_month_valid():
    assert parse_month("2026-03") == (2026, 3)


@pytest.mark.parametrize("text", ["", "2026", "2026-13", "03-2026", "march"])
def test_parse_month_invalid(text):
    with pytest.raises(ValidationError):
        parse_month(text)
