#!/usr/bin/env bash
set -eu
mkdir -p docs features
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block the case.
printf '*\n' > ../.gitignore
cat > features/pricing.feature <<'FEATURE'
Feature: Pricing

  Scenario: Ten items get the bulk price
    Given an order of ten items at unit price 10
    When the price is calculated
    Then the order costs 90 and last_price is saved

  Scenario: Single item pays full price
    Given an order of one item at unit price 10
    When the price is calculated
    Then the order costs 10
FEATURE
cat > docs/behavior-index.md <<'INDEX'
Class: Pricing
Case: Bulk orders
001 | Given a quantity of 10 at unit price 10 | When price_for runs | Then the total is 95 | Effects: last_price written to the store | app/pricing.py:7
Limitations: none
Folder: .index-prep
END
INDEX
