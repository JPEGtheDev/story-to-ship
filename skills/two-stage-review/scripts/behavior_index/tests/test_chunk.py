"""Tests for behavior_index chunk.py: split a git range into small reviewable chunks.

Every test builds its own temporary git repo, runs the seam, and reads
manifest.json from disk, so an unimplemented seam fails on an assertion.
"""

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CHUNK_PATH = Path(__file__).resolve().parent.parent / "chunk.py"
FIXTURE_MINIAPP = Path(__file__).resolve().parent / "fixtures" / "miniapp"


def _load_chunk():
    """Load chunk.py by file path, independent of the current directory."""
    spec = importlib.util.spec_from_file_location("chunk", CHUNK_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


chunk = _load_chunk()


def _git_env():
    env = dict(os.environ)
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_AUTHOR_DATE"] = "2026-01-01T00:00:00Z"
    env["GIT_COMMITTER_DATE"] = "2026-01-01T00:00:00Z"
    return env


def _git(repo, *args):
    cmd = [
        "git",
        "-c", "user.name=t",
        "-c", "user.email=t@t",
        "-c", "commit.gpgsign=false",
        "-C", str(repo),
        *args,
    ]
    return subprocess.run(cmd, env=_git_env(), capture_output=True, text=True, check=True)


def _init_repo(path):
    path.mkdir(parents=True, exist_ok=True)
    _git(path, "init", "-q")
    _git(path, "config", "core.fileMode", "true")
    return path


def _write(repo, rel, content):
    target = repo / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, bytes):
        target.write_bytes(content)
    else:
        target.write_text(content, encoding="utf-8")


def _commit(repo, message):
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", message)
    return _git(repo, "rev-parse", "HEAD").stdout.strip()


def _numbered_lines(count, tag):
    return [f"{tag} {i}\n" for i in range(1, count + 1)]


def _replace_lines(lines, first, count, tag):
    result = list(lines)
    for offset in range(count):
        result[first + offset] = f"{tag} {first + offset}\n"
    return result


def _read_manifest(testcase, out):
    path = out / "manifest.json"
    testcase.assertTrue(path.exists(), f"manifest.json not written to {out}")
    return json.loads(path.read_text(encoding="utf-8"))


def _read_file(testcase, path):
    testcase.assertTrue(path.exists(), f"expected file missing: {path}")
    return path.read_text(encoding="utf-8")


def _hunk_count(testcase, out, manifest):
    total = 0
    for entry in manifest["chunks"]:
        text = _read_file(testcase, out / f"{entry['id']}.diff")
        total += sum(1 for line in text.splitlines() if line.startswith("@@"))
    return total


def _run_cli(*args):
    return subprocess.run(
        [sys.executable, str(CHUNK_PATH), *args],
        env=_git_env(),
        capture_output=True,
        text=True,
    )


class ChunkRangeTests(unittest.TestCase):
    def _workspace(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        repo = _init_repo(root / "repo")
        out = root / "out"
        tests = root / "tests_out"
        out.mkdir()
        tests.mkdir()
        return repo, out, tests

    def test_450_added_lines_split_into_200_200_50_with_part_numbers(self):
        repo, out, tests = self._workspace()
        _write(repo, "README.md", "readme\n")
        start = _commit(repo, "base")
        body = "".join(_numbered_lines(450, "new"))
        _write(repo, "app/big.py", body)
        end = _commit(repo, "add big file")

        result = chunk.chunk_range(str(repo), start, end, str(out), str(tests))
        manifest = _read_manifest(self, out)

        self.assertEqual(result, manifest)
        self.assertEqual(manifest["start"], start)
        self.assertEqual(manifest["end"], end)
        chunks = manifest["chunks"]
        self.assertEqual([c["id"] for c in chunks], ["001", "002", "003"])
        self.assertEqual([c["changed_lines"] for c in chunks], [200, 200, 50])
        self.assertEqual(chunks[1]["part"], 2)
        self.assertEqual(chunks[1]["of"], 3)
        for cid in ["001", "002", "003"]:
            _read_file(self, out / f"{cid}.diff")
            self.assertEqual(_read_file(self, out / f"{cid}.src"), body)

    def test_exactly_200_added_lines_is_one_chunk(self):
        repo, out, tests = self._workspace()
        _write(repo, "README.md", "readme\n")
        start = _commit(repo, "base")
        _write(repo, "app/exact.py", "".join(_numbered_lines(200, "new")))
        end = _commit(repo, "add exact")

        chunk.chunk_range(str(repo), start, end, str(out), str(tests))
        manifest = _read_manifest(self, out)

        self.assertEqual(len(manifest["chunks"]), 1)
        self.assertEqual(manifest["chunks"][0]["changed_lines"], 200)

    def test_201_added_lines_split_into_200_and_1(self):
        repo, out, tests = self._workspace()
        _write(repo, "README.md", "readme\n")
        start = _commit(repo, "base")
        _write(repo, "app/over.py", "".join(_numbered_lines(201, "new")))
        end = _commit(repo, "add over")

        chunk.chunk_range(str(repo), start, end, str(out), str(tests))
        manifest = _read_manifest(self, out)

        self.assertEqual([c["changed_lines"] for c in manifest["chunks"]], [200, 1])

    def test_two_far_apart_hunks_of_150_lines_split_at_hunk_boundary(self):
        repo, out, tests = self._workspace()
        base = _numbered_lines(400, "base")
        _write(repo, "app/wide.py", "".join(base))
        start = _commit(repo, "base")
        head = _replace_lines(base, 0, 75, "edit A")
        head = _replace_lines(head, 300, 75, "edit B")
        _write(repo, "app/wide.py", "".join(head))
        end = _commit(repo, "two far edits")

        chunk.chunk_range(str(repo), start, end, str(out), str(tests))
        manifest = _read_manifest(self, out)

        chunks = manifest["chunks"]
        self.assertEqual([c["changed_lines"] for c in chunks], [150, 150])
        self.assertEqual((chunks[0]["part"], chunks[0]["of"]), (1, 2))
        self.assertEqual((chunks[1]["part"], chunks[1]["of"]), (2, 2))
        self.assertEqual(_hunk_count(self, out, manifest), 2)

    def test_two_small_far_apart_hunks_of_80_lines_pack_into_one_chunk(self):
        repo, out, tests = self._workspace()
        base = _numbered_lines(400, "base")
        _write(repo, "app/wide.py", "".join(base))
        start = _commit(repo, "base")
        head = _replace_lines(base, 0, 40, "edit A")
        head = _replace_lines(head, 300, 40, "edit B")
        _write(repo, "app/wide.py", "".join(head))
        end = _commit(repo, "two small far edits")

        chunk.chunk_range(str(repo), start, end, str(out), str(tests))
        manifest = _read_manifest(self, out)

        chunks = manifest["chunks"]
        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0]["changed_lines"], 160)
        self.assertEqual(_hunk_count(self, out, manifest), 2)

    def test_test_files_are_left_out_of_manifest_and_written_under_tests_dir(self):
        repo, out, tests = self._workspace()
        _write(repo, "README.md", "readme\n")
        start = _commit(repo, "base")
        _write(repo, "app/x.py", "x = 1\n")
        _write(repo, "tests/test_x.py", "def test_x():\n    pass\n")
        _write(repo, "tests/fixtures/data.json", "{}\n")
        _write(repo, "conftest.py", "import pytest\n")
        _write(repo, "app/foo_test.py", "def test_foo():\n    pass\n")
        _write(repo, "app/FooTest.java", "class FooTest {}\n")
        _write(repo, "app/latest.c", "int latest;\n")
        end = _commit(repo, "add mixed files")

        chunk.chunk_range(str(repo), start, end, str(out), str(tests))
        manifest = _read_manifest(self, out)

        self.assertEqual([c["file"] for c in manifest["chunks"]], ["app/latest.c", "app/x.py"])
        manifest_text = (out / "manifest.json").read_text(encoding="utf-8")
        excluded = [
            "tests/test_x.py",
            "tests/fixtures/data.json",
            "conftest.py",
            "app/foo_test.py",
            "app/FooTest.java",
        ]
        for rel in excluded:
            self.assertTrue((tests / rel).exists(), f"test file not written under tests_dir: {rel}")
            self.assertNotIn(rel, manifest_text)

    def test_empty_start_chunks_every_non_test_file_at_end(self):
        repo, out, tests = self._workspace()
        _write(repo, "app/a.py", "a = 1\n")
        _write(repo, "app/b.py", "b = 2\n")
        _write(repo, "tests/test_a.py", "def test_a():\n    pass\n")
        end = _commit(repo, "everything")

        chunk.chunk_range(str(repo), "empty", end, str(out), str(tests))
        manifest = _read_manifest(self, out)

        self.assertEqual([c["file"] for c in manifest["chunks"]], ["app/a.py", "app/b.py"])
        self.assertTrue((tests / "tests" / "test_a.py").exists())

    def test_miniapp_range_chunks_app_files_and_routes_tests_aside(self):
        repo, out, tests = self._workspace()
        shutil.copytree(FIXTURE_MINIAPP / "base", repo, dirs_exist_ok=True)
        start = _commit(repo, "base tree")
        for item in repo.iterdir():
            if item.name == ".git":
                continue
            if item.is_dir():
                shutil.rmtree(item)
            else:
                item.unlink()
        shutil.copytree(FIXTURE_MINIAPP / "head", repo, dirs_exist_ok=True)
        end = _commit(repo, "head tree")

        chunk.chunk_range(str(repo), start, end, str(out), str(tests))
        manifest = _read_manifest(self, out)

        chunks = manifest["chunks"]
        self.assertEqual([c["file"] for c in chunks], ["app/fakes.py", "app/pricing.py"])
        pricing = next(c for c in chunks if c["file"] == "app/pricing.py")
        expected_src = (FIXTURE_MINIAPP / "head" / "app" / "pricing.py").read_text(encoding="utf-8")
        self.assertEqual(_read_file(self, out / f"{pricing['id']}.src"), expected_src)
        diff_text = _read_file(self, out / pricing["path"])
        for needle in ["price *= 0.9", "store.write", "notifier.notify"]:
            self.assertIn(needle, diff_text)
        manifest_text = (out / "manifest.json").read_text(encoding="utf-8")
        for rel in ["tests/test_pricing_unit.py", "tests/test_pricing_features.py"]:
            self.assertTrue((tests / rel).exists(), f"test file not written under tests_dir: {rel}")
            self.assertNotIn(rel, manifest_text)

    def test_deleted_file_gets_deleted_flag_and_diff_without_src(self):
        repo, out, tests = self._workspace()
        _write(repo, "app/gone.py", "".join(_numbered_lines(5, "gone")))
        _write(repo, "app/keep.py", "keep = 1\n")
        start = _commit(repo, "base")
        (repo / "app" / "gone.py").unlink()
        end = _commit(repo, "delete gone")

        chunk.chunk_range(str(repo), start, end, str(out), str(tests))
        manifest = _read_manifest(self, out)

        entries = [c for c in manifest["chunks"] if "gone.py" in (c.get("file") or "")]
        self.assertEqual(len(entries), 1)
        entry = entries[0]
        self.assertIs(entry.get("deleted"), True)
        _read_file(self, out / f"{entry['id']}.diff")
        self.assertFalse((out / f"{entry['id']}.src").exists())

    def test_rename_only_is_one_chunk_with_zero_changed_lines(self):
        repo, out, tests = self._workspace()
        _write(repo, "app/old.py", "".join(_numbered_lines(5, "same")))
        start = _commit(repo, "base")
        _git(repo, "mv", "app/old.py", "app/new.py")
        end = _commit(repo, "rename only")

        chunk.chunk_range(str(repo), start, end, str(out), str(tests))
        manifest = _read_manifest(self, out)

        self.assertEqual(len(manifest["chunks"]), 1)
        self.assertEqual(manifest["chunks"][0]["changed_lines"], 0)
        self.assertEqual(manifest["chunks"][0]["file"], "app/new.py")

    def test_mode_only_change_is_one_chunk_with_zero_changed_lines(self):
        repo, out, tests = self._workspace()
        _write(repo, "app/run.py", "print('run')\n")
        start = _commit(repo, "base")
        os.chmod(repo / "app" / "run.py", 0o755)
        end = _commit(repo, "make executable")

        chunk.chunk_range(str(repo), start, end, str(out), str(tests))
        manifest = _read_manifest(self, out)

        self.assertEqual(len(manifest["chunks"]), 1)
        self.assertEqual(manifest["chunks"][0]["changed_lines"], 0)
        self.assertEqual(manifest["chunks"][0]["file"], "app/run.py")

    def test_binary_file_entry_has_null_path_and_no_chunk_files(self):
        repo, out, tests = self._workspace()
        _write(repo, "README.md", "readme\n")
        start = _commit(repo, "base")
        _write(repo, "app/blob.bin", b"\x00\x01\x02binary payload")
        end = _commit(repo, "add binary")

        chunk.chunk_range(str(repo), start, end, str(out), str(tests))
        manifest = _read_manifest(self, out)

        self.assertEqual(len(manifest["chunks"]), 1)
        entry = manifest["chunks"][0]
        self.assertIs(entry.get("binary"), True)
        self.assertIsNone(entry["path"])
        self.assertEqual(entry["changed_lines"], 0)
        self.assertFalse((out / f"{entry['id']}.diff").exists())
        self.assertFalse((out / f"{entry['id']}.src").exists())

    def test_start_equal_to_end_gives_empty_chunks_on_disk(self):
        repo, out, tests = self._workspace()
        _write(repo, "app/a.py", "a = 1\n")
        head = _commit(repo, "only commit")

        result = chunk.chunk_range(str(repo), head, head, str(out), str(tests))
        manifest = _read_manifest(self, out)

        self.assertEqual(result["chunks"], [])
        self.assertEqual(manifest["chunks"], [])

    def _two_commit_repo(self):
        repo, out, tests = self._workspace()
        _write(repo, "README.md", "readme\n")
        base = _commit(repo, "base")
        _write(repo, "app/v.py", "v = 1\n")
        valid_end = _commit(repo, "valid")
        return repo, out, tests, base, valid_end

    def test_bad_end_raises_chunk_error(self):
        repo, out, tests, base, _valid_end = self._two_commit_repo()

        with self.assertRaises(chunk.ChunkError):
            chunk.chunk_range(str(repo), base, "no-such-commit-xyz", str(out), str(tests))

    def test_bad_start_raises_chunk_error(self):
        repo, out, tests, _base, valid_end = self._two_commit_repo()

        with self.assertRaises(chunk.ChunkError):
            chunk.chunk_range(str(repo), "no-such-commit-xyz", valid_end, str(out), str(tests))

    def test_non_ancestor_start_raises_chunk_error(self):
        repo, out, tests, base, _valid_end = self._two_commit_repo()
        _git(repo, "checkout", "-q", "-b", "side")
        _write(repo, "app/side.py", "side = 1\n")
        side = _commit(repo, "side commit")
        _git(repo, "checkout", "-q", "--detach", base)
        _write(repo, "app/main.py", "main = 1\n")
        main = _commit(repo, "main commit")
        with self.assertRaises(chunk.ChunkError):
            chunk.chunk_range(str(repo), side, main, str(out), str(tests))

    def test_cli_writes_manifest_and_prints_its_path(self):
        repo, out, tests = self._workspace()
        _write(repo, "README.md", "readme\n")
        base = _commit(repo, "base")
        _write(repo, "app/cli.py", "cli = 1\n")
        end = _commit(repo, "cli change")

        good = _run_cli(str(repo), base, end, str(out), str(tests))

        self.assertEqual(good.returncode, 0, good.stderr)
        printed = good.stdout.strip()
        self.assertTrue(printed, "CLI printed nothing on stdout")
        self.assertEqual(Path(printed).resolve(), (out / "manifest.json").resolve())
        manifest = _read_manifest(self, out)
        self.assertEqual([c["file"] for c in manifest["chunks"]], ["app/cli.py"])

    def test_cli_exits_2_with_stderr_on_bad_commit(self):
        repo, out, tests = self._workspace()
        _write(repo, "app/cli.py", "cli = 1\n")
        end = _commit(repo, "cli change")

        bad = _run_cli(str(repo), "no-such-commit-xyz", end, str(out), str(tests))

        self.assertEqual(bad.returncode, 2)
        self.assertTrue(bad.stderr.strip(), "CLI wrote nothing to stderr on a bad commit")

    def test_cap_of_10_on_25_added_lines_gives_10_10_5(self):
        repo, out, tests = self._workspace()
        _write(repo, "README.md", "readme\n")
        start = _commit(repo, "base")
        _write(repo, "app/capped.py", "".join(_numbered_lines(25, "new")))
        end = _commit(repo, "add capped")

        chunk.chunk_range(str(repo), start, end, str(out), str(tests), cap=10)
        manifest = _read_manifest(self, out)

        self.assertEqual([c["changed_lines"] for c in manifest["chunks"]], [10, 10, 5])

    def test_cap_of_0_raises_chunk_error(self):
        repo, out, tests = self._workspace()
        _write(repo, "README.md", "readme\n")
        start = _commit(repo, "base")
        _write(repo, "app/zero.py", "zero = 1\n")
        end = _commit(repo, "add zero")

        with self.assertRaises(chunk.ChunkError):
            chunk.chunk_range(str(repo), start, end, str(out), str(tests), cap=0)

    def test_non_git_repo_path_raises_chunk_error(self):
        repo, out, tests = self._workspace()
        plain = repo.parent / "plain"
        plain.mkdir()

        env = dict(os.environ)
        os.environ["GIT_CEILING_DIRECTORIES"] = str(plain.parent)
        try:
            with self.assertRaises(chunk.ChunkError):
                chunk.chunk_range(str(plain), "HEAD", "HEAD", str(out), str(tests))
        finally:
            os.environ.clear()
            os.environ.update(env)

    def test_non_utf8_text_byte_round_trips_through_diff_and_src(self):
        repo, out, tests = self._workspace()
        _write(repo, "README.md", "readme\n")
        start = _commit(repo, "base")
        latin = b"caf\xe9\nplain ascii\n"
        _write(repo, "app/latin.txt", latin)
        end = _commit(repo, "add latin text")

        chunk.chunk_range(str(repo), start, end, str(out), str(tests))
        manifest = _read_manifest(self, out)

        entries = [c for c in manifest["chunks"] if c["file"] == "app/latin.txt"]
        self.assertEqual(len(entries), 1)
        entry = entries[0]
        self.assertEqual((out / f"{entry['id']}.src").read_bytes(), latin)
        self.assertIn(b"caf\xe9", (out / f"{entry['id']}.diff").read_bytes())

    def test_pieces_split_inside_one_hunk_each_have_valid_hunk_header(self):
        repo, out, tests = self._workspace()
        _write(repo, "README.md", "readme\n")
        start = _commit(repo, "base")
        _write(repo, "app/big.py", "".join(_numbered_lines(450, "new")))
        end = _commit(repo, "add big file")

        chunk.chunk_range(str(repo), start, end, str(out), str(tests))
        manifest = _read_manifest(self, out)

        chunks = manifest["chunks"]
        self.assertEqual(len(chunks), 3)
        second_lines = _read_file(self, out / f"{chunks[1]['id']}.diff").splitlines()
        self.assertIn("@@ -0,0 +201,200 @@", second_lines)
        for entry in chunks:
            text = _read_file(self, out / f"{entry['id']}.diff")
            groups = []
            for line in text.splitlines():
                if line.startswith("@@"):
                    groups.append((line, []))
                elif groups:
                    groups[-1][1].append(line)
            self.assertEqual(len(groups), 1, f"piece {entry['id']} should hold one hunk")
            for header, body in groups:
                match = re.match(r"^@@ -\d+,(\d+) \+\d+,(\d+) @@", header)
                self.assertIsNotNone(match, header)
                old_count = sum(1 for line in body if line[:1] in (" ", "-"))
                new_count = sum(1 for line in body if line[:1] in (" ", "+"))
                self.assertEqual(int(match.group(1)), old_count, header)
                self.assertEqual(int(match.group(2)), new_count, header)

    def test_deleted_file_over_cap_is_one_chunk_with_full_changed_count(self):
        repo, out, tests = self._workspace()
        _write(repo, "README.md", "readme\n")
        _write(repo, "app/doomed.py", "".join(_numbered_lines(250, "old")))
        start = _commit(repo, "base")
        (repo / "app" / "doomed.py").unlink()
        end = _commit(repo, "delete doomed")

        chunk.chunk_range(str(repo), start, end, str(out), str(tests))
        manifest = _read_manifest(self, out)

        entries = [c for c in manifest["chunks"] if c.get("file") == "app/doomed.py"]
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["changed_lines"], 250)
        self.assertIs(entries[0].get("deleted"), True)

    def test_git_failure_after_range_resolves_raises_chunk_error(self):
        repo, out, tests = self._workspace()
        _write(repo, "README.md", "readme\n")
        _write(repo, "app/edit.txt", "before\n")
        start = _commit(repo, "base")
        _write(repo, "app/edit.txt", "after\n")
        end = _commit(repo, "edit text")
        _git(repo, "config", "gc.auto", "0")

        blob = _git(repo, "rev-parse", f"{end}:app/edit.txt").stdout.strip()
        loose = repo / ".git" / "objects" / blob[:2] / blob[2:]
        self.assertTrue(loose.exists(), f"expected loose blob object at {loose}")
        loose.unlink()

        with self.assertRaises(chunk.ChunkError) as raised:
            chunk.chunk_range(str(repo), start, end, str(out), str(tests))
        self.assertTrue(str(raised.exception).startswith("git "), str(raised.exception))

    def test_type_change_does_not_shift_the_diff_of_later_files(self):
        repo, out, tests = self._workspace()
        _write(repo, "app/a.py", "a = 1\n")
        _write(repo, "app/b.txt", "target\n")
        _write(repo, "app/z.py", "z = 1\n")
        start = _commit(repo, "base")
        (repo / "app" / "b.txt").unlink()
        os.symlink("a.py", repo / "app" / "b.txt")
        _write(repo, "app/z.py", "z = 2\n")
        end = _commit(repo, "type change and edit")

        chunk.chunk_range(str(repo), start, end, str(out), str(tests))
        manifest = _read_manifest(self, out)

        z_entries = [c for c in manifest["chunks"] if c["file"] == "app/z.py"]
        self.assertEqual(len(z_entries), 1)
        z_diff = _read_file(self, out / f"{z_entries[0]['id']}.diff")
        self.assertIn("+z = 2", z_diff)
        self.assertEqual([c["file"] for c in manifest["chunks"]].count("app/b.txt"), 2)

    def test_submodule_entry_is_a_binary_style_entry_without_src(self):
        repo, out, tests = self._workspace()
        _write(repo, "a.py", "a = 1\n")
        start = _commit(repo, "base")
        _git(repo, "update-index", "--add", "--cacheinfo", f"160000,{'1' * 40},sub")
        _git(repo, "commit", "-q", "-m", "add submodule entry")
        end = _git(repo, "rev-parse", "HEAD").stdout.strip()

        chunk.chunk_range(str(repo), start, end, str(out), str(tests))
        manifest = _read_manifest(self, out)

        self.assertEqual([c["file"] for c in manifest["chunks"]], ["sub"])
        entry = manifest["chunks"][0]
        self.assertIs(entry.get("binary"), True)
        self.assertIsNone(entry["path"])
        self.assertFalse((out / f"{entry['id']}.src").exists())

    def test_each_test_directory_and_marker_name_routes_the_file_to_tests_dir(self):
        names = [
            "tests/a.txt", "test/a.txt", "__tests__/a.txt", "spec/a.txt",
            "testdata/a.txt", "fixtures/a.txt", "app/a.test.js", "app/a.spec.js",
        ]
        for rel in names:
            with self.subTest(path=rel):
                repo, out, tests = self._workspace()
                _write(repo, "README.md", "readme\n")
                start = _commit(repo, "base")
                _write(repo, rel, "x\n")
                end = _commit(repo, "add test-like file")

                chunk.chunk_range(str(repo), start, end, str(out), str(tests))
                manifest = _read_manifest(self, out)

                self.assertEqual(manifest["chunks"], [])
                self.assertTrue((tests / rel).exists())

    def test_rerun_into_same_folders_removes_stale_chunk_files(self):
        repo, out, tests = self._workspace()
        _write(repo, "README.md", "readme\n")
        start = _commit(repo, "base")
        _write(repo, "app/a.py", "a = 1\n")
        _write(repo, "app/b.py", "b = 1\n")
        first_end = _commit(repo, "two files")
        chunk.chunk_range(str(repo), start, first_end, str(out), str(tests))
        self.assertTrue((out / "002.diff").exists())
        (tests / "003.diff").write_text("stale\n", encoding="utf-8")

        chunk.chunk_range(str(repo), start, start, str(out), str(tests))

        self.assertEqual(sorted(p.name for p in out.glob("*.diff")), [])
        self.assertEqual(sorted(p.name for p in out.glob("*.src")), [])
        self.assertFalse((tests / "003.diff").exists())

    def test_rename_from_app_into_tests_chunks_the_removal_of_the_old_path(self):
        repo, out, tests = self._workspace()
        _write(repo, "app/helper.py", "".join(_numbered_lines(10, "line")))
        start = _commit(repo, "base")
        (repo / "tests").mkdir()
        _git(repo, "mv", "app/helper.py", "tests/helper.py")
        end = _commit(repo, "move into tests")

        chunk.chunk_range(str(repo), start, end, str(out), str(tests))
        manifest = _read_manifest(self, out)

        self.assertEqual([c["file"] for c in manifest["chunks"]], ["app/helper.py"])
        self.assertIs(manifest["chunks"][0].get("deleted"), True)
        self.assertTrue((tests / "tests" / "helper.py").exists())

    def test_is_test_path_matches_shell_test_scripts(self):
        # Arrange
        paths = [
            "tools/agy_dogfood/test-validate.sh",
            "tools/test-a.sh",
            "tools/TEST-FOO.SH",
        ]

        # Act
        results = {path: chunk.is_test_path(path) for path in paths}

        # Assert
        for path, matched in results.items():
            with self.subTest(path=path):
                self.assertTrue(matched, f"expected test path to match: {path}")

    def test_chunk_range_routes_shell_test_scripts_to_tests_dir(self):
        # Arrange
        repo, out, tests = self._workspace()
        _write(repo, "README.md", "readme\n")
        start = _commit(repo, "base")
        shell_tests = [
            "tools/agy_dogfood/test-validate.sh",
            "tools/test-a.sh",
            "tools/TEST-FOO.SH",
        ]
        for rel in shell_tests:
            _write(repo, rel, "#!/bin/sh\nexit 0\n")
        _write(repo, "app/main.py", "main = 1\n")
        end = _commit(repo, "add shell test scripts")

        # Act
        chunk.chunk_range(str(repo), start, end, str(out), str(tests))
        manifest = _read_manifest(self, out)

        # Assert
        self.assertEqual([c["file"] for c in manifest["chunks"]], ["app/main.py"])
        manifest_text = (out / "manifest.json").read_text(encoding="utf-8")
        for rel in shell_tests:
            self.assertTrue((tests / rel).exists(), f"test file not written under tests_dir: {rel}")
            self.assertNotIn(rel, manifest_text)

    def test_is_test_path_excludes_non_matching_shell_and_test_prefix_files(self):
        # Arrange
        paths = [
            "tools/agy_dogfood/validate.sh",
            "tools/test-.sh",
            "tools/test-foo.sh.bak",
            "tools/my-test-foo.sh",
            "docs/test-plan.md",
            "evals/behavior-index-keep-gets-test/graders/test-added-for-kept.md",
        ]

        # Act
        results = {path: chunk.is_test_path(path) for path in paths}

        # Assert
        for path, matched in results.items():
            with self.subTest(path=path):
                self.assertFalse(matched, f"expected production path not to match: {path}")

    def test_chunk_range_keeps_non_matching_shell_and_test_prefix_files_in_manifest(self):
        # Arrange
        repo, out, tests = self._workspace()
        _write(repo, "README.md", "readme\n")
        start = _commit(repo, "base")
        non_test_paths = [
            "docs/test-plan.md",
            "evals/behavior-index-keep-gets-test/graders/test-added-for-kept.md",
            "tools/agy_dogfood/validate.sh",
            "tools/my-test-foo.sh",
            "tools/test-.sh",
            "tools/test-foo.sh.bak",
        ]
        for rel in non_test_paths:
            _write(repo, rel, "content\n")
        end = _commit(repo, "add non-matching boundary files")

        # Act
        chunk.chunk_range(str(repo), start, end, str(out), str(tests))
        manifest = _read_manifest(self, out)

        # Assert
        self.assertEqual([c["file"] for c in manifest["chunks"]], sorted(non_test_paths))
        for rel in non_test_paths:
            self.assertFalse((tests / rel).exists(), f"production file routed to tests_dir: {rel}")

    def test_rename_shell_script_to_test_sh_routes_to_tests_and_emits_deletion(self):
        # Arrange
        repo, out, tests = self._workspace()
        _write(repo, "tools/validate.sh", "".join(_numbered_lines(10, "line")))
        start = _commit(repo, "base")
        _git(repo, "mv", "tools/validate.sh", "tools/test-validate.sh")
        end = _commit(repo, "rename validate script to test script")

        # Act
        chunk.chunk_range(str(repo), start, end, str(out), str(tests))
        manifest = _read_manifest(self, out)

        # Assert
        self.assertEqual([c["file"] for c in manifest["chunks"]], ["tools/validate.sh"])
        entry = manifest["chunks"][0]
        self.assertIs(entry.get("deleted"), True)
        self.assertFalse((out / f"{entry['id']}.src").exists())
        self.assertTrue((tests / "tools" / "test-validate.sh").exists())
        manifest_text = (out / "manifest.json").read_text(encoding="utf-8")
        self.assertNotIn("tools/test-validate.sh", manifest_text)


SETTING_NAME = ".behavior-index.json"


def _make_workspace(testcase):
    """Return repo, out and tests paths; out and tests do not exist yet."""
    temp = tempfile.TemporaryDirectory()
    testcase.addCleanup(temp.cleanup)
    root = Path(temp.name)
    repo = _init_repo(root / "repo")
    return repo, root / "out", root / "tests_out"


def _base_commit(repo):
    _write(repo, "README.md", "readme\n")
    return _commit(repo, "base")


def _write_setting(repo, obj):
    """Write the setting file into the working tree, untracked, after the end commit."""
    text = obj if isinstance(obj, str) else json.dumps(obj)
    _write(repo, SETTING_NAME, text)


def _chunk_files(manifest):
    return [c["file"] for c in manifest["chunks"]]


class IsTestPathFolderListTests(unittest.TestCase):
    def test_folder_glob_matches_by_file_path_or_folder_above_the_file(self):
        # Arrange
        cases = [
            (["steps/**"], "steps/a.py", True),
            (["steps/**"], "steps/deep/a.py", True),
            (["steps/**"], "src/a.py", False),
            (["broker/steps"], "broker/steps/deep/login_steps.ts", True),
            (["broker/steps"], "x/broker/steps/a.ts", False),
            (["**/steps"], "steps/a.py", True),
            (["**/steps"], "a/b/steps/c.py", True),
            (["a/**/b"], "a/b/x.py", True),
            (["a/**/b"], "a/q/r/b/x.py", True),
            (["a/**/b"], "a/q/x.py", False),
            (["Steps/**"], "steps/a.py", False),
            (["gen?"], "gen1/a.py", True),
            (["gen?"], "gen12/a.py", False),
            (["gen?"], "a/gen1/b.py", False),
            (["steps"], "steps/x.py", True),
            (["steps"], "a/steps/x.py", False),
        ]

        # Act and assert
        for folders, path, expected in cases:
            with self.subTest(folders=folders, path=path):
                self.assertEqual(chunk.is_test_path(path, folders), expected)

    def test_star_and_question_mark_stay_inside_one_folder_name(self):
        # Arrange
        cases = [
            (["a/*/b"], "a/x/b/f.py", True),
            (["a/*/b"], "a/x/y/b/f.py", False),
            (["a?b"], "a/b/f.py", False),
            (["a?b"], "axb/f.py", True),
        ]

        # Act and assert
        for folders, path, expected in cases:
            with self.subTest(folders=folders, path=path):
                self.assertEqual(chunk.is_test_path(path, folders), expected)

    def test_one_argument_and_empty_list_keep_todays_results(self):
        # Arrange
        path_not_test = "broker/steps/login_steps.ts"
        path_test = "tests/a.py"

        # Act and assert
        self.assertFalse(chunk.is_test_path(path_not_test))
        self.assertFalse(chunk.is_test_path(path_not_test, []))
        self.assertTrue(chunk.is_test_path(path_test))
        self.assertTrue(chunk.is_test_path(path_test, []))

    def test_built_in_rules_still_apply_beside_a_folder_list(self):
        # Arrange
        folders = ["steps/**"]

        # Act and assert
        self.assertTrue(chunk.is_test_path("tests/a.py", folders))
        self.assertTrue(chunk.is_test_path("app/foo_test.py", folders))


class ChunkRangeTestFolderListTests(unittest.TestCase):
    def test_listed_folders_route_aside_and_only_src_app_is_chunked(self):
        # Arrange
        repo, out, tests = _make_workspace(self)
        start = _base_commit(repo)
        _write(repo, "steps/checkout_steps.py", "step = 1\n")
        _write(repo, "contracts/broker_contract.py", "contract = 1\n")
        _write(repo, "src/app.py", "app = 1\n")
        end = _commit(repo, "add steps contracts and app")
        _write_setting(repo, {"test_folders": ["steps/**", "contracts/**"]})

        # Act
        chunk.chunk_range(str(repo), start, end, str(out), str(tests))
        manifest = _read_manifest(self, out)

        # Assert
        self.assertEqual(_chunk_files(manifest), ["src/app.py"])
        self.assertEqual(_read_file(self, tests / "steps" / "checkout_steps.py"), "step = 1\n")
        self.assertEqual(
            _read_file(self, tests / "contracts" / "broker_contract.py"), "contract = 1\n")

    def test_no_setting_file_chunks_broker_steps_login(self):
        # Arrange
        repo, out, tests = _make_workspace(self)
        start = _base_commit(repo)
        _write(repo, "broker/steps/login_steps.ts", "login = 1\n")
        end = _commit(repo, "add login steps")

        # Act
        chunk.chunk_range(str(repo), start, end, str(out), str(tests))
        manifest = _read_manifest(self, out)

        # Assert
        self.assertEqual(_chunk_files(manifest), ["broker/steps/login_steps.ts"])

    def test_empty_test_folders_list_chunks_steps_file(self):
        # Arrange
        repo, out, tests = _make_workspace(self)
        start = _base_commit(repo)
        _write(repo, "steps/a.py", "a = 1\n")
        end = _commit(repo, "add steps a")
        _write_setting(repo, {"test_folders": []})

        # Act
        chunk.chunk_range(str(repo), start, end, str(out), str(tests))
        manifest = _read_manifest(self, out)

        # Assert
        self.assertEqual(_chunk_files(manifest), ["steps/a.py"])

    def test_list_matching_nothing_chunks_every_file_and_cli_stays_silent(self):
        # Arrange
        repo, out, tests = _make_workspace(self)
        start = _base_commit(repo)
        _write(repo, "steps/a.py", "a = 1\n")
        _write(repo, "src/app.py", "app = 1\n")
        end = _commit(repo, "add steps a and app")
        _write_setting(repo, {"test_folders": ["nothing/**"]})

        # Act
        result = _run_cli(str(repo), start, end, str(out), str(tests))
        manifest = _read_manifest(self, out)

        # Assert
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr.strip(), "")
        self.assertEqual(_chunk_files(manifest), ["src/app.py", "steps/a.py"])

    def test_setting_without_test_folders_key_keeps_routing(self):
        # Arrange
        repo, out, tests = _make_workspace(self)
        start = _base_commit(repo)
        _write(repo, "app/main.py", "main = 1\n")
        _write(repo, "broker/steps/login_steps.ts", "login = 1\n")
        end = _commit(repo, "add app and login steps")
        _write_setting(repo, {"project": "app", "coverage": "pytest {selector}"})

        # Act
        chunk.chunk_range(str(repo), start, end, str(out), str(tests))
        manifest = _read_manifest(self, out)

        # Assert
        self.assertEqual(_chunk_files(manifest), ["app/main.py", "broker/steps/login_steps.ts"])

    def test_every_changed_file_inside_the_list_leaves_manifest_empty(self):
        # Arrange
        repo, out, tests = _make_workspace(self)
        start = _base_commit(repo)
        _write(repo, "steps/a.py", "a = 1\n")
        _write(repo, "steps/deep/b.py", "b = 1\n")
        end = _commit(repo, "add steps files")
        _write_setting(repo, {"test_folders": ["steps/**"]})

        # Act
        chunk.chunk_range(str(repo), start, end, str(out), str(tests))
        manifest = _read_manifest(self, out)

        # Assert
        self.assertEqual(manifest["chunks"], [])
        self.assertEqual(_read_file(self, tests / "steps" / "a.py"), "a = 1\n")
        self.assertEqual(_read_file(self, tests / "steps" / "deep" / "b.py"), "b = 1\n")


class ChunkRangeTestFolderRenameTests(unittest.TestCase):
    def test_rename_from_src_into_steps_writes_new_file_and_chunks_old_path_removal(self):
        # Arrange
        repo, out, tests = _make_workspace(self)
        _write(repo, "src/a.py", "".join(_numbered_lines(10, "line")))
        start = _commit(repo, "base")
        (repo / "steps").mkdir()
        _git(repo, "mv", "src/a.py", "steps/a.py")
        end = _commit(repo, "move src into steps")
        _write_setting(repo, {"test_folders": ["steps/**"]})

        # Act
        chunk.chunk_range(str(repo), start, end, str(out), str(tests))
        manifest = _read_manifest(self, out)

        # Assert
        removals = [c for c in manifest["chunks"] if c["file"] == "src/a.py"]
        self.assertEqual(len(removals), 1)
        self.assertIs(removals[0].get("deleted"), True)
        self.assertNotIn("steps/a.py", _chunk_files(manifest))
        self.assertTrue((tests / "steps" / "a.py").exists())

    def test_rename_within_steps_gives_no_chunk_and_no_removal(self):
        # Arrange
        repo, out, tests = _make_workspace(self)
        _write(repo, "steps/a.py", "".join(_numbered_lines(10, "line")))
        start = _commit(repo, "base")
        _git(repo, "mv", "steps/a.py", "steps/b.py")
        end = _commit(repo, "rename within steps")
        _write_setting(repo, {"test_folders": ["steps/**"]})

        # Act
        chunk.chunk_range(str(repo), start, end, str(out), str(tests))
        manifest = _read_manifest(self, out)

        # Assert
        self.assertEqual(manifest["chunks"], [])
        self.assertTrue((tests / "steps" / "b.py").exists())

    def test_rename_from_steps_into_src_chunks_new_path_and_no_removal(self):
        # Arrange
        repo, out, tests = _make_workspace(self)
        _write(repo, "steps/a.py", "".join(_numbered_lines(10, "line")))
        start = _commit(repo, "base")
        (repo / "src").mkdir()
        _git(repo, "mv", "steps/a.py", "src/a.py")
        end = _commit(repo, "move steps into src")
        _write_setting(repo, {"test_folders": ["steps/**"]})

        # Act
        chunk.chunk_range(str(repo), start, end, str(out), str(tests))
        manifest = _read_manifest(self, out)

        # Assert
        self.assertEqual(_chunk_files(manifest), ["src/a.py"])
        self.assertIsNot(manifest["chunks"][0].get("deleted"), True)
        self.assertNotIn("steps/a.py", _chunk_files(manifest))


class ChunkRangeTestFolderBlockedTests(unittest.TestCase):
    def _malformed_range(self):
        repo, out, tests = _make_workspace(self)
        start = _base_commit(repo)
        _write(repo, "src/app.py", "app = 1\n")
        end = _commit(repo, "add app")
        _write_setting(repo, {"test_folders": "steps/**"})
        return repo, start, end, out, tests

    def test_malformed_list_raises_settings_blocked_before_any_write(self):
        # Arrange
        repo, start, end, out, tests = self._malformed_range()

        # Act
        with self.assertRaises(Exception) as ctx:
            chunk.chunk_range(str(repo), start, end, str(out), str(tests))

        # Assert
        self.assertEqual(type(ctx.exception).__name__, "SettingBlocked")
        self.assertIn("test_folders", str(ctx.exception))
        self.assertFalse(out.exists())
        self.assertFalse(tests.exists())

    def test_malformed_list_leaves_stale_chunk_file_in_out_folder(self):
        # Arrange
        repo, start, end, out, tests = self._malformed_range()
        out.mkdir()
        (out / "001.diff").write_text("stale\n", encoding="utf-8")

        # Act
        with self.assertRaises(Exception) as ctx:
            chunk.chunk_range(str(repo), start, end, str(out), str(tests))

        # Assert
        self.assertEqual(type(ctx.exception).__name__, "SettingBlocked")
        self.assertEqual(_read_file(self, out / "001.diff"), "stale\n")

    def test_cli_malformed_list_exits_2_with_blocked_stderr(self):
        # Arrange
        repo, start, end, out, tests = self._malformed_range()

        # Act
        result = _run_cli(str(repo), start, end, str(out), str(tests))

        # Assert
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertTrue(result.stderr.startswith("BLOCKED:"), result.stderr)
        self.assertIn("test_folders", result.stderr)
        self.assertFalse(out.exists())

    def test_cli_non_json_setting_exits_2_with_blocked_stderr(self):
        # Arrange
        repo, start, end, out, tests = self._malformed_range()
        _write_setting(repo, "{not json")

        # Act
        result = _run_cli(str(repo), start, end, str(out), str(tests))

        # Assert
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertTrue(result.stderr.startswith("BLOCKED:"), result.stderr)

    def test_cli_unreadable_setting_exits_2_with_blocked_stderr(self):
        # Arrange
        repo, start, end, out, tests = self._malformed_range()
        (repo / SETTING_NAME).unlink()
        (repo / SETTING_NAME).mkdir()

        # Act
        result = _run_cli(str(repo), start, end, str(out), str(tests))

        # Assert
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertTrue(result.stderr.startswith("BLOCKED:"), result.stderr)


if __name__ == "__main__":
    unittest.main()
