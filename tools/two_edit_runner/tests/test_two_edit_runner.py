"""Tests for the two-edit runner's verify and run subcommands, the manifest,
patch and in-place modes, and the proof digest.

Hermetic: each test builds its own temp git repo and proof directory under
tempfile, uses only the Python 3 standard library plus git, and makes no
network calls.
"""

import contextlib
import hashlib
import io
import json
import os
import shlex
import shutil
import signal
import stat
import string
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
RUNNER_DIR = os.path.dirname(TESTS_DIR)
WRAPPER = os.path.join(RUNNER_DIR, "two-edit-runner.sh")

sys.path.insert(0, RUNNER_DIR)
import two_edit_runner  # noqa: E402

MISSING = object()

CALC_ORIGINAL = "def apply(total, discount):\n    return total - discount\n"
CALC_EDITED = "def apply(total, discount):\n    return total + discount\n"
TEST_CALC = (
    "from src.calc import apply\n"
    "\n"
    "\n"
    "def test_total_applies_discount():\n"
    "    assert apply(10, 3) == 7\n"
)
MUTATION_DIFF = (
    "--- a/src/calc.py\n"
    "+++ b/src/calc.py\n"
    "@@ -1,2 +1,2 @@\n"
    " def apply(total, discount):\n"
    "-    return total - discount\n"
    "+    return total + discount\n"
)


def write_file(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="ascii", newline="") as handle:
        handle.write(text)


def sha256_file(path):
    with open(path, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


def kill_pid_from_file(pid_file):
    """Kill the process whose pid is in pid_file; ignore a missing or dead one."""
    if not os.path.isfile(pid_file):
        return
    with open(pid_file, encoding="ascii") as handle:
        pid = int(handle.read().strip())
    try:
        os.kill(pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def pid_is_gone(pid):
    """Return True when pid no longer runs: os.kill finds no such process, or
    the process is a zombie (it has exited, but its parent has not reaped it).
    A zombie still answers os.kill(pid, 0), and a sandbox or container without
    an init reaper can keep zombies around."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    try:
        with open(f"/proc/{pid}/status", encoding="ascii", errors="replace") as handle:
            for line in handle:
                if line.startswith("State:"):
                    return line.split(":", 1)[1].strip().startswith("Z")
    except FileNotFoundError:
        pass
    return False


HAS_PROC_STATUS = os.path.exists("/proc/self/status")


def read_bytes(path):
    with open(path, "rb") as handle:
        return handle.read()


def git(repo, *args):
    result = subprocess.run(
        ["git", "-C", repo, *args],
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout


def count_loose_objects(objects_dir):
    # A loose object is a file inside a two-hex-digit folder of .git/objects.
    # Files directly in objects_dir (such as maintenance.lock) and under info
    # or pack are not loose objects.
    count = 0
    for name in os.listdir(objects_dir):
        fan_out = os.path.join(objects_dir, name)
        if len(name) != 2 or not all(c in string.hexdigits for c in name):
            continue
        if not os.path.isdir(fan_out):
            continue
        count += sum(
            1 for entry in os.listdir(fan_out) if os.path.isfile(os.path.join(fan_out, entry))
        )
    return count


class VerifyTestCase(unittest.TestCase):
    def make_repo(self):
        repo = tempfile.mkdtemp(prefix="two-edit-repo-")
        self.addCleanup(shutil.rmtree, repo, True)
        git(repo, "init", "-b", "main")
        git(repo, "config", "user.name", "Test Author")
        git(repo, "config", "user.email", "test@example.invalid")
        git(repo, "config", "commit.gpgsign", "false")
        write_file(os.path.join(repo, "src", "calc.py"), CALC_ORIGINAL)
        write_file(os.path.join(repo, "tests", "test_calc.py"), TEST_CALC)
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "initial")
        return repo

    def make_proof(self, repo, recompute=True, **overrides):
        payload = {
            "schema_version": "1",
            "repo_head_sha": git(repo, "rev-parse", "HEAD").strip(),
            "target_path": "src/calc.py",
            "target_sha256": sha256_file(os.path.join(repo, "src", "calc.py")),
            "mutation_diff": MUTATION_DIFF,
            "baseline_cmd": "python3 -m unittest tests.test_calc",
            "baseline_exit": 0,
            "baseline_tail": "ok",
            "mutated_cmd": "python3 -m unittest tests.test_calc",
            "mutated_exit": 1,
            "mutated_tail": "FAIL test_total_applies_discount",
            "timed_out": False,
            "restore_verified": True,
        }
        original_digest = two_edit_runner.proof_digest(dict(payload))
        for field, value in overrides.items():
            if value is MISSING:
                payload.pop(field, None)
            else:
                payload[field] = value
        if recompute:
            digest = two_edit_runner.proof_digest(dict(payload))
        else:
            digest = original_digest
        payload["proof_sha256"] = digest
        proof_dir = tempfile.mkdtemp(prefix="two-edit-proof-")
        self.addCleanup(shutil.rmtree, proof_dir, True)
        proof_path = os.path.join(proof_dir, "proof.json")
        with open(proof_path, "w", encoding="ascii") as handle:
            handle.write(json.dumps(payload, indent=2, sort_keys=True) + "\n")
        return proof_path

    def run_verify(self, proof, repo=None, extra=(), cwd=None):
        argv = ["sh", WRAPPER, "verify", "--proof", proof]
        if repo is not None:
            argv += ["--repo", repo]
        argv += list(extra)
        result = subprocess.run(
            argv,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=120,
        )
        return result.returncode, result.stderr


class ProofDigestTest(unittest.TestCase):
    def test_proof_digest_known_value_sorted_compact_ascii(self):
        expected = hashlib.sha256(b'{"a":"x","b":1}').hexdigest()
        self.assertEqual(two_edit_runner.proof_digest({"b": 1, "a": "x"}), expected)
        self.assertEqual(
            two_edit_runner.proof_digest({"a": "x", "b": 1}),
            two_edit_runner.proof_digest({"b": 1, "a": "x"}),
        )
        non_ascii_expected = hashlib.sha256(b'{"a":"\\u00e9"}').hexdigest()
        self.assertEqual(
            two_edit_runner.proof_digest({"a": "\N{LATIN SMALL LETTER E WITH ACUTE}"}),
            non_ascii_expected,
        )


class VerifyTest(VerifyTestCase):
    def test_valid_proof_exits_zero(self):
        repo = self.make_repo()
        proof = self.make_proof(repo)
        rc, err = self.run_verify(proof, repo=repo)
        self.assertEqual(rc, 0, err)

    def test_mutated_exit_edited_without_recompute_names_proof_sha256(self):
        repo = self.make_repo()
        proof = self.make_proof(repo, recompute=False, mutated_exit=2)
        rc, err = self.run_verify(proof, repo=repo)
        self.assertEqual(rc, 1, err)
        self.assertIn("proof_sha256", err)

    def test_target_edited_uncommitted_names_target_sha256(self):
        repo = self.make_repo()
        proof = self.make_proof(repo)
        write_file(os.path.join(repo, "src", "calc.py"), CALC_EDITED)
        rc, err = self.run_verify(proof, repo=repo)
        self.assertEqual(rc, 1, err)
        self.assertIn("target_sha256", err)

    def test_new_commit_after_proof_names_repo_head_sha(self):
        repo = self.make_repo()
        proof = self.make_proof(repo)
        write_file(os.path.join(repo, "README.md"), "later\n")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "later")
        rc, err = self.run_verify(proof, repo=repo)
        self.assertEqual(rc, 1, err)
        self.assertIn("repo_head_sha", err)

    def test_uncommitted_edit_to_other_tracked_file_names_that_path(self):
        repo = self.make_repo()
        proof = self.make_proof(repo)
        write_file(
            os.path.join(repo, "tests", "test_calc.py"),
            TEST_CALC + "\n# local edit\n",
        )
        rc, err = self.run_verify(proof, repo=repo)
        self.assertEqual(rc, 1, err)
        self.assertIn("tests/test_calc.py", err)

    def test_untracked_file_does_not_fail_verify(self):
        repo = self.make_repo()
        proof = self.make_proof(repo)
        write_file(os.path.join(repo, "notes.txt"), "scratch\n")
        rc, err = self.run_verify(proof, repo=repo)
        self.assertEqual(rc, 0, err)

    def test_proof_missing_target_sha256_names_target_sha256(self):
        repo = self.make_repo()
        proof = self.make_proof(repo, target_sha256=MISSING)
        rc, err = self.run_verify(proof, repo=repo)
        self.assertEqual(rc, 1, err)
        self.assertIn("target_sha256", err)

    def test_absent_proof_file_exits_two(self):
        repo = self.make_repo()
        missing_dir = tempfile.mkdtemp(prefix="two-edit-absent-")
        self.addCleanup(shutil.rmtree, missing_dir, True)
        proof = os.path.join(missing_dir, "absent.json")
        rc, err = self.run_verify(proof, repo=repo)
        self.assertEqual(rc, 2, err)

    def test_malformed_json_proof_exits_one(self):
        repo = self.make_repo()
        proof_dir = tempfile.mkdtemp(prefix="two-edit-bad-")
        self.addCleanup(shutil.rmtree, proof_dir, True)
        proof = os.path.join(proof_dir, "proof.json")
        write_file(proof, "{not json")
        rc, err = self.run_verify(proof, repo=repo)
        self.assertEqual(rc, 1, err)

    def test_target_deleted_after_proof_exits_one(self):
        repo = self.make_repo()
        proof = self.make_proof(repo)
        os.remove(os.path.join(repo, "src", "calc.py"))
        rc, err = self.run_verify(proof, repo=repo)
        self.assertEqual(rc, 1, err)
        self.assertIn("target_sha256", err)

    def test_proof_target_through_tracked_dir_symlink_exits_one_and_names_target_sha256(
        self,
    ):
        repo = self.make_repo()
        outside = tempfile.mkdtemp(prefix="two-edit-outside-")
        self.addCleanup(shutil.rmtree, outside, True)
        write_file(os.path.join(outside, "outside.txt"), CALC_ORIGINAL)
        os.symlink(outside, os.path.join(repo, "dirlink"))
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "add dir link")
        proof = self.make_proof(
            repo,
            target_path="dirlink/outside.txt",
            target_sha256=sha256_file(os.path.join(outside, "outside.txt")),
        )
        rc, err = self.run_verify(proof, repo=repo)
        self.assertEqual(rc, 1, err)
        self.assertIn("target_sha256", err)
        self.assertIn("symlink", err)
        self.assertIn("crosses a symlink", err)

    def test_proof_target_that_is_tracked_leaf_symlink_exits_one_and_names_symlink(
        self,
    ):
        repo = self.make_repo()
        os.symlink("calc.py", os.path.join(repo, "src", "alias.py"))
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "add leaf link")
        proof = self.make_proof(repo, target_path="src/alias.py")
        rc, err = self.run_verify(proof, repo=repo)
        self.assertEqual(rc, 1, err)
        self.assertIn("target_sha256", err)
        self.assertIn("symlink", err)

    def test_proof_target_that_exists_but_is_untracked_exits_one_and_names_target(
        self,
    ):
        repo = self.make_repo()
        write_file(os.path.join(repo, ".gitignore"), "ignored.py\n")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "ignore one file")
        write_file(os.path.join(repo, "ignored.py"), CALC_ORIGINAL)
        proof = self.make_proof(
            repo,
            target_path="ignored.py",
            target_sha256=sha256_file(os.path.join(repo, "ignored.py")),
        )
        rc, err = self.run_verify(proof, repo=repo)
        self.assertEqual(rc, 1, err)
        self.assertIn("target_sha256", err)
        self.assertIn("ignored.py", err)
        self.assertIn("not tracked", err)

    def test_default_repo_is_current_directory(self):
        repo = self.make_repo()
        proof = self.make_proof(repo)
        rc, err = self.run_verify(proof, repo=None, cwd=repo)
        self.assertEqual(rc, 0, err)

    def test_hand_edited_fields_with_recomputed_digest_fail_by_name(self):
        repo = self.make_repo()
        edits = [
            ("mutated_exit", 0),
            ("timed_out", True),
            ("restore_verified", False),
            ("mutation_diff", ""),
            ("baseline_exit", 1),
        ]
        for field, value in edits:
            with self.subTest(field=field):
                proof = self.make_proof(repo, **{field: value})
                rc, err = self.run_verify(proof, repo=repo)
                self.assertEqual(rc, 1, err)
                self.assertIn(field, err)

    def test_wrong_types_with_recomputed_digest_fail_by_name(self):
        repo = self.make_repo()
        edits = [
            ("mutated_exit", "1"),
            ("timed_out", 0),
        ]
        for field, value in edits:
            with self.subTest(field=field):
                proof = self.make_proof(repo, **{field: value})
                rc, err = self.run_verify(proof, repo=repo)
                self.assertEqual(rc, 1, err)
                self.assertIn(field, err)

    def test_schema_version_other_than_one_with_recomputed_digest_fails_by_name(self):
        repo = self.make_repo()
        proof = self.make_proof(repo, schema_version="2")
        rc, err = self.run_verify(proof, repo=repo)
        self.assertEqual(rc, 1, err)
        self.assertIn("schema_version", err)

    def test_target_path_with_dot_dot_part_fails_by_name(self):
        repo = self.make_repo()
        proof = self.make_proof(repo, target_path="src/../src/calc.py")
        rc, err = self.run_verify(proof, repo=repo)
        self.assertEqual(rc, 1, err)
        self.assertIn("target_path", err)

    def test_target_path_with_leading_dot_slash_fails_by_name(self):
        repo = self.make_repo()
        proof = self.make_proof(repo, target_path="./src/calc.py")
        rc, err = self.run_verify(proof, repo=repo)
        self.assertEqual(rc, 1, err)
        self.assertIn("target_path", err)

    def test_invalid_expect_fail_regex_exits_two(self):
        repo = self.make_repo()
        proof = self.make_proof(repo)
        rc, err = self.run_verify(proof, repo=repo, extra=["--expect-fail-regex", "("])
        self.assertEqual(rc, 2, err)
        self.assertIn("invalid --expect-fail-regex", err)

    def test_extra_field_without_recompute_names_proof_sha256(self):
        repo = self.make_repo()
        proof = self.make_proof(repo, recompute=False, extra_field="x")
        rc, err = self.run_verify(proof, repo=repo)
        self.assertEqual(rc, 1, err)
        self.assertIn("proof_sha256", err)

    def test_extra_field_with_recomputed_digest_names_extra_field(self):
        repo = self.make_repo()
        proof = self.make_proof(repo, extra_field="x")
        rc, err = self.run_verify(proof, repo=repo)
        self.assertEqual(rc, 1, err)
        self.assertIn("extra_field", err)

    def test_expect_fail_regex_match_exits_zero_and_mismatch_exits_one(self):
        repo = self.make_repo()
        proof = self.make_proof(repo)
        rc, err = self.run_verify(
            proof,
            repo=repo,
            extra=["--expect-fail-regex", "FAIL test_total_applies_discount"],
        )
        self.assertEqual(rc, 0, err)
        rc, err = self.run_verify(
            proof,
            repo=repo,
            extra=["--expect-fail-regex", "NO_SUCH_TEXT_ANYWHERE"],
        )
        self.assertEqual(rc, 1, err)

    def test_repo_that_is_not_a_git_repository_exits_two(self):
        repo = self.make_repo()
        proof = self.make_proof(repo)
        plain = tempfile.mkdtemp(prefix="two-edit-plain-")
        self.addCleanup(shutil.rmtree, plain, True)
        rc, err = self.run_verify(proof, repo=plain)
        self.assertEqual(rc, 2, err)

    def test_verify_is_read_only_for_passing_and_failing_runs(self):
        repo = self.make_repo()
        proof = self.make_proof(repo)

        before_bytes = read_bytes(proof)
        before_status = git(repo, "status", "--porcelain")
        rc, err = self.run_verify(proof, repo=repo)
        self.assertEqual(rc, 0, err)
        self.assertEqual(read_bytes(proof), before_bytes)
        self.assertEqual(git(repo, "status", "--porcelain"), before_status)

        write_file(os.path.join(repo, "src", "calc.py"), CALC_EDITED)
        before_bytes = read_bytes(proof)
        before_status = git(repo, "status", "--porcelain")
        rc, err = self.run_verify(proof, repo=repo)
        self.assertEqual(rc, 1, err)
        self.assertEqual(read_bytes(proof), before_bytes)
        self.assertEqual(git(repo, "status", "--porcelain"), before_status)

    def test_verify_leaves_index_hash_unchanged_after_tracked_file_touch(self):
        repo = self.make_repo()
        proof = self.make_proof(repo)
        index_rel = git(repo, "rev-parse", "--git-path", "index").strip()
        index_path = os.path.join(repo, index_rel)
        # A mtime older than the index avoids git's racy-timestamp path, which
        # skips the index rewrite when the touch lands in the same instant.
        past = time.time() - 60
        os.utime(os.path.join(repo, "src", "calc.py"), (past, past))
        before_hash = sha256_file(index_path)
        rc, err = self.run_verify(proof, repo=repo)
        self.assertEqual(rc, 0, err)
        self.assertEqual(sha256_file(index_path), before_hash)

    def test_verify_with_repo_in_subdirectory_exits_zero_for_valid_proof(self):
        repo = self.make_repo()
        proof = self.make_proof(repo)
        rc, err = self.run_verify(proof, repo=os.path.join(repo, "src"))
        self.assertEqual(rc, 0, err)

    def test_unknown_flag_exits_two(self):
        repo = self.make_repo()
        proof = self.make_proof(repo)
        rc, err = self.run_verify(proof, repo=repo, extra=["--no-such-flag"])
        self.assertEqual(rc, 2, err)


CHECK_SCRIPT = (
    "#!/bin/sh\n"
    "if grep -q 'total - discount' src/calc.py; then\n"
    "  echo ok test_total_applies_discount\n"
    "  exit 0\n"
    "fi\n"
    "echo FAIL test_total_applies_discount\n"
    "exit 1\n"
)
RUN_TEST_CMD = "sh tests/check.sh"


class RunTest(VerifyTestCase):
    def make_tmp_dir(self):
        path = tempfile.mkdtemp(prefix="two-edit-run-tmp-")
        self.addCleanup(shutil.rmtree, path, True)
        return path

    def make_check_repo(self):
        repo = tempfile.mkdtemp(prefix="two-edit-run-repo-")
        self.addCleanup(shutil.rmtree, repo, True)
        git(repo, "init", "-b", "main")
        git(repo, "config", "user.name", "Test Author")
        git(repo, "config", "user.email", "test@example.invalid")
        git(repo, "config", "commit.gpgsign", "false")
        write_file(os.path.join(repo, "src", "calc.py"), CALC_ORIGINAL)
        write_file(os.path.join(repo, "tests", "check.sh"), CHECK_SCRIPT)
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "initial")
        return repo

    def out_path(self):
        return os.path.join(self.make_tmp_dir(), "proof.json")

    def valid_args(self, target="src/calc.py"):
        return [
            "--target",
            target,
            "--replace-old",
            "total - discount",
            "--replace-new",
            "total + discount",
            "--test-cmd",
            RUN_TEST_CMD,
        ]

    def run_runner(self, repo, out, tmp, args):
        env = dict(os.environ)
        env["TMPDIR"] = tmp
        argv = ["sh", WRAPPER, "run", "--repo", repo, "--out", out, *args]
        result = subprocess.run(
            argv,
            capture_output=True,
            text=True,
            timeout=120,
            env=env,
        )
        return result.returncode, result.stderr

    def marker_path(self):
        return os.path.join(self.make_tmp_dir(), "test-cmd-ran")

    def touch_args(self, args, marker):
        args[args.index("--test-cmd") + 1] = "touch " + shlex.quote(marker)
        return args

    def assert_marker_absent(self, marker, err):
        self.assertFalse(
            os.path.exists(marker),
            "test command ran before the rejection: " + err,
        )

    def test_valid_run_writes_proof_that_verifies(self):
        repo = self.make_check_repo()
        original_sha = sha256_file(os.path.join(repo, "src", "calc.py"))
        head = git(repo, "rev-parse", "HEAD").strip()
        out = self.out_path()
        rc, err = self.run_runner(repo, out, self.make_tmp_dir(), self.valid_args())
        self.assertEqual(rc, 0, err)
        self.assertTrue(os.path.isfile(out), "no proof file was written")
        raw = read_bytes(out)
        self.assertTrue(raw.isascii(), "proof file is not plain ASCII")
        proof = json.loads(raw.decode("ascii"))
        self.assertEqual(proof["baseline_exit"], 0)
        self.assertNotEqual(proof["mutated_exit"], 0)
        self.assertIs(proof["timed_out"], False)
        self.assertIs(proof["restore_verified"], True)
        self.assertIn("test_total_applies_discount", proof["mutated_tail"])
        diff = proof["mutation_diff"]
        self.assertTrue(diff, "mutation_diff is empty")
        self.assertTrue(diff.isascii(), "mutation_diff is not plain ASCII")
        diff_lines = diff.splitlines()
        removed = [line for line in diff_lines if line.startswith("-")]
        added = [line for line in diff_lines if line.startswith("+")]
        self.assertTrue(
            any(not line.startswith("---") for line in removed),
            "mutation_diff has no removed line",
        )
        self.assertTrue(
            any(not line.startswith("+++") for line in added),
            "mutation_diff has no added line",
        )
        self.assertEqual(proof["target_path"], "src/calc.py")
        self.assertEqual(proof["target_sha256"], original_sha)
        self.assertEqual(proof["repo_head_sha"], head)
        rc, err = self.run_verify(out, repo=repo)
        self.assertEqual(rc, 0, err)

    def test_default_run_leaves_live_repo_bytes_and_status_unchanged(self):
        repo = self.make_check_repo()
        tracked = [name for name in git(repo, "ls-files", "-z").split("\0") if name]
        before_bytes = {name: read_bytes(os.path.join(repo, name)) for name in tracked}
        before_status = git(repo, "status", "--porcelain")
        rc, err = self.run_runner(
            repo, self.out_path(), self.make_tmp_dir(), self.valid_args()
        )
        self.assertEqual(rc, 0, err)
        after_bytes = {name: read_bytes(os.path.join(repo, name)) for name in tracked}
        self.assertEqual(after_bytes, before_bytes)
        self.assertEqual(git(repo, "status", "--porcelain"), before_status)

    def test_dirty_tracked_tree_without_in_place_exits_one_and_writes_no_proof(self):
        repo = self.make_check_repo()
        write_file(
            os.path.join(repo, "tests", "check.sh"),
            CHECK_SCRIPT + "# local edit\n",
        )
        out = self.out_path()
        rc, err = self.run_runner(repo, out, self.make_tmp_dir(), self.valid_args())
        self.assertEqual(rc, 1, err)
        self.assertFalse(os.path.exists(out), "proof written for a dirty tree")

    def test_untracked_file_from_mutated_run_exits_one_and_writes_no_proof(self):
        repo = self.make_check_repo()
        stray_cmd = (
            "if grep -q 'total - discount' src/calc.py; then exit 0; fi; "
            "touch stray-from-mutation.txt; exit 1"
        )
        args = self.valid_args()
        args[args.index("--test-cmd") + 1] = stray_cmd
        out = self.out_path()
        rc, err = self.run_runner(repo, out, self.make_tmp_dir(), args)
        self.assertEqual(rc, 1, err)
        self.assertIn("git status differs", err)
        self.assertFalse(os.path.exists(out), "proof written after a restore failure")

    def test_target_outside_repo_or_absolute_exits_two(self):
        repo = self.make_check_repo()
        targets = ["../outside.py", os.path.join(repo, "src", "calc.py")]
        for target in targets:
            with self.subTest(target=target):
                rc, err = self.run_runner(
                    repo,
                    self.out_path(),
                    self.make_tmp_dir(),
                    self.valid_args(target=target),
                )
                self.assertEqual(rc, 2, err)

    def test_target_with_dot_or_empty_path_part_exits_two_naming_path_rule(self):
        repo = self.make_check_repo()
        targets = ["./src/calc.py", "src//calc.py", "src/./calc.py", "src/calc.py/"]
        for target in targets:
            with self.subTest(target=target):
                out = self.out_path()
                rc, err = self.run_runner(
                    repo,
                    out,
                    self.make_tmp_dir(),
                    self.valid_args(target=target),
                )
                self.assertEqual(rc, 2, err)
                self.assertIn("--target", err)
                self.assertIn("no . or empty parts", err)
                self.assertFalse(
                    os.path.exists(out), "proof written for a bad target path"
                )

    def make_dir_symlink_repo(self):
        repo = self.make_check_repo()
        outside = tempfile.mkdtemp(prefix="two-edit-outside-")
        self.addCleanup(shutil.rmtree, outside, True)
        outside_file = os.path.join(outside, "outside.txt")
        write_file(outside_file, CALC_ORIGINAL)
        os.symlink(outside, os.path.join(repo, "dirlink"))
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "add dir link")
        return repo, outside_file

    def assert_dir_symlink_target_rejected(self, extra):
        repo, outside_file = self.make_dir_symlink_repo()
        before = read_bytes(outside_file)
        out = self.out_path()
        marker = self.marker_path()
        args = self.touch_args(
            self.valid_args(target="dirlink/outside.txt") + extra, marker
        )
        rc, err = self.run_runner(repo, out, self.make_tmp_dir(), args)
        self.assert_marker_absent(marker, err)
        self.assertEqual(rc, 2, err)
        self.assertIn("crosses a symlink", err)
        self.assertEqual(read_bytes(outside_file), before, "outside file changed")
        self.assertFalse(os.path.exists(out), "proof written for a symlinked target")
        self.assertEqual(git(repo, "status", "--porcelain"), "")

    def test_run_target_through_tracked_dir_symlink_exits_two_and_keeps_outside_file(
        self,
    ):
        self.assert_dir_symlink_target_rejected([])

    def test_run_in_place_target_through_tracked_dir_symlink_exits_two_and_keeps_outside_file(
        self,
    ):
        self.assert_dir_symlink_target_rejected(["--in-place"])

    def test_run_target_that_is_untracked_exits_two_and_writes_no_proof(self):
        repo = self.make_check_repo()
        write_file(os.path.join(repo, "src", "extra.py"), CALC_ORIGINAL)
        before_status = git(repo, "status", "--porcelain")
        out = self.out_path()
        marker = self.marker_path()
        args = self.touch_args(self.valid_args(target="src/extra.py"), marker)
        rc, err = self.run_runner(repo, out, self.make_tmp_dir(), args)
        self.assert_marker_absent(marker, err)
        self.assertEqual(rc, 2, err)
        self.assertIn("not tracked", err)
        self.assertFalse(os.path.exists(out), "proof written for an untracked target")
        # src/extra.py is untracked before the run, so compare to the pre-run status.
        self.assertEqual(git(repo, "status", "--porcelain"), before_status)

    def test_run_in_place_target_that_is_untracked_exits_two_and_does_not_run_the_test_command(
        self,
    ):
        repo = self.make_check_repo()
        write_file(os.path.join(repo, "src", "extra.py"), CALC_ORIGINAL)
        before_status = git(repo, "status", "--porcelain")
        out = self.out_path()
        marker = self.marker_path()
        args = self.touch_args(
            self.valid_args(target="src/extra.py") + ["--in-place"], marker
        )
        rc, err = self.run_runner(repo, out, self.make_tmp_dir(), args)
        self.assert_marker_absent(marker, err)
        self.assertEqual(rc, 2, err)
        self.assertFalse(os.path.exists(out), "proof written for an untracked target")
        # src/extra.py is untracked before the run, so compare to the pre-run status.
        self.assertEqual(git(repo, "status", "--porcelain"), before_status)

    def test_out_whose_parent_folder_is_missing_exits_two(self):
        repo = self.make_check_repo()
        out = os.path.join(self.make_tmp_dir(), "no-such-folder", "proof.json")
        rc, err = self.run_runner(repo, out, self.make_tmp_dir(), self.valid_args())
        self.assertEqual(rc, 2, err)

    def test_zero_timeout_exits_two(self):
        repo = self.make_check_repo()
        args = self.valid_args() + ["--timeout", "0"]
        rc, err = self.run_runner(repo, self.out_path(), self.make_tmp_dir(), args)
        self.assertEqual(rc, 2, err)
        self.assertIn("--timeout must be a positive integer", err)

    def test_negative_timeout_exits_two(self):
        repo = self.make_check_repo()
        args = self.valid_args() + ["--timeout", "-1"]
        rc, err = self.run_runner(repo, self.out_path(), self.make_tmp_dir(), args)
        self.assertEqual(rc, 2, err)
        self.assertIn("--timeout must be a positive integer", err)

    def test_mutation_source_must_be_exactly_one(self):
        repo = self.make_check_repo()
        patch_dir = self.make_tmp_dir()
        patch_file = os.path.join(patch_dir, "change.diff")
        write_file(patch_file, MUTATION_DIFF)
        neither = ["--target", "src/calc.py", "--test-cmd", RUN_TEST_CMD]
        both = self.valid_args() + ["--patch", patch_file]
        for label, args in [("neither", neither), ("both", both)]:
            with self.subTest(sources=label):
                rc, err = self.run_runner(
                    repo, self.out_path(), self.make_tmp_dir(), args
                )
                self.assertEqual(rc, 2, err)

    def test_only_one_replace_flag_exits_two_with_pairing_message(self):
        repo = self.make_check_repo()
        base = ["--target", "src/calc.py", "--test-cmd", RUN_TEST_CMD]
        cases = [
            ("old_only", ["--replace-old", "total - discount"]),
            ("new_only", ["--replace-new", "total + discount"]),
        ]
        for label, flags in cases:
            with self.subTest(flags=label):
                rc, err = self.run_runner(
                    repo, self.out_path(), self.make_tmp_dir(), base + flags
                )
                self.assertEqual(rc, 2, err)
                self.assertIn("must be given together", err)

    def test_empty_replace_old_exits_two_with_empty_message(self):
        repo = self.make_check_repo()
        args = self.valid_args()
        args[args.index("--replace-old") + 1] = ""
        rc, err = self.run_runner(repo, self.out_path(), self.make_tmp_dir(), args)
        self.assertEqual(rc, 2, err)
        self.assertIn("must not be empty", err)

    def test_invalid_expect_fail_regex_exits_two(self):
        repo = self.make_check_repo()
        args = self.valid_args() + ["--expect-fail-regex", "("]
        rc, err = self.run_runner(repo, self.out_path(), self.make_tmp_dir(), args)
        self.assertEqual(rc, 2, err)
        self.assertIn("invalid --expect-fail-regex", err)

    def test_replace_old_must_occur_exactly_once(self):
        repo = self.make_check_repo()
        write_file(
            os.path.join(repo, "src", "calc.py"),
            "total - discount\ntotal - discount\n",
        )
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "duplicate")
        cases = [("twice", "total - discount"), ("zero", "total * discount")]
        for label, old in cases:
            with self.subTest(occurrences=label):
                args = [
                    "--target",
                    "src/calc.py",
                    "--replace-old",
                    old,
                    "--replace-new",
                    "total + discount",
                    "--test-cmd",
                    RUN_TEST_CMD,
                ]
                rc, err = self.run_runner(
                    repo, self.out_path(), self.make_tmp_dir(), args
                )
                self.assertEqual(rc, 2, err)

    def test_out_inside_repo_exits_two(self):
        repo = self.make_check_repo()
        out = os.path.join(repo, "proof.json")
        rc, err = self.run_runner(repo, out, self.make_tmp_dir(), self.valid_args())
        self.assertEqual(rc, 2, err)

    def test_runner_temp_dir_is_empty_after_success_and_baseline_failure(self):
        repo = self.make_check_repo()
        failing = self.valid_args()
        failing[failing.index("--test-cmd") + 1] = "exit 1"
        cases = [("success", self.valid_args(), 0), ("baseline_failure", failing, 1)]
        for label, args, expected_rc in cases:
            with self.subTest(case=label):
                tmp = self.make_tmp_dir()
                rc, err = self.run_runner(repo, self.out_path(), tmp, args)
                self.assertEqual(rc, expected_rc, err)
                self.assertEqual(os.listdir(tmp), [])

    def test_build_isolated_copy_copies_tracked_content_only(self):
        repo = self.make_check_repo()
        write_file(os.path.join(repo, "bin", "tool.sh"), "#!/bin/sh\necho tool\n")
        os.chmod(os.path.join(repo, "bin", "tool.sh"), 0o755)
        os.symlink("src/calc.py", os.path.join(repo, "alias.py"))
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "extras")
        write_file(os.path.join(repo, "untracked.txt"), "scratch\n")
        write_file(os.path.join(repo, ".worktrees", "feature", "note.txt"), "wt\n")
        dest = os.path.join(self.make_tmp_dir(), "copy")

        two_edit_runner.build_isolated_copy(repo, dest)

        self.assertTrue(os.path.isdir(dest), "build_isolated_copy did not create dest")
        self.assertEqual(
            read_bytes(os.path.join(dest, "src", "calc.py")),
            read_bytes(os.path.join(repo, "src", "calc.py")),
        )
        self.assertFalse(os.path.lexists(os.path.join(dest, "untracked.txt")))
        self.assertFalse(os.path.lexists(os.path.join(dest, ".worktrees")))
        alias = os.path.join(dest, "alias.py")
        self.assertTrue(os.path.islink(alias), "tracked symlink was not kept")
        self.assertEqual(os.readlink(alias), "src/calc.py")
        mode = os.stat(os.path.join(dest, "bin", "tool.sh")).st_mode
        self.assertTrue(mode & stat.S_IXUSR, "executable bit was lost")
        self.assertEqual(git(dest, "status", "--porcelain"), "")
        self.assertEqual(
            git(dest, "rev-parse", "HEAD").strip(),
            git(repo, "rev-parse", "HEAD").strip(),
        )
        alternates = os.path.join(dest, ".git", "objects", "info", "alternates")
        self.assertTrue(os.path.isfile(alternates), "no alternates file")
        names = read_bytes(alternates).decode("ascii").strip()
        self.assertTrue(os.path.isabs(names), "alternates path is not absolute")
        git_objects = git(repo, "rev-parse", "--git-path", "objects").strip()
        real_objects = os.path.join(repo, git_objects)
        self.assertEqual(os.path.realpath(names), os.path.realpath(real_objects))

    def test_commit_in_isolated_copy_leaves_real_object_store_untouched(self):
        repo = self.make_check_repo()
        objects = os.path.join(repo, ".git", "objects")
        before = count_loose_objects(objects)
        dest = os.path.join(self.make_tmp_dir(), "copy")

        two_edit_runner.build_isolated_copy(repo, dest)

        self.assertTrue(os.path.isdir(dest), "build_isolated_copy did not create dest")
        git(
            dest,
            "-c",
            "user.name=x",
            "-c",
            "user.email=x@example.invalid",
            "commit",
            "--allow-empty",
            "-m",
            "probe",
        )
        self.assertEqual(count_loose_objects(objects), before)

    def test_count_loose_objects_with_maintenance_lock_returns_same_count(self):
        # Arrange
        repo = self.make_check_repo()
        objects = os.path.join(repo, ".git", "objects")
        before = count_loose_objects(objects)

        # Act
        write_file(os.path.join(objects, "maintenance.lock"), "")
        after = count_loose_objects(objects)

        # Assert
        self.assertEqual(after, before, "maintenance.lock was counted as a loose object")

    def test_count_loose_objects_after_new_object_is_one_higher(self):
        # Arrange
        repo = self.make_check_repo()
        objects = os.path.join(repo, ".git", "objects")
        before = count_loose_objects(objects)
        content = os.path.join(self.make_tmp_dir(), "new.txt")
        write_file(content, "loose object probe for the count test\n")

        # Act
        git(repo, "hash-object", "-w", content)
        after = count_loose_objects(objects)

        # Assert
        self.assertEqual(after, before + 1)

    def test_count_loose_objects_ignores_files_outside_hex_folders(self):
        # Arrange
        repo = self.make_check_repo()
        objects = os.path.join(repo, ".git", "objects")
        before = count_loose_objects(objects)

        # Act
        write_file(os.path.join(objects, "info", "probe"), "probe\n")
        write_file(os.path.join(objects, "pack", "probe"), "probe\n")
        write_file(os.path.join(objects, "zz", "probe"), "probe\n")
        after = count_loose_objects(objects)

        # Assert
        self.assertEqual(after, before, "a file outside a two-hex-digit folder was counted")

    def test_build_isolated_copy_accepts_linked_worktree(self):
        repo = self.make_check_repo()
        parent = self.make_tmp_dir()
        wt = os.path.join(parent, "wt")
        git(repo, "worktree", "add", "-q", "-b", "probe-branch", wt)
        dest = os.path.join(parent, "copy")

        two_edit_runner.build_isolated_copy(wt, dest)

        self.assertTrue(os.path.isdir(dest), "build_isolated_copy did not create dest")
        self.assertEqual(
            git(dest, "rev-parse", "HEAD").strip(),
            git(wt, "rev-parse", "HEAD").strip(),
        )
        log = subprocess.run(
            ["git", "-C", dest, "log", "-1"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(log.returncode, 0, log.stderr)


# Prefix for a mutated run: exit 0 while the original target text is present
# (the baseline run), so only the mutated run reaches the body that follows.
MUTATED_GUARD = "if grep -q 'total - discount' src/calc.py; then exit 0; fi; "


class PidIsGoneTest(unittest.TestCase):
    @unittest.skipUnless(HAS_PROC_STATUS, "needs /proc/self/status")
    def test_zombie_process_counts_as_gone_before_it_is_reaped(self):
        proc = subprocess.Popen(["true"])
        self.addCleanup(proc.wait)
        deadline = time.monotonic() + 5
        while True:
            with open(f"/proc/{proc.pid}/status", encoding="ascii") as handle:
                state = next(
                    line for line in handle if line.startswith("State:")
                )
            if state.split(":", 1)[1].strip().startswith("Z"):
                break
            if time.monotonic() > deadline:
                self.fail(f"child {proc.pid} never became a zombie")
            time.sleep(0.05)
        self.assertTrue(pid_is_gone(proc.pid))


class RunFailureTest(VerifyTestCase):
    # Reuse the RunTest fixture helpers without copying RunTest's test methods.
    make_tmp_dir = RunTest.make_tmp_dir
    make_check_repo = RunTest.make_check_repo
    out_path = RunTest.out_path
    valid_args = RunTest.valid_args
    run_runner = RunTest.run_runner

    def args_with_cmd(self, cmd):
        args = self.valid_args()
        args[args.index("--test-cmd") + 1] = cmd
        return args

    def assert_pid_dead(self, pid_file):
        self.assertTrue(os.path.isfile(pid_file), "no pid file was written")
        with open(pid_file, encoding="ascii") as handle:
            pid = int(handle.read().strip())
        deadline = time.monotonic() + 3
        while True:
            if pid_is_gone(pid):
                return
            if time.monotonic() > deadline:
                self.fail(f"process {pid} still alive 3 seconds after the timeout")
            time.sleep(0.05)

    def run_runner_in_process(
        self, repo, out, tmp, args, timeout=0.3, drain_seconds=0.25
    ):
        """Run two_edit_runner.main in-process with tightened timeout and drain."""
        argv = ["run", "--repo", repo, "--out", out, *args]
        orig_run_test = two_edit_runner.run_test
        stderr_buf = io.StringIO()

        def fast_run_test(cmd, cwd, _timeout):
            return orig_run_test(cmd, cwd, timeout)

        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.dict(os.environ, {"TMPDIR": tmp}))
            stack.enter_context(mock.patch.object(tempfile, "tempdir", tmp))
            stack.enter_context(
                mock.patch.object(two_edit_runner, "KILL_DRAIN_SECONDS", drain_seconds)
            )
            stack.enter_context(
                mock.patch.object(two_edit_runner, "run_test", fast_run_test)
            )
            stack.enter_context(mock.patch.object(sys, "stderr", stderr_buf))
            rc = two_edit_runner.main(argv)
        return rc, stderr_buf.getvalue()

    def run_timeout_case(self, build_cmd, use_cli=False):
        repo = self.make_check_repo()
        pid_file = os.path.join(self.make_tmp_dir(), "pid")
        out = self.out_path()
        args = self.args_with_cmd(build_cmd(shlex.quote(pid_file)))
        args += ["--timeout", "1"]
        runner = self.run_runner if use_cli else self.run_runner_in_process
        rc, err = runner(repo, out, self.make_tmp_dir(), args)
        self.assertEqual(rc, 1, err)
        self.assertFalse(os.path.exists(out), "proof written after a timeout")
        self.assert_pid_dead(pid_file)

    def test_failing_baseline_exits_one_and_leaves_target_unchanged(self):
        repo = self.make_check_repo()
        target = os.path.join(repo, "src", "calc.py")
        before_bytes = read_bytes(target)
        before_status = git(repo, "status", "--porcelain")
        out = self.out_path()
        args = self.args_with_cmd("exit 1")
        rc, err = self.run_runner(repo, out, self.make_tmp_dir(), args)
        self.assertEqual(rc, 1, err)
        self.assertFalse(os.path.exists(out), "proof written for a failing baseline")
        self.assertEqual(read_bytes(target), before_bytes)
        self.assertEqual(git(repo, "status", "--porcelain"), before_status)

    def test_no_op_edit_exits_one_and_writes_no_proof(self):
        repo = self.make_check_repo()
        out = self.out_path()
        args = self.valid_args()
        args[args.index("--replace-new") + 1] = "total - discount"
        rc, err = self.run_runner(repo, out, self.make_tmp_dir(), args)
        self.assertEqual(rc, 1, err)
        self.assertFalse(os.path.exists(out), "proof written for a no-op edit")

    def test_mutated_test_that_still_passes_exits_one_and_writes_no_proof(self):
        repo = self.make_check_repo()
        out = self.out_path()
        rc, err = self.run_runner(
            repo, out, self.make_tmp_dir(), self.args_with_cmd("true")
        )
        self.assertEqual(rc, 1, err)
        self.assertFalse(os.path.exists(out), "proof written for a passing mutation")

    def test_mutated_run_timeout_exits_one_and_kills_sleep(self):
        self.run_timeout_case(
            lambda pid: MUTATED_GUARD + "sleep 120 & echo $! > " + pid + "; wait"
        )

    def test_baseline_timeout_exits_one_and_kills_sleep(self):
        self.run_timeout_case(
            lambda pid: "sleep 120 & echo $! > " + pid + "; wait",
            use_cli=True,
        )

    def test_child_ignoring_sigterm_is_dead_after_timeout(self):
        self.run_timeout_case(
            lambda pid: MUTATED_GUARD
            + "trap '' TERM; sleep 120 & echo $! > "
            + pid
            + "; wait"
        )

    def test_grandchild_in_subshell_is_dead_after_timeout(self):
        self.run_timeout_case(
            lambda pid: MUTATED_GUARD
            + "( sleep 120 & echo $! > "
            + pid
            + "; wait ) & wait"
        )

    def test_setsid_child_holding_stdout_does_not_block_past_timeout(self):
        repo = self.make_check_repo()
        pid_file = os.path.join(self.make_tmp_dir(), "pid")
        self.addCleanup(kill_pid_from_file, pid_file)
        out = self.out_path()
        cmd = "setsid sh -c 'sleep 20' & echo $! > " + shlex.quote(pid_file) + "; wait"
        args = self.args_with_cmd(cmd)
        args += ["--timeout", "1"]
        started = time.monotonic()
        rc, err = self.run_runner_in_process(repo, out, self.make_tmp_dir(), args)
        elapsed = time.monotonic() - started
        self.assertEqual(rc, 1, err)
        self.assertTrue(os.path.isfile(pid_file), "no pid file was written")
        self.assertLess(elapsed, 12, f"run took {elapsed:.1f} seconds")
        self.assertFalse(os.path.exists(out), "proof written after a timeout")

    def test_expect_fail_regex_must_match_mutated_tail(self):
        repo = self.make_check_repo()
        cases = [
            ("no_match", "NO_SUCH_TEXT_ANYWHERE", 1),
            ("match", "FAIL test_total_applies_discount", 0),
        ]
        for label, regex, expected_rc in cases:
            with self.subTest(regex=label):
                out = self.out_path()
                args = self.valid_args() + ["--expect-fail-regex", regex]
                rc, err = self.run_runner(repo, out, self.make_tmp_dir(), args)
                self.assertEqual(rc, expected_rc, err)
                self.assertEqual(os.path.exists(out), expected_rc == 0)

    def test_mutated_tail_is_last_forty_lines_or_empty(self):
        repo = self.make_check_repo()
        many_lines = (
            MUTATED_GUARD
            + "i=1; while [ $i -le 100 ]; do echo line$i; i=$((i+1)); done; "
            + "echo ERRLINE >&2; exit 1"
        )
        out = self.out_path()
        rc, err = self.run_runner(
            repo, out, self.make_tmp_dir(), self.args_with_cmd(many_lines)
        )
        self.assertEqual(rc, 0, err)
        tail = json.loads(read_bytes(out).decode("ascii"))["mutated_tail"]
        lines = tail.splitlines()
        self.assertEqual(len(lines), 40)
        self.assertEqual(lines[-1], "ERRLINE")
        self.assertEqual(lines[0], "line62")

        out = self.out_path()
        rc, err = self.run_runner(
            repo,
            out,
            self.make_tmp_dir(),
            self.args_with_cmd(MUTATED_GUARD + "exit 1"),
        )
        self.assertEqual(rc, 0, err)
        tail = json.loads(read_bytes(out).decode("ascii"))["mutated_tail"]
        self.assertEqual(tail, "")

    def test_non_ascii_mutated_output_is_escaped_in_proof(self):
        repo = self.make_check_repo()
        out = self.out_path()
        cmd = MUTATED_GUARD + r"printf 'caf\303\251\n'; exit 1"
        args = self.args_with_cmd(cmd)
        rc, err = self.run_runner(repo, out, self.make_tmp_dir(), args)
        self.assertEqual(rc, 0, err)
        raw = read_bytes(out)
        self.assertTrue(raw.isascii(), "proof bytes are not plain ASCII")
        tail = json.loads(raw.decode("ascii"))["mutated_tail"]
        self.assertIn("caf\\xe9", tail)


# Both files must contain the replaced text, so a mutation of either one
# makes the mutated run fail, whichever file the rule's target is.
BOTH_CHECK_SCRIPT = (
    "#!/bin/sh\n"
    "if grep -q 'total - discount' src/calc.py"
    " && grep -q 'total - discount' src/sub/deep.py; then\n"
    "  echo ok test_total_applies_discount\n"
    "  exit 0\n"
    "fi\n"
    "echo FAIL test_total_applies_discount\n"
    "exit 1\n"
)
DEEP_ORIGINAL = "def apply(total, discount):\n    return total - discount\n"


class ManifestTest(VerifyTestCase):
    # Reuse the RunTest fixture helpers without copying RunTest's test methods.
    make_tmp_dir = RunTest.make_tmp_dir
    make_check_repo = RunTest.make_check_repo
    out_path = RunTest.out_path
    run_runner = RunTest.run_runner

    def make_manifest_repo(self):
        repo = self.make_check_repo()
        write_file(os.path.join(repo, "tests", "check.sh"), BOTH_CHECK_SCRIPT)
        write_file(os.path.join(repo, "docs", "x.md"), "alpha\n")
        write_file(os.path.join(repo, "src", "sub", "deep.py"), DEEP_ORIGINAL)
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "manifest fixtures")
        return repo

    def marker_cmd(self, marker):
        return (
            "sh tests/check.sh; rc=$?; echo ran >> "
            + shlex.quote(marker)
            + "; exit $rc"
        )

    def write_text(self, text):
        path = os.path.join(self.make_tmp_dir(), "test-commands.json")
        write_file(path, text)
        return path

    def write_manifest(self, rules):
        return self.write_text(json.dumps({"rules": rules}))

    def manifest_args(
        self,
        target="src/calc.py",
        old="total - discount",
        new="total + discount",
        manifest=None,
        test_cmd=None,
    ):
        args = ["--target", target, "--replace-old", old, "--replace-new", new]
        if manifest is not None:
            args += ["--manifest", manifest]
        if test_cmd is not None:
            args += ["--test-cmd", test_cmd]
        return args

    def test_matching_rule_runs_its_command_and_skips_earlier_non_match(self):
        repo = self.make_manifest_repo()
        tmp = self.make_tmp_dir()
        docs_marker = os.path.join(tmp, "docs.ran")
        py_marker = os.path.join(tmp, "py.ran")
        manifest = self.write_manifest(
            [
                {"glob": "docs/*.md", "cmd": self.marker_cmd(docs_marker)},
                {"glob": "src/*.py", "cmd": self.marker_cmd(py_marker)},
            ]
        )
        rc, err = self.run_runner(
            repo,
            self.out_path(),
            self.make_tmp_dir(),
            self.manifest_args(manifest=manifest),
        )
        self.assertEqual(rc, 0, err)
        self.assertTrue(os.path.exists(py_marker), "matching rule command did not run")
        self.assertFalse(os.path.exists(docs_marker), "non-matching rule command ran")

    def test_unmatched_target_without_test_cmd_exits_two_and_writes_no_proof(self):
        repo = self.make_manifest_repo()
        out = self.out_path()
        manifest = self.write_manifest(
            [
                {
                    "glob": "src/*.py",
                    "cmd": self.marker_cmd(os.path.join(self.make_tmp_dir(), "py.ran")),
                }
            ]
        )
        args = self.manifest_args(
            target="docs/x.md", old="alpha", new="beta", manifest=manifest
        )
        rc, err = self.run_runner(repo, out, self.make_tmp_dir(), args)
        self.assertEqual(rc, 2, err)
        self.assertTrue(err.strip(), "no diagnostic was written")
        lowered = err.lower()
        self.assertTrue(
            "manifest" in lowered or "test command" in lowered,
            "diagnostic does not mention the manifest or the test command: " + err,
        )
        self.assertFalse(os.path.exists(out), "proof written for an unmatched target")

    def test_explicit_test_cmd_wins_over_matching_manifest_rule(self):
        repo = self.make_manifest_repo()
        tmp = self.make_tmp_dir()
        explicit_marker = os.path.join(tmp, "explicit.ran")
        rule_marker = os.path.join(tmp, "rule.ran")
        manifest = self.write_manifest(
            [{"glob": "src/*.py", "cmd": self.marker_cmd(rule_marker)}]
        )
        args = self.manifest_args(
            manifest=manifest, test_cmd=self.marker_cmd(explicit_marker)
        )
        rc, err = self.run_runner(repo, self.out_path(), self.make_tmp_dir(), args)
        self.assertEqual(rc, 0, err)
        self.assertTrue(
            os.path.exists(explicit_marker), "explicit --test-cmd did not run"
        )
        self.assertFalse(
            os.path.exists(rule_marker), "manifest rule ran despite --test-cmd"
        )

    def test_first_matching_rule_wins_when_two_rules_match(self):
        repo = self.make_manifest_repo()
        tmp = self.make_tmp_dir()
        first_marker = os.path.join(tmp, "first.ran")
        second_marker = os.path.join(tmp, "second.ran")
        manifest = self.write_manifest(
            [
                {"glob": "src/*.py", "cmd": self.marker_cmd(first_marker)},
                {"glob": "src/*", "cmd": self.marker_cmd(second_marker)},
            ]
        )
        rc, err = self.run_runner(
            repo,
            self.out_path(),
            self.make_tmp_dir(),
            self.manifest_args(manifest=manifest),
        )
        self.assertEqual(rc, 0, err)
        self.assertTrue(os.path.exists(first_marker), "first matching rule did not run")
        self.assertFalse(os.path.exists(second_marker), "second matching rule also ran")

    def test_star_glob_crosses_slash_and_matches_nested_target(self):
        repo = self.make_manifest_repo()
        marker = os.path.join(self.make_tmp_dir(), "nested.ran")
        manifest = self.write_manifest(
            [{"glob": "src/*.py", "cmd": self.marker_cmd(marker)}]
        )
        args = self.manifest_args(
            target="src/sub/deep.py", manifest=manifest
        )
        rc, err = self.run_runner(repo, self.out_path(), self.make_tmp_dir(), args)
        self.assertEqual(rc, 0, err)
        self.assertTrue(
            os.path.exists(marker), "rule glob did not match src/sub/deep.py"
        )

    def test_empty_or_blank_test_cmd_exits_two_naming_test_cmd_and_writes_no_proof(
        self,
    ):
        repo = self.make_manifest_repo()
        marker = os.path.join(self.make_tmp_dir(), "py.ran")
        manifest = self.write_manifest(
            [{"glob": "src/*.py", "cmd": self.marker_cmd(marker)}]
        )
        for test_cmd in ["", "   "]:
            with self.subTest(test_cmd=test_cmd):
                out = self.out_path()
                rc, err = self.run_runner(
                    repo,
                    out,
                    self.make_tmp_dir(),
                    self.manifest_args(manifest=manifest, test_cmd=test_cmd),
                )
                self.assertEqual(rc, 2, err)
                self.assertIn("--test-cmd", err)
                self.assertEqual(len(err.strip().splitlines()), 1, err)
                self.assertFalse(
                    os.path.exists(out), "proof written for an empty test command"
                )
        self.assertFalse(
            os.path.exists(marker), "manifest command ran after empty --test-cmd"
        )

    def test_manifest_rule_with_empty_or_blank_cmd_exits_two_naming_manifest(self):
        repo = self.make_manifest_repo()
        for cmd in ["", "   "]:
            with self.subTest(cmd=cmd):
                out = self.out_path()
                manifest = self.write_manifest([{"glob": "src/*.py", "cmd": cmd}])
                rc, err = self.run_runner(
                    repo,
                    out,
                    self.make_tmp_dir(),
                    self.manifest_args(manifest=manifest),
                )
                self.assertEqual(rc, 2, err)
                self.assertIn("manifest", err)
                self.assertIn("cmd", err)
                self.assertFalse(
                    os.path.exists(out), "proof written for an empty manifest cmd"
                )

    def test_invalid_manifests_exit_two_with_diagnostic_and_no_proof(self):
        repo = self.make_manifest_repo()
        cases = [
            ("malformed_json", "{not json"),
            ("rules_not_a_list", json.dumps({"rules": "src/*.py"})),
            ("rule_missing_glob", json.dumps({"rules": [{"cmd": "true"}]})),
            ("rule_missing_cmd", json.dumps({"rules": [{"glob": "src/*.py"}]})),
        ]
        for label, text in cases:
            with self.subTest(manifest=label):
                out = self.out_path()
                manifest = self.write_text(text)
                rc, err = self.run_runner(
                    repo,
                    out,
                    self.make_tmp_dir(),
                    self.manifest_args(manifest=manifest),
                )
                self.assertEqual(rc, 2, err)
                self.assertIn("manifest", err.lower(), err)
                self.assertFalse(
                    os.path.exists(out), "proof written for a bad manifest"
                )

    def test_manifest_flag_naming_missing_file_exits_two(self):
        repo = self.make_manifest_repo()
        out = self.out_path()
        absent = os.path.join(self.make_tmp_dir(), "absent.json")
        rc, err = self.run_runner(
            repo, out, self.make_tmp_dir(), self.manifest_args(manifest=absent)
        )
        self.assertEqual(rc, 2, err)
        self.assertIn("manifest", err.lower(), err)
        self.assertFalse(os.path.exists(out), "proof written for a missing manifest")

    def test_default_manifest_path_inside_repo_is_read_when_untracked(self):
        repo = self.make_manifest_repo()
        marker = os.path.join(self.make_tmp_dir(), "default.ran")
        rules = [{"glob": "src/*.py", "cmd": self.marker_cmd(marker)}]
        write_file(
            os.path.join(repo, ".story-to-ship", "test-commands.json"),
            json.dumps({"rules": rules}),
        )
        rc, err = self.run_runner(
            repo, self.out_path(), self.make_tmp_dir(), self.manifest_args()
        )
        self.assertEqual(rc, 0, err)
        self.assertTrue(os.path.exists(marker), "default manifest rule did not run")

    def test_no_manifest_and_no_test_cmd_exits_two(self):
        repo = self.make_manifest_repo()
        out = self.out_path()
        rc, err = self.run_runner(repo, out, self.make_tmp_dir(), self.manifest_args())
        self.assertEqual(rc, 2, err)
        self.assertIn("test command", err, err)
        self.assertFalse(os.path.exists(out), "proof written with no test command")


PATCH_OUTSIDE_TARGET_DIFF = (
    "--- a/docs/x.md\n"
    "+++ b/docs/x.md\n"
    "@@ -1 +1 @@\n"
    "-old line\n"
    "+new line\n"
)
PATCH_STALE_CONTEXT_DIFF = (
    "--- a/src/calc.py\n"
    "+++ b/src/calc.py\n"
    "@@ -1,2 +1,2 @@\n"
    " def apply(total, discount):\n"
    "-    return total * discount\n"
    "+    return total + discount\n"
)
MODE_CHANGE_DIFF = (
    "diff --git a/src/calc.py b/src/calc.py\n"
    "old mode 100644\n"
    "new mode 100755\n"
    "--- a/src/calc.py\n"
    "+++ b/src/calc.py\n"
    "@@ -1,2 +1,2 @@\n"
    " def apply(total, discount):\n"
    "-    return total - discount\n"
    "+    return total + discount\n"
)
RENAME_DIFF = (
    "diff --git a/src/calc.py b/src/calc2.py\n"
    "similarity index 100%\n"
    "rename from src/calc.py\n"
    "rename to src/calc2.py\n"
)
DELETE_MODE_DIFF = (
    "diff --git a/src/calc.py b/src/calc.py\n"
    "deleted file mode 100644\n"
    "--- a/src/calc.py\n"
    "+++ /dev/null\n"
    "@@ -1,2 +0,0 @@\n"
    "-def apply(total, discount):\n"
    "-    return total - discount\n"
)
OUTSIDE_TEXT = "outside original\n"


def symlink_swap_diff(victim):
    """Patch that deletes src/calc.py (100644) and creates it as a symlink to victim."""
    return (
        "diff --git a/src/calc.py b/src/calc.py\n"
        "deleted file mode 100644\n"
        "--- a/src/calc.py\n"
        "+++ /dev/null\n"
        "@@ -1,2 +0,0 @@\n"
        "-def apply(total, discount):\n"
        "-    return total - discount\n"
        "diff --git a/src/calc.py b/src/calc.py\n"
        "new file mode 120000\n"
        "--- /dev/null\n"
        "+++ b/src/calc.py\n"
        "@@ -0,0 +1 @@\n"
        "+" + victim + "\n"
        "\\ No newline at end of file\n"
    )


class PatchInPlaceTest(VerifyTestCase):
    # Reuse the RunTest fixture helpers without copying RunTest's test methods.
    make_tmp_dir = RunTest.make_tmp_dir
    make_check_repo = RunTest.make_check_repo
    out_path = RunTest.out_path
    valid_args = RunTest.valid_args
    run_runner = RunTest.run_runner
    args_with_cmd = RunFailureTest.args_with_cmd
    marker_path = RunTest.marker_path
    touch_args = RunTest.touch_args
    assert_marker_absent = RunTest.assert_marker_absent

    def write_patch(self, text):
        path = os.path.join(self.make_tmp_dir(), "change.patch")
        write_file(path, text)
        return path

    def patch_args(self, patch, target="src/calc.py"):
        return [
            "--target",
            target,
            "--patch",
            patch,
            "--test-cmd",
            RUN_TEST_CMD,
        ]

    def in_place_args(self):
        return self.valid_args() + ["--in-place"]

    def snapshot(self, repo):
        tracked = [name for name in git(repo, "ls-files", "-z").split("\0") if name]
        data = {name: read_bytes(os.path.join(repo, name)) for name in tracked}
        return data, git(repo, "status", "--porcelain")

    def test_patch_file_with_unified_diff_writes_verifying_proof(self):
        repo = self.make_check_repo()
        patch = self.write_patch(MUTATION_DIFF)
        out = self.out_path()
        head = git(repo, "rev-parse", "HEAD").strip()
        rc, err = self.run_runner(
            repo, out, self.make_tmp_dir(), self.patch_args(patch)
        )
        self.assertEqual(rc, 0, err)
        self.assertTrue(os.path.isfile(out), "no proof file was written")
        proof = json.loads(read_bytes(out).decode("ascii"))
        self.assertEqual(proof["repo_head_sha"], head)
        self.assertEqual(proof["target_path"], "src/calc.py")
        self.assertTrue(proof["mutation_diff"], "mutation_diff is empty")
        self.assertIn("total + discount", proof["mutation_diff"])
        rc, err = self.run_verify(out, repo=repo)
        self.assertEqual(rc, 0, err)

    def test_patch_file_problems_exit_two_and_write_no_proof(self):
        repo = self.make_check_repo()
        missing = os.path.join(self.make_tmp_dir(), "no-such.patch")
        empty = self.write_patch("")
        cases = (
            ("missing patch file", missing),
            ("empty patch file", empty),
        )
        for label, patch in cases:
            with self.subTest(label=label):
                out = self.out_path()
                rc, err = self.run_runner(
                    repo, out, self.make_tmp_dir(), self.patch_args(patch)
                )
                self.assertEqual(rc, 2, err)
                self.assertFalse(os.path.exists(out), "proof written for " + label)

    def test_patch_touching_second_file_exits_two_and_writes_no_proof(self):
        repo = self.make_check_repo()
        before = self.snapshot(repo)
        patch = self.write_patch(MUTATION_DIFF + PATCH_OUTSIDE_TARGET_DIFF)
        out = self.out_path()
        rc, err = self.run_runner(
            repo, out, self.make_tmp_dir(), self.patch_args(patch)
        )
        self.assertEqual(rc, 2, err)
        self.assertFalse(os.path.exists(out), "proof written for a second-file patch")
        self.assertEqual(self.snapshot(repo), before)

    def test_patch_that_does_not_apply_exits_two_and_writes_no_proof(self):
        repo = self.make_check_repo()
        before = self.snapshot(repo)
        patch = self.write_patch(PATCH_STALE_CONTEXT_DIFF)
        out = self.out_path()
        rc, err = self.run_runner(
            repo, out, self.make_tmp_dir(), self.patch_args(patch)
        )
        self.assertEqual(rc, 2, err)
        self.assertFalse(
            os.path.exists(out), "proof written for a patch that does not apply"
        )
        self.assertEqual(self.snapshot(repo), before)

    def test_in_place_valid_run_restores_target_and_writes_verifying_proof(self):
        repo = self.make_check_repo()
        target = os.path.join(repo, "src", "calc.py")
        before_bytes = read_bytes(target)
        before_status = git(repo, "status", "--porcelain")
        out = self.out_path()
        rc, err = self.run_runner(
            repo, out, self.make_tmp_dir(), self.in_place_args()
        )
        self.assertEqual(rc, 0, err)
        self.assertEqual(read_bytes(target), before_bytes)
        self.assertEqual(git(repo, "status", "--porcelain"), before_status)
        self.assertTrue(os.path.isfile(out), "no proof file was written")
        rc, err = self.run_verify(out, repo=repo)
        self.assertEqual(rc, 0, err)

    def test_in_place_failing_run_restores_target_and_writes_no_proof(self):
        cases = (
            ("failing baseline", "exit 1", 1),
            ("mutated test passes", "true", 1),
        )
        for label, cmd, expected in cases:
            with self.subTest(label=label):
                repo = self.make_check_repo()
                target = os.path.join(repo, "src", "calc.py")
                before_bytes = read_bytes(target)
                before_status = git(repo, "status", "--porcelain")
                out = self.out_path()
                args = self.args_with_cmd(cmd) + ["--in-place"]
                rc, err = self.run_runner(repo, out, self.make_tmp_dir(), args)
                self.assertEqual(rc, expected, err)
                self.assertFalse(os.path.exists(out), "proof written for " + label)
                self.assertEqual(read_bytes(target), before_bytes)
                self.assertEqual(git(repo, "status", "--porcelain"), before_status)

    def test_in_place_restores_target_when_out_names_existing_directory(self):
        repo = self.make_check_repo()
        target = os.path.join(repo, "src", "calc.py")
        before_bytes = read_bytes(target)
        before_status = git(repo, "status", "--porcelain")
        out_dir = self.make_tmp_dir()
        rc, err = self.run_runner(
            repo, out_dir, self.make_tmp_dir(), self.in_place_args()
        )
        self.assertEqual(rc, 2, err)
        self.assertIn("Is a directory", err)
        self.assertEqual(read_bytes(target), before_bytes)
        self.assertEqual(git(repo, "status", "--porcelain"), before_status)

    def test_in_place_allows_dirty_unrelated_tracked_file(self):
        repo = self.make_check_repo()
        other = os.path.join(repo, "tests", "check.sh")
        write_file(other, CHECK_SCRIPT + "# local edit\n")
        target = os.path.join(repo, "src", "calc.py")
        before_target = read_bytes(target)
        before_other = read_bytes(other)
        before_status = git(repo, "status", "--porcelain")
        out = self.out_path()
        rc, err = self.run_runner(repo, out, self.make_tmp_dir(), self.in_place_args())
        self.assertEqual(rc, 0, err)
        self.assertEqual(read_bytes(other), before_other)
        self.assertEqual(read_bytes(target), before_target)
        self.assertEqual(git(repo, "status", "--porcelain"), before_status)

    def test_in_place_with_patch_restores_target(self):
        repo = self.make_check_repo()
        target = os.path.join(repo, "src", "calc.py")
        before_bytes = read_bytes(target)
        before_status = git(repo, "status", "--porcelain")
        patch = self.write_patch(MUTATION_DIFF)
        out = self.out_path()
        args = self.patch_args(patch) + ["--in-place"]
        rc, err = self.run_runner(repo, out, self.make_tmp_dir(), args)
        self.assertEqual(rc, 0, err)
        self.assertEqual(read_bytes(target), before_bytes)
        self.assertEqual(git(repo, "status", "--porcelain"), before_status)
        self.assertTrue(os.path.isfile(out), "no proof file was written")

    def test_in_place_mode_change_patch_is_rejected_and_leaves_target_and_repo_unchanged(
        self,
    ):
        repo = self.make_check_repo()
        target = os.path.join(repo, "src", "calc.py")
        before_mode = stat.S_IMODE(os.stat(target).st_mode)
        before_bytes = read_bytes(target)
        patch = self.write_patch(MODE_CHANGE_DIFF)
        out = self.out_path()
        marker = self.marker_path()
        args = self.touch_args(self.patch_args(patch), marker)
        rc, err = self.run_runner(repo, out, self.make_tmp_dir(), args + ["--in-place"])
        self.assert_marker_absent(marker, err)
        self.assertEqual(rc, 2, err)
        self.assertIn("mode", err)
        self.assertFalse(os.path.exists(out), "proof written for a mode-change patch")
        self.assertEqual(read_bytes(target), before_bytes)
        self.assertEqual(stat.S_IMODE(os.stat(target).st_mode), before_mode)
        self.assertEqual(git(repo, "status", "--porcelain"), "")

    def outside_victim(self):
        victim = os.path.join(self.make_tmp_dir(), "victim.txt")
        write_file(victim, OUTSIDE_TEXT)
        return victim

    def test_in_place_symlink_swap_patch_is_rejected_and_keeps_outside_file(self):
        repo = self.make_check_repo()
        victim = self.outside_victim()
        target = os.path.join(repo, "src", "calc.py")
        before_bytes = read_bytes(target)
        patch = self.write_patch(symlink_swap_diff(victim))
        out = self.out_path()
        marker = self.marker_path()
        args = self.touch_args(self.patch_args(patch), marker) + ["--in-place"]
        rc, err = self.run_runner(repo, out, self.make_tmp_dir(), args)
        self.assert_marker_absent(marker, err)
        self.assertEqual(rc, 2, err)
        self.assertIn("mode", err)
        self.assertFalse(os.path.exists(out), "proof written for a symlink-swap patch")
        self.assertEqual(read_bytes(victim), OUTSIDE_TEXT.encode("ascii"))
        self.assertFalse(os.path.islink(target), "live target became a symlink")
        self.assertEqual(read_bytes(target), before_bytes)
        self.assertEqual(git(repo, "status", "--porcelain"), "")

    def test_symlink_swap_patch_without_in_place_is_rejected_and_keeps_outside_file(
        self,
    ):
        repo = self.make_check_repo()
        victim = self.outside_victim()
        before = self.snapshot(repo)
        patch = self.write_patch(symlink_swap_diff(victim))
        out = self.out_path()
        marker = self.marker_path()
        args = self.touch_args(self.patch_args(patch), marker)
        rc, err = self.run_runner(repo, out, self.make_tmp_dir(), args)
        self.assert_marker_absent(marker, err)
        self.assertEqual(rc, 2, err)
        self.assertIn("mode", err)
        self.assertFalse(os.path.exists(out), "proof written for a symlink-swap patch")
        self.assertEqual(read_bytes(victim), OUTSIDE_TEXT.encode("ascii"))
        self.assertEqual(self.snapshot(repo), before)

    def test_rename_patch_is_rejected_and_names_rename(self):
        repo = self.make_check_repo()
        before = self.snapshot(repo)
        patch = self.write_patch(RENAME_DIFF)
        out = self.out_path()
        marker = self.marker_path()
        args = self.touch_args(self.patch_args(patch), marker)
        rc, err = self.run_runner(repo, out, self.make_tmp_dir(), args)
        self.assert_marker_absent(marker, err)
        self.assertEqual(rc, 2, err)
        self.assertIn("rename", err)
        self.assertFalse(os.path.exists(out), "proof written for a rename patch")
        self.assertEqual(self.snapshot(repo), before)

    def test_delete_mode_patch_is_rejected_and_names_mode(self):
        repo = self.make_check_repo()
        before = self.snapshot(repo)
        patch = self.write_patch(DELETE_MODE_DIFF)
        out = self.out_path()
        marker = self.marker_path()
        args = self.touch_args(self.patch_args(patch), marker)
        rc, err = self.run_runner(repo, out, self.make_tmp_dir(), args)
        self.assert_marker_absent(marker, err)
        self.assertEqual(rc, 2, err)
        self.assertIn("mode", err)
        self.assertFalse(os.path.exists(out), "proof written for a delete-mode patch")
        self.assertEqual(self.snapshot(repo), before)

    def test_in_place_test_cmd_that_swaps_target_for_symlink_is_restored_as_regular_file(
        self,
    ):
        repo = self.make_check_repo()
        victim = self.outside_victim()
        target = os.path.join(repo, "src", "calc.py")
        before_bytes = read_bytes(target)
        swap_cmd = (
            "if grep -q 'total + discount' src/calc.py; then "
            "rm -f src/calc.py; ln -s " + shlex.quote(victim) + " src/calc.py; "
            "exit 1; fi; " + RUN_TEST_CMD
        )
        args = self.args_with_cmd(swap_cmd) + ["--in-place"]
        out = self.out_path()
        rc, err = self.run_runner(repo, out, self.make_tmp_dir(), args)
        self.assertEqual(rc, 0, err)
        self.assertEqual(read_bytes(victim), OUTSIDE_TEXT.encode("ascii"))
        self.assertFalse(os.path.islink(target), "restore left a symlink in place")
        self.assertEqual(read_bytes(target), before_bytes)
        self.assertEqual(git(repo, "status", "--porcelain"), "")


if __name__ == "__main__":
    unittest.main()
