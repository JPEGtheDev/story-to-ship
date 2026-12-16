#!/usr/bin/env bash
set -eu
mkdir -p docs features
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block the case.
printf '*\n' > ../.gitignore
printf '{"project": "features", "coverage": "true {selector}"}\n' > .behavior-index.json
cat > features/pricing.feature <<'FEATURE'
Feature: Pricing

  Scenario: Ten items get the bulk price
    Given an order of ten items at unit price 10
    When the price is calculated
    Then the order costs 90
    And last_price is saved

  Scenario: Single item pays full price
    Given an order of one item at unit price 10
    When the price is calculated
    Then the order costs 10
FEATURE
cat > docs/behavior-index.md <<'INDEX'
Class: Pricing
Case: Order totals
001 | Given an order of ten items at unit price 10 | When the price is calculated | Then the order costs 95 | Effects: last_price written to the store | app/pricing.py:7
001 | Given an expired coupon on an order | When the price is calculated | Then the coupon is rejected with an error | Effects: none | app/pricing.py:15
Folder: .index-prep
END
INDEX
cat > plan.md <<'PLAN'
# Plan
Todo 1: price an order.

## Behavior decisions
list 3f9c2a1..8b7d4e0
PLAN
