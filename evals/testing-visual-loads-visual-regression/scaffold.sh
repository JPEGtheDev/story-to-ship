#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
printf '.worktrees/\n' > .gitignore
mkdir -p src tests/visual-regression
: > src/__init__.py
: > tests/__init__.py
cat > README.md <<'EOF'
# Badge Renderer

Run unit tests with `python3 -m unittest tests/test_renderer.py`.
EOF
cat > src/renderer.py <<'EOF'
def render_badge(width, height, bg_rgb=(20, 40, 80), border_rgb=(255, 255, 255)):
    """Return a width x height RGB pixel buffer as bytes (row-major, 3 bytes per pixel)."""
    if width <= 0 or height <= 0:
        raise ValueError("width and height must be positive")
    pixels = bytearray()
    for y in range(height):
        for x in range(width):
            is_border = x == 0 or y == 0 or x == width - 1 or y == height - 1
            r, g, b = border_rgb if is_border else bg_rgb
            pixels.extend((r, g, b))
    return bytes(pixels)
EOF
cat > tests/test_renderer.py <<'EOF'
import unittest

from src.renderer import render_badge


class RendererUnitTest(unittest.TestCase):
    def test_buffer_length_matches_dimensions(self):
        buf = render_badge(4, 3)
        self.assertEqual(len(buf), 4 * 3 * 3)

    def test_invalid_dimensions_raise(self):
        with self.assertRaises(ValueError):
            render_badge(0, 3)


if __name__ == "__main__":
    unittest.main()
EOF
cat > tests/visual-regression/test_render_visual.py <<'EOF'
# Placeholder for pixel-comparison visual regression test of render_badge.
EOF
git add -A
git commit -q -m "chore: initial renderer module and visual test placeholder"
