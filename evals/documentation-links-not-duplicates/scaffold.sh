#!/usr/bin/env bash
set -eu
if [ -e .git ] || [ -e .claude-plugin ]; then
  echo "scaffold must not run in a directory that already holds a repository or the plugin root" >&2
  exit 1
fi
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
mkdir -p docs/payments/refunds docs/support/tickets
cat > README.md <<'END'
# Shop Backend

Order, payment and support handling for the web shop.
END
cat > docs/INDEX.md <<'END'
---
title: Documentation Index
description: Lists the documentation domains of the web shop.
domain: cross-cutting
tags: [cross-cutting, index]
related: [payments/INDEX.md, support/INDEX.md]
---

# Documentation Index

- [Payments](payments/INDEX.md) -- money movement.
- [Support](support/INDEX.md) -- handling customer tickets.

## Related

- [Payments](payments/INDEX.md) -- refunds.
END
cat > docs/payments/INDEX.md <<'END'
---
title: Payments
description: Lists the payment pages.
domain: payments
tags: [payments, index]
related: [refunds/refund-window.md]
---

# Payments

- [Refund window](refunds/refund-window.md) -- when a customer can ask for a refund.

## Related

- [Documentation Index](../INDEX.md) -- all domains.
END
cat > docs/payments/refunds/refund-window.md <<'END'
---
title: Refund Window
description: How long a customer has to ask for a refund.
domain: payments
subdomain: refunds
tags: [payments, refunds]
related: [../INDEX.md]
---

# Refund Window

A customer has 17 days from delivery to ask for a refund. A request made later
is declined.

## Related

- [Payments](../INDEX.md) -- the other payment pages.
END
cat > docs/support/INDEX.md <<'END'
---
title: Support
description: Lists the support pages.
domain: support
tags: [support, index]
related: [tickets/refund-requests.md, tickets/ticket-priorities.md]
---

# Support

- [Refund requests](tickets/refund-requests.md) -- handling a refund ticket.
- [Ticket priorities](tickets/ticket-priorities.md) -- how quickly tickets are answered.

## Related

- [Documentation Index](../INDEX.md) -- all domains.
END
cat > docs/support/tickets/ticket-priorities.md <<'END'
---
title: Ticket Priorities
description: How quickly each kind of support ticket is answered.
domain: support
subdomain: tickets
tags: [support, tickets]
related: [refund-requests.md]
---

# Ticket Priorities

Payment problems are answered the same working day. Other tickets are answered
within two working days.

## Related

- [Refund requests](refund-requests.md) -- handling a refund ticket.
END
cat > docs/support/tickets/refund-requests.md <<'END'
---
title: Refund Requests
description: How support staff handle a ticket that asks for a refund.
domain: support
subdomain: tickets
tags: [support, tickets]
related: [ticket-priorities.md]
---

# Refund Requests

1. Find the order named in the ticket.
2. Check that the delivery date is recorded on the order.
3. Record the customer's reason on the ticket.
4. Pass approved requests to the payments team.

## Related

- [Ticket priorities](ticket-priorities.md) -- how quickly each ticket is answered.
END
git add -A
git commit -q -m "Initial commit"
