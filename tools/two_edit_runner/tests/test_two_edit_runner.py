"""Tests for the two-edit runner's verify subcommand and proof digest.

Hermetic: each test builds its own temp git repo and proof directory under
tempfile, uses only the Python 3 standard library plus git, and makes no
network calls.
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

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

    def test_extra_field_without_recompute_names_proof_sha256(self):
        repo = self.make_repo()
        proof = self.make_proof(repo, recompute=False, extra_field="x")
        rc, err = self.run_verify(proof, repo=repo)
        self.assertEqual(rc, 1, err)
        self.assertIn("proof_sha256", err)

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

    def test_unknown_flag_exits_two(self):
        repo = self.make_repo()
        proof = self.make_proof(repo)
        rc, err = self.run_verify(proof, repo=repo, extra=["--no-such-flag"])
        self.assertEqual(rc, 2, err)


if __name__ == "__main__":
    unittest.main()
