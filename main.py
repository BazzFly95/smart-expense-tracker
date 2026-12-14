"""Entry point. Run with:  python main.py"""

import sys
from pathlib import Path

from expense_tracker.cli import ExpenseTrackerApp

# The CSV lives next to this file, no matter which folder you run it from.
DATA_FILE = Path(__file__).resolve().parent / "data" / "transactions.csv"


def main() -> int:
    return ExpenseTrackerApp(DATA_FILE).run()


if __name__ == "__main__":
    sys.exit(main())
