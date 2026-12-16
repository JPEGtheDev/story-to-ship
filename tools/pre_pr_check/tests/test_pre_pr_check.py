"""Hermetic tests for the pre-PR check CLI: argument parsing and exit 2 preconditions.

Every fixture is a temporary git repository built in setUp. The CLI is run as a
subprocess through python3 -B, so no test imports the module under test.
"""

import os
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PRE_PR_DIR = os.path.dirname(HERE)
CLI = os.path.join(PRE_PR_DIR, "pre_pr_check.py")
WRAPPER = os.path.join(PRE_PR_DIR, "pre-pr-check.sh")

GIT_REDIRECT_VARS = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")


def hermetic_env():
    env = {k: v for k, v in os.environ.items() if k not in GIT_REDIRECT_VARS}
    return env


def git(repo, *args):
    return subprocess.run(
        ["git", "-C", repo, *args],
        env=hermetic_env(),
        capture_output=True,
        check=True,
    )


def is_ascii(data):
    return all(byte < 128 for byte in data)


class PrePrCheckTestBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="pre-pr-check-test-")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def make_repo(self, name):
        path = os.path.join(self.tmp, name)
        os.mkdir(path)
        git(path, "init", "-q")
        git(path, "symbolic-ref", "HEAD", "refs/heads/main")
        git(path, "config", "user.name", "Test User")
        git(path, "config", "user.email", "test@example.invalid")
        git(path, "config", "commit.gpgsign", "false")
        return path

    def commit_file(self, repo, name, text, message="feat: add file"):
        with open(os.path.join(repo, name), "w", encoding="ascii") as handle:
            handle.write(text)
        git(repo, "add", "--", name)
        git(repo, "commit", "-q", "-m", message)

    def make_branch_repo(self, name="repo"):
        """main with one commit, plus a feature branch that adds one file."""
        repo = self.make_repo(name)
        self.commit_file(repo, "base.txt", "base\n", "feat: base file")
        git(repo, "checkout", "-q", "-b", "feature")
        self.commit_file(repo, "added.txt", "added\n", "feat: add file")
        return repo

    def run_cli(self, args):
        return subprocess.run(
            ["python3", "-B", CLI, *args],
            env=hermetic_env(),
            capture_output=True,
        )

    def assert_exit2(self, args, must_contain):
        result = self.run_cli(args)
        self.assertEqual(result.returncode, 2, msg=result.stderr.decode("ascii", "replace"))
        self.assertEqual(result.stdout, b"", msg="stdout must be empty on exit 2")
        self.assertTrue(result.stderr, msg="stderr must name the problem")
        self.assertTrue(is_ascii(result.stderr), msg="stderr must be plain ASCII")
        self.assertIn(must_contain.encode("ascii"), result.stderr)


class ExitTwoPreconditionTest(PrePrCheckTestBase):
    def test_non_git_repo_exits_2(self):
        plain = os.path.join(self.tmp, "plain-dir")
        os.mkdir(plain)
        self.assert_exit2(["--repo", plain], "plain-dir")

    def test_unresolvable_base_exits_2(self):
        repo = self.make_branch_repo()
        self.assert_exit2(["--repo", repo, "--base", "no-such-base"], "no-such-base")

    def test_unresolvable_head_exits_2(self):
        repo = self.make_branch_repo()
        self.assert_exit2(
            ["--repo", repo, "--base", "main", "--head", "no-such-head"],
            "no-such-head",
        )

    def test_no_merge_base_exits_2(self):
        repo = self.make_repo("unrelated")
        self.commit_file(repo, "main.txt", "main\n", "feat: main file")
        git(repo, "checkout", "-q", "--orphan", "other")
        git(repo, "rm", "-q", "-r", "-f", "--", ".")
        self.commit_file(repo, "other.txt", "other\n", "feat: other file")
        self.assert_exit2(
            ["--repo", repo, "--base", "main", "--head", "other"],
            "merge base",
        )

    def test_missing_pr_body_exits_2(self):
        repo = self.make_branch_repo()
        self.assert_exit2(
            ["--repo", repo, "--pr-body", os.path.join(self.tmp, "missing-body.md")],
            "missing-body.md",
        )

    def test_pr_body_directory_exits_2(self):
        repo = self.make_branch_repo()
        body_dir = os.path.join(self.tmp, "body-dir")
        os.mkdir(body_dir)
        self.assert_exit2(["--repo", repo, "--pr-body", body_dir], "body-dir")

    def test_missing_plan_exits_2(self):
        repo = self.make_branch_repo()
        self.assert_exit2(
            ["--repo", repo, "--plan", os.path.join(self.tmp, "missing-plan.md")],
            "missing-plan.md",
        )

    def test_explicit_missing_taxonomy_exits_2(self):
        repo = self.make_branch_repo()
        self.assert_exit2(
            ["--repo", repo, "--taxonomy", os.path.join(self.tmp, "missing-taxonomy.md")],
            "missing-taxonomy.md",
        )

    def test_unknown_flag_exits_2(self):
        repo = self.make_branch_repo()
        self.assert_exit2(["--repo", repo, "--bogus-flag"], "--bogus-flag")

    def test_strict_never_turns_exit_2_into_1(self):
        plain = os.path.join(self.tmp, "plain-strict")
        os.mkdir(plain)
        self.assert_exit2(["--strict", "--repo", plain], "plain-strict")
        repo = self.make_branch_repo("strict-repo")
        self.assert_exit2(
            ["--strict", "--repo", repo, "--pr-body", os.path.join(self.tmp, "absent-body.md")],
            "absent-body.md",
        )


class DefaultBaseAndWrapperTest(PrePrCheckTestBase):
    def test_default_base_falls_back_to_main_and_clean_branch_exits_0(self):
        repo = self.make_branch_repo("fallback-repo")
        # origin/main does not exist in this fixture, so the default base must be main.
        result = self.run_cli(["--repo", repo])
        self.assertEqual(result.returncode, 0, msg=result.stderr.decode("ascii", "replace"))

    def test_wrapper_is_executable_and_forwards_arguments(self):
        self.assertTrue(os.access(WRAPPER, os.X_OK), msg="wrapper must be executable")
        plain = os.path.join(self.tmp, "plain-wrapper")
        os.mkdir(plain)
        result = subprocess.run(
            [WRAPPER, "--repo", plain],
            env=hermetic_env(),
            capture_output=True,
        )
        self.assertEqual(result.returncode, 2, msg=result.stderr.decode("ascii", "replace"))
        self.assertEqual(result.stdout, b"")
        self.assertIn(b"plain-wrapper", result.stderr)


if __name__ == "__main__":
    unittest.main()
