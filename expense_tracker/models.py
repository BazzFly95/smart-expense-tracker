"""Data models for the expense tracker.

A Transaction represents a single movement of money: either an income
(money coming in) or an expense (money going out).
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum


class TransactionType(Enum):
    """The two kinds of transactions the app supports."""

    INCOME = "income"
    EXPENSE = "expense"


@dataclass(frozen=True)
class Transaction:
    """A single income or expense.

    Attributes:
        type: Whether the money comes in (INCOME) or goes out (EXPENSE).
        amount: Always a positive number. The type decides the sign.
        category: A label such as "food" or "salary".
        date: The day the transaction happened.
        description: Optional free text.
    """

    type: TransactionType
    amount: Decimal
    category: str
    date: date
    description: str = ""

    def __post_init__(self) -> None:
        """Reject impossible transactions right when they are created."""
        if not isinstance(self.type, TransactionType):
            raise TypeError("type must be a TransactionType")
        if not isinstance(self.amount, Decimal):
            raise TypeError("amount must be a Decimal")
        if self.amount <= 0:
            raise ValueError("amount must be greater than zero")
        if not self.category.strip():
            raise ValueError("category cannot be empty")

    @property
    def signed_amount(self) -> Decimal:
        """Return the amount with its sign: positive for income, negative for expense."""
        if self.type is TransactionType.INCOME:
            return self.amount
        return -self.amount
