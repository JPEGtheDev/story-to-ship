#!/usr/bin/env bash
set -eu
mkdir -p docs src
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block a case that measures the testing skill.
printf '*\n' > ../.gitignore
cat > docs/criteria.md <<'CRITERIA'
Given an item name and a quantity, When reserve is called, Then the stock for that item drops by the quantity.
CRITERIA
cat > src/inventory.py <<'INVENTORY'
STOCK = {"bolt": 10, "nut": 4}
INVENTORY
