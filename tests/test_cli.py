"""Tests for expense_tracker.cli.

The app receives fake input/output functions, so we can "type" answers
and read everything it printed, without a real keyboard.
"""

from datetime import date

import pytest

from expense_tracker import cli
from expense_tracker.cli import ExpenseTrackerApp
from expense_tracker.storage import FIELDNAMES, StorageError, load_transactions

TODAY = date(2026, 12, 14)
HEADER = ",".join(FIELDNAMES) + "\n"


class FakeConsole:
    """Plays the role of the user: returns scripted answers and records output."""

    def __init__(self, answers):
        self.answers = list(answers)
        self.lines = []

    def input(self, prompt):
        self.lines.append(prompt)
        if not self.answers:
            raise EOFError  # same as the user closing the input
        return self.answers.pop(0)

    def output(self, text=""):
        self.lines.append(text)

    @property
    def text(self):
        return "\n".join(self.lines)


def run_app(tmp_path, answers):
    """Run the app with scripted answers. Returns (exit_code, console, csv_path)."""
    path = tmp_path / "transactions.csv"
    console = FakeConsole(answers)
    app = ExpenseTrackerApp(path, console.input, console.output, lambda: TODAY)
    code = app.run()
    return code, console, path


# ---------- menu ----------

def test_exit_option(tmp_path):
    code, console, path = run_app(tmp_path, ["0"])
    assert code == 0
    assert "Goodbye!" in console.text
    assert not path.exists()  # nothing saved if nothing was added


def test_invalid_menu_option(tmp_path):
    code, console, _ = run_app(tmp_path, ["9", "abc", "0"])
    assert code == 0
    assert console.text.count("Invalid option") == 2


def test_end_of_input_exits_cleanly(tmp_path):
    code, console, _ = run_app(tmp_path, [])  # no answers at all -> EOFError
    assert code == 0
    assert "Goodbye!" in console.text


def test_ctrl_c_exits_cleanly(tmp_path):
    path = tmp_path / "transactions.csv"

    def press_ctrl_c(prompt):
        raise KeyboardInterrupt

    app = ExpenseTrackerApp(path, press_ctrl_c, lambda text="": None, lambda: TODAY)
    assert app.run() == 0


# ---------- adding transactions ----------

def test_add_expense_is_saved_to_csv(tmp_path):
    answers = ["2", "12,50", "  Food ", "2026-12-01", "lunch", "0"]
    code, console, path = run_app(tmp_path, answers)
    assert code == 0
    assert "Saved: expense of 12.50 in 'food'." in console.text
    saved = load_transactions(path).transactions
    assert len(saved) == 1
    assert saved[0].category == "food"
    assert str(saved[0].amount) == "12.50"


def test_empty_date_means_today(tmp_path):
    _, _, path = run_app(tmp_path, ["1", "100", "salary", "", "", "0"])
    assert load_transactions(path).transactions[0].date == TODAY


def test_invalid_answers_are_asked_again(tmp_path):
    answers = [
        "2",
        "0", "abc", "10",               # amount: two errors, then valid
        "", "food",                     # category: empty, then valid
        "2026-12-31", "01/12/2026", "", # date: future, bad format, then today
        "",                             # description
        "0",
    ]
    code, console, path = run_app(tmp_path, answers)
    assert code == 0
    assert "greater than zero" in console.text
    assert "Invalid amount" in console.text
    assert "category cannot be empty" in console.text
    assert "future" in console.text
    assert "format YYYY-MM-DD" in console.text
    assert len(load_transactions(path).transactions) == 1


def test_cancel_returns_to_menu_without_saving(tmp_path):
    code, console, path = run_app(tmp_path, ["2", "10", "CANCEL", "0"])
    assert code == 0
    assert "Operation cancelled." in console.text
    assert not path.exists()


def test_existing_categories_are_suggested(tmp_path):
    # The third expense is cancelled at the category question, after the suggestion.
    answers = ["2", "10", "food", "", "", "2", "5", "transport", "", "", "2", "1", "cancel", "0"]
    _, console, _ = run_app(tmp_path, answers)
    assert "Existing categories: food, transport" in console.text


def test_failed_save_is_reported_and_not_kept(tmp_path, monkeypatch):
    def broken_save(path, transactions):
        raise StorageError("disk is full")

    monkeypatch.setattr(cli, "save_transactions", broken_save)
    answers = ["2", "10", "food", "", "", "3", "0"]
    code, console, _ = run_app(tmp_path, answers)
    assert code == 0
    assert "disk is full" in console.text
    assert "NOT saved" in console.text
    # The balance must not include the unsaved expense.
    assert "Expenses:           0.00" in console.text


# ---------- reports ----------

@pytest.fixture
def csv_with_data(tmp_path):
    path = tmp_path / "transactions.csv"
    path.write_text(
        HEADER
        + "2026-11-30,income,salary,1000.00,\n"
        + "2026-12-01,expense,home,400.00,rent\n"
        + "2026-12-03,expense,food,100.00,market\n"
        + "2026-11-10,expense,food,50.00,\n",
        encoding="utf-8",
    )
    return path


def test_show_balance(tmp_path, csv_with_data):
    _, console, _ = run_app(tmp_path, ["3", "0"])
    assert "Income:         1,000.00" in console.text
    assert "Expenses:         550.00" in console.text
    assert "Balance:          450.00" in console.text


def test_show_history_newest_first(tmp_path, csv_with_data):
    _, console, _ = run_app(tmp_path, ["4", "0"])
    rows = [line for line in console.lines if line.startswith("2026-")]
    assert [row[:10] for row in rows] == ["2026-12-03", "2026-12-01", "2026-11-30", "2026-11-10"]
    assert "-400.00" in console.text
    assert "+1,000.00" in console.text


def test_show_history_when_empty(tmp_path):
    _, console, _ = run_app(tmp_path, ["4", "0"])
    assert "No transactions yet." in console.text


def test_show_category_stats(tmp_path, csv_with_data):
    _, console, _ = run_app(tmp_path, ["5", "0"])
    home = next(line for line in console.lines if line.startswith("home"))
    food = next(line for line in console.lines if line.startswith("food"))
    assert "72.7%" in home and "(1)" in home   # 400 / 550
    assert "27.3%" in food and "(2)" in food   # 150 / 550


def test_show_month(tmp_path, csv_with_data):
    _, console, _ = run_app(tmp_path, ["6", "2026-13", "2026-12", "0"])
    assert "Months with data: 2026-12, 2026-11" in console.text
    assert "Invalid month" in console.text
    assert "Income:             0.00" in console.text
    assert "Expenses:         500.00" in console.text
    assert "2026-11-30" not in console.text.split("--- 2026-12 ---")[1]


def test_show_month_without_data(tmp_path, csv_with_data):
    _, console, _ = run_app(tmp_path, ["6", "2020-01", "0"])
    assert "No transactions in this month." in console.text


# ---------- error handling ----------

def test_bad_file_stops_app_without_touching_it(tmp_path):
    path = tmp_path / "transactions.csv"
    path.write_text("this is not our file\n", encoding="utf-8")
    code, console, _ = run_app(tmp_path, ["0"])
    assert code == 1
    assert "header" in console.text
    assert path.read_text(encoding="utf-8") == "this is not our file\n"


def test_corrupted_rows_show_warning_and_create_backup(tmp_path):
    path = tmp_path / "transactions.csv"
    original = HEADER + "2026-12-01,expense,food,10,\n" + "broken,line\n"
    path.write_text(original, encoding="utf-8")
    code, console, _ = run_app(tmp_path, ["0"])
    assert code == 0
    assert "Warning: Line 3 skipped" in console.text
    backup = tmp_path / "transactions.csv.bak"
    assert backup.read_text(encoding="utf-8") == original


def test_backup_failure_stops_app_without_crash(tmp_path, monkeypatch):
    def broken_copy(source, destination):
        raise PermissionError("access denied")

    monkeypatch.setattr(cli.shutil, "copyfile", broken_copy)
    path = tmp_path / "transactions.csv"
    original = HEADER + "broken,line\n"
    path.write_text(original, encoding="utf-8")
    code, console, _ = run_app(tmp_path, ["0"])
    assert code == 1
    assert "Could not create a backup" in console.text
    assert path.read_text(encoding="utf-8") == original


def test_backup_name_taken_by_a_folder(tmp_path):
    # Real file system case: copying onto a folder must fail, not copy "inside" it.
    path = tmp_path / "transactions.csv"
    path.write_text(HEADER + "broken,line\n", encoding="utf-8")
    (tmp_path / "transactions.csv.bak").mkdir()
    code, console, _ = run_app(tmp_path, ["0"])
    assert code == 1
    assert "Could not create a backup" in console.text
    assert list((tmp_path / "transactions.csv.bak").iterdir()) == []


def test_long_category_keeps_table_aligned(tmp_path):
    _, console, _ = run_app(tmp_path, ["2", "10", "x" * 30, "", "", "4", "0"])
    header = next(line for line in console.lines if line.startswith("Date ") and "Amount" in line)
    row = next(line for line in console.lines if line.startswith("2026-"))
    # The amount must end in the same column as the "Amount" title.
    assert row.index("-10.00") + len("-10.00") == header.index("Amount") + len("Amount")


def test_unexpected_error_does_not_crash_app(tmp_path, monkeypatch):
    def explode(transactions):
        raise RuntimeError("boom")

    monkeypatch.setattr(cli, "calculate_totals", explode)
    code, console, _ = run_app(tmp_path, ["3", "4", "0"])
    assert code == 0
    assert "Unexpected error: boom" in console.text
    assert "No transactions yet." in console.text  # option 4 still worked afterwards
