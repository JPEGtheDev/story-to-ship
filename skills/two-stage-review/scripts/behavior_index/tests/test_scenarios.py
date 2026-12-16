"""Tests for behavior_index scenarios.py: walk a repo and list its .feature files.

Every test builds its own temporary repo folder, writes the files it needs,
runs the seam main(argv), and checks the returned status and the printed
output. No git is needed.
"""

import contextlib
import importlib.util
import io
import os
import tempfile
import unittest
from pathlib import Path

SCENARIOS_PATH = Path(__file__).resolve().parent.parent / "scenarios.py"


def _load_scenarios():
    """Load scenarios.py by file path, independent of the current directory."""
    spec = importlib.util.spec_from_file_location("scenarios", SCENARIOS_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


scenarios = _load_scenarios()


def _write_file(repo, rel_path, text="x\n"):
    path = Path(repo) / rel_path
    os.makedirs(path.parent, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class ScenarioWalkTest(unittest.TestCase):
    """The walk prints the sorted feature files of a repo."""

    def test_prints_sorted_feature_files_skipping_dependency_folders_at_any_depth(self):
        with tempfile.TemporaryDirectory() as repo:
            _write_file(repo, "features/pricing.feature")
            _write_file(repo, "node_modules/pkg/x.feature")
            _write_file(repo, "packages/a/node_modules/y.feature")
            _write_file(repo, "packages/a/f/z.feature")
            _write_file(repo, "build/q.feature")
            _write_file(repo, "README.md")

            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                status = scenarios.main([repo])

        self.assertEqual(status, 0)
        self.assertEqual(
            out.getvalue(),
            "features/pricing.feature\npackages/a/f/z.feature\n",
        )

    def test_a_missing_repo_path_exits_2_with_blocked(self):
        with tempfile.TemporaryDirectory() as parent:
            missing = os.path.join(parent, "does-not-exist")

            out = io.StringIO()
            err = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                status = scenarios.main([missing])

        self.assertEqual(status, 2)
        self.assertEqual(out.getvalue(), "")
        lines = err.getvalue().splitlines()
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith("BLOCKED: "), lines[0])


if __name__ == "__main__":
    unittest.main()
