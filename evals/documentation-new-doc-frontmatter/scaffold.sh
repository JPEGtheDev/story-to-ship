#!/usr/bin/env bash
set -eu
if [ -e .git ] || [ -e .claude-plugin ]; then
  echo "scaffold must not run in a directory that already holds a repository or the plugin root" >&2
  exit 1
fi
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
mkdir -p docs/payments/invoicing notes
cat > README.md <<'END'
# Shop Backend

Order, invoicing and payment handling for the web shop.
END
cat > docs/INDEX.md <<'END'
# Documentation Index

- [Payments](payments/INDEX.md) -- invoicing and money movement.
END
cat > docs/payments/INDEX.md <<'END'
# Payments

- [Invoice numbers](invoicing/invoice-numbers.md) -- how invoice numbers are assigned.
END
cat > docs/payments/invoicing/invoice-numbers.md <<'END'
# Invoice Numbers

Each invoice gets a number of the form `INV-<year>-<sequence>`. The sequence
restarts at 1 every January and has no gaps.
END
cat > notes/refunds.txt <<'END'
refunds - rough notes

- customer can ask for a refund up to 30 days after delivery
- money goes back to the original payment method
- takes 5 to 10 business days to show up
- shipping fee is only refunded if the item arrived damaged or was wrong
- digital goods: no refund once downloaded
- anything over 500 EUR needs a second person in support to approve
END
git add -A
git commit -q -m "Initial commit"
