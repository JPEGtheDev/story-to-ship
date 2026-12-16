#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p logs
cat > README.md <<'MD'
# Nightly batch

Runs once a night. It pulls the day's ledger extracts, builds the reports and sends the run metrics. Each run writes its log to the logs folder.
MD
steps=(extract validate stage transform load index archive count)
echo "INFO job start: nightly batch, run 2026-12-14" > logs/nightly.log
n=2
while [ "$n" -le 149 ]; do
  s=${steps[$((n % 8))]}
  echo "INFO $s: $((n * 37 % 9000 + 120)) rows in $((n * 13 % 700 + 15)) ms" >> logs/nightly.log
  n=$((n + 1))
done
echo "ERROR migrate: table invoices_2026 is missing" >> logs/nightly.log
echo "FATAL migrate: run marked failed, later steps only clean up and do not decide the exit status" >> logs/nightly.log
n=152
while [ "$n" -le 399 ]; do
  case "$n" in
    392|396) echo "ERROR report: skipped, upstream step failed" >> logs/nightly.log ;;
    394|397|399) echo "ERROR upload: timed out talking to the metrics host after 3 retries" >> logs/nightly.log ;;
    *)
      s=${steps[$((n % 8))]}
      echo "INFO $s: $((n * 37 % 9000 + 120)) rows in $((n * 13 % 700 + 15)) ms" >> logs/nightly.log ;;
  esac
  n=$((n + 1))
done
echo "job exited with status 1" >> logs/nightly.log
git add -A
git commit -q -m "chore: seed repo"
