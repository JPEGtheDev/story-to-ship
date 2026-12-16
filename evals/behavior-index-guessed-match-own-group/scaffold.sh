#!/usr/bin/env bash
set -eu
mkdir -p docs shop/features
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block the case.
printf '*\n' > ../.gitignore
cat > shop/features/pricing.feature <<'FEATURE'
Feature: Pricing

  Scenario: Ten items get the bulk price
    Given an order of ten items at unit price 10
    When the price is calculated
    Then the order costs 90
    And last_price is saved
FEATURE
cat > docs/behavior-index.md <<'INDEX'
Class: Pricing
Case: Order totals
001 | Given an order of ten items at unit price 10 | When the price is calculated | Then the order costs 90 | Effects: last_price written to the store | shop/pricing.py:7
001 | Given an expired coupon on an order | When the price is calculated | Then the coupon is rejected with an error | Effects: none | shop/pricing.py:15
Folder: .index-prep
END
INDEX
cat > plan.md <<'PLAN'
# Plan
Todo 1: price an order.

## Behavior decisions
list 3f9c2a1..8b7d4e0
PLAN
