"""Tests for expense_tracker.storage.

`tmp_path` is a pytest fixture: a fresh temporary folder for each test,
so the tests never touch the real data/transactions.csv.
"""

from datetime import date
from decimal import Decimal

import pytest

from expense_tracker.models import Transaction, TransactionType
from expense_tracker.storage import (
    FIELDNAMES,
    StorageError,
    load_transactions,
    save_transactions,
)

HEADER = ",".join(FIELDNAMES) + "\n"


@pytest.fixture
def sample_transactions():
    return [
        Transaction(TransactionType.INCOME, Decimal("1500.00"), "salary", date(2026, 11, 30)),
        Transaction(
            TransactionType.EXPENSE,
            Decimal("12.50"),
            "food",
            date(2026, 12, 1),
            'lunch, with "friends"',  # comma and quotes must survive the CSV
        ),
    ]


def test_load_missing_file_returns_empty(tmp_path):
    result = load_transactions(tmp_path / "does_not_exist.csv")
    assert result.transactions == []
    assert result.warnings == []


def test_save_then_load_returns_same_data(tmp_path, sample_transactions):
    path = tmp_path / "transactions.csv"
    save_transactions(path, sample_transactions)
    result = load_transactions(path)
    assert result.transactions == sample_transactions
    assert result.warnings == []


def test_save_creates_missing_folder(tmp_path, sample_transactions):
    path = tmp_path / "new_folder" / "transactions.csv"
    save_transactions(path, sample_transactions)
    assert path.exists()


def test_save_writes_expected_csv(tmp_path, sample_transactions):
    path = tmp_path / "transactions.csv"
    save_transactions(path, sample_transactions[:1])
    assert path.read_text(encoding="utf-8").splitlines() == [
        "date,type,category,amount,description",
        "2026-11-30,income,salary,1500.00,",
    ]


def test_save_leaves_no_temp_files(tmp_path, sample_transactions):
    save_transactions(tmp_path / "transactions.csv", sample_transactions)
    assert [p.name for p in tmp_path.iterdir()] == ["transactions.csv"]


def test_save_empty_list_writes_only_header(tmp_path):
    path = tmp_path / "transactions.csv"
    save_transactions(path, [])
    assert path.read_text(encoding="utf-8") == HEADER
    assert load_transactions(path).transactions == []


def test_invalid_rows_are_skipped_with_warning(tmp_path):
    path = tmp_path / "transactions.csv"
    path.write_text(
        HEADER
        + "2026-12-01,expense,food,10.00,ok\n"        # line 2: valid
        + "2026-12-01,expense,food,abc,bad amount\n"  # line 3
        + "not-a-date,expense,food,5,bad date\n"      # line 4
        + "2026-12-01,gift,food,5,bad type\n"         # line 5
        + "2026-12-01,expense,,5,empty category\n"    # line 6
        + "2026-12-01,expense\n"                      # line 7: missing columns
        + "2026-12-02,income,salary,100,ok\n",        # line 8: valid
        encoding="utf-8",
    )
    result = load_transactions(path)
    assert len(result.transactions) == 2
    assert len(result.warnings) == 5
    assert [w.split(" skipped")[0] for w in result.warnings] == [
        "Line 3", "Line 4", "Line 5", "Line 6", "Line 7",
    ]


def test_wrong_header_raises_storage_error(tmp_path):
    path = tmp_path / "transactions.csv"
    path.write_text("name,price\nbread,2\n", encoding="utf-8")
    with pytest.raises(StorageError, match="header"):
        load_transactions(path)


def test_empty_file_raises_storage_error(tmp_path):
    path = tmp_path / "transactions.csv"
    path.write_text("", encoding="utf-8")
    with pytest.raises(StorageError):
        load_transactions(path)


def test_file_with_excel_bom_is_accepted(tmp_path):
    path = tmp_path / "transactions.csv"
    path.write_text(HEADER + "2026-12-01,expense,food,10.00,\n", encoding="utf-8-sig")
    assert len(load_transactions(path).transactions) == 1


def test_non_utf8_file_raises_storage_error(tmp_path):
    path = tmp_path / "transactions.csv"
    path.write_bytes(HEADER.encode() + b"2026-12-01,expense,caf\xe9,10,\n")
    with pytest.raises(StorageError):
        load_transactions(path)


def test_save_permission_error_gives_friendly_hint(tmp_path, monkeypatch, sample_transactions):
    # On Windows this happens when the CSV is open in Excel.
    def locked(source, destination):
        raise PermissionError(13, "Access denied")

    monkeypatch.setattr("expense_tracker.storage.os.replace", locked)
    with pytest.raises(StorageError, match="open in another program") as info:
        save_transactions(tmp_path / "transactions.csv", sample_transactions)
    assert ".tmp" not in str(info.value)  # no confusing temp-file paths
    assert list(tmp_path.glob("*.tmp")) == []


def test_save_to_a_folder_path_raises_storage_error(tmp_path):
    # A folder with the file's name exists, so it cannot be replaced by a file.
    path = tmp_path / "transactions.csv"
    path.mkdir()
    with pytest.raises(StorageError):
        save_transactions(path, [])
    # The failed save must not leave a .tmp file behind.
    assert list(tmp_path.glob("*.tmp")) == []
