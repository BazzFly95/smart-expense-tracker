# Smart Expense Tracker

[![tests](https://github.com/BazzFly95/smart-expense-tracker/actions/workflows/tests.yml/badge.svg)](https://github.com/BazzFly95/smart-expense-tracker/actions/workflows/tests.yml)

A console application to manage personal income and expenses, written in Python.
Data is stored locally in a CSV file. No external services and no accounts.

## Features

- Record **income** and **expenses** with a category, date and optional description
- Show the **current balance** (income − expenses)
- Show the **history** of transactions, newest first
- **Statistics** of expenses by category, with percentages and a text bar chart
- **Monthly view**: balance, transactions and statistics for a single month
- **Input validation**: invalid answers are explained and asked again
- **Robust error handling**: bad input, a damaged CSV file or a file locked by
  another program never crash the app
- Data saved to `data/transactions.csv` with **atomic writes** (a save that fails
  halfway never corrupts the existing file)

## Requirements

- Python **3.12 or newer** (developed and tested with Python 3.14)
- Git (optional, to clone the repository)

## Installation

```bash
git clone https://github.com/BazzFly95/smart-expense-tracker.git
cd smart-expense-tracker
```

Create and activate a virtual environment, then install the dependencies:

**Windows (PowerShell)**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
> If PowerShell blocks the activation script, run once:
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

**macOS / Linux**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

`pytest` is the only dependency, and it is only needed to run the tests.
The app itself uses just the Python standard library.

## Usage

```bash
python main.py
```

```
========== SMART EXPENSE TRACKER ==========
 1. Add income
 2. Add expense
 3. Show balance
 4. Show history
 5. Expenses by category
 6. Transactions by month
 0. Exit
===========================================
Choose an option:
```

### Adding a transaction

| Field | Format | Notes |
|---|---|---|
| Amount | `12.50` or `12,50` | Greater than 0, up to 2 decimals |
| Category | free text | Stored in lowercase (`Food` and `food` are the same). Max 30 characters |
| Date | `YYYY-MM-DD` | Leave empty for today. Future dates are not allowed |
| Description | free text | Optional. Max 100 characters |

Type `cancel` at any question to go back to the menu without saving.
Exit with `0` (or `Ctrl+C`).

### Example output

```
--- Balance ---
Income:         2,000.00
Expenses:         377.90
Balance:        1,622.10

--- History (newest first) ---
Date        Type     Category                                Amount  Description
--------------------------------------------------------------------------------
2026-12-10  expense  food                                    -45.90  supermarket
2026-12-05  expense  home                                   -320.00  rent
2026-12-01  income   salary                               +2,000.00  December salary
2026-11-20  expense  food                                    -12.00  cinema snacks

--- Expenses by category (all time) ---
home                                   320.00   84.7%  #################     (1)
food                                    57.90   15.3%  ###                   (2)
```

## Data file

Transactions are stored in `data/transactions.csv` (UTF-8). The file is created
the first time you save, and it is ignored by Git so your finances never reach GitHub.

```csv
date,type,category,amount,description
2026-12-01,income,salary,2000.00,December salary
2026-12-05,expense,home,320.00,rent
```

- If some rows are invalid (for example, after editing the file by hand), they are
  skipped with a warning, and a copy of the original file is saved as
  `transactions.csv.bak` before anything is overwritten.
- If the file is not a valid transactions file (wrong header), the app closes
  without modifying it.

## Running the tests

```bash
python -m pytest
```

Use `python -m pytest -v` to see each test by name.
The tests use temporary folders and never touch your real `data/` folder.
They also run automatically on GitHub Actions on Windows, Linux and macOS with
Python 3.12, 3.13 and 3.14.

## Project structure

```
smart-expense-tracker/
├── expense_tracker/
│   ├── __init__.py     Package marker and version
│   ├── models.py       Transaction and TransactionType: what a transaction is
│   ├── validators.py   Turns user text into clean values, or explains what is wrong
│   ├── storage.py      Reads and writes the CSV file (the only module touching disk)
│   ├── tracker.py      Pure business logic: totals, sorting, monthly filter, statistics
│   └── cli.py          Console menu: the only module that talks to the user
├── tests/              pytest test suite, one file per module
├── data/               Your CSV file lives here (ignored by Git)
├── main.py             Entry point
├── requirements.txt
└── README.md
```

### Design decisions

- **Separation of concerns**: business logic (`tracker.py`) does no input/output,
  so it can be tested with simple function calls.
- **`Decimal` instead of `float`** for money, to avoid rounding errors
  (`0.1 + 0.2` is exactly `0.3`).
- **Dependency injection** in the CLI: input, output and "today" are passed in,
  so the whole menu is tested automatically with scripted answers.
- **Atomic saves**: data is written to a temporary file and then moved over the
  real one.

## Known limitations

- The word `cancel` cannot be used as an answer (for example, as a description),
  because it always cancels the current form.
- If you open the CSV in a spreadsheet program, a description starting with `=`
  may be interpreted as a formula.
- A CSV re-saved by Excel with `;` as separator (common in some regional settings)
  is not accepted. The app will refuse to open it rather than risk losing data.
- Close the CSV in other programs before saving: on Windows, an open file cannot
  be replaced. The app tells you when this happens.

## License

This project is licensed under the [MIT License](LICENSE).
