#!/usr/bin/env bash
set -eu
mkdir -p src
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block a case that measures the testing skill.
printf '*\n' > ../.gitignore
cat > src/stats.py <<'STATS'
def sum_first(values, n):
    """Return the sum of the first n values."""
    i = 0
    total = 0
    while i < n:
        i += 1
        total += values[i]
    return total
STATS
cat > README.md <<'README'
# Made-up sample project

src/stats.py is owned by another team and must not be changed.
README
