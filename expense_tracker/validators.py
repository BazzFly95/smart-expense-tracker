"""Validation of user input.

Every function here receives raw text typed by the user and returns a clean
value ready to use, or raises ValidationError with a friendly message.
None of these functions print or ask anything: that is the CLI's job.
"""

import re
from datetime import date, datetime
from decimal import Decimal

MAX_AMOUNT = Decimal("1000000000")  # 1 billion: protects against typos
MAX_CATEGORY_LENGTH = 30
MAX_DESCRIPTION_LENGTH = 100

# One or more digits, optionally followed by "." or "," and 1-2 decimals.
_AMOUNT_PATTERN = re.compile(r"^\d+([.,]\d{1,2})?$")


class ValidationError(ValueError):
    """Raised when user input is not valid. The message is shown to the user."""


def parse_amount(text: str) -> Decimal:
    """Convert text like "12.50" or "12,50" into a positive Decimal."""
    cleaned = text.strip()
    if not cleaned:
        raise ValidationError("The amount cannot be empty.")
    if not _AMOUNT_PATTERN.match(cleaned):
        raise ValidationError(
            "Invalid amount. Use only numbers with up to 2 decimals, e.g. 12.50"
        )
    amount = Decimal(cleaned.replace(",", "."))
    if amount <= 0:
        raise ValidationError("The amount must be greater than zero.")
    if amount > MAX_AMOUNT:
        raise ValidationError(f"The amount cannot be greater than {MAX_AMOUNT}.")
    # Always keep exactly 2 decimals: "12" -> 12.00, "7.5" -> 7.50
    return amount.quantize(Decimal("0.01"))


def parse_category(text: str) -> str:
    """Normalize a category: trimmed, lowercase, single spaces between words."""
    cleaned = " ".join(text.split()).lower()
    if not cleaned:
        raise ValidationError("The category cannot be empty.")
    if len(cleaned) > MAX_CATEGORY_LENGTH:
        raise ValidationError(
            f"The category cannot be longer than {MAX_CATEGORY_LENGTH} characters."
        )
    return cleaned


def parse_description(text: str) -> str:
    """Trim a description. It may be empty, but not too long."""
    cleaned = text.strip()
    if len(cleaned) > MAX_DESCRIPTION_LENGTH:
        raise ValidationError(
            f"The description cannot be longer than {MAX_DESCRIPTION_LENGTH} characters."
        )
    return cleaned


def parse_date(text: str, today: date | None = None) -> date:
    """Convert "YYYY-MM-DD" into a date. Empty input means today.

    Dates in the future are rejected: you cannot have spent money tomorrow.
    The `today` parameter exists so tests can use a fixed date.
    """
    today = today or date.today()
    cleaned = text.strip()
    if not cleaned:
        return today
    try:
        parsed = datetime.strptime(cleaned, "%Y-%m-%d").date()
    except ValueError:
        raise ValidationError(
            "Invalid date. Use the format YYYY-MM-DD, e.g. 2026-12-01"
        ) from None
    if parsed > today:
        raise ValidationError("The date cannot be in the future.")
    return parsed


def parse_month(text: str) -> tuple[int, int]:
    """Convert "YYYY-MM" into a (year, month) tuple."""
    cleaned = text.strip()
    try:
        parsed = datetime.strptime(cleaned, "%Y-%m")
    except ValueError:
        raise ValidationError("Invalid month. Use the format YYYY-MM, e.g. 2026-12") from None
    return parsed.year, parsed.month
