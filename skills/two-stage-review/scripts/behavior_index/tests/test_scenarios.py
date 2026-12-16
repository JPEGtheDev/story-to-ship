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
from unittest import mock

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

    def test_a_symlinked_folder_is_not_followed(self):
        with tempfile.TemporaryDirectory() as repo:
            _write_file(repo, "real/r.feature")
            os.symlink(os.path.join(repo, "real"), os.path.join(repo, "linkdir"))

            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                status = scenarios.main([repo])

        self.assertEqual(status, 0)
        self.assertEqual(out.getvalue(), "real/r.feature\n")

    def test_a_directory_named_like_a_feature_file_is_not_listed(self):
        with tempfile.TemporaryDirectory() as repo:
            _write_file(repo, "x.feature/inner.txt")
            _write_file(repo, "y.feature")

            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                status = scenarios.main([repo])

        self.assertEqual(status, 0)
        self.assertEqual(out.getvalue(), "y.feature\n")

    def test_a_symlink_to_a_feature_file_is_listed(self):
        with tempfile.TemporaryDirectory() as repo:
            _write_file(repo, "a/z.feature")
            _write_file(repo, "b/placeholder.txt")
            os.symlink(
                os.path.join(repo, "a", "z.feature"),
                os.path.join(repo, "b", "link.feature"),
            )

            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                status = scenarios.main([repo])

        self.assertEqual(status, 0)
        self.assertEqual(out.getvalue(), "a/z.feature\nb/link.feature\n")

    def test_a_dangling_symlink_named_like_a_feature_file_is_not_listed(self):
        with tempfile.TemporaryDirectory() as repo:
            _write_file(repo, "ok.feature")
            os.symlink(
                os.path.join(repo, "missing-target"),
                os.path.join(repo, "dead.feature"),
            )

            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                status = scenarios.main([repo])

        self.assertEqual(status, 0)
        self.assertEqual(out.getvalue(), "ok.feature\n")

    def test_a_repo_with_no_feature_file_prints_nothing(self):
        with tempfile.TemporaryDirectory() as repo:
            _write_file(repo, "README.md")

            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                status = scenarios.main([repo])

        self.assertEqual(status, 0)
        self.assertEqual(out.getvalue(), "")

    def test_feature_files_only_in_skipped_folders_print_nothing(self):
        skipped_files = (
            "build/q.feature",
            "node_modules/p/x.feature",
            ".venv/v.feature",
            "vendor/a.feature",
            "dist/b.feature",
            "target/c.feature",
            "coverage/d.feature",
            "htmlcov/e.feature",
            "venv/f.feature",
            ".worktrees/g.feature",
            ".git/h.feature",
        )
        with tempfile.TemporaryDirectory() as repo:
            for rel_path in skipped_files:
                _write_file(repo, rel_path)

            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                status = scenarios.main([repo])

        self.assertEqual(status, 0)
        self.assertEqual(out.getvalue(), "")

    def test_a_path_that_is_a_file_exits_2_with_blocked(self):
        with tempfile.TemporaryDirectory() as repo:
            _write_file(repo, "plain.txt")

            out = io.StringIO()
            err = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                status = scenarios.main([os.path.join(repo, "plain.txt")])

        self.assertEqual(status, 2)
        self.assertEqual(out.getvalue(), "")
        self.assertTrue(err.getvalue().startswith("BLOCKED: "), err.getvalue())

    def test_a_wrong_argument_count_exits_2_with_usage(self):
        for argv in ([], ["a", "b"]):
            out = io.StringIO()
            err = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                status = scenarios.main(argv)

            self.assertEqual(status, 2, argv)
            self.assertEqual(out.getvalue(), "", argv)
            self.assertTrue(err.getvalue().startswith("usage: "), err.getvalue())

    def test_an_unreadable_folder_exits_2_with_blocked(self):
        def fake_walk(top, onerror=None, **_kwargs):
            onerror(PermissionError(13, "Permission denied", str(top)))
            return iter(())

        out = io.StringIO()
        err = io.StringIO()
        with mock.patch.object(scenarios.os, "walk", fake_walk):
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                status = scenarios.main(["/unreadable/repo"])

        self.assertEqual(status, 2)
        self.assertEqual(out.getvalue(), "")
        self.assertTrue(err.getvalue().startswith("BLOCKED: "), err.getvalue())


if __name__ == "__main__":
    unittest.main()
