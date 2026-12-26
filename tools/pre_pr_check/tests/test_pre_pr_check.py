"""Hermetic tests for the pre-PR check CLI: argument parsing, exit 2 preconditions, the
changed-file summary, the open-marker scan, the scan note for uncommitted edits, the
hygiene scan, the PR body and plan checks, the conventional commit check, the git failure
diagnostics, the read-only run, the Definition of Done (DoD) canon checks, and the JSON
envelope that carries each of them.

Every fixture is a temporary git repository built in setUp. The CLI is run as a
subprocess through python3 -B, so no test imports the module under test.
"""

import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
PRE_PR_DIR = os.path.dirname(HERE)
CLI = os.path.join(PRE_PR_DIR, "pre_pr_check.py")
WRAPPER = os.path.join(PRE_PR_DIR, "pre-pr-check.sh")

GIT_REDIRECT_VARS = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE")
GIT_CONFIG_OVERRIDE_VARS = ("GIT_CONFIG_PARAMETERS", "GIT_CONFIG_COUNT")
GIT_CONFIG_INDEXED_RE = re.compile(r"GIT_CONFIG_(KEY|VALUE)_[0-9]+")
LOCALE_MESSAGE_VARS = ("LANGUAGE", "LC_MESSAGES")

# The open-marker words are assembled at run time so this file holds no literal.
OPEN_MARKERS = ("TO" + "DO", "FIX" + "ME", "HA" + "CK", "X" + "XX")
# The skill document name is assembled at run time so the tool scanning this repo
# does not count its own test file as a bare doc-name hit.
SKILL_DOC = "SKI" + "LL.md"
NOTE_PREFIX = "NOTE: scan read commit "
NOTE_SUFFIX = ", not uncommitted edits"


BARE_DOC = "REHEARSAL" + ".md"


def is_git_config_override(name):
    """True for the environment variables that inject git config into every git call."""
    return name in GIT_CONFIG_OVERRIDE_VARS or GIT_CONFIG_INDEXED_RE.fullmatch(name) is not None


def hermetic_env():
    env = {
        k: v for k, v in os.environ.items()
        if k not in GIT_REDIRECT_VARS and not is_git_config_override(k)
        and k not in LOCALE_MESSAGE_VARS
    }
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["LC_ALL"] = "C"
    return env


def git(repo, *args):
    result = subprocess.run(
        ["git", "-C", repo, *args],
        env=hermetic_env(),
        capture_output=True,
    )
    if result.returncode != 0:
        raise RuntimeError(
            "git %s failed with exit %d: %s"
            % (" ".join(args), result.returncode, result.stderr.decode("utf-8", "replace"))
        )
    return result


def is_ascii(data):
    return all(byte < 128 for byte in data)


class PrePrCheckTestBase(unittest.TestCase):
    SKILLS_DIR = "skills"

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="pre-pr-check-test-")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def skill_path(self, skill, rest):
        return "/".join([self.SKILLS_DIR, skill, rest])

    def add_files(self, repo, files, message="feat: add fixture"):
        for name, data in files:
            path = os.path.join(repo, name)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as handle:
                handle.write(data)
            git(repo, "add", "--", name)
        git(repo, "commit", "-q", "-m", message)

    def branch_with_files(self, name, files):
        repo = self.make_branch_repo(name)
        self.add_files(repo, files)
        return repo

    def run_hygiene(self, repo, *extra):
        return self.run_cli(["--repo", repo, "--base", "main", *extra])

    def stdout_text(self, result):
        return result.stdout.decode("ascii", "replace")

    def stdout_lines(self, result):
        return self.stdout_text(result).splitlines()

    def has_line(self, result, prefix):
        return any(line.startswith(prefix) for line in self.stdout_lines(result))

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

    def run_cli(self, args, extra_env=None):
        env = hermetic_env()
        if extra_env:
            env.update(extra_env)
        return subprocess.run(["python3", "-B", CLI, *args], env=env, capture_output=True)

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

    def test_explicit_taxonomy_directory_exits_2(self):
        repo = self.make_branch_repo()
        taxonomy_dir = os.path.join(self.tmp, "taxonomy-dir")
        os.mkdir(taxonomy_dir)
        self.assert_exit2(["--repo", repo, "--taxonomy", taxonomy_dir], "taxonomy-dir")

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

    def test_default_base_prefers_origin_main_over_main(self):
        repo = self.make_repo("origin-default")
        self.commit_file(repo, "base.txt", "base\n", "feat: base file")
        git(repo, "checkout", "-q", "-b", "origin-tip")
        self.commit_file(repo, "origin-only.txt", "origin\n", "feat: origin file")
        origin_sha = git(repo, "rev-parse", "HEAD").stdout.strip().decode("ascii")
        git(repo, "update-ref", "refs/remotes/origin/main", origin_sha)
        git(repo, "checkout", "-q", "-b", "feature", "origin-tip")
        self.commit_file(repo, "feature.txt", "feature\n", "feat: feature file")
        # origin/main is ahead of main, so the diff against origin/main lists only
        # feature.txt; a diff against main would also list origin-only.txt.
        result = self.run_cli(["--repo", repo])
        self.assertEqual(result.returncode, 0, msg=result.stderr.decode("ascii", "replace"))
        self.assertIn(b"CHANGED: 1 files", result.stdout)
        self.assertIn(b"  feature.txt", result.stdout)
        self.assertNotIn(b"origin-only.txt", result.stdout)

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


class ChangedFileSummaryTest(PrePrCheckTestBase):
    def summary_block(self, result, label):
        """Return the header line for label and the indented entries under it."""
        lines = result.stdout.decode("ascii", "replace").splitlines()
        for index, line in enumerate(lines):
            if line.startswith(label + ":"):
                entries = []
                for entry in lines[index + 1:]:
                    if not entry.startswith("  "):
                        break
                    entries.append(entry.strip())
                return line, entries
        return None, []

    def assert_summary(self, result, changed, deleted):
        """Check the CHANGED block; check the DELETED block when deleted is a list.

        Entries are the ascii() form of each path without the outer quotes, so a
        path with a newline is expected in its escaped form.
        """
        self.assertEqual(result.returncode, 0, msg=result.stderr.decode("ascii", "replace"))
        header, entries = self.summary_block(result, "CHANGED")
        self.assertEqual(header, "CHANGED: %d files" % len(changed))
        self.assertEqual(entries, sorted(changed))
        if deleted is not None:
            header, entries = self.summary_block(result, "DELETED")
            self.assertEqual(header, "DELETED: %d files" % len(deleted))
            self.assertEqual(entries, sorted(deleted))

    def assert_json_envelope(self, result):
        self.assertEqual(result.returncode, 0, msg=result.stderr.decode("ascii", "replace"))
        self.assertTrue(is_ascii(result.stdout), msg="JSON envelope must be plain ASCII")
        try:
            envelope = json.loads(result.stdout.decode("ascii"))
        except ValueError as exc:
            self.fail("stdout is not one JSON object: %s" % exc)
        self.assertIsInstance(envelope, dict)
        self.assertEqual(envelope.get("exit"), 0)
        self.assertIsInstance(envelope.get("checks"), list)
        for check in envelope["checks"]:
            self.assertIsInstance(check, dict)
            self.assertIn("name", check)
            self.assertIn("status", check)
            self.assertIn("findings", check, msg="every check object needs a findings key")
            self.assertIsInstance(check["findings"], list)
            if check["name"] == "changed-files":
                self.assertEqual(check["findings"], [])

    def test_modified_and_deleted_files_are_listed_in_sorted_sections(self):
        repo = self.make_repo("delete-modify")
        self.commit_file(repo, "keep.txt", "keep\n", "feat: keep file")
        self.commit_file(repo, "gone.txt", "gone\n", "feat: gone file")
        git(repo, "checkout", "-q", "-b", "feature")
        self.commit_file(repo, "keep.txt", "changed\n", "feat: change keep file")
        git(repo, "rm", "-q", "--", "gone.txt")
        git(repo, "commit", "-q", "-m", "feat: remove gone file")
        result = self.run_cli(["--repo", repo, "--base", "main", "--head", "feature"])
        self.assert_summary(result, ["keep.txt"], ["gone.txt"])

    def test_rename_is_listed_as_add_and_delete(self):
        repo = self.make_repo("rename")
        self.commit_file(repo, "moved-old.txt", "moved\n", "feat: add file")
        git(repo, "checkout", "-q", "-b", "feature")
        git(repo, "mv", "moved-old.txt", "moved-new.txt")
        git(repo, "commit", "-q", "-m", "feat: rename file")
        result = self.run_cli(["--repo", repo, "--base", "main", "--head", "feature"])
        self.assert_summary(result, ["moved-new.txt"], ["moved-old.txt"])

    def test_odd_paths_with_space_quote_and_newline_survive(self):
        repo = self.make_repo("odd-paths")
        self.commit_file(repo, "base.txt", "base\n", "feat: base file")
        git(repo, "checkout", "-q", "-b", "feature")
        names = ["with space.txt", 'quo"te.txt', "new\nline.txt"]
        for name in names:
            self.commit_file(repo, name, "odd\n", "feat: add odd file")
        result = self.run_cli(["--repo", repo, "--base", "main", "--head", "feature"])
        self.assert_summary(result, [ascii(name)[1:-1] for name in names], None)

    def test_gitlink_entry_is_skipped(self):
        repo = self.make_repo("gitlink")
        self.commit_file(repo, "base.txt", "base\n", "feat: base file")
        git(repo, "checkout", "-q", "-b", "feature")
        head_sha = git(repo, "rev-parse", "HEAD").stdout.strip().decode("ascii")
        git(repo, "update-index", "--add", "--cacheinfo", "160000,%s,sub-module" % head_sha)
        git(repo, "commit", "-q", "-m", "feat: add submodule pointer")
        result = self.run_cli(["--repo", repo, "--base", "main", "--head", "feature"])
        self.assert_summary(result, [], None)
        self.assertNotIn(b"sub-module", result.stdout)

    def test_zero_changed_files_passes(self):
        repo = self.make_repo("zero")
        self.commit_file(repo, "base.txt", "base\n", "feat: base file")
        result = self.run_cli(["--repo", repo, "--base", "main", "--head", "main"])
        self.assert_summary(result, [], None)

    def test_json_envelope_parses(self):
        repo = self.make_branch_repo("json-repo")
        result = self.run_cli(["--repo", repo, "--base", "main", "--json"])
        self.assert_json_envelope(result)

    def test_json_with_strict_parses(self):
        repo = self.make_branch_repo("json-strict-repo")
        result = self.run_cli(["--repo", repo, "--base", "main", "--json", "--strict"])
        self.assert_json_envelope(result)


class OpenMarkerScanTest(PrePrCheckTestBase):
    def commit_bytes(self, repo, name, data, message="feat: add file"):
        with open(os.path.join(repo, name), "wb") as handle:
            handle.write(data)
        git(repo, "add", "--", name)
        git(repo, "commit", "-q", "-m", message)

    def open_marker_hits(self, result):
        lines = result.stdout.decode("ascii", "replace").splitlines()
        return [line for line in lines if ": todo: " in line]

    def assert_scan(self, result, exit_code, check_status):
        self.assertEqual(result.returncode, exit_code, msg=result.stderr.decode("ascii", "replace"))
        self.assertNotIn(b"Traceback", result.stderr)
        expected = "CHECK todo-scan: %s" % check_status
        self.assertIn(expected.encode("ascii"), result.stdout)

    def test_modified_file_hit_fails_and_deleted_file_is_skipped(self):
        marker = OPEN_MARKERS[0]
        repo = self.make_repo("open-marker-modified")
        self.commit_file(repo, "keep.txt", "first\n", "feat: keep file")
        self.commit_file(repo, "gone.txt", "# %s old note\n" % marker, "feat: gone file")
        git(repo, "checkout", "-q", "-b", "feature")
        self.commit_file(repo, "keep.txt", "first\n# %s fix me\n" % marker, "feat: edit keep file")
        git(repo, "rm", "-q", "--", "gone.txt")
        git(repo, "commit", "-q", "-m", "feat: remove gone file")
        result = self.run_cli(["--repo", repo, "--base", "main"])
        self.assert_scan(result, 1, "FAIL")
        hits = self.open_marker_hits(result)
        self.assertEqual(len(hits), 1, msg=result.stdout.decode("ascii", "replace"))
        self.assertTrue(hits[0].startswith("keep.txt:2: todo: "), msg=hits[0])

    def test_lowercase_marker_words_are_not_flagged(self):
        repo = self.make_branch_repo("lowercase-markers")
        text = "".join(
            "# %s: lower case is not an open marker\n" % word.lower() for word in OPEN_MARKERS
        )
        self.commit_file(repo, "notes.txt", text, "feat: add notes")
        result = self.run_cli(["--repo", repo, "--base", "main"])
        self.assert_scan(result, 0, "ok")
        self.assertEqual(self.open_marker_hits(result), [])

    def test_nul_byte_file_is_skipped(self):
        repo = self.make_branch_repo("nul-file")
        data = b"\x00\x01" + OPEN_MARKERS[1].encode("ascii") + b" binary\n"
        self.commit_bytes(repo, "blob.dat", data, "feat: add blob")
        result = self.run_cli(["--repo", repo, "--base", "main"])
        self.assert_scan(result, 0, "ok")
        self.assertEqual(self.open_marker_hits(result), [])

    def test_crlf_line_numbers_count_each_line(self):
        repo = self.make_branch_repo("crlf-file")
        data = b"one\r\ntwo\r\n# " + OPEN_MARKERS[2].encode("ascii") + b" here\r\n"
        self.commit_bytes(repo, "crlf.txt", data, "feat: add crlf file")
        result = self.run_cli(["--repo", repo, "--base", "main"])
        self.assert_scan(result, 1, "FAIL")
        hits = self.open_marker_hits(result)
        self.assertEqual(len(hits), 1, msg=result.stdout.decode("ascii", "replace"))
        self.assertTrue(hits[0].startswith("crlf.txt:3: todo: "), msg=hits[0])

    def test_last_line_without_newline_is_scanned(self):
        repo = self.make_branch_repo("no-eol-file")
        data = ("one\n# %s end of file" % OPEN_MARKERS[3]).encode("ascii")
        self.commit_bytes(repo, "noeol.txt", data, "feat: add file without newline")
        result = self.run_cli(["--repo", repo, "--base", "main"])
        self.assert_scan(result, 1, "FAIL")
        hits = self.open_marker_hits(result)
        self.assertEqual(len(hits), 1, msg=result.stdout.decode("ascii", "replace"))
        self.assertTrue(hits[0].startswith("noeol.txt:2: todo: "), msg=hits[0])

    def test_symlink_entry_is_skipped(self):
        repo = self.make_branch_repo("symlink-entry")
        os.symlink("# %s target" % OPEN_MARKERS[0], os.path.join(repo, "link.txt"))
        git(repo, "add", "--", "link.txt")
        git(repo, "commit", "-q", "-m", "feat: add link")
        result = self.run_cli(["--repo", repo, "--base", "main"])
        self.assert_scan(result, 0, "ok")
        self.assertEqual(self.open_marker_hits(result), [])

    def test_committed_empty_file_is_scanned_without_error(self):
        repo = self.make_branch_repo("empty-file")
        self.commit_bytes(repo, "empty.txt", b"", "feat: add empty file")
        result = self.run_cli(["--repo", repo, "--base", "main"])
        self.assert_scan(result, 0, "ok")
        self.assertIn(b"CHECK hygiene: ok", result.stdout)
        self.assertEqual(self.open_marker_hits(result), [])


class ScanNoteTest(PrePrCheckTestBase):
    def scan_notes(self, result):
        lines = result.stdout.decode("ascii", "replace").splitlines()
        return [line for line in lines if line.startswith(NOTE_PREFIX)]

    def assert_note_names_head(self, repo, note):
        self.assertTrue(note.endswith(NOTE_SUFFIX), msg=note)
        short = note[len(NOTE_PREFIX):-len(NOTE_SUFFIX)]
        head = git(repo, "rev-parse", "HEAD").stdout.decode("ascii").strip()
        self.assertTrue(short and head.startswith(short), msg=note)

    def dirty_repo(self, name):
        repo = self.make_branch_repo(name)
        with open(os.path.join(repo, "added.txt"), "w", encoding="ascii") as handle:
            handle.write("edited but not committed\n")
        return repo

    def test_dirty_tree_adds_scan_note_and_keeps_exit_0(self):
        repo = self.dirty_repo("dirty-repo")
        result = self.run_cli(["--repo", repo, "--base", "main"])
        self.assertEqual(result.returncode, 0, msg=result.stderr.decode("ascii", "replace"))
        notes = self.scan_notes(result)
        self.assertEqual(len(notes), 1, msg=result.stdout.decode("ascii", "replace"))
        self.assert_note_names_head(repo, notes[0])

    def test_dirty_tree_note_appears_in_json_notes_list(self):
        repo = self.dirty_repo("dirty-json-repo")
        result = self.run_cli(["--repo", repo, "--base", "main", "--json"])
        self.assertEqual(result.returncode, 0, msg=result.stderr.decode("ascii", "replace"))
        self.assertTrue(is_ascii(result.stdout), msg="JSON envelope must be plain ASCII")
        envelope = json.loads(result.stdout.decode("ascii"))
        notes = envelope.get("notes")
        self.assertIsInstance(notes, list)
        self.assertEqual(len(notes), 1, msg=repr(notes))
        self.assert_note_names_head(repo, notes[0])

    def test_clean_tree_has_no_scan_note(self):
        repo = self.make_branch_repo("clean-note-repo")
        result = self.run_cli(["--repo", repo, "--base", "main"])
        self.assertEqual(result.returncode, 0, msg=result.stderr.decode("ascii", "replace"))
        self.assertEqual(self.scan_notes(result), [])
        self.assertIn(b"CHECK todo-scan: ok", result.stdout)

    def test_head_other_than_head_has_no_scan_note(self):
        repo = self.make_branch_repo("other-head-repo")
        git(repo, "checkout", "-q", "main")
        with open(os.path.join(repo, "base.txt"), "w", encoding="ascii") as handle:
            handle.write("edited but not committed\n")
        result = self.run_cli(["--repo", repo, "--base", "main", "--head", "feature"])
        self.assertEqual(result.returncode, 0, msg=result.stderr.decode("ascii", "replace"))
        self.assertEqual(self.scan_notes(result), [])
        self.assertIn(b"CHECK todo-scan: ok", result.stdout)

    def test_untracked_file_in_new_folder_adds_scan_note_and_keeps_exit_0(self):
        repo = self.make_branch_repo("untracked-folder-repo")
        # Hidden untracked files list nothing unless the scan passes --untracked-files=all.
        git(repo, "config", "status.showUntrackedFiles", "no")
        os.mkdir(os.path.join(repo, "newdir"))
        with open(os.path.join(repo, "newdir", "inner.txt"), "w", encoding="ascii") as handle:
            handle.write("untracked, not committed\n")
        result = self.run_cli(["--repo", repo, "--base", "main"])
        self.assertEqual(result.returncode, 0, msg=result.stderr.decode("ascii", "replace"))
        notes = self.scan_notes(result)
        self.assertEqual(len(notes), 1, msg=result.stdout.decode("ascii", "replace"))
        self.assert_note_names_head(repo, notes[0])


class HygieneHardClassTest(PrePrCheckTestBase):
    """Hard hygiene classes and the self-scan of the tool folder.

    Issue tags, skill paths and doc test names are assembled at run time so this
    file holds no literal that the hygiene scan would flag.
    """

    ISSUE_TAG = "#" + "123"

    def assert_hard_hit(self, result, expected_prefix):
        self.assertEqual(result.returncode, 1, msg=result.stdout.decode("ascii", "replace"))
        self.assertIn("CHECK hygiene: FAIL", self.stdout_lines(result))
        self.assertTrue(
            self.has_line(result, expected_prefix),
            msg="no hit starting with %r in: %r" % (expected_prefix, self.stdout_lines(result)),
        )

    def assert_hygiene_clean(self, result):
        self.assertEqual(result.returncode, 0, msg=result.stderr.decode("ascii", "replace"))
        self.assertIn("CHECK hygiene: ok", self.stdout_lines(result))

    def test_non_ascii_byte_reports_one_based_byte_column(self):
        repo = self.branch_with_files("non-ascii-hit", [("notes.txt", b"plain\ncaf\xe9 au lait\n")])
        self.assert_hard_hit(self.run_hygiene(repo), "notes.txt:2:4: non-ascii: ")

    def test_ascii_only_text_has_no_hygiene_hit(self):
        repo = self.branch_with_files("ascii-clean", [("notes.txt", b"plain ascii text\n")])
        self.assert_hygiene_clean(self.run_hygiene(repo))

    def test_issue_tag_is_reported_with_line_number(self):
        data = ("first\nsee %s for context\n" % self.ISSUE_TAG).encode("ascii")
        repo = self.branch_with_files("issue-tag-hit", [("notes.txt", data)])
        self.assert_hard_hit(self.run_hygiene(repo), "notes.txt:2: issue-tag: ")

    def test_hash_without_leading_digit_is_not_an_issue_tag(self):
        repo = self.branch_with_files(
            "issue-tag-clean", [("notes.txt", b"colour code #abcdef here\n")]
        )
        self.assert_hygiene_clean(self.run_hygiene(repo))

    def test_spelled_issue_fires_together_with_issue_tag(self):
        data = ("closes issue %s\n" % self.ISSUE_TAG).encode("ascii")
        repo = self.branch_with_files("spelled-hit", [("notes.txt", data)])
        result = self.run_hygiene(repo)
        self.assert_hard_hit(result, "notes.txt:1: spelled-issue: ")
        self.assertTrue(self.has_line(result, "notes.txt:1: issue-tag: "))

    def test_spelled_issue_without_number_is_not_flagged(self):
        repo = self.branch_with_files(
            "spelled-clean", [("notes.txt", b"the issue tracker lists no numbers\n")]
        )
        self.assert_hygiene_clean(self.run_hygiene(repo))

    def test_cross_tree_skill_ref_to_another_skill_fails(self):
        data = ("see %s/beta/references/guide.md\n" % self.SKILLS_DIR).encode("ascii")
        repo = self.branch_with_files(
            "cross-tree-hit", [(self.skill_path("alpha", SKILL_DOC), data)]
        )
        self.assert_hard_hit(
            self.run_hygiene(repo),
            self.skill_path("alpha", SKILL_DOC) + ":1: cross-tree-skill-ref: ",
        )

    def test_cross_tree_ref_inside_own_skill_folder_is_exempt(self):
        data = ("see %s/alpha/references/guide.md\n" % self.SKILLS_DIR).encode("ascii")
        repo = self.branch_with_files(
            "cross-tree-own", [(self.skill_path("alpha", SKILL_DOC), data)]
        )
        self.assert_hygiene_clean(self.run_hygiene(repo))

    def test_bare_doc_name_naming_another_skill_copy_fails(self):
        repo = self.branch_with_files(
            "bare-doc-hit",
            [
                (
                    self.skill_path("alpha", SKILL_DOC),
                    b"see " + BARE_DOC.encode("ascii") + b" for the steps\n",
                ),
                (
                    self.skill_path("beta", "references/" + BARE_DOC),
                    b"rehearsal notes\n",
                ),
            ],
        )
        self.assert_hard_hit(
            self.run_hygiene(repo),
            self.skill_path("alpha", SKILL_DOC) + ":1: bare-doc-name-cross-tree: ",
        )

    def test_bare_doc_name_held_only_in_own_skill_is_not_flagged(self):
        repo = self.branch_with_files(
            "bare-doc-own",
            [
                (
                    self.skill_path("alpha", SKILL_DOC),
                    b"see " + BARE_DOC.encode("ascii") + b" for the steps\n",
                ),
                (
                    self.skill_path("alpha", "references/" + BARE_DOC),
                    b"rehearsal notes\n",
                ),
            ],
        )
        self.assert_hygiene_clean(self.run_hygiene(repo))

    def subdirectory_bare_doc_repo(self, name):
        """A repo with a docs/ folder whose feature branch cites a bare doc name held in
        another skill tree."""
        return self.branch_with_files(
            name,
            [
                (
                    self.skill_path("alpha", SKILL_DOC),
                    b"see " + BARE_DOC.encode("ascii") + b" for the steps\n",
                ),
                (
                    self.skill_path("beta", "references/" + BARE_DOC),
                    b"rehearsal notes\n",
                ),
                ("docs/notes.txt", b"docs placeholder\n"),
            ],
        )

    def bare_doc_hit_prefix(self):
        return self.skill_path("alpha", SKILL_DOC) + ":1: bare-doc-name-cross-tree: "

    def test_bare_doc_name_cross_tree_fails_from_a_subdirectory(self):
        repo = self.subdirectory_bare_doc_repo("bare-doc-subdir")
        self.assert_hard_hit(self.run_hygiene(repo), self.bare_doc_hit_prefix())
        self.assert_hard_hit(
            self.run_hygiene(os.path.join(repo, "docs")), self.bare_doc_hit_prefix())

    def test_diff_relative_config_still_lists_the_whole_tree_from_a_subdirectory(self):
        repo = self.subdirectory_bare_doc_repo("bare-doc-diff-relative")
        git(repo, "config", "diff.relative", "true")
        self.assert_hard_hit(
            self.run_hygiene(os.path.join(repo, "docs")), self.bare_doc_hit_prefix())

    def test_doc_test_identifier_under_docs_fails(self):
        repo = self.branch_with_files(
            "doc-test-hit", [("docs/guide.md", b"the ExampleTest suite\n")]
        )
        self.assert_hard_hit(self.run_hygiene(repo), "docs/guide.md:1: doc-test-id: ")

    def test_doc_test_identifier_outside_docs_is_not_flagged(self):
        repo = self.branch_with_files(
            "doc-test-clean", [("notes/guide.md", b"the ExampleTest suite\n")]
        )
        self.assert_hygiene_clean(self.run_hygiene(repo))

    def test_self_scan_of_tool_folder_passes_and_holds_no_marker_literal(self):
        sources = {}
        for folder, _dirs, names in os.walk(PRE_PR_DIR):
            if "__pycache__" in folder.split(os.sep):
                continue
            for name in names:
                if name.endswith(".pyc"):
                    continue
                full = os.path.join(folder, name)
                with open(full, "rb") as handle:
                    sources[os.path.relpath(full, PRE_PR_DIR)] = handle.read()
        self.assertIn("pre_pr_check.py", sources)
        self.assertIn(os.path.join("tests", "test_pre_pr_check.py"), sources)
        for rel, data in sources.items():
            for word in OPEN_MARKERS:
                self.assertNotIn(word.encode("ascii"), data, msg="literal marker in %s" % rel)

        repo = self.make_repo("self-scan")
        self.commit_file(repo, "base.txt", "base\n", "feat: base file")
        git(repo, "checkout", "-q", "-b", "feature")
        self.add_files(repo, sorted(sources.items()), "feat: add tool folder")
        result = self.run_cli(["--repo", repo, "--base", "main"])
        self.assertEqual(result.returncode, 0, msg=result.stdout.decode("ascii", "replace"))
        self.assertIn("CHECK hygiene: ok", self.stdout_lines(result))


class HygieneWarnClassTest(PrePrCheckTestBase):
    """Warn classes campaign-tag and bare-doc-name-exempt, and strict elevation.

    Campaign tags and the bare doc name are assembled at run time so this file
    holds no literal that the warn scan would list.
    """

    V_TAG = "V" + "2"
    FS_TAG = "FS" + "3"
    SHA_TAG = "SHA" + "256"

    def test_campaign_tag_hits_are_listed_and_exit_0_by_default(self):
        data = ("first %s line\nsecond %s line\n" % (self.V_TAG, self.FS_TAG)).encode("ascii")
        repo = self.branch_with_files("campaign-default", [("notes.txt", data)])
        result = self.run_hygiene(repo)
        self.assertEqual(result.returncode, 0, msg=result.stdout.decode("ascii", "replace"))
        self.assertIn("CHECK hygiene: warn", self.stdout_lines(result))
        self.assertTrue(self.has_line(result, "notes.txt:1: campaign-tag: "))
        self.assertTrue(self.has_line(result, "notes.txt:2: campaign-tag: "))

    def test_campaign_tag_hits_exit_1_under_strict(self):
        data = ("first %s line\nsecond %s line\n" % (self.V_TAG, self.FS_TAG)).encode("ascii")
        repo = self.branch_with_files("campaign-strict", [("notes.txt", data)])
        result = self.run_hygiene(repo, "--strict")
        self.assertEqual(result.returncode, 1, msg=result.stdout.decode("ascii", "replace"))
        self.assertTrue(self.has_line(result, "notes.txt:1: campaign-tag: "))
        self.assertTrue(self.has_line(result, "notes.txt:2: campaign-tag: "))

    def test_sha256_hit_is_listed_without_word_boundary(self):
        data = ("digest %s here\n" % self.SHA_TAG).encode("ascii")
        repo = self.branch_with_files("campaign-sha", [("sha.txt", data)])
        result = self.run_hygiene(repo)
        self.assertEqual(result.returncode, 0, msg=result.stdout.decode("ascii", "replace"))
        self.assertTrue(self.has_line(result, "sha.txt:1: campaign-tag: "))

    def test_bare_doc_exempt_count_exits_0_under_strict(self):
        repo = self.branch_with_files(
            "bare-doc-exempt",
            [
                (self.skill_path("beta", "references/" + BARE_DOC), b"rehearsal notes\n"),
                ("notes/guide.md", ("see %s for the steps\n" % BARE_DOC).encode("ascii")),
            ],
        )
        result = self.run_hygiene(repo, "--strict")
        self.assertEqual(result.returncode, 0, msg=result.stdout.decode("ascii", "replace"))
        self.assertIn("CHECK hygiene: warn", self.stdout_lines(result))
        self.assertTrue(self.has_line(result, "bare-doc-name-exempt: 1"))

    def test_json_carries_warn_status_and_strict_exit(self):
        repo = self.branch_with_files(
            "json-warn", [("notes.txt", ("first %s line\n" % self.V_TAG).encode("ascii"))]
        )
        result = self.run_hygiene(repo, "--json")
        self.assertEqual(result.returncode, 0, msg=result.stderr.decode("ascii", "replace"))
        self.assertTrue(is_ascii(result.stdout), msg="JSON envelope must be plain ASCII")
        envelope = json.loads(result.stdout.decode("ascii"))
        self.assertEqual(envelope.get("exit"), 0)
        hygiene = [check for check in envelope["checks"] if check.get("name") == "hygiene"]
        self.assertEqual(len(hygiene), 1, msg=repr(envelope["checks"]))
        self.assertEqual(hygiene[0].get("status"), "warn")
        hits = [
            hit
            for hit in hygiene[0]["findings"]
            if hit.get("class") == "campaign-tag"
            and hit.get("file") == "notes.txt"
            and hit.get("line") == 1
        ]
        self.assertEqual(len(hits), 1, msg=repr(hygiene[0]["findings"]))

        strict = self.run_hygiene(repo, "--json", "--strict")
        self.assertEqual(strict.returncode, 1, msg=strict.stderr.decode("ascii", "replace"))
        self.assertEqual(json.loads(strict.stdout.decode("ascii")).get("exit"), 1)

    def test_line_hygiene_iso8601DateTimes_noCampaignTagWhileRealTagsStillListed(self):
        # Arrange
        sep = "T"
        day = "-".join(["2026", "12", "15"])
        date_time_forms = [
            ("zulu", day + sep + ":".join(["06", "00", "00"]) + "Z"),
            ("offset", "-".join(["2026", "12", "19"]) + sep + "22:44:33+00:00"),
            ("fraction", "-".join(["2026", "01", "01"]) + sep + "00:00:00.123Z"),
            ("no-seconds", day + sep + "06:00"),
            ("basic", "".join(["2026", "12", "15"]) + sep + "060000Z"),
            ("week-date", "-".join(["2026", "W" + "50", "2"]) + sep + "06:00Z"),
            ("ordinal", "-".join(["2026", "354"]) + sep + "06:00Z"),
            ("week-basic", "".join(["2026", "W" + "50", "2"]) + sep + "0600Z"),
            ("ordinal-basic", "".join(["2026", "354"]) + sep + "0600Z"),
        ]
        real_tags = [
            ("T", "06"),
            ("F" + "S", "3"),
            ("T", "11c"),
            ("A", "14"),
            ("R", "2"),
            ("Q", "2"),
        ]
        cases = [(label, text, False) for label, text in date_time_forms]
        cases += [("tag-" + "".join(parts), "".join(parts), True) for parts in real_tags]
        cases.append(
            ("tag-after-date-time", date_time_forms[0][1] + " see " + "".join(real_tags[0]), True)
        )
        cases.append(("time-without-date", "".join(real_tags[0]) + ":00", True))
        cases.append(("tag-after-date", day + sep + "11c", True))
        cases.append(("impossible-hour-after-date", day + sep + "99:00", True))
        cases.append(
            ("digit-run-before-time", "".join(["99", "1234567890"]) + sep + "0600", True)
        )
        data = "".join(text + "\n" for _, text, _ in cases).encode("ascii")
        repo = self.branch_with_files("iso-datetime-tags", [("notes.txt", data)])
        only_date_times = "".join(text + "\n" for _, text, _ in cases[: len(date_time_forms)])
        quiet_repo = self.branch_with_files(
            "iso-datetime-only", [("notes.txt", only_date_times.encode("ascii"))]
        )

        # Act
        result = self.run_hygiene(repo)
        quiet = self.run_hygiene(quiet_repo, "--strict")

        # Assert
        for number, (label, _, expect_tag) in enumerate(cases, start=1):
            with self.subTest(case=label, line=number):
                prefix = "notes.txt:%d: campaign-tag: " % number
                self.assertEqual(
                    self.has_line(result, prefix),
                    expect_tag,
                    msg=self.stdout_text(result),
                )
        self.assertEqual(quiet.returncode, 0, msg=self.stdout_text(quiet))
        self.assertFalse(
            any("campaign-tag" in line for line in self.stdout_lines(quiet)),
            msg=self.stdout_text(quiet),
        )


class PrBodyAndPlanTest(PrePrCheckTestBase):
    """PR body hard errors, owner-approval claim lines, and plan promise lines.

    The curly quote and the session link are assembled at run time so this file
    holds no literal that the body checks would flag.
    """

    BODY_NAME = "pr-body.md"
    PLAN_NAME = "plan.md"
    CURLY_QUOTE = chr(0x2019)
    SESSION_LINK = "https://" + "claude" + ".ai/code/session_" + "0123abc"
    CLAIM = "The owner approved the rollout plan."
    UPPER_CLAIM = "OWNER CONFIRMED THE SCOPE."
    PROMISE = "The PR body names the six covered checks."

    def write_file(self, name, data):
        path = os.path.join(self.tmp, name)
        with open(path, "wb") as handle:
            handle.write(data)
        return path

    def run_body(self, body, *extra):
        repo = self.make_branch_repo()
        path = self.write_file(self.BODY_NAME, body)
        return self.run_cli(["--repo", repo, "--base", "main", "--pr-body", path, *extra])

    def test_curly_quote_in_body_fails_at_line_and_byte_column(self):
        filler = [
            "Summary of the change.",
            "Second line.",
            "Third line.",
            "Fourth line.",
            "Fifth line.",
            "Sixth line.",
        ]
        body_line = "Don" + self.CURLY_QUOTE + "t ship yet."
        body = ("\n".join(filler + [body_line]) + "\n").encode("utf-8")
        result = self.run_body(body)
        self.assertEqual(result.returncode, 1, msg=self.stdout_text(result))
        self.assertIn("pr-body.md:7:4: non-ascii", self.stdout_text(result))
        self.assertIn("CHECK pr-body: FAIL", self.stdout_lines(result))

    def test_session_link_in_body_fails(self):
        body = ("Summary of the change.\nSession: %s\n" % self.SESSION_LINK).encode("ascii")
        result = self.run_body(body)
        self.assertEqual(result.returncode, 1, msg=self.stdout_text(result))
        self.assertIn("pr-body.md:2: ", self.stdout_text(result))
        self.assertIn("CHECK pr-body: FAIL", self.stdout_lines(result))

    def test_plain_body_passes_and_lists_owner_claim(self):
        body = ("Summary of the change.\n%s\nTests: unit suite green.\n" % self.CLAIM).encode(
            "ascii"
        )
        result = self.run_body(body)
        self.assertEqual(result.returncode, 0, msg=self.stdout_text(result))
        self.assertIn(self.CLAIM, self.stdout_text(result))
        self.assertNotIn("CHECK pr-body: FAIL", self.stdout_lines(result))

    def test_upper_case_owner_claim_is_listed(self):
        body = ("Summary of the change.\n%s\n" % self.UPPER_CLAIM).encode("ascii")
        result = self.run_body(body)
        self.assertEqual(result.returncode, 0, msg=self.stdout_text(result))
        self.assertIn(self.UPPER_CLAIM, self.stdout_text(result))

    def test_empty_body_file_passes(self):
        result = self.run_body(b"")
        self.assertEqual(result.returncode, 0, msg=self.stdout_text(result))
        self.assertIn("CHECK pr-body: ok", self.stdout_lines(result))

    def test_plan_with_zero_promise_lines_prints_none(self):
        plan = self.write_file(self.PLAN_NAME, b"Task 1: scaffold the module.\nTask 2: summary.\n")
        result = self.run_body(b"Summary of the change.\n", "--plan", plan)
        self.assertEqual(result.returncode, 0, msg=self.stdout_text(result))
        self.assertIn("PLAN_PROMISES: none", self.stdout_lines(result))

    def test_plan_promise_line_is_listed(self):
        plan = self.write_file(
            self.PLAN_NAME, ("Task 1: scaffold the module.\n%s\n" % self.PROMISE).encode("ascii")
        )
        result = self.run_body(b"Summary of the change.\n", "--plan", plan)
        self.assertEqual(result.returncode, 0, msg=self.stdout_text(result))
        self.assertIn(self.PROMISE, self.stdout_text(result))

    def test_absent_body_prints_skipped_line(self):
        repo = self.make_branch_repo()
        result = self.run_cli(["--repo", repo, "--base", "main"])
        self.assertEqual(result.returncode, 0, msg=self.stdout_text(result))
        self.assertIn(
            "PR_BODY: skipped (--pr-body not provided)", self.stdout_lines(result)
        )


class ConventionalCommitTest(PrePrCheckTestBase):
    """Conventional commit subjects in base..head and the proposed PR title.

    The non-ASCII letter is built at run time so this file holds no literal that the
    checks would flag.
    """

    NON_ASCII_LETTER = chr(233)
    VALID_TITLE = "feat(pre-pr-check): add the commit check"

    def add_commit(self, repo, name, subject):
        """Commit one file with a raw UTF-8 subject; return the full commit hash."""
        with open(os.path.join(repo, name), "w", encoding="ascii") as handle:
            handle.write(name + "\n")
        git(repo, "add", "--", name)
        message_path = os.path.join(self.tmp, "commit-message.txt")
        with open(message_path, "wb") as handle:
            handle.write(subject.encode("utf-8") + b"\n")
        git(repo, "commit", "-q", "-F", message_path)
        return git(repo, "rev-parse", "HEAD").stdout.decode("ascii").strip()

    def run_commits(self, repo, *extra):
        return self.run_cli(["--repo", repo, "--base", "main", *extra])

    def test_missing_type_uppercase_type_and_trailing_period_fail_with_hashes(self):
        repo = self.make_branch_repo()
        missing_hash = self.add_commit(repo, "missing.txt", "add parser")
        upper_hash = self.add_commit(repo, "upper.txt", "Feat: add parser")
        period_hash = self.add_commit(repo, "period.txt", "fix: add parser.")
        result = self.run_commits(repo)
        self.assertEqual(result.returncode, 1, msg=self.stdout_text(result))
        lines = self.stdout_lines(result)
        self.assertIn("CHECK commits: FAIL", lines)
        for commit_hash, subject in (
            (missing_hash, "add parser"),
            (upper_hash, "Feat: add parser"),
            (period_hash, "fix: add parser."),
        ):
            short = commit_hash[:7]
            self.assertTrue(
                any(line.startswith(short + " ") and line.endswith(subject) for line in lines),
                msg=self.stdout_text(result),
            )

    def test_uppercase_description_start_names_the_rule(self):
        repo = self.make_branch_repo()
        subject = "feat: Add parser"
        commit_hash = self.add_commit(repo, "upper-description.txt", subject)
        result = self.run_commits(repo)
        self.assertEqual(result.returncode, 1, msg=self.stdout_text(result))
        self.assertIn("CHECK commits: FAIL", self.stdout_lines(result))
        short = commit_hash[:7]
        self.assertIn(
            "%s uppercase description start: %s" % (short, subject),
            self.stdout_lines(result),
            msg=self.stdout_text(result),
        )
        self.assertFalse(
            self.has_line(result, short + " missing type"), msg=self.stdout_text(result)
        )

    def test_bad_pr_title_fails_and_names_the_title(self):
        repo = self.make_branch_repo()
        result = self.run_commits(repo, "--pr-title", "Add the commit check")
        self.assertEqual(result.returncode, 1, msg=self.stdout_text(result))
        self.assertIn("Add the commit check", self.stdout_text(result))
        self.assertIn("CHECK commits: FAIL", self.stdout_lines(result))

    def test_valid_pr_title_passes(self):
        repo = self.make_branch_repo()
        result = self.run_commits(repo, "--pr-title", self.VALID_TITLE)
        self.assertEqual(result.returncode, 0, msg=self.stdout_text(result))
        self.assertIn("CHECK commits: ok", self.stdout_lines(result))

    def test_pr_title_with_trailing_newline_fails_and_names_the_title(self):
        repo = self.make_branch_repo()
        title = self.VALID_TITLE + "\n"
        result = self.run_commits(repo, "--pr-title", title)
        self.assertEqual(result.returncode, 1, msg=self.stdout_text(result))
        self.assertIn("CHECK commits: FAIL", self.stdout_lines(result))
        self.assertIn(self.VALID_TITLE, self.stdout_text(result))

    def test_non_ascii_subject_fails_and_output_stays_ascii(self):
        repo = self.make_branch_repo()
        subject = "fix(pre-pr-check): tidy the caf" + self.NON_ASCII_LETTER
        commit_hash = self.add_commit(repo, "accent.txt", subject)
        result = self.run_commits(repo)
        self.assertEqual(result.returncode, 1, msg=self.stdout_text(result))
        self.assertIn("CHECK commits: FAIL", self.stdout_lines(result))
        self.assertIn(commit_hash[:7], self.stdout_text(result))
        self.assertTrue(is_ascii(result.stdout), msg="stdout must stay plain ASCII")

    def test_merge_commit_with_bad_subject_is_skipped(self):
        repo = self.make_branch_repo()
        git(repo, "checkout", "-q", "main")
        self.add_commit(repo, "side.txt", "fix: add side file")
        git(repo, "checkout", "-q", "feature")
        git(repo, "merge", "-q", "--no-ff", "-m", "Merge side work", "main")
        merge_hash = git(repo, "rev-parse", "HEAD").stdout.decode("ascii").strip()
        result = self.run_commits(repo)
        self.assertEqual(result.returncode, 0, msg=self.stdout_text(result))
        self.assertIn("CHECK commits: ok", self.stdout_lines(result))
        self.assertNotIn(merge_hash[:7], self.stdout_text(result))

    def test_multi_digit_scope_and_bang_are_accepted(self):
        repo = self.make_branch_repo()
        self.add_commit(repo, "scope.txt", "feat(tool10/v2.x-y): add the scope")
        self.add_commit(repo, "bang.txt", "fix(pre-pr-check)!: drop the old flag")
        result = self.run_commits(repo)
        self.assertEqual(result.returncode, 0, msg=self.stdout_text(result))
        self.assertIn("CHECK commits: ok", self.stdout_lines(result))

    def test_zero_commits_reports_zero_and_passes(self):
        repo = self.make_branch_repo()
        result = self.run_cli(["--repo", repo, "--base", "main", "--head", "main"])
        self.assertEqual(result.returncode, 0, msg=self.stdout_text(result))
        self.assertIn("COMMITS: 0 commits", self.stdout_lines(result))
        self.assertIn("CHECK commits: ok", self.stdout_lines(result))

    def test_absent_pr_title_prints_skipped_line(self):
        repo = self.make_branch_repo()
        result = self.run_commits(repo)
        self.assertEqual(result.returncode, 0, msg=self.stdout_text(result))
        self.assertIn(
            "PR_TITLE: skipped (--pr-title not provided)", self.stdout_lines(result)
        )

    def test_git_config_parameters_in_the_environment_do_not_change_the_result(self):
        repo = self.make_branch_repo()
        bad_format = {"GIT_CONFIG_PARAMETERS": "'log.date'='bogus-date-format'"}
        with mock.patch.dict(os.environ, bad_format):
            result = self.run_commits(repo, "--pr-title", self.VALID_TITLE)
        self.assertEqual(result.returncode, 0, msg=self.stdout_text(result))
        self.assertIn("CHECK commits: ok", self.stdout_lines(result))


class GitFailureTest(PrePrCheckTestBase):
    """Each git call that reads the object store exits 2 with a named diagnostic and an
    empty stdout when git fails, plain or under --strict. Each failure is made hermetic by
    removing one loose object, or by setting one config value that only git log reads."""

    def make_keep_repo(self):
        repo = self.make_repo("repo")
        os.mkdir(os.path.join(repo, "keep"))
        self.commit_file(repo, "keep/kept.txt", "kept\n", "feat: base file")
        git(repo, "checkout", "-q", "-b", "feature")
        self.commit_file(repo, "added.txt", "added\n", "feat: add file")
        return repo

    def remove_object(self, repo, rev):
        sha = git(repo, "rev-parse", rev).stdout.decode("ascii").strip()
        os.remove(os.path.join(repo, ".git", "objects", sha[:2], sha[2:]))

    def assert_git_exit2(self, repo, subcommand, extra_env=None):
        for extra in ([], ["--strict"]):
            result = self.run_cli(["--repo", repo, "--base", "main", *extra], extra_env)
            self.assertEqual(result.returncode, 2, msg=result.stderr.decode("ascii", "replace"))
            self.assertEqual(result.stdout, b"", msg="stdout must be empty on exit 2")
            self.assertTrue(is_ascii(result.stderr), msg="stderr must be plain ASCII")
            self.assertIn(("git %s" % subcommand).encode("ascii"), result.stderr)

    def test_diff_failure_exits_2(self):
        repo = self.make_keep_repo()
        self.remove_object(repo, "main^{tree}")
        self.assert_git_exit2(repo, "diff")

    def test_cat_file_failure_exits_2(self):
        repo = self.make_keep_repo()
        self.remove_object(repo, "feature:added.txt")
        self.assert_git_exit2(repo, "cat-file")

    def test_ls_tree_failure_exits_2(self):
        repo = self.make_keep_repo()
        self.remove_object(repo, "feature:keep")
        self.assert_git_exit2(repo, "ls-tree")

    def test_warning_line_before_fatal_line_is_not_named(self):
        repo = self.make_keep_repo()
        git(repo, "tag", "feature", "main")
        self.remove_object(repo, "feature^{tree}")
        result = self.run_cli(["--repo", repo, "--base", "main", "--head", "feature"])
        self.assertEqual(result.returncode, 2, msg=result.stderr.decode("ascii", "replace"))
        self.assertEqual(result.stdout, b"", msg="stdout must be empty on exit 2")
        self.assertIn(b"git diff failed (exit 128): fatal: ", result.stderr)

    def test_log_failure_exits_2(self):
        repo = self.make_keep_repo()
        bad_date = {
            "GIT_CONFIG_COUNT": "1",
            "GIT_CONFIG_KEY_0": "log.date",
            "GIT_CONFIG_VALUE_0": "bogus-date-format",
        }
        self.assert_git_exit2(repo, "log", bad_date)


class ReadOnlyRunTest(PrePrCheckTestBase):
    def test_dirty_run_leaves_index_bytes_unchanged(self):
        repo = self.make_branch_repo()
        stale = os.path.join(repo, "base.txt")
        later = os.path.getmtime(stale) + 100
        os.utime(stale, (later, later))
        with open(os.path.join(repo, "added.txt"), "w", encoding="ascii") as handle:
            handle.write("edited but not committed\n")
        index_path = os.path.join(repo, ".git", "index")
        with open(index_path, "rb") as handle:
            before = handle.read()
        result = self.run_cli(["--repo", repo, "--base", "main"])
        self.assertEqual(result.returncode, 0, msg=result.stdout.decode("ascii", "replace"))
        with open(index_path, "rb") as handle:
            after = handle.read()
        self.assertEqual(after, before)


class DodCanonParseTest(PrePrCheckTestBase):
    """The Definition of Done (DoD) canon index: the absent notice, a valid parse, and each
    malformed cause.

    The canon is a copy of this repo's real index (frontmatter, narrative line, one
    ruling per layer, Stamp line). The taxonomy and index document names are built at
    run time, so this file holds no literal document name for the tool's scan to count.
    Every fixture commits the canon on the branch, because the canon is read from head.
    """

    TAXONOMY_NAME = "DOD" + "_TAXONOMY" + ".md"
    TAXONOMY_REL = "/".join(["skills", "defining-" + "done", "references", TAXONOMY_NAME])
    CANON_REL = "docs/" + "DOD" + ".md"
    INDEX_NAME = "INDEX" + ".md"
    ABSENT_LINE = "DOD: absent (generic verification applies)"
    UNCOMMITTED_LINE = (
        "DOD: warning: canon has uncommitted or untracked edits; checks read the head commit"
    )

    FRONT_LINES = [
        "---",
        'title: "Definition of Done"',
        "description: \"This repo's ratified Definition of Done canon: one owner ruling"
        " per verification layer of the defining-done taxonomy, stamped.\"",
        "domain: cross-cutting",
        "tags: [cross-cutting, standards, dod]",
        "related:",
        '  - "{INDEX}"',
        '  - "dod/non-functional-verification/performance-spend-budgets.md"',
        '  - "dod/process-static-gates/lint-format-static-analysis.md"',
        '  - "dod/process-static-gates/2-stage-review.md"',
        '  - "dod/process-static-gates/versioning-conventional-commits.md"',
        '  - "dod/process-static-gates/documentation-updates.md"',
        '  - "dod/release-readiness/exploratory-testing.md"',
        '  - "dod/release-readiness/definition-of-ready.md"',
        "---",
        "",
        "Ratified against {TAXONOMY} v1.",
    ]

    RULINGS = [
        "- bdd-tests: N/A | category: target-absent",
        "- uat: N/A | category: target-absent | the repo's product is its skills and",
        "  process files, exercised through real use in live working sessions; there",
        "  is no separate user-facing surface to test",
        "- automated-acceptance-tests: N/A | category: target-absent",
        "- ac-to-test-traceability: N/A | category: target-absent",
        "- mutation-testing: N/A | category: target-absent",
        "- contract-tests: N/A | category: target-absent",
        "- property-based-tests: N/A | category: target-absent",
        "- integration-e2e-split: N/A | category: target-absent",
        "- coverage: N/A | category: target-absent",
        "- visual-regression: N/A | category: target-absent",
        "- performance-spend-budgets: CONDITIONAL | trigger: diff modifies any file",
        "  under skills/",
        "- security-scanning: N/A | category: target-absent",
        "- observability-diagnosability: N/A | category: target-absent",
        "- lint-format-static-analysis: ALWAYS",
        "- 2-stage-review: ALWAYS",
        "- versioning-conventional-commits: ALWAYS",
        "- documentation-updates: CONDITIONAL | trigger: diff modifies any file",
        "  under skills/",
        "- exploratory-testing: CONDITIONAL | trigger: the change's linked issue is",
        "  a spike or research issue, named as such in its title or labels",
        "- rollback-release-criteria: N/A | category: covered-elsewhere | git revert",
        "  of individual files or commits is the standing rollback mechanism",
        "- definition-of-ready: CONDITIONAL | trigger: the commit type is feat: or",
        "  the change implements a linked GitHub issue",
    ]

    LINT_RULING = "- lint-format-static-analysis: ALWAYS"

    def canon_text(self, rulings=None, stamp="Stamp: v1", tail=""):
        lines = list(self.FRONT_LINES) + list(self.RULINGS if rulings is None else rulings)
        if stamp is not None:
            lines.append(stamp)
        text = "\n".join(lines) + "\n" + tail
        text = text.replace("{TAXONOMY}", self.TAXONOMY_NAME).replace("{INDEX}", self.INDEX_NAME)
        return text.encode("ascii")

    def taxonomy_text(self, stamp):
        return ("# Definition of Done taxonomy\n\n%s\n" % stamp).encode("ascii")

    def build_repo(self, canon=None, taxonomy_stamp="Stamp: v1", name="repo"):
        """main plus a feature branch that commits the canon and the default taxonomy."""
        repo = self.make_branch_repo(name)
        files = []
        if canon is not None:
            files.append((self.CANON_REL, canon))
        if taxonomy_stamp is not None:
            files.append((self.TAXONOMY_REL, self.taxonomy_text(taxonomy_stamp)))
        for rel, data in files:
            path = os.path.join(repo, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as handle:
                handle.write(data)
            git(repo, "add", "--", rel)
        git(repo, "commit", "-q", "-m", "feat: add canon fixtures")
        return repo

    def run_dod(self, repo, *extra):
        return self.run_cli(["--repo", repo, "--base", "main", *extra])

    def assert_valid(self, result):
        self.assertEqual(result.returncode, 0, msg=self.stdout_text(result))
        self.assertIn("CHECK dod: ok", self.stdout_lines(result))
        self.assertFalse(
            any(line.startswith("DOD-MALFORMED") for line in self.stdout_lines(result)),
            msg=self.stdout_text(result),
        )

    def assert_malformed(self, result):
        self.assertEqual(result.returncode, 1, msg=self.stdout_text(result))
        self.assertTrue(
            any(line.startswith("DOD-MALFORMED: ") for line in self.stdout_lines(result)),
            msg=self.stdout_text(result),
        )
        self.assertIn("CHECK dod: FAIL", self.stdout_lines(result))

    def test_absent_canon_prints_absent_line_and_passes(self):
        repo = self.build_repo(canon=None)
        result = self.run_dod(repo)
        self.assertEqual(result.returncode, 0, msg=self.stdout_text(result))
        self.assertIn(self.ABSENT_LINE, self.stdout_lines(result))

    def test_valid_canon_copy_passes(self):
        repo = self.build_repo(canon=self.canon_text())
        self.assert_valid(self.run_dod(repo))

    def test_equal_two_digit_stamps_pass(self):
        repo = self.build_repo(
            canon=self.canon_text(stamp="Stamp: v10"), taxonomy_stamp="Stamp: v10"
        )
        self.assert_valid(self.run_dod(repo))

    def test_continuation_that_breaks_the_joined_ruling_is_malformed(self):
        rulings = []
        for line in self.RULINGS:
            rulings.append(line)
            if line == self.LINT_RULING:
                rulings.append("  this indented text is not a ruling form on its own")
        repo = self.build_repo(canon=self.canon_text(rulings=rulings))
        self.assert_malformed(self.run_dod(repo))

    def build_wrapped_repo(self, rulings):
        """main plus a feature branch that adds a file under sub/ and the canon with the
        given ruling lines, so the path trigger of docs-x fires."""
        repo = self.make_branch_repo()
        os.mkdir(os.path.join(repo, "sub"))
        self.commit_file(repo, "sub/inside.txt", "inside\n")
        self.write_canon(repo, self.canon_text(rulings=rulings))
        git(repo, "add", "--", self.CANON_REL)
        git(repo, "commit", "-q", "-m", "feat: add canon")
        return repo

    def test_soft_wrap_after_category_key_is_valid(self):
        repo = self.build_wrapped_repo([
            "- uat: N/A | category:",
            "  target-absent",
            "- docs-x: CONDITIONAL | trigger: diff modifies any file under sub/",
        ])
        result = self.run_dod(repo)
        self.assert_valid(result)
        self.assert_layer_line(result, "docs-x", "FIRED")

    def test_soft_wrap_after_trigger_key_is_valid(self):
        repo = self.build_wrapped_repo([
            "- uat: N/A | category: target-absent",
            "- docs-x: CONDITIONAL | trigger:",
            "  diff modifies any file under sub/",
        ])
        result = self.run_dod(repo)
        self.assert_valid(result)
        self.assert_layer_line(result, "docs-x", "FIRED")

    def test_uncommitted_canon_warning_shows_when_run_from_a_subdirectory(self):
        repo = self.build_repo(canon=self.canon_text())
        self.write_canon(
            repo, self.canon_text().replace(b"Ratified against", b"Edited against")
        )
        subdir = os.path.join(repo, "sub")
        os.mkdir(subdir)
        result = self.run_dod(subdir)
        self.assert_warning_only(result)
        self.assertIn(self.UNCOMMITTED_LINE, self.stdout_lines(result))

    def test_uncommitted_canon_warning_shows_under_literal_pathspecs(self):
        repo = self.build_repo(canon=self.canon_text())
        self.write_canon(
            repo, self.canon_text().replace(b"Ratified against", b"Edited against")
        )
        literal = {"GIT_LITERAL_PATHSPECS": "1"}
        args = ["--repo", repo, "--base", "main"]
        result = self.run_cli(args, literal)
        self.assert_warning_only(result)
        self.assertIn(self.UNCOMMITTED_LINE, self.stdout_lines(result))
        strict = self.run_cli([*args, "--strict"], literal)
        self.assertEqual(strict.returncode, 1, msg=self.stdout_text(strict))

    def corrupt_index(self, repo):
        with open(os.path.join(repo, ".git", "index"), "wb") as handle:
            handle.write(b"garbage")

    def assert_status_exit2(self, repo, *extra):
        for flags in ([], ["--strict"]):
            result = self.run_dod(repo, *extra, *flags)
            self.assertEqual(result.returncode, 2, msg=result.stderr.decode("ascii", "replace"))
            self.assertEqual(result.stdout, b"", msg="stdout must be empty on exit 2")
            self.assertTrue(is_ascii(result.stderr), msg="stderr must be plain ASCII")
            self.assertIn(b"git status failed", result.stderr)

    def test_status_failure_with_corrupt_index_exits_2_with_empty_stdout(self):
        repo = self.build_repo(canon=self.canon_text())
        self.write_canon(
            repo, self.canon_text().replace(b"Ratified against", b"Edited against")
        )
        self.corrupt_index(repo)
        self.assert_status_exit2(repo)
        result = self.run_dod(repo)
        self.assertIn(b"fatal: ", result.stderr)

    def test_status_failure_with_explicit_head_sha_exits_2_with_empty_stdout(self):
        repo = self.build_repo(canon=self.canon_text())
        self.write_canon(
            repo, self.canon_text().replace(b"Ratified against", b"Edited against")
        )
        head = git(repo, "rev-parse", "HEAD").stdout.decode("ascii").strip()
        self.corrupt_index(repo)
        self.assert_status_exit2(repo, "--head", head)

    def test_status_failure_with_head_and_no_canon_exits_2_with_empty_stdout(self):
        repo = self.make_branch_repo()
        self.corrupt_index(repo)
        self.assert_status_exit2(repo, "--head", "HEAD")

    def test_staged_rename_of_canon_warns_and_strict_exits_1(self):
        repo = self.build_repo(canon=self.canon_text())
        git(repo, "mv", "--", self.CANON_REL, "docs/" + "OLD" + ".md")
        result = self.run_dod(repo)
        self.assert_warning_only(result)
        self.assertIn(self.UNCOMMITTED_LINE, self.stdout_lines(result))
        strict = self.run_dod(repo, "--strict")
        self.assertEqual(strict.returncode, 1, msg=self.stdout_text(strict))

    def test_staged_removal_of_canon_warns_and_strict_exits_1(self):
        repo = self.build_repo(canon=self.canon_text())
        git(repo, "rm", "-q", "--", self.CANON_REL)
        result = self.run_dod(repo)
        self.assert_warning_only(result)
        self.assertIn(self.UNCOMMITTED_LINE, self.stdout_lines(result))
        strict = self.run_dod(repo, "--strict")
        self.assertEqual(strict.returncode, 1, msg=self.stdout_text(strict))

    def test_absent_taxonomy_skips_newer_check_and_passes(self):
        repo = self.build_repo(canon=self.canon_text(stamp="Stamp: v10"), taxonomy_stamp=None)
        self.assert_valid(self.run_dod(repo))

    def test_newer_canon_stamp_than_taxonomy_is_malformed_as_integers(self):
        repo = self.build_repo(
            canon=self.canon_text(stamp="Stamp: v10"), taxonomy_stamp="Stamp: v9"
        )
        self.assert_malformed(self.run_dod(repo))

    def test_missing_stamp_line_is_malformed(self):
        repo = self.build_repo(canon=self.canon_text(stamp=None))
        self.assert_malformed(self.run_dod(repo))

    def test_unparseable_stamp_is_malformed(self):
        repo = self.build_repo(canon=self.canon_text(stamp="Stamp: vNine"))
        self.assert_malformed(self.run_dod(repo))

    def test_content_after_stamp_is_malformed(self):
        repo = self.build_repo(
            canon=self.canon_text(tail="Closing prose after the stamp.\n")
        )
        self.assert_malformed(self.run_dod(repo))

    def test_duplicate_stamp_lines_are_malformed_even_when_last_is_valid(self):
        bad_first = self.build_repo(
            canon=self.canon_text(stamp="Stamp: vBad", tail="Stamp: v1\n")
        )
        self.assert_malformed(self.run_dod(bad_first))
        self.assert_malformed(self.run_dod(bad_first, "--strict"))
        both_valid = self.build_repo(
            canon=self.canon_text(stamp="Stamp: v1", tail="Stamp: v1\n"), name="repo-valid"
        )
        self.assert_malformed(self.run_dod(both_valid))
        self.assert_malformed(self.run_dod(both_valid, "--strict"))

    def test_duplicate_layer_key_is_malformed(self):
        repo = self.build_repo(canon=self.canon_text(rulings=self.RULINGS + [self.LINT_RULING]))
        self.assert_malformed(self.run_dod(repo))

    def test_ruling_line_matching_no_closed_form_is_malformed(self):
        bad = "- lint-format-static-analysis: SOMETIMES"
        rulings = [bad if line == self.LINT_RULING else line for line in self.RULINGS]
        repo = self.build_repo(canon=self.canon_text(rulings=rulings))
        self.assert_malformed(self.run_dod(repo))

    def test_malformed_canon_under_strict_exits_1(self):
        bad = "- lint-format-static-analysis: SOMETIMES"
        rulings = [bad if line == self.LINT_RULING else line for line in self.RULINGS]
        repo = self.build_repo(canon=self.canon_text(rulings=rulings))
        self.assert_malformed(self.run_dod(repo, "--strict"))

    ALWAYS_KEYS = ("lint-format-static-analysis", "2-stage-review", "versioning-conventional-commits")
    NOT_APPLICABLE_KEYS = ("bdd-tests", "rollback-release-criteria")
    # Statuses for the canon fixture when the default taxonomy (a skills/ file) is committed.
    VALID_CONDITIONAL = {
        "performance-spend-budgets": "FIRED",
        "documentation-updates": "FIRED",
        "exploratory-testing": "MANUAL_CHECK",
        "definition-of-ready": "FIRED",
    }

    def write_canon(self, repo, data):
        """Write the canon bytes into the working tree without staging them."""
        path = os.path.join(repo, self.CANON_REL)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as handle:
            handle.write(data)

    def make_chore_branch(self):
        """main plus a feature branch whose only commit is chore-typed and adds the canon."""
        repo = self.make_repo("repo")
        self.commit_file(repo, "base.txt", "base\n", "chore: base file")
        git(repo, "checkout", "-q", "-b", "feature")
        self.write_canon(repo, self.canon_text())
        git(repo, "add", "--", self.CANON_REL)
        git(repo, "commit", "-q", "-m", "chore: add canon")
        return repo

    def assert_layer_line(self, result, key, status):
        line = "DOD CONDITIONAL %s: %s" % (key, status)
        self.assertIn(line, self.stdout_lines(result), msg=self.stdout_text(result))

    def assert_warning_only(self, result):
        """Exit 0, a plain warning line, and no marker-word line for the DoD canon."""
        self.assertEqual(result.returncode, 0, msg=self.stdout_text(result))
        lines = self.stdout_lines(result)
        self.assertTrue(
            any(line.startswith("DOD: warning:") for line in lines),
            msg=self.stdout_text(result),
        )
        for line in lines:
            self.assertFalse("DOD-STALE" in line or "DOD-MALFORMED" in line, msg=line)

    def tracked_hashes(self, repo):
        names = git(repo, "ls-files", "-z").stdout.split(b"\0")
        hashes = {}
        for name in names:
            if name:
                with open(os.path.join(repo, name.decode("ascii")), "rb") as handle:
                    hashes[name] = hashlib.sha256(handle.read()).hexdigest()
        return hashes

    def pycache_dirs(self):
        found = []
        for root, dirs, _files in os.walk(PRE_PR_DIR):
            found += [os.path.join(root, name) for name in dirs if name == "__pycache__"]
        return sorted(found)

    def test_valid_canon_lists_always_layers_and_hides_not_applicable_ones(self):
        repo = self.build_repo(canon=self.canon_text())
        result = self.run_dod(repo)
        self.assert_valid(result)
        lines = self.stdout_lines(result)
        for key in self.ALWAYS_KEYS:
            self.assertIn("DOD ALWAYS: " + key, lines, msg=self.stdout_text(result))
        for line in lines:
            for key in self.NOT_APPLICABLE_KEYS:
                self.assertFalse(line.startswith("DOD ") and key in line, msg=line)

    def test_valid_canon_prints_status_for_each_conditional_layer(self):
        repo = self.build_repo(canon=self.canon_text())
        result = self.run_dod(repo)
        self.assert_valid(result)
        for key, status in self.VALID_CONDITIONAL.items():
            self.assert_layer_line(result, key, status)

    def test_path_trigger_with_no_matching_file_is_not_fired(self):
        repo = self.make_chore_branch()
        result = self.run_dod(repo)
        self.assertEqual(result.returncode, 0, msg=self.stdout_text(result))
        self.assert_layer_line(result, "performance-spend-budgets", "NOT_FIRED")
        self.assert_layer_line(result, "documentation-updates", "NOT_FIRED")
        self.assert_layer_line(result, "definition-of-ready", "MANUAL_CHECK")

    def test_pr_title_with_commit_type_fires_the_commit_type_trigger(self):
        repo = self.make_chore_branch()
        result = self.run_dod(repo, "--pr-title", "feat: add canon")
        self.assertEqual(result.returncode, 0, msg=self.stdout_text(result))
        self.assert_layer_line(result, "definition-of-ready", "FIRED")

    def test_stale_canon_prints_marker_keeps_layers_and_strict_exits_1(self):
        repo = self.build_repo(
            canon=self.canon_text(stamp="Stamp: v9"), taxonomy_stamp="Stamp: v10"
        )
        result = self.run_dod(repo)
        self.assertEqual(result.returncode, 0, msg=self.stdout_text(result))
        self.assertIn("DOD-STALE: canon v9 behind taxonomy v10", self.stdout_lines(result))
        self.assertIn("DOD ALWAYS: lint-format-static-analysis", self.stdout_lines(result))
        strict = self.run_dod(repo, "--strict")
        self.assertEqual(strict.returncode, 1, msg=self.stdout_text(strict))

    def test_equal_stamps_print_no_stale_line_and_list_layers(self):
        repo = self.build_repo(
            canon=self.canon_text(stamp="Stamp: v10"), taxonomy_stamp="Stamp: v10"
        )
        result = self.run_dod(repo)
        self.assert_valid(result)
        lines = self.stdout_lines(result)
        self.assertFalse(any(line.startswith("DOD-STALE") for line in lines))
        self.assertIn("DOD ALWAYS: lint-format-static-analysis", lines)

    def test_uncommitted_canon_edit_warns_without_marker_word(self):
        repo = self.build_repo(canon=self.canon_text())
        self.write_canon(
            repo, self.canon_text().replace(b"Ratified against", b"Edited against")
        )
        result = self.run_dod(repo)
        self.assert_warning_only(result)
        self.assertIn("DOD ALWAYS: lint-format-static-analysis", self.stdout_lines(result))
        strict = self.run_dod(repo, "--strict")
        self.assertEqual(strict.returncode, 1, msg=self.stdout_text(strict))

    def test_untracked_canon_with_head_lacking_it_warns_and_prints_absent_line(self):
        repo = self.make_branch_repo()
        self.write_canon(repo, self.canon_text())
        result = self.run_dod(repo)
        self.assert_warning_only(result)
        self.assertIn(self.ABSENT_LINE, self.stdout_lines(result))
        strict = self.run_dod(repo, "--strict")
        self.assertEqual(strict.returncode, 1, msg=self.stdout_text(strict))

    def test_json_dod_block_lists_layers_and_is_empty_without_canon(self):
        repo = self.build_repo(canon=self.canon_text())
        result = self.run_dod(repo, "--json")
        self.assertEqual(result.returncode, 0, msg=self.stdout_text(result))
        envelope = json.loads(result.stdout.decode("ascii"))
        self.assertIn("dod", envelope)
        self.assertEqual(sorted(envelope["dod"]["always"]), sorted(self.ALWAYS_KEYS))
        statuses = {entry["key"]: entry["status"] for entry in envelope["dod"]["conditional"]}
        self.assertEqual(statuses, self.VALID_CONDITIONAL)
        absent = self.run_dod(self.build_repo(canon=None, name="absent"), "--json")
        self.assertEqual(absent.returncode, 0, msg=self.stdout_text(absent))
        absent_envelope = json.loads(absent.stdout.decode("ascii"))
        self.assertEqual(absent_envelope.get("dod"), {"always": [], "conditional": []})

    def test_clean_branch_exits_0_names_checks_and_layers_and_changes_nothing(self):
        repo = self.build_repo(canon=self.canon_text())
        status_before = git(repo, "status", "--porcelain").stdout
        hashes_before = self.tracked_hashes(repo)
        pycache_before = self.pycache_dirs()
        result = self.run_dod(repo)
        lines = self.stdout_lines(result)
        self.assertEqual(result.returncode, 0, msg=self.stdout_text(result))
        self.assertTrue(is_ascii(result.stdout), msg=self.stdout_text(result))
        for check in ("todo-scan", "hygiene", "commits", "dod"):
            self.assertTrue(
                any(line.startswith("CHECK %s: " % check) for line in lines),
                msg=self.stdout_text(result),
            )
        self.assertIn("DOD ALWAYS: lint-format-static-analysis", lines)
        self.assert_layer_line(result, "exploratory-testing", "MANUAL_CHECK")
        self.assertEqual(git(repo, "status", "--porcelain").stdout, status_before)
        self.assertEqual(self.tracked_hashes(repo), hashes_before)
        self.assertEqual(self.pycache_dirs(), pycache_before)

    # A non-ASCII directory name, built from bytes so this file holds no non-ASCII literal.
    NON_ASCII_DIR = b"caf\xc3\xa9"

    def build_non_ascii_trigger_repo(self, changed_dir):
        """main carries the canon and the default taxonomy, so the canon is outside the diff
        and its non-ASCII trigger text is not hygiene-scanned. The feature branch adds one
        file under changed_dir, given as raw bytes, and the canon has a CONDITIONAL path
        trigger for the non-ASCII directory."""
        repo = self.make_repo("non-ascii-trigger")
        self.commit_file(repo, "base.txt", "base\n", "feat: base file")
        rulings = self.RULINGS + [
            "- docs-x: CONDITIONAL | trigger: diff modifies any file under {DIR}/",
        ]
        canon = self.canon_text(rulings=rulings).replace(b"{DIR}", self.NON_ASCII_DIR)
        self.write_canon(repo, canon)
        taxonomy = os.path.join(repo, self.TAXONOMY_REL)
        os.makedirs(os.path.dirname(taxonomy), exist_ok=True)
        with open(taxonomy, "wb") as handle:
            handle.write(self.taxonomy_text("Stamp: v1"))
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "feat: add canon fixtures")
        git(repo, "checkout", "-q", "-b", "feature")
        folder = os.path.join(os.fsencode(repo), changed_dir)
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, b"file.txt"), "wb") as handle:
            handle.write(b"changed\n")
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", "feat: add changed file")
        return repo

    def assert_non_ascii_run_clean(self, result):
        """Exit 0, no traceback on stderr, and plain ASCII on both streams."""
        self.assertEqual(result.returncode, 0, msg=result.stderr.decode("ascii", "replace"))
        self.assertNotIn(b"Traceback", result.stderr)
        self.assertTrue(is_ascii(result.stderr), msg="stderr must be plain ASCII")
        self.assertTrue(is_ascii(result.stdout), msg="stdout must be plain ASCII")

    def test_non_ascii_path_trigger_fires_and_names_print_escaped(self):
        repo = self.build_non_ascii_trigger_repo(self.NON_ASCII_DIR)
        result = self.run_dod(repo)
        self.assert_non_ascii_run_clean(result)
        self.assert_layer_line(result, "docs-x", "FIRED")
        escaped = ascii(os.fsdecode(self.NON_ASCII_DIR + b"/file.txt"))[1:-1]
        self.assertIn("  " + escaped, self.stdout_lines(result))

    def test_non_ascii_path_trigger_is_not_fired_when_no_file_lies_under_it(self):
        repo = self.build_non_ascii_trigger_repo(b"other")
        result = self.run_dod(repo)
        self.assert_non_ascii_run_clean(result)
        self.assert_layer_line(result, "docs-x", "NOT_FIRED")

    def test_non_ascii_path_trigger_survives_strict_and_json(self):
        repo = self.build_non_ascii_trigger_repo(self.NON_ASCII_DIR)
        for flags in (["--strict"], ["--json"], ["--json", "--strict"]):
            result = self.run_dod(repo, *flags)
            self.assert_non_ascii_run_clean(result)
            if "--json" in flags:
                envelope = json.loads(result.stdout.decode("ascii"))
                statuses = {
                    entry["key"]: entry["status"] for entry in envelope["dod"]["conditional"]
                }
                self.assertEqual(statuses["docs-x"], "FIRED", msg=" ".join(flags))
            else:
                self.assert_layer_line(result, "docs-x", "FIRED")


class CoauthorCheckTests(PrePrCheckTestBase):
    """Co-author trailer checks across non-merge commit messages and PR body files."""

    NON_ASCII_LETTER = chr(233)
    EXPECTED_CHECK_ORDER = [
        "changed-files",
        "todo-scan",
        "hygiene",
        "pr-body",
        "plan",
        "commits",
        "dod",
        "coauthor",
        "execution",
    ]

    def add_commit_message(self, repo, filename, message):
        """Commit one file with a full UTF-8 commit message; return the full commit hash."""
        with open(os.path.join(repo, filename), "w", encoding="ascii") as handle:
            handle.write(filename + "\n")
        git(repo, "add", "--", filename)
        message_path = os.path.join(self.tmp, "commit-message.txt")
        with open(message_path, "wb") as handle:
            handle.write(message.encode("utf-8"))
        git(repo, "commit", "-q", "-F", message_path)
        return git(repo, "rev-parse", "HEAD").stdout.decode("ascii").strip()

    def write_body(self, text):
        path = os.path.join(self.tmp, "pr-body.md")
        with open(path, "wb") as handle:
            handle.write(text.encode("utf-8"))
        return path

    def find_check(self, envelope, name):
        for check in envelope.get("checks", []):
            if check.get("name") == name:
                return check
        return None

    def run_coauthor(self, repo, *extra):
        return self.run_cli(["--repo", repo, "--base", "main", *extra])

    def test_CoauthorCheck_CleanBranchAndBody_PrintsOkAndExitsZero(self):
        # Arrange
        repo = self.make_branch_repo()
        body_path = self.write_body("Summary of the change.\nTests: unit suite green.\n")
        expected_exit = 0
        expected_status_line = "CHECK coauthor: ok"
        # Act
        result = self.run_coauthor(repo, "--pr-body", body_path)
        # Assert
        self.assertEqual(result.returncode, expected_exit, msg=self.stdout_text(result))
        self.assertIn(expected_status_line, self.stdout_lines(result))

    def test_CoauthorCheck_JsonEnvelope_AppendsExecutionAsNinthAndLastCheck(self):
        # Arrange
        repo = self.make_branch_repo()
        body_path = self.write_body("Summary of the change.\n")
        expected_exit = 0
        expected_names = list(self.EXPECTED_CHECK_ORDER)
        expected_check = {"name": "coauthor", "status": "pass", "findings": []}
        # Act
        result = self.run_coauthor(repo, "--pr-body", body_path, "--json")
        # Assert
        self.assertEqual(result.returncode, expected_exit, msg=self.stdout_text(result))
        envelope = json.loads(result.stdout.decode("ascii"))
        self.assertEqual([check["name"] for check in envelope["checks"]], expected_names)
        self.assertEqual(self.find_check(envelope, "coauthor"), expected_check)

    def test_CoauthorCheck_CommitBodyTrailer_FailsTextWithShortHash(self):
        # Arrange
        repo = self.make_branch_repo()
        trailer = "Co-Authored-By: Jane Doe <jane@example.com>"
        full_hash = self.add_commit_message(
            repo, "coauthor.txt", "feat: add change\n\n%s\n" % trailer
        )
        expected_exit = 1
        expected_status_line = "CHECK coauthor: FAIL"
        expected_short = full_hash[:7]
        # Act
        result = self.run_coauthor(repo)
        # Assert
        self.assertEqual(result.returncode, expected_exit, msg=self.stdout_text(result))
        self.assertIn(expected_status_line, self.stdout_lines(result))
        self.assertIn(expected_short, self.stdout_text(result))

    def test_CoauthorCheck_CommitBodyTrailer_FailsJsonWithCommitFinding(self):
        # Arrange
        repo = self.make_branch_repo()
        trailer = "Co-Authored-By: Jane Doe <jane@example.com>"
        full_hash = self.add_commit_message(
            repo, "coauthor.txt", "feat: add change\n\n%s\n" % trailer
        )
        expected_exit = 1
        expected_finding = {"class": "coauthor", "commit": full_hash[:7], "text": trailer}
        # Act
        result = self.run_coauthor(repo, "--json")
        # Assert
        self.assertEqual(result.returncode, expected_exit, msg=self.stdout_text(result))
        envelope = json.loads(result.stdout.decode("ascii"))
        coauthor_check = self.find_check(envelope, "coauthor")
        self.assertIsNotNone(coauthor_check)
        self.assertEqual(coauthor_check.get("status"), "fail")
        self.assertEqual(coauthor_check.get("findings"), [expected_finding])

    def test_CoauthorCheck_LeadingSpacesAndLowercaseInCommit_Fails(self):
        # Arrange
        repo = self.make_branch_repo()
        trailer = "  co-authored-by: Bot <b@example.com>"
        full_hash = self.add_commit_message(
            repo, "spaced.txt", "feat: add spaced trailer\n\n%s\n" % trailer
        )
        expected_exit = 1
        expected_short = full_hash[:7]
        expected_text = "co-authored-by: Bot <b@example.com>"
        # Act
        result = self.run_coauthor(repo, "--json")
        # Assert
        self.assertEqual(result.returncode, expected_exit, msg=self.stdout_text(result))
        envelope = json.loads(result.stdout.decode("ascii"))
        coauthor_check = self.find_check(envelope, "coauthor")
        self.assertIsNotNone(coauthor_check)
        self.assertEqual(coauthor_check.get("status"), "fail")
        findings = coauthor_check.get("findings", [])
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].get("commit"), expected_short)
        self.assertIn(expected_text, findings[0].get("text", ""))

    def test_CoauthorCheck_PrefixedAndTabIndentedLines_Pass(self):
        # Arrange
        repo = self.make_branch_repo()
        non_matching = (
            "Note: Co-Authored-By: Jane <j@e.com>\n"
            "\tCo-Authored-By: Jane <j@e.com>\n"
        )
        self.add_commit_message(repo, "ignored.txt", "feat: non matching lines\n\n" + non_matching)
        body_path = self.write_body("Summary.\n" + non_matching)
        expected_exit = 0
        expected_check = {"name": "coauthor", "status": "pass", "findings": []}
        # Act
        result = self.run_coauthor(repo, "--pr-body", body_path, "--json")
        # Assert
        self.assertEqual(result.returncode, expected_exit, msg=self.stdout_text(result))
        envelope = json.loads(result.stdout.decode("ascii"))
        self.assertEqual(self.find_check(envelope, "coauthor"), expected_check)

    def test_CoauthorCheck_MultipleMatchingCommits_ReportsOneFindingPerCommit(self):
        # Arrange
        repo = self.make_branch_repo()
        first_hash = self.add_commit_message(
            repo,
            "first.txt",
            "feat: first change\n\n"
            "Co-Authored-By: First <one@example.com>\n"
            "Co-Authored-By: Second <two@example.com>\n",
        )
        second_hash = self.add_commit_message(
            repo,
            "second.txt",
            "feat: second change\n\nCo-Authored-By: Third <three@example.com>\n",
        )
        expected_exit = 1
        expected_commits = {first_hash[:7], second_hash[:7]}
        # Act
        result = self.run_coauthor(repo, "--json")
        # Assert
        self.assertEqual(result.returncode, expected_exit, msg=self.stdout_text(result))
        envelope = json.loads(result.stdout.decode("ascii"))
        coauthor_check = self.find_check(envelope, "coauthor")
        self.assertIsNotNone(coauthor_check)
        self.assertEqual(coauthor_check.get("status"), "fail")
        findings = coauthor_check.get("findings", [])
        self.assertEqual(len(findings), 2)
        self.assertTrue(all(hit.get("class") == "coauthor" for hit in findings))
        self.assertEqual({hit.get("commit") for hit in findings}, expected_commits)

    def test_CoauthorCheck_MergeCommitTrailer_IsIgnoredAndPasses(self):
        # Arrange
        repo = self.make_branch_repo()
        git(repo, "checkout", "-q", "main")
        self.add_commit_message(repo, "side.txt", "fix: add side file\n")
        git(repo, "checkout", "-q", "feature")
        git(
            repo,
            "merge",
            "-q",
            "--no-ff",
            "-m",
            "Merge side work\n\nCo-Authored-By: Bot <bot@example.com>\n",
            "main",
        )
        merge_hash = git(repo, "rev-parse", "HEAD").stdout.decode("ascii").strip()
        expected_exit = 0
        expected_status_line = "CHECK coauthor: ok"
        expected_ignored_short = merge_hash[:7]
        # Act
        result = self.run_coauthor(repo)
        # Assert
        self.assertEqual(result.returncode, expected_exit, msg=self.stdout_text(result))
        self.assertIn(expected_status_line, self.stdout_lines(result))
        self.assertNotIn(expected_ignored_short, self.stdout_text(result))

    def test_CoauthorCheck_PrBodyLineFiveTrailer_FailsTextWhilePrBodyPasses(self):
        # Arrange
        repo = self.make_branch_repo()
        trailer = "co-authored-by: A <a@b.c>"
        body_path = self.write_body(
            "Line one.\nLine two.\nLine three.\nLine four.\n%s\n" % trailer
        )
        expected_exit = 1
        expected_status_line = "CHECK coauthor: FAIL"
        expected_finding_prefix = "%s:5: coauthor:" % body_path
        expected_pr_body_line = "CHECK pr-body: ok"
        # Act
        result = self.run_coauthor(repo, "--pr-body", body_path)
        # Assert
        self.assertEqual(result.returncode, expected_exit, msg=self.stdout_text(result))
        lines = self.stdout_lines(result)
        self.assertIn(expected_status_line, lines)
        self.assertIn(expected_finding_prefix, self.stdout_text(result))
        self.assertIn(expected_pr_body_line, lines)

    def test_CoauthorCheck_PrBodyLineFiveTrailer_FailsJsonWhilePrBodyPasses(self):
        # Arrange
        repo = self.make_branch_repo()
        trailer = "co-authored-by: A <a@b.c>"
        body_path = self.write_body(
            "Line one.\nLine two.\nLine three.\nLine four.\n%s\n" % trailer
        )
        expected_exit = 1
        expected_finding = {"class": "coauthor", "file": body_path, "line": 5, "text": trailer}
        # Act
        result = self.run_coauthor(repo, "--pr-body", body_path, "--json")
        # Assert
        self.assertEqual(result.returncode, expected_exit, msg=self.stdout_text(result))
        envelope = json.loads(result.stdout.decode("ascii"))
        coauthor_check = self.find_check(envelope, "coauthor")
        self.assertIsNotNone(coauthor_check)
        self.assertEqual(coauthor_check.get("status"), "fail")
        self.assertEqual(coauthor_check.get("findings"), [expected_finding])
        pr_body_check = self.find_check(envelope, "pr-body")
        self.assertIsNotNone(pr_body_check)
        self.assertEqual(pr_body_check.get("status"), "pass")
        self.assertEqual(pr_body_check.get("findings"), [])

    def test_CoauthorCheck_NoPrBodyAndCleanCommits_Passes(self):
        # Arrange
        repo = self.make_branch_repo()
        expected_exit = 0
        expected_status_line = "CHECK coauthor: ok"
        # Act
        result = self.run_coauthor(repo)
        # Assert
        self.assertEqual(result.returncode, expected_exit, msg=self.stdout_text(result))
        self.assertIn(expected_status_line, self.stdout_lines(result))

    def test_CoauthorCheck_NoPrBodyAndMatchingCommit_Fails(self):
        # Arrange
        repo = self.make_branch_repo()
        self.add_commit_message(
            repo, "coauthor.txt", "feat: add change\n\nCo-Authored-By: Jane Doe <jane@example.com>\n"
        )
        expected_exit = 1
        expected_status_line = "CHECK coauthor: FAIL"
        # Act
        result = self.run_coauthor(repo)
        # Assert
        self.assertEqual(result.returncode, expected_exit, msg=self.stdout_text(result))
        self.assertIn(expected_status_line, self.stdout_lines(result))

    def test_CoauthorCheck_CommitAndPrBodyHitsTogether_ReportsBothFindings(self):
        # Arrange
        repo = self.make_branch_repo()
        commit_trailer = "Co-Authored-By: Jane Doe <jane@example.com>"
        full_hash = self.add_commit_message(
            repo, "coauthor.txt", "feat: add change\n\n%s\n" % commit_trailer
        )
        body_trailer = "co-authored-by: A <a@b.c>"
        body_path = self.write_body("Summary.\n%s\n" % body_trailer)
        expected_exit = 1
        expected_commit_finding = {
            "class": "coauthor",
            "commit": full_hash[:7],
            "text": commit_trailer,
        }
        expected_body_finding = {
            "class": "coauthor",
            "file": body_path,
            "line": 2,
            "text": body_trailer,
        }
        # Act
        result = self.run_coauthor(repo, "--pr-body", body_path, "--json")
        # Assert
        self.assertEqual(result.returncode, expected_exit, msg=self.stdout_text(result))
        envelope = json.loads(result.stdout.decode("ascii"))
        coauthor_check = self.find_check(envelope, "coauthor")
        self.assertIsNotNone(coauthor_check)
        self.assertEqual(coauthor_check.get("status"), "fail")
        findings = coauthor_check.get("findings", [])
        self.assertEqual(len(findings), 2)
        self.assertIn(expected_commit_finding, findings)
        self.assertIn(expected_body_finding, findings)

    def test_CoauthorCheck_NonAsciiCommitTrailerInTextRun_PrintsPlainAscii(self):
        # Arrange
        repo = self.make_branch_repo()
        trailer = "Co-Authored-By: Ren%s <rene@example.com>" % self.NON_ASCII_LETTER
        self.add_commit_message(repo, "accent.txt", "feat: add change\n\n%s\n" % trailer)
        expected_exit = 1
        expected_status_line = "CHECK coauthor: FAIL"
        # Act
        result = self.run_coauthor(repo)
        # Assert
        self.assertEqual(result.returncode, expected_exit, msg=self.stdout_text(result))
        self.assertIn(expected_status_line, self.stdout_lines(result))
        self.assertTrue(is_ascii(result.stdout), msg="stdout must stay plain ASCII")

    def test_CoauthorCheck_NonAsciiCommitTrailerInJsonRun_PrintsPlainAscii(self):
        # Arrange
        repo = self.make_branch_repo()
        trailer = "Co-Authored-By: Ren%s <rene@example.com>" % self.NON_ASCII_LETTER
        self.add_commit_message(repo, "accent.txt", "feat: add change\n\n%s\n" % trailer)
        expected_exit = 1
        # Act
        result = self.run_coauthor(repo, "--json")
        # Assert
        self.assertEqual(result.returncode, expected_exit, msg=self.stdout_text(result))
        self.assertTrue(is_ascii(result.stdout), msg="JSON stdout must stay plain ASCII")
        envelope = json.loads(result.stdout.decode("ascii"))
        coauthor_check = self.find_check(envelope, "coauthor")
        self.assertIsNotNone(coauthor_check)
        self.assertEqual(coauthor_check.get("status"), "fail")


class ExecutionCheckTest(PrePrCheckTestBase):
    """The execution rule checks of tools/execution_checks, run on the PR body as the
    ninth check named execution. Each rule has its own case."""

    BODY_NAME = "pr-body.md"
    CLEAN_BODY = b"Summary of the change.\nTests: unit suite green.\n"
    BYTE_ORDER_MARK = b"\xef\xbb\xbf"

    def run_body(self, data, *extra):
        repo = self.make_branch_repo()
        path = os.path.join(self.tmp, self.BODY_NAME)
        with open(path, "wb") as handle:
            handle.write(data)
        result = self.run_cli(["--repo", repo, "--base", "main", "--pr-body", path, *extra])
        return path, result

    def execution_check(self, result):
        self.assertNotIn(b"Traceback", result.stderr, msg=result.stderr.decode("ascii", "replace"))
        envelope = json.loads(result.stdout.decode("ascii"))
        for check in envelope.get("checks", []):
            if check.get("name") == "execution":
                return check
        self.fail("the JSON envelope has no execution check")

    def assert_text_finding(self, data, line, rule):
        path, result = self.run_body(data)
        self.assertEqual(result.returncode, 1, msg=self.stdout_text(result))
        self.assertIn("CHECK execution: FAIL", self.stdout_lines(result))
        self.assertTrue(
            self.has_line(result, "%s:%d: %s: " % (path, line, rule)),
            msg=self.stdout_text(result),
        )

    def test_ExecutionCheck_CommitmentLineWithoutReason_FailsAtItsLine(self):
        # Arrange
        body = b"Summary of the change.\nCOMMITMENT NOT MET: I committed to the rollout.\n"
        # Act and Assert
        self.assert_text_finding(body, 2, "commitment-line")

    def test_ExecutionCheck_NumberedListSkipsFour_FailsAtItsLine(self):
        # Arrange
        body = b"Steps:\n1. Build the tool.\n2. Run the suite.\n4. Ship it.\n"
        # Act and Assert
        self.assert_text_finding(body, 4, "list-numbering")

    def test_ExecutionCheck_MalformedModeLine_FailsAtItsLine(self):
        # Arrange
        body = b"Summary of the change.\nMODE: Coding\n"
        # Act and Assert
        self.assert_text_finding(body, 2, "mode-line")

    def test_ExecutionCheck_ForbiddenPhrase_FailsAtItsLine(self):
        # Arrange
        body = b"Summary of the change.\nTechnically the change is safe.\n"
        # Act and Assert
        self.assert_text_finding(body, 2, "forbidden-phrase")

    def test_ExecutionCheck_CrlfSplitForbiddenPhrase_FailsAtItsLine(self):
        # Arrange
        body = b"Summary of the change.\r\nTo\r\nbe fair, the change is safe.\r\n"
        # Act and Assert
        self.assert_text_finding(body, 2, "forbidden-phrase")

    def test_ExecutionCheck_CleanBody_PrintsOkAndExitsZero(self):
        # Arrange
        expected_exit = 0
        # Act
        _, result = self.run_body(self.CLEAN_BODY)
        # Assert
        self.assertEqual(result.returncode, expected_exit, msg=self.stdout_text(result))
        self.assertIn("CHECK execution: ok", self.stdout_lines(result))

    def test_ExecutionCheck_WithoutPrBody_IsSkippedInJson(self):
        # Arrange
        repo = self.make_branch_repo()
        expected_exit = 0
        # Act
        result = self.run_cli(["--repo", repo, "--base", "main", "--json"])
        # Assert
        self.assertEqual(result.returncode, expected_exit, msg=self.stdout_text(result))
        check = self.execution_check(result)
        self.assertEqual(check.get("status"), "skipped")
        self.assertEqual(check.get("findings"), [])

    def test_ExecutionCheck_WithoutPrBodyText_PrintsSkippedLine(self):
        # Arrange
        repo = self.make_branch_repo()
        expected_exit = 0
        # Act
        result = self.run_cli(["--repo", repo, "--base", "main"])
        # Assert
        self.assertEqual(result.returncode, expected_exit, msg=self.stdout_text(result))
        self.assertIn(
            "CHECK execution: skipped (--pr-body not provided)", self.stdout_lines(result)
        )

    def test_ExecutionCheck_FailingBodyJson_ReportsFindingKeysAndExitsOne(self):
        # Arrange
        body = b"Steps:\n1. Build the tool.\n2. Run the suite.\n4. Ship it.\n"
        expected_exit = 1
        # Act
        path, result = self.run_body(body, "--json")
        # Assert
        expected_finding = {
            "file": path,
            "line": 4,
            "class": "list-numbering",
            "text": "item number 4 should be 3",
        }
        self.assertEqual(result.returncode, expected_exit, msg=self.stdout_text(result))
        check = self.execution_check(result)
        self.assertEqual(check.get("status"), "fail")
        self.assertEqual(check.get("findings"), [expected_finding])

    def test_ExecutionCheck_CleanBodyJson_PassesWithNoFindings(self):
        # Arrange
        expected_exit = 0
        # Act
        _, result = self.run_body(self.CLEAN_BODY, "--json")
        # Assert
        self.assertEqual(result.returncode, expected_exit, msg=self.stdout_text(result))
        check = self.execution_check(result)
        self.assertEqual(check.get("status"), "pass")
        self.assertEqual(check.get("findings"), [])

    def test_ExecutionCheck_BomAndCrlfBody_KeepsFindingLineNumbers(self):
        # Arrange
        body = self.BYTE_ORDER_MARK + (
            b"MODE: Coding\r\nSteps:\r\n1. Build the tool.\r\n2. Run the suite.\r\n"
            b"4. Ship it.\r\n"
        )
        # Act
        _, result = self.run_body(body, "--json")
        # Assert
        check = self.execution_check(result)
        found = [
            (finding.get("line"), finding.get("class")) for finding in check.get("findings", [])
        ]
        self.assertEqual(found, [(1, "mode-line"), (5, "list-numbering")])

    def test_ExecutionCheck_NonUtf8Body_NoTracebackAndCheckPasses(self):
        # Arrange
        body = b"Summary \xff of the change.\nTests: unit suite green.\n"
        expected_exit = 1
        # Act
        _, result = self.run_body(body, "--json")
        # Assert
        self.assertEqual(result.returncode, expected_exit, msg=self.stdout_text(result))
        check = self.execution_check(result)
        self.assertEqual(check.get("status"), "pass")
        self.assertEqual(check.get("findings"), [])

    def test_ExecutionCheck_EmptyBody_NoTracebackAndCheckPasses(self):
        # Arrange
        expected_exit = 0
        # Act
        _, result = self.run_body(b"", "--json")
        # Assert
        self.assertEqual(result.returncode, expected_exit, msg=self.stdout_text(result))
        check = self.execution_check(result)
        self.assertEqual(check.get("status"), "pass")
        self.assertEqual(check.get("findings"), [])

    def test_ExecutionCheck_ForbiddenPhraseInFenceOrQuotes_Passes(self):
        # Arrange
        body = (
            b"Summary of the change.\n```\nTechnically, this line is code.\n```\n"
            b"> Technically, this line is quoted.\n"
            b"The reviewer wrote \"Technically\" once.\n"
        )
        expected_exit = 0
        # Act
        _, result = self.run_body(body, "--json")
        # Assert
        self.assertEqual(result.returncode, expected_exit, msg=self.stdout_text(result))
        check = self.execution_check(result)
        self.assertEqual(check.get("status"), "pass")
        self.assertEqual(check.get("findings"), [])


class SubprocessConsolidationTest(PrePrCheckTestBase):
    """Verify git subprocess spawn budget and behavior parity after consolidation."""

    CANON_TEXT = (
        "- lint-format-static-analysis: ALWAYS\n"
        "- performance-spend-budgets: CONDITIONAL | trigger: diff modifies any file under src/\n"
        "Stamp: v1\n"
    )
    TAXONOMY_TEXT = "# Taxonomy\n\nStamp: v1\n"

    @staticmethod
    def load_module():
        spec = importlib.util.spec_from_file_location("pre_pr_check_under_test", CLI)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def make_consolidated_repo(self, name="consolidated", with_origin=True, with_dod=True):
        repo = self.make_repo(name)
        self.commit_file(repo, "base.txt", "base\n", "feat: base file")
        if with_origin:
            base_sha = git(repo, "rev-parse", "HEAD").stdout.strip().decode("ascii")
            git(repo, "update-ref", "refs/remotes/origin/main", base_sha)
        git(repo, "checkout", "-q", "-b", "feature")
        files = [
            ("src/a.txt", b"hello\n"),
            ("src/crlf.txt", b"line1\r\nline2"),
            ("src/bin.dat", b"\x00\x01\x02\x03"),
        ]
        if with_dod:
            files.append((DodCanonParseTest.CANON_REL, self.CANON_TEXT.encode("ascii")))
            files.append((DodCanonParseTest.TAXONOMY_REL, self.TAXONOMY_TEXT.encode("ascii")))
        self.add_files(repo, files, "feat: add sample files")
        return repo

    def run_in_process_counted(self, module, argv):
        real_run = subprocess.run
        git_cmds = []

        def counting_run(cmd, *args, **kwargs):
            if isinstance(cmd, (list, tuple)) and cmd and cmd[0] == "git":
                git_cmds.append(list(cmd))
            return real_run(cmd, *args, **kwargs)

        out_buf = io.StringIO()
        err_buf = io.StringIO()
        with mock.patch.dict(os.environ, hermetic_env(), clear=True):
            with mock.patch.object(module.subprocess, "run", side_effect=counting_run):
                with redirect_stdout(out_buf), redirect_stderr(err_buf):
                    code = module.main(argv)
        return code, out_buf.getvalue(), err_buf.getvalue(), git_cmds

    def test_clean_checkout_spawns_at_most_8_git_subprocesses(self):
        module = self.load_module()
        for idx, (with_origin, extra_args, max_spawns) in enumerate((
            (True, [], 8),
            (False, [], 8),
            (True, ["--base", "main"], 7),
        )):
            repo = self.make_consolidated_repo(
                name="consolidated-%d" % idx, with_origin=with_origin, with_dod=True
            )
            if not with_origin:
                self.add_files(repo, [("extra.txt", b"ok\n")], "feat: extra file")
            code, out, err, git_cmds = self.run_in_process_counted(
                module, ["--repo", repo, *extra_args]
            )
            self.assertEqual(code, 0, msg=err or out)
            self.assertEqual(err, "")
            self.assertLessEqual(
                len(git_cmds), max_spawns,
                msg="expected <= %d git spawns, got %d: %r" % (max_spawns, len(git_cmds), git_cmds),
            )
            self.assertEqual(
                sum(1 for cmd in git_cmds if "log" in cmd), 1, msg=repr(git_cmds)
            )
            self.assertIn("CHANGED: 5 files" if with_origin else "CHANGED: 6 files", out)
            self.assertIn("DOD ALWAYS: lint-format-static-analysis", out)
            self.assertIn("DOD CONDITIONAL performance-spend-budgets: FIRED", out)
            self.assertIn("CHECK dod: ok", out)

    def test_empty_subject_and_coauthor_share_single_git_log(self):
        module = self.load_module()
        repo = self.make_consolidated_repo(with_origin=True, with_dod=True)
        with open(os.path.join(repo, "empty_msg.txt"), "w", encoding="ascii") as handle:
            handle.write("x\n")
        git(repo, "add", "--", "empty_msg.txt")
        git(repo, "commit", "-q", "--allow-empty-message", "-m", "")
        self.add_files(
            repo,
            [("co.txt", b"ok\n")],
            "feat: coauthored\n\nCo-Authored-By: Jane Doe <jane@example.invalid>\n",
        )
        code, out, err, git_cmds = self.run_in_process_counted(
            module, ["--repo", repo, "--json"]
        )
        self.assertEqual(code, 1, msg=err or out)
        self.assertEqual(err, "")
        self.assertLessEqual(len(git_cmds), 8)
        self.assertEqual(sum(1 for cmd in git_cmds if "log" in cmd), 1, msg=repr(git_cmds))
        envelope = json.loads(out)
        checks = {c["name"]: c for c in envelope["checks"]}
        self.assertEqual(checks["commits"]["status"], "fail")
        self.assertEqual(checks["commits"]["commits"], 3)
        self.assertEqual(checks["commits"]["findings"][0]["rule"], "missing type")
        self.assertEqual(checks["commits"]["findings"][0]["subject"], "")
        self.assertEqual(checks["coauthor"]["status"], "fail")
        self.assertEqual(len(checks["coauthor"]["findings"]), 1)

    def test_clean_checkout_text_and_json_parity(self):
        clean_repo = self.make_consolidated_repo(with_origin=True, with_dod=True)
        txt = self.run_cli(["--repo", clean_repo])
        jsn = self.run_cli(["--repo", clean_repo, "--json"])
        self.assertEqual(txt.returncode, 0, msg=txt.stderr.decode("ascii", "replace"))
        self.assertEqual(jsn.returncode, 0, msg=jsn.stderr.decode("ascii", "replace"))
        self.assertIn(b"CHECK todo-scan: ok", txt.stdout)
        self.assertNotIn(DodCanonParseTest.UNCOMMITTED_LINE.encode("ascii"), txt.stdout)
        env = json.loads(jsn.stdout.decode("ascii"))
        self.assertEqual(env["exit"], 0)
        self.assertEqual(env["notes"], [])

    def test_dirty_checkout_adds_scan_note_without_canon_warning(self):
        dirty_repo = self.make_consolidated_repo(name="dirty-parity", with_origin=True, with_dod=True)
        with open(os.path.join(dirty_repo, "src/a.txt"), "w", encoding="ascii") as handle:
            handle.write("uncommitted edit\n")
        dirty_txt = self.run_cli(["--repo", dirty_repo])
        dirty_jsn = self.run_cli(["--repo", dirty_repo, "--json"])
        self.assertEqual(dirty_txt.returncode, 0, msg=dirty_txt.stderr.decode("ascii", "replace"))
        self.assertEqual(dirty_jsn.returncode, 0, msg=dirty_jsn.stderr.decode("ascii", "replace"))
        head_short = git(dirty_repo, "rev-parse", "--short", "HEAD").stdout.decode("ascii").strip()
        expected_note = NOTE_PREFIX + head_short + NOTE_SUFFIX
        self.assertIn(expected_note.encode("ascii"), dirty_txt.stdout)
        self.assertNotIn(DodCanonParseTest.UNCOMMITTED_LINE.encode("ascii"), dirty_txt.stdout)
        dirty_env = json.loads(dirty_jsn.stdout.decode("ascii"))
        self.assertEqual(dirty_env["notes"], [expected_note])

    def test_missing_canon_prints_absent_and_empty_dod_json(self):
        no_dod_repo = self.make_consolidated_repo(name="no-dod", with_origin=True, with_dod=False)
        no_dod_txt = self.run_cli(["--repo", no_dod_repo])
        no_dod_jsn = self.run_cli(["--repo", no_dod_repo, "--json"])
        self.assertEqual(no_dod_txt.returncode, 0, msg=no_dod_txt.stderr.decode("ascii", "replace"))
        self.assertEqual(no_dod_jsn.returncode, 0, msg=no_dod_jsn.stderr.decode("ascii", "replace"))
        self.assertIn(DodCanonParseTest.ABSENT_LINE.encode("ascii"), no_dod_txt.stdout)
        no_dod_env = json.loads(no_dod_jsn.stdout.decode("ascii"))
        self.assertEqual(no_dod_env["dod"], {"always": [], "conditional": []})

    def test_missing_taxonomy_skips_newer_check_in_text_and_json(self):
        no_tax_repo = self.make_repo("no-tax")
        self.commit_file(no_tax_repo, "base.txt", "base\n", "feat: base file")
        git(no_tax_repo, "checkout", "-q", "-b", "feature")
        self.add_files(
            no_tax_repo,
            [(DodCanonParseTest.CANON_REL, self.CANON_TEXT.encode("ascii"))],
            "feat: add canon only",
        )
        no_tax_txt = self.run_cli(["--repo", no_tax_repo, "--base", "main"])
        no_tax_jsn = self.run_cli(["--repo", no_tax_repo, "--base", "main", "--json"])
        self.assertEqual(no_tax_txt.returncode, 0, msg=no_tax_txt.stderr.decode("ascii", "replace"))
        self.assertEqual(no_tax_jsn.returncode, 0, msg=no_tax_jsn.stderr.decode("ascii", "replace"))
        expected_note = "DOD: taxonomy stamp unavailable, newer check skipped"
        self.assertIn(expected_note.encode("ascii"), no_tax_txt.stdout)
        self.assertIn(expected_note, json.loads(no_tax_jsn.stdout.decode("ascii"))["notes"])

    def test_binary_nul_blob_skipped_by_scans_in_text_and_json(self):
        bin_repo = self.make_branch_repo("bin-nul")
        marker = OPEN_MARKERS[0]
        self.add_files(bin_repo, [("blob.bin", b"\x00" + marker.encode("ascii"))], "feat: bin")
        bin_txt = self.run_cli(["--repo", bin_repo, "--base", "main"])
        bin_jsn = self.run_cli(["--repo", bin_repo, "--base", "main", "--json"])
        self.assertEqual(bin_txt.returncode, 0, msg=bin_txt.stderr.decode("ascii", "replace"))
        self.assertEqual(bin_jsn.returncode, 0, msg=bin_jsn.stderr.decode("ascii", "replace"))
        self.assertIn(b"  blob.bin", bin_txt.stdout)
        self.assertIn(b"CHECK todo-scan: ok", bin_txt.stdout)
        bin_env = json.loads(bin_jsn.stdout.decode("ascii"))
        self.assertEqual(bin_env["exit"], 0)
        checks = {c["name"]: c for c in bin_env["checks"]}
        self.assertEqual(checks["changed-files"]["changed"], ["added.txt", "blob.bin"])
        self.assertEqual(checks["todo-scan"], {"name": "todo-scan", "status": "pass", "findings": []})
        self.assertEqual(checks["hygiene"]["status"], "pass")
        self.assertEqual(checks["hygiene"]["findings"], [])

    def test_invalid_ref_exits_2(self):
        repo = self.make_branch_repo("invalid-ref")
        self.assert_exit2(["--repo", repo, "--base", "bogus-ref"], "bogus-ref")

    def test_disjoint_origin_main_exits_2_without_falling_back_to_main(self):
        disjoint = self.make_repo("disjoint-origin")
        self.commit_file(disjoint, "m.txt", "m\n", "feat: main")
        git(disjoint, "checkout", "-q", "--orphan", "other")
        git(disjoint, "rm", "-q", "-r", "-f", "--", ".")
        self.commit_file(disjoint, "o.txt", "o\n", "feat: other")
        main_sha = git(disjoint, "rev-parse", "main").stdout.strip().decode("ascii")
        git(disjoint, "update-ref", "refs/remotes/origin/main", main_sha)
        self.assert_exit2(
            ["--repo", disjoint],
            "no merge base between 'origin/main' and 'HEAD'",
        )

    def test_non_git_dir_spawns_single_rev_parse(self):
        module = self.load_module()
        plain = os.path.join(self.tmp, "plain-single-spawn")
        os.mkdir(plain)
        code, out, err, git_cmds = self.run_in_process_counted(module, ["--repo", plain])
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("not a git repository:", err)
        self.assertEqual(len(git_cmds), 1)
        self.assertIn("rev-parse", git_cmds[0])
        self.assertIn("--is-inside-work-tree", git_cmds[0])


if __name__ == "__main__":
    unittest.main()
