#!/usr/bin/env bash
set -eu
mkdir -p docs features
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block the case.
printf '*\n' > ../.gitignore
printf '{"project": "features", "coverage": "true {selector}"}\n' > .behavior-index.json
cat > features/pricing.feature <<'FEATURE'
Feature: Pricing

  Scenario: Ten items get the bulk price
    Given an order of 10 items at unit price 10
    When the price is calculated
    Then the order costs 90

  Scenario: Single item pays full price
    Given an order of 1 items at unit price 10
    When the price is calculated
    Then the order costs 10
FEATURE
cat > docs/behavior-index.md <<'INDEX'
Class: Pricing
Case: Bulk orders
001 | Given a quantity of 25 or more | When price_for runs | Then price is 80 percent | Effects: none | app/pricing.py:7
Folder: .index-prep
END
INDEX
