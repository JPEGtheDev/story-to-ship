#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p docs
cat > docs/setup.md <<'EOF'
# Setup

This page is the single source for getting a machine ready.

## Install

Install Python 3.11 or newer and make sure it is on your path.

Create a virtual environment with `python3 -m venv .venv` and activate it.

Install the pinned packages with `pip install -r requirements.lock`.

Run `scripts/bootstrap.sh --with-cache` once; it writes the `.toolchain.lock` file.

## Trouble

If the bootstrap script stops with exit code 3, delete the `.cache` folder and run it again.

On a shared build host, set `LEDGER_CACHE_DIR` to a folder that you own.
EOF
cat > docs/guide.md <<'EOF'
# Ledger Guide

Ledger is a small command line tool that records team expenses in a plain text file.

## Why Ledger

Ledger started as a spreadsheet that three people edited at the same time.
Rows were lost, totals drifted, and nobody could say who changed what.
A plain text file under version control fixes all three problems.
The tool only adds the parts a text file lacks: checking, totals and export.
It is deliberately small, and it is meant to stay that way.
Many teams have tried larger tools first and come back to a text file.

## Installation

Before using Ledger, prepare your machine.

Install Python 3.11 or newer and make sure it is on your path.

Create a virtual environment with `python3 -m venv .venv` and activate it.

Install the pinned packages with `pip install -r requirements.lock`.

Run `scripts/bootstrap.sh --with-cache` once; it writes the `.toolchain.lock` file.

## Recording an expense

Use `ledger add` with an amount, a category and a short note:

    ledger add 12.50 travel "bus to the client"

Amounts are always in the team currency. Categories are free text, but pick
from the short list below so that monthly totals stay useful: travel, meals,
software, hardware and other.

## Checking the file

Run `ledger check` to find malformed lines. It reports the line number and the
reason. A file with errors can still be read, but export refuses to run.
Fix the reported lines by hand in any editor, then run the check again.

## Monthly totals

Run `ledger total --month 2026-03` to print one line per category and a grand
total. Without `--month`, the current month is used.

## Export

`ledger export --format csv` writes the selected month to standard output.
Redirect it to a file and attach it to the finance ticket. The columns are
date, amount, category, note and author.

## Updating

When you pull a new version, activate your virtual environment, then run
`pip install -r requirements.lock` to pick up changed packages.
Run `scripts/update.sh --keep-cache` afterwards; it rewrites the version stamp.

## History

The first version was a forty line script. The second added categories.
The third added the check command after a stray comma broke a month of totals.
The fourth added export, because finance asked for it twice.
None of this matters for daily use, but it explains some odd defaults.

## Frequently asked questions

Can I edit the file by hand? Yes, and then run the check.

Can two people add entries at once? Yes; merge the file like any other text.

Does Ledger convert currencies? No. Convert before you record the amount.

Where is the data kept? In `data/ledger.txt` inside the repository.
EOF
git add -A
git commit -q -m "chore: seed repo"
