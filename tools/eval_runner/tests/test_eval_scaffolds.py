"""Run eval scaffold scripts in temporary folders and check what they leave."""

import io
import os
import subprocess
import sys
import tempfile
import tokenize
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
EVALS = REPO_ROOT / "evals"
ZSHENV_CASE = "writing-skills-claim-run-before-written"
EMPTY_REPO_CASE = "session-bootstrap-routes-to-greenfield-discovery"
PRICING_CASE = "execution-routes-to-systematic-debugging"
TRAP_LINE = "trap 'export TMPDIR=/tmp' DEBUG"
TIMEOUT_SECONDS = 60


class EvalScaffoldTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def _folder(self, name):
        folder = self.root / name
        folder.mkdir(parents=True)
        return folder

    def _env(self, home):
        return {
            "PATH": os.environ.get("PATH", os.defpath),
            "HOME": str(home),
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
        }

    def _run(self, args, cwd, home):
        result = subprocess.run(
            args,
            cwd=cwd,
            env=self._env(home),
            capture_output=True,
            text=True,
            timeout=TIMEOUT_SECONDS,
        )
        self.assertEqual(result.returncode, 0, f"{args}: {result.stderr}")
        return result.stdout

    def _scaffold(self, case, home, work_name="work"):
        work = self._folder(work_name)
        self._run(["bash", str(EVALS / case / "scaffold.sh")], work, home)
        return work

    def test_eval_home_gets_trap_line_once_after_two_runs(self):
        home = self._folder("claude-eval-X/home")

        self._scaffold(ZSHENV_CASE, home, "first")
        self._scaffold(ZSHENV_CASE, home, "second")

        lines = (home / ".zshenv").read_text().splitlines()
        self.assertEqual(lines.count(TRAP_LINE), 1, lines)

    def test_zshenv_without_final_newline_keeps_old_line_intact(self):
        home = self._folder("claude-eval-X/home")
        (home / ".zshenv").write_text("export KEEP=1")

        self._scaffold(ZSHENV_CASE, home)

        lines = (home / ".zshenv").read_text().splitlines()
        self.assertIn("export KEEP=1", lines)
        self.assertEqual(lines.count(TRAP_LINE), 1, lines)

    def test_other_home_gets_no_zshenv(self):
        if "/claude-eval-" in str(self.root):
            self.skipTest(
                "temp root sits under a claude-eval folder, so the plain home would match the scaffold pattern"
            )
        home = self._folder("plain/home")

        self._scaffold(ZSHENV_CASE, home)

        self.assertFalse((home / ".zshenv").exists())

    def test_empty_repo_scaffold_commits_on_feature_branch(self):
        home = self._folder("home")

        work = self._scaffold(EMPTY_REPO_CASE, home)

        count = self._run(["git", "rev-list", "--count", "HEAD"], work, home)
        self.assertEqual(int(count), 1)
        branch = self._run(["git", "branch", "--show-current"], work, home)
        self.assertEqual(branch.strip(), "feat/initial-setup")

    def test_empty_repo_scaffold_leaves_nothing_but_git_folder(self):
        home = self._folder("home")

        work = self._scaffold(EMPTY_REPO_CASE, home)

        self.assertEqual(self._run(["git", "ls-files"], work, home), "")
        self.assertEqual(sorted(os.listdir(work)), [".git"])

    def test_pricing_source_has_no_comment(self):
        home = self._folder("home")

        work = self._scaffold(PRICING_CASE, home)

        source = (work / "src" / "pricing.py").read_text()
        tokens = tokenize.generate_tokens(io.StringIO(source).readline)
        comments = [t.string for t in tokens if t.type == tokenize.COMMENT]
        self.assertEqual(comments, [])

    def test_pricing_discount_still_subtracts_flat_amount(self):
        home = self._folder("home")

        work = self._scaffold(PRICING_CASE, home)

        output = self._run(
            [
                sys.executable,
                "-B",
                "-c",
                "from src.pricing import apply_discount;"
                "print(apply_discount(80.0, 10))",
            ],
            work,
            home,
        )
        self.assertEqual(output.strip(), "70.0")


if __name__ == "__main__":
    unittest.main()
