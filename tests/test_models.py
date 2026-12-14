"""Tests for expense_tracker.models."""

from dataclasses import FrozenInstanceError
from datetime import date
from decimal import Decimal

import pytest

from expense_tracker.models import Transaction, TransactionType


def make_transaction(**overrides) -> Transaction:
    """Build a valid transaction, letting each test change only what it needs."""
    data = {
        "type": TransactionType.EXPENSE,
        "amount": Decimal("10.50"),
        "category": "food",
        "date": date(2026, 12, 1),
        "description": "lunch",
    }
    data.update(overrides)
    return Transaction(**data)


def test_create_valid_transaction():
    t = make_transaction()
    assert t.type is TransactionType.EXPENSE
    assert t.amount == Decimal("10.50")
    assert t.category == "food"
    assert t.date == date(2026, 12, 1)
    assert t.description == "lunch"


def test_description_is_optional():
    t = Transaction(TransactionType.INCOME, Decimal("100"), "salary", date(2026, 12, 1))
    assert t.description == ""


def test_signed_amount_is_positive_for_income():
    t = make_transaction(type=TransactionType.INCOME, amount=Decimal("500"))
    assert t.signed_amount == Decimal("500")


def test_signed_amount_is_negative_for_expense():
    t = make_transaction(type=TransactionType.EXPENSE, amount=Decimal("20"))
    assert t.signed_amount == Decimal("-20")


@pytest.mark.parametrize("bad_amount", [Decimal("0"), Decimal("-5")])
def test_amount_must_be_positive(bad_amount):
    with pytest.raises(ValueError, match="greater than zero"):
        make_transaction(amount=bad_amount)


def test_amount_must_be_decimal():
    with pytest.raises(TypeError, match="Decimal"):
        make_transaction(amount=10.5)


def test_type_must_be_transaction_type():
    with pytest.raises(TypeError, match="TransactionType"):
        make_transaction(type="expense")


@pytest.mark.parametrize("bad_category", ["", "   "])
def test_category_cannot_be_empty(bad_category):
    with pytest.raises(ValueError, match="category"):
        make_transaction(category=bad_category)


def test_transaction_is_immutable():
    t = make_transaction()
    with pytest.raises(FrozenInstanceError):
        t.amount = Decimal("999")
