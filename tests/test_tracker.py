"""Tests for expense_tracker.tracker."""

from datetime import date
from decimal import Decimal

from expense_tracker.models import Transaction, TransactionType
from expense_tracker.tracker import (
    CategoryStat,
    Totals,
    calculate_totals,
    expenses_by_category,
    filter_by_month,
    list_months,
    sort_by_date,
)

INCOME = TransactionType.INCOME
EXPENSE = TransactionType.EXPENSE


def tx(kind, amount, category, day, description=""):
    """Short helper to build transactions in a readable way."""
    return Transaction(kind, Decimal(amount), category, day, description)


SALARY = tx(INCOME, "1000.00", "salary", date(2026, 11, 30))
RENT = tx(EXPENSE, "400.00", "home", date(2026, 12, 1))
LUNCH = tx(EXPENSE, "15.50", "food", date(2026, 12, 3))
DINNER = tx(EXPENSE, "34.50", "food", date(2026, 12, 3))
BUS = tx(EXPENSE, "50.00", "transport", date(2026, 11, 15))
GIFT = tx(INCOME, "100.00", "gift", date(2025, 12, 24))

ALL = [SALARY, RENT, LUNCH, DINNER, BUS, GIFT]


# ---------- calculate_totals ----------

def test_totals_of_empty_list_are_zero():
    assert calculate_totals([]) == Totals(Decimal("0"), Decimal("0"), Decimal("0"))


def test_totals_with_income_and_expenses():
    totals = calculate_totals(ALL)
    assert totals.income == Decimal("1100.00")
    assert totals.expenses == Decimal("500.00")
    assert totals.balance == Decimal("600.00")


def test_balance_can_be_negative():
    assert calculate_totals([RENT]).balance == Decimal("-400.00")


def test_decimal_avoids_float_errors():
    # With floats, 0.1 + 0.2 - 0.3 would not be exactly 0.
    items = [tx(INCOME, "0.10", "a", date(2026, 1, 1)),
             tx(INCOME, "0.20", "a", date(2026, 1, 1)),
             tx(EXPENSE, "0.30", "a", date(2026, 1, 1))]
    assert calculate_totals(items).balance == Decimal("0")


# ---------- sort_by_date ----------

def test_sort_newest_first():
    assert sort_by_date(ALL) == [DINNER, LUNCH, RENT, SALARY, BUS, GIFT]


def test_sort_oldest_first():
    assert sort_by_date(ALL, newest_first=False) == [GIFT, BUS, SALARY, RENT, LUNCH, DINNER]


def test_same_day_keeps_insertion_order():
    # LUNCH was added before DINNER, both on 2026-12-03.
    assert sort_by_date([LUNCH, DINNER], newest_first=False) == [LUNCH, DINNER]
    assert sort_by_date([LUNCH, DINNER], newest_first=True) == [DINNER, LUNCH]


def test_sort_does_not_modify_original_list():
    original = list(ALL)
    sort_by_date(ALL)
    assert ALL == original


# ---------- filter_by_month ----------

def test_filter_by_month():
    assert filter_by_month(ALL, 2026, 12) == [RENT, LUNCH, DINNER]


def test_filter_by_month_checks_year_too():
    # December 2025 must not be mixed with December 2026.
    assert filter_by_month(ALL, 2025, 12) == [GIFT]


def test_filter_by_month_without_data():
    assert filter_by_month(ALL, 2020, 1) == []


# ---------- list_months ----------

def test_list_months_unique_and_recent_first():
    assert list_months(ALL) == [(2026, 12), (2026, 11), (2025, 12)]


def test_list_months_empty():
    assert list_months([]) == []


# ---------- expenses_by_category ----------

def test_expenses_by_category():
    stats = expenses_by_category(ALL)
    assert stats == [
        CategoryStat("home", Decimal("400.00"), Decimal("80.0"), 1),
        CategoryStat("food", Decimal("50.00"), Decimal("10.0"), 2),
        CategoryStat("transport", Decimal("50.00"), Decimal("10.0"), 1),
    ]


def test_expenses_by_category_ignores_income():
    assert expenses_by_category([SALARY, GIFT]) == []


def test_expenses_by_category_empty():
    assert expenses_by_category([]) == []


def test_percentages_are_rounded_half_up():
    # 1/3 = 33.333...% and 2/3 = 66.666...%
    items = [tx(EXPENSE, "1", "a", date(2026, 1, 1)),
             tx(EXPENSE, "2", "b", date(2026, 1, 1))]
    stats = expenses_by_category(items)
    assert [s.percentage for s in stats] == [Decimal("66.7"), Decimal("33.3")]
