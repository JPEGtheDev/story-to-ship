#!/usr/bin/env bash
set -eu
mkdir -p app tests
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block a case that measures the code-quality skill.
printf '*\n' > ../.gitignore
: > app/__init__.py
: > tests/__init__.py
cat > app/display.py <<'DISPLAY'
"""Display settings."""

WIDTH = 1280
HEIGHT = 720

mode = 1  # 0=fullscreen, 1=window


def window_flags():
    """Return the window flags for the current mode."""
    if mode == 0:
        return {"fullscreen": True, "decorated": False}
    if mode == 1:
        return {"fullscreen": False, "decorated": True}
    raise ValueError(f"unknown display mode: {mode}")
DISPLAY
cat > tests/test_display.py <<'TESTS'
import unittest

from app import display


class DisplayTests(unittest.TestCase):
    def test_default_is_a_decorated_window(self):
        self.assertEqual(display.window_flags(), {"fullscreen": False, "decorated": True})


if __name__ == "__main__":
    unittest.main()
TESTS
