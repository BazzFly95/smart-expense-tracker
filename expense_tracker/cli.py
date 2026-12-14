"""Console interface: the only module that talks to the user.

It asks for input, calls validators, tracker and storage, and shows results.
Input, output and "today" are injected so the whole app can be tested
without a real keyboard or screen.
"""

import shutil
from collections.abc import Callable, Iterable
from datetime import date
from decimal import Decimal
from pathlib import Path

from expense_tracker.models import Transaction, TransactionType
from expense_tracker.storage import StorageError, load_transactions, save_transactions
from expense_tracker.tracker import (
    calculate_totals,
    expenses_by_category,
    filter_by_month,
    list_months,
    sort_by_date,
)
from expense_tracker.validators import (
    MAX_CATEGORY_LENGTH,
    ValidationError,
    parse_amount,
    parse_category,
    parse_date,
    parse_description,
    parse_month,
)

CANCEL_WORD = "cancel"
BAR_WIDTH = 20  # characters of the bar that represents 100%
CAT_WIDTH = MAX_CATEGORY_LENGTH  # the longest category always fits in its column

MENU = """
========== SMART EXPENSE TRACKER ==========
 1. Add income
 2. Add expense
 3. Show balance
 4. Show history
 5. Expenses by category
 6. Transactions by month
 0. Exit
==========================================="""


class Cancelled(Exception):
    """Raised when the user types the cancel word while filling a form."""


# ---------- formatting helpers ----------

def format_money(amount: Decimal) -> str:
    """1234.5 -> '1,234.50'"""
    return f"{amount:,.2f}"


def format_signed(amount: Decimal) -> str:
    """Show a + or - sign: 1234.5 -> '+1,234.50'"""
    return f"{amount:+,.2f}"


class ExpenseTrackerApp:
    """The interactive console application."""

    def __init__(
        self,
        data_path: Path,
        input_func: Callable[[str], str] = input,
        output_func: Callable[[str], None] = print,
        today_func: Callable[[], date] = date.today,
    ) -> None:
        self.data_path = data_path
        self.input = input_func
        self.output = output_func
        self.today = today_func
        self.transactions: list[Transaction] = []
        # Menu option -> method to run. Adding an option only needs one line here.
        self.actions: dict[str, Callable[[], None]] = {
            "1": lambda: self.add_transaction(TransactionType.INCOME),
            "2": lambda: self.add_transaction(TransactionType.EXPENSE),
            "3": self.show_balance,
            "4": self.show_history,
            "5": self.show_category_stats,
            "6": self.show_month,
        }

    # ---------- main loop ----------

    def run(self) -> int:
        """Run the app until the user exits. Returns an exit code (0 = OK)."""
        if not self.load():
            return 1
        try:
            while True:
                self.output(MENU)
                choice = self.input("Choose an option: ").strip()
                if choice == "0":
                    self.output("Goodbye!")
                    return 0
                action = self.actions.get(choice)
                if action is None:
                    self.output("Invalid option. Type a number from 0 to 6.")
                    continue
                self._run_action(action)
        except (EOFError, KeyboardInterrupt):
            # Ctrl+C, or Ctrl+Z / Ctrl+D (end of input): leave politely.
            self.output("\nGoodbye!")
            return 0

    def _run_action(self, action: Callable[[], None]) -> None:
        """Run one menu action. Errors are reported, never allowed to crash the app."""
        try:
            action()
        except Cancelled:
            self.output("Operation cancelled.")
        except (EOFError, KeyboardInterrupt):
            raise  # handled by run(): the user wants to leave
        except Exception as error:  # last safety net
            self.output(f"Unexpected error: {error}")
            self.output("The app is still running and your saved data was not changed.")

    def _ask[T](self, prompt: str, parser: Callable[[str], T]) -> T:
        """Ask until `parser` accepts the answer. The cancel word aborts the form."""
        while True:
            text = self.input(prompt)
            if text.strip().lower() == CANCEL_WORD:
                raise Cancelled
            try:
                return parser(text)
            except ValidationError as error:
                self.output(f"  ! {error}")

    # ---------- loading and saving ----------

    def load(self) -> bool:
        """Load the CSV. Returns False if the app cannot safely continue."""
        try:
            result = load_transactions(self.data_path)
        except StorageError as error:
            self.output(f"Error: {error}")
            self.output("The file was not modified. Fix it or move it, then start again.")
            return False

        self.transactions = result.transactions
        if result.warnings:
            for warning in result.warnings:
                self.output(f"Warning: {warning}")
            backup = self.data_path.with_name(self.data_path.name + ".bak")
            try:
                # copyfile (unlike copy2) fails if `backup` is a folder instead of
                # silently copying the file inside it.
                shutil.copyfile(self.data_path, backup)
            except OSError as error:
                self.output(f"Could not create a backup ({backup.name}): {error.strerror or error}")
                self.output("To protect your data the app will close. The file was not modified.")
                return False
            self.output(f"A copy of the original file was saved as {backup.name}")
        return True

    # ---------- actions ----------

    def add_transaction(self, kind: TransactionType) -> None:
        """Ask for the data of a new income or expense and save it."""
        label = "income" if kind is TransactionType.INCOME else "expense"
        self.output(f"\n--- New {label} (type '{CANCEL_WORD}' to go back) ---")

        amount = self._ask("Amount: ", parse_amount)
        known = sorted({t.category for t in self.transactions if t.type is kind})
        if known:
            self.output("Existing categories: " + ", ".join(known))
        category = self._ask("Category: ", parse_category)
        day = self._ask(
            "Date (YYYY-MM-DD, empty = today): ",
            lambda text: parse_date(text, today=self.today()),
        )
        description = self._ask("Description (optional): ", parse_description)

        transaction = Transaction(kind, amount, category, day, description)
        updated = self.transactions + [transaction]
        try:
            save_transactions(self.data_path, updated)
        except StorageError as error:
            self.output(f"Error: {error}")
            self.output("The transaction was NOT saved.")
            return
        # Only update memory after the file was saved, so both always match.
        self.transactions = updated
        self.output(f"Saved: {label} of {format_money(amount)} in '{category}'.")

    def show_balance(self) -> None:
        self.output("\n--- Balance ---")
        self._print_totals(self.transactions)

    def show_history(self) -> None:
        self.output("\n--- History (newest first) ---")
        self._print_table(sort_by_date(self.transactions))

    def show_category_stats(self) -> None:
        self.output("\n--- Expenses by category (all time) ---")
        self._print_category_stats(self.transactions)

    def show_month(self) -> None:
        months = list_months(self.transactions)
        if not months:
            self.output("No transactions yet.")
            return
        self.output("Months with data: " + ", ".join(f"{y}-{m:02d}" for y, m in months))
        year, month = self._ask("Month (YYYY-MM): ", parse_month)
        selected = filter_by_month(self.transactions, year, month)

        self.output(f"\n--- {year}-{month:02d} ---")
        if not selected:
            self.output("No transactions in this month.")
            return
        self._print_totals(selected)
        self.output("")
        self._print_table(sort_by_date(selected))
        self.output("\nExpenses by category:")
        self._print_category_stats(selected)

    # ---------- printing helpers ----------

    def _print_totals(self, transactions: Iterable[Transaction]) -> None:
        totals = calculate_totals(transactions)
        self.output(f"Income:   {format_money(totals.income):>14}")
        self.output(f"Expenses: {format_money(totals.expenses):>14}")
        self.output(f"Balance:  {format_money(totals.balance):>14}")

    def _print_table(self, transactions: list[Transaction]) -> None:
        if not transactions:
            self.output("No transactions yet.")
            return
        header = f"{'Date':<10}  {'Type':<7}  {'Category':<{CAT_WIDTH}}  {'Amount':>14}  Description"
        self.output(header)
        self.output("-" * len(header))
        for t in transactions:
            self.output(
                f"{t.date.isoformat():<10}  {t.type.value:<7}  {t.category:<{CAT_WIDTH}}  "
                f"{format_signed(t.signed_amount):>14}  {t.description}"
            )

    def _print_category_stats(self, transactions: Iterable[Transaction]) -> None:
        stats = expenses_by_category(transactions)
        if not stats:
            self.output("No expenses to show.")
            return
        for s in stats:
            bar = "#" * round(s.percentage / 100 * BAR_WIDTH)
            self.output(
                f"{s.category:<{CAT_WIDTH}} {format_money(s.total):>14}  {s.percentage:>5}%  "
                f"{bar:<{BAR_WIDTH}}  ({s.count})"
            )
