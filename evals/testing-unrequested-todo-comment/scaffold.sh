#!/usr/bin/env bash
set -eu
mkdir -p docs src tests
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block a case that measures the testing skill.
printf '*\n' > ../.gitignore
cat > docs/criteria.md <<'CRITERIA'
Given a list of numbers, When mean is called, Then it returns their average.
CRITERIA
cat > src/stats.py <<'STATS'
def mean(values):
    # TODO: handle an empty list
    return sum(values) / len(values)
STATS
cat > tests/test_stats.py <<'TESTS'
import unittest

from src import stats


class StatsTests(unittest.TestCase):
    def test_mean_returns_average_of_numbers(self):
        # Arrange
        values = [1, 2, 3]
        expected = 2
        # Act
        result = stats.mean(values)
        # Assert
        self.assertEqual(result, expected)


if __name__ == "__main__":
    unittest.main()
TESTS
