"""Business logic: balance, history, statistics and monthly filtering.

Every function here is "pure": it receives transactions, returns a result,
and never prints, asks for input or touches files. That makes them easy to test.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from expense_tracker.models import Transaction, TransactionType

ZERO = Decimal("0")


@dataclass(frozen=True)
class Totals:
    """Income, expenses and the resulting balance of a group of transactions."""

    income: Decimal
    expenses: Decimal
    balance: Decimal


@dataclass(frozen=True)
class CategoryStat:
    """How much was spent in one category and what share of all expenses it is."""

    category: str
    total: Decimal
    percentage: Decimal  # 0-100, rounded to 1 decimal
    count: int


def calculate_totals(transactions: Iterable[Transaction]) -> Totals:
    """Add up income and expenses. Balance = income - expenses."""
    income = ZERO
    expenses = ZERO
    for transaction in transactions:
        if transaction.type is TransactionType.INCOME:
            income += transaction.amount
        else:
            expenses += transaction.amount
    return Totals(income=income, expenses=expenses, balance=income - expenses)


def sort_by_date(
    transactions: Iterable[Transaction], newest_first: bool = True
) -> list[Transaction]:
    """Return a new list ordered by date.

    Transactions on the same day keep the order they were added in
    (or the reverse order, when newest_first is True).
    """
    items = list(transactions)
    if newest_first:
        # Reverse first so that, within the same day, the last one added comes first.
        return sorted(reversed(items), key=lambda t: t.date, reverse=True)
    return sorted(items, key=lambda t: t.date)


def filter_by_month(
    transactions: Iterable[Transaction], year: int, month: int
) -> list[Transaction]:
    """Keep only the transactions of the given month."""
    return [t for t in transactions if t.date.year == year and t.date.month == month]


def list_months(transactions: Iterable[Transaction]) -> list[tuple[int, int]]:
    """Return the (year, month) pairs that have data, most recent first."""
    months = {(t.date.year, t.date.month) for t in transactions}
    return sorted(months, reverse=True)


def expenses_by_category(transactions: Iterable[Transaction]) -> list[CategoryStat]:
    """Group expenses by category, biggest spending first.

    Income is ignored. Percentages are rounded to 1 decimal, so they may
    not add up to exactly 100.
    """
    totals: dict[str, Decimal] = {}
    counts: dict[str, int] = {}
    for transaction in transactions:
        if transaction.type is not TransactionType.EXPENSE:
            continue
        totals[transaction.category] = totals.get(transaction.category, ZERO) + transaction.amount
        counts[transaction.category] = counts.get(transaction.category, 0) + 1

    grand_total = sum(totals.values(), ZERO)
    stats = [
        CategoryStat(
            category=category,
            total=total,
            percentage=(total / grand_total * 100).quantize(
                Decimal("0.1"), rounding=ROUND_HALF_UP
            ),
            count=counts[category],
        )
        for category, total in totals.items()
    ]
    # Biggest total first; ties are ordered alphabetically so the result is predictable.
    return sorted(stats, key=lambda s: (-s.total, s.category))
