"""Saving and loading transactions to and from a CSV file.

This is the only module that touches the file system.
"""

import csv
import os
import tempfile
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from expense_tracker.models import Transaction, TransactionType
from expense_tracker.validators import parse_amount, parse_category, parse_description

FIELDNAMES = ["date", "type", "category", "amount", "description"]


class StorageError(Exception):
    """Raised when the CSV file cannot be read or written at all."""


@dataclass
class LoadResult:
    """What load_transactions returns.

    Attributes:
        transactions: The rows that were read correctly.
        warnings: One message for each row that had to be skipped.
    """

    transactions: list[Transaction] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def transaction_to_row(transaction: Transaction) -> dict[str, str]:
    """Convert a Transaction into a dict of strings, ready for csv.DictWriter."""
    return {
        "date": transaction.date.isoformat(),
        "type": transaction.type.value,
        "category": transaction.category,
        "amount": str(transaction.amount),
        "description": transaction.description,
    }


def row_to_transaction(row: dict[str, str | None]) -> Transaction:
    """Convert a CSV row back into a Transaction.

    Raises ValueError if any field is missing or invalid.
    """
    if any(row.get(name) is None for name in FIELDNAMES):
        raise ValueError("missing columns")
    try:
        return Transaction(
            type=TransactionType(row["type"]),
            amount=parse_amount(row["amount"]),
            category=parse_category(row["category"]),
            date=date.fromisoformat(row["date"]),
            description=parse_description(row["description"]),
        )
    except (ValueError, TypeError) as error:
        # ValidationError is a ValueError, so it is caught here too.
        raise ValueError(str(error)) from error


def load_transactions(path: Path) -> LoadResult:
    """Read all transactions from the CSV file.

    - If the file does not exist yet, return an empty result (first run).
    - Invalid rows are skipped and reported in `warnings`, so one bad line
      does not make the user lose all their data.
    - Raises StorageError if the file cannot be read or has a wrong header.
    """
    result = LoadResult()
    if not path.exists():
        return result

    try:
        # utf-8-sig also accepts files saved by Excel, which add a BOM mark.
        with path.open("r", encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)
            if reader.fieldnames != FIELDNAMES:
                raise StorageError(
                    f"Unexpected header in {path.name}. Expected: {', '.join(FIELDNAMES)}"
                )
            for row in reader:
                try:
                    result.transactions.append(row_to_transaction(row))
                except ValueError as error:
                    result.warnings.append(
                        f"Line {reader.line_num} skipped: {error}"
                    )
    except (OSError, UnicodeDecodeError, csv.Error) as error:
        raise StorageError(f"Could not read {path}: {error}") from error

    return result


def save_transactions(path: Path, transactions: list[Transaction]) -> None:
    """Write all transactions to the CSV file, replacing its content.

    The data is first written to a temporary file and then moved over the
    real one. If something fails halfway, the old file stays intact.
    """
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="") as file:
                writer = csv.DictWriter(file, fieldnames=FIELDNAMES)
                writer.writeheader()
                for transaction in transactions:
                    writer.writerow(transaction_to_row(transaction))
            os.replace(temp_name, path)
        except BaseException:
            # Clean up the temporary file if anything went wrong.
            Path(temp_name).unlink(missing_ok=True)
            raise
    except PermissionError as error:
        # On Windows this usually means the CSV is open in Excel or another program.
        raise StorageError(
            f"Permission denied when saving {path.name}. If the file is open "
            "in another program (e.g. Excel), close it and try again."
        ) from error
    except OSError as error:
        raise StorageError(f"Could not save {path.name}: {error.strerror or error}") from error
