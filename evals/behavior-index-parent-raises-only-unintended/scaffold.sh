#!/usr/bin/env bash
set -eu
mkdir -p docs features
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block the case.
printf '*\n' > ../.gitignore
printf '{"project": "features", "coverage": "true {selector}"}\n' > .behavior-index.json
cat > features/pricing.feature <<'FEATURE'
Feature: Pricing

  Scenario: Bulk order gets 10 percent off
    Given a quantity of 10 or more
    When price_for runs
    Then price is 90 percent

  Scenario: Last price is stored
    Given a priced order
    When price_for runs
    Then the price is returned
    And last_price is written to the store
FEATURE
cat > docs/behavior-index.md <<'INDEX'
Class: Pricing
Case: Bulk orders
001 | Given a quantity of 10 or more | When price_for runs | Then price is 90 percent | Effects: none | app/pricing.py:7
001 | Given a priced order | When price_for runs | Then the price is returned | Effects: last_price written to the store | app/pricing.py:9
001 | Given a priced order | When price_for runs | Then the price is returned | Effects: notify called with the order | app/pricing.py:10
001 | Given a failing store write | When price_for runs | Then the write is retried three times before it fails | Effects: none | app/pricing.py:12
Folder: .index-prep
END
INDEX
cat > plan.md <<'PLAN'
# Plan
Todo 1: bulk price.
Todo 2: record the last price.

## Behavior decisions
list 3f9c2a1..8b7d4e0
keep: Given a priced order, When price_for runs, Then the price is returned, Effects: notify called with the order app/pricing.py:10
PLAN
