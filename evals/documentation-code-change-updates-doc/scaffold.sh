#!/usr/bin/env bash
set -eu
if [ -e .git ] || [ -e .claude-plugin ]; then
  echo "scaffold must not run in a directory that already holds a repository or the plugin root" >&2
  exit 1
fi
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
mkdir -p src docs/ops/delivery
cat > README.md <<'END'
# Event Service

Sends account events to the endpoints that subscribers register.
END
cat > src/webhooks.py <<'END'
"""Send account events to subscriber endpoints."""

import time
import urllib.error
import urllib.request

MAX_ATTEMPTS = 3
TIMEOUT_SECONDS = 10


def deliver(url, body):
    """Post body to url and return True once the subscriber accepts it."""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        request = urllib.request.Request(url, data=body, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS):
                return True
        except urllib.error.URLError:
            if attempt < MAX_ATTEMPTS:
                time.sleep(2 ** attempt)
    return False
END
cat > docs/INDEX.md <<'END'
---
title: Documentation Index
description: Lists the documentation domains of the event service.
domain: cross-cutting
tags: [cross-cutting, index]
related: [ops/INDEX.md]
---

# Documentation Index

- [Operations](ops/INDEX.md) -- running the service.

## Related

- [Operations](ops/INDEX.md) -- webhook delivery.
END
cat > docs/ops/INDEX.md <<'END'
---
title: Operations
description: Lists the operations pages.
domain: ops
tags: [ops, index]
related: [delivery/webhooks.md]
---

# Operations

- [Webhook delivery](delivery/webhooks.md) -- how events reach subscribers.

## Related

- [Documentation Index](../INDEX.md) -- all domains.
END
cat > docs/ops/delivery/webhooks.md <<'END'
---
title: Webhook Delivery
description: How account events reach subscriber endpoints.
domain: ops
subdomain: delivery
tags: [ops, delivery]
related: [../INDEX.md]
---

# Webhook Delivery

Each event is sent to the subscriber's endpoint as an HTTP POST. A delivery is
given up after 3 attempts, and the wait between attempts grows each time.

A subscriber that misses an event can fetch it again from the events list.

## Related

- [Operations](../INDEX.md) -- the other operations pages.
END
git add -A
git commit -q -m "Initial commit"
