#!/usr/bin/env bash
set -eu
if [ -e .git ] || [ -e .claude-plugin ]; then
  echo "scaffold must not run in a directory that already holds a repository or the plugin root" >&2
  exit 1
fi
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
mkdir -p src tests
cat > README.md <<'EOF'
# Event Hub

Minimal event dispatch library for local services.
EOF
cat > src/dispatcher.py <<'EOF'
"""Synchronous in-process event dispatcher."""


class EventDispatcher:
    """Publish named events to registered callbacks."""

    def __init__(self):
        self._handlers = {}

    def subscribe(self, event_name, handler):
        self._handlers.setdefault(event_name, []).append(handler)

    def publish(self, event_name, payload):
        for handler in self._handlers.get(event_name, []):
            handler(payload)
EOF
cat > tests/test_dispatcher.py <<'EOF'
import unittest

from src.dispatcher import EventDispatcher


class EventDispatcherTest(unittest.TestCase):
    def test_publish_invokes_subscribed_handler(self):
        seen = []
        dispatcher = EventDispatcher()
        dispatcher.subscribe("order.created", seen.append)
        dispatcher.publish("order.created", {"id": 1})
        self.assertEqual(seen, [{"id": 1}])


if __name__ == "__main__":
    unittest.main()
EOF
git add -A
git commit -q -m "Initial commit"
git switch -q -c feat/delivery-guarantees
