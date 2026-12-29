from __future__ import annotations

import argparse
import contextlib
import importlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
TOOL_DIR = os.path.dirname(TESTS_DIR)
sys.path.insert(0, TOOL_DIR)

ENV_LOG_NAME = "STS_TELEMETRY_LOG"
NON_ASCII_CONTROL_NAME = "caf\u00e9\tname.txt"
NON_ASCII_CONTROL_ESCAPED = "caf\\xe9\\tname.txt"


class SprawlTests(unittest.TestCase):
    """Tests for the ft_sprawl module and `friction-telemetry sprawl` CLI."""

    def setUp(self) -> None:
        self._saved_env = os.environ.pop(ENV_LOG_NAME, None)
        self._tmp_root = tempfile.mkdtemp(prefix="ft sprawl ")

    def tearDown(self) -> None:
        shutil.rmtree(self._tmp_root, ignore_errors=True)
        if self._saved_env is not None:
            os.environ[ENV_LOG_NAME] = self._saved_env

    def _load_module(self, name: str):
        try:
            return importlib.import_module(name)
        except ImportError as exc:
            self.fail(f"module {name} is missing: {exc}")

    def _sprawl_module(self):
        return self._load_module("ft_sprawl")

    def _cli(self):
        return self._load_module("friction_telemetry")

    def _run_sprawl(self, argv: list[str]) -> tuple[int, str, str]:
        self._sprawl_module()
        cli = self._cli()
        out = io.StringIO()
        err = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(["sprawl", *argv])
        return code, out.getvalue(), err.getvalue()

    def _git(self, repo: str, *args: str) -> bytes:
        result = subprocess.run(
            ["git", "-C", repo, *args],
            capture_output=True,
            check=True,
            timeout=30,
        )
        return result.stdout

    def _write_file(self, root: str, rel_path: str, content: str = "x\n") -> str:
        path = os.path.join(root, rel_path)
        parent = os.path.dirname(path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(content)
        return path

    def _init_repo(
        self,
        name: str,
        *,
        commit_files: dict[str, str] | None = None,
    ) -> str:
        repo = os.path.join(self._tmp_root, name)
        os.makedirs(repo, exist_ok=True)
        subprocess.run(
            ["git", "init", repo],
            capture_output=True,
            check=True,
            timeout=30,
        )
        if commit_files:
            for rel_path, content in commit_files.items():
                self._write_file(repo, rel_path, content)
            self._git(repo, "add", "--all")
            self._git(
                repo,
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.com",
                "commit",
                "-m",
                "init",
            )
        return repo

    def _check_invalid_cli_flags_and_paths(self) -> None:
        valid_repo = self._init_repo("invalid_repo")
        missing_dir = os.path.join(self._tmp_root, "does_not_exist")
        non_git_dir = os.path.join(self._tmp_root, "plain_dir")
        os.makedirs(non_git_dir, exist_ok=True)
        cases = (
            ("negative_stray_limit", ["--repo", valid_repo, "--stray-limit", "-1"]),
            ("empty_allowed", ["--repo", valid_repo, "--allowed", ""]),
            ("whitespace_allowed", ["--repo", valid_repo, "--allowed", "  "]),
            ("escaping_allowed", ["--repo", valid_repo, "--allowed", "../outside"]),
            ("missing_repo", ["--repo", missing_dir]),
            ("non_git_repo", ["--repo", non_git_dir]),
        )
        for label, argv in cases:
            with self.subTest(invalid=label):
                # Arrange
                expected_code = 2
                expected_err_prefix = "friction-telemetry: error:"
                # Act
                code, out, err = self._run_sprawl(argv)
                # Assert
                self.assertEqual(code, expected_code, err)
                self.assertEqual(out, "")
                self.assertIn(expected_err_prefix, err)
                self.assertTrue(err.isascii())
                self.assertNotIn("Traceback", err)

    def _check_default_repo_and_stray_limit(self) -> None:
        # Arrange
        repo = self._init_repo("default_repo", commit_files={"base.txt": "ok\n"})
        self._write_file(repo, "stray.txt")
        expected = {
            "repo": os.path.realpath(repo),
            "stray_limit": 5,
            "stray_count": 1,
            "alert": False,
            "allowed_paths": [],
            "stray_files": ["stray.txt"],
        }
        saved_cwd = os.getcwd()
        # Act
        try:
            os.chdir(repo)
            code, out, err = self._run_sprawl(["--json"])
        finally:
            os.chdir(saved_cwd)
        # Assert
        self.assertEqual(code, 0, err)
        self.assertEqual(err, "")
        self.assertEqual(json.loads(out), expected)

    def _check_untracked_subdir_alerts(self) -> None:
        # Arrange
        repo = self._init_repo("subdir_six", commit_files={"base.txt": "ok\n"})
        nested = [
            "untracked_dir/f1.txt",
            "untracked_dir/f2.txt",
            "untracked_dir/sub/f3.txt",
            "untracked_dir/sub/f4.txt",
            "untracked_dir/sub/deep/f5.txt",
            "untracked_dir/sub/deep/f6.txt",
        ]
        for rel_path in nested:
            self._write_file(repo, rel_path)
        self._write_file(repo, "allowed_dir/kept.txt")
        expected_files = sorted(nested)
        expected_dict = {
            "repo": os.path.realpath(repo),
            "stray_limit": 5,
            "stray_count": 6,
            "alert": True,
            "allowed_paths": ["allowed_dir"],
            "stray_files": expected_files,
        }
        expected_text_lines = [
            "sprawl stray_count=6 stray_limit=5 alert=true",
            *[f"stray_file {p}" for p in expected_files],
            "sprawl_alert stray_count=6 exceeds stray_limit=5",
        ]
        # Act
        sprawl_mod = self._sprawl_module()
        direct = sprawl_mod.count_sprawl(repo, ["allowed_dir"], 5)
        json_code, json_out, json_err = self._run_sprawl(
            ["--repo", repo, "--allowed", "allowed_dir", "--json"]
        )
        text_code, text_out, text_err = self._run_sprawl(
            ["--repo", repo, "--allowed", "allowed_dir"]
        )
        # Assert
        self.assertEqual(direct, expected_dict)
        self.assertEqual(json_code, 0, json_err)
        self.assertEqual(json_err, "")
        self.assertEqual(json.loads(json_out), expected_dict)
        self.assertEqual(text_code, 0, text_err)
        self.assertEqual(text_err, "")
        self.assertEqual(text_out.splitlines(), expected_text_lines)

    def _check_equal_limit_does_not_alert(self) -> None:
        # Arrange
        repo = self._init_repo("equal_limit", commit_files={"base.txt": "ok\n"})
        files = [f"s{i}.txt" for i in range(1, 6)]
        for rel_path in files:
            self._write_file(repo, rel_path)
        limit = 5
        expected_alert = False
        expected_text_lines = [
            "sprawl stray_count=5 stray_limit=5 alert=false",
            *[f"stray_file {p}" for p in sorted(files)],
        ]
        # Act
        sprawl_mod = self._sprawl_module()
        direct = sprawl_mod.count_sprawl(repo, [], limit)
        text_code, text_out, text_err = self._run_sprawl(
            ["--repo", repo, "--stray-limit", str(limit)]
        )
        # Assert
        self.assertEqual(direct["stray_count"], limit)
        self.assertEqual(direct["stray_limit"], limit)
        self.assertIs(direct["alert"], expected_alert)
        self.assertEqual(text_code, 0, text_err)
        self.assertEqual(text_err, "")
        self.assertEqual(text_out.splitlines(), expected_text_lines)

    def _check_segment_boundary_and_dot_allowed(self) -> None:
        # Arrange
        repo = self._init_repo("segment_norm", commit_files={"base.txt": "ok\n"})
        self._write_file(repo, "tools/ok.py")
        self._write_file(repo, "tools_extra/file.py")
        self._write_file(repo, "docs/guide.md")
        self._write_file(repo, "other/note.md")
        expected_boundary = {
            "repo": os.path.realpath(repo),
            "stray_limit": 5,
            "stray_count": 2,
            "alert": False,
            "allowed_paths": ["docs", "tools"],
            "stray_files": ["other/note.md", "tools_extra/file.py"],
        }
        expected_dot = {
            "repo": os.path.realpath(repo),
            "stray_limit": 5,
            "stray_count": 0,
            "alert": False,
            "allowed_paths": ["."],
            "stray_files": [],
        }
        # Act
        code_b, out_b, err_b = self._run_sprawl(
            [
                "--repo",
                repo,
                "--allowed",
                "./tools/",
                "--allowed",
                "docs/",
                "--allowed",
                "tools",
                "--json",
            ]
        )
        code_d, out_d, err_d = self._run_sprawl(
            ["--repo", repo, "--allowed", ".", "--json"]
        )
        # Assert
        self.assertEqual(code_b, 0, err_b)
        self.assertEqual(err_b, "")
        self.assertEqual(json.loads(out_b), expected_boundary)
        self.assertEqual(code_d, 0, err_d)
        self.assertEqual(err_d, "")
        self.assertEqual(json.loads(out_d), expected_dot)

    def _check_subdir_repo_scoping(self) -> None:
        # Arrange
        repo = self._init_repo("scoped_repo", commit_files={"base.txt": "ok\n"})
        self._write_file(repo, "outside.txt")
        self._write_file(repo, "other/x.txt")
        self._write_file(repo, "sub/a.py")
        self._write_file(repo, "sub/nested/b.py")
        subdir = os.path.join(repo, "sub")
        toplevel = os.path.realpath(repo)
        expected_none = {
            "repo": toplevel,
            "stray_limit": 5,
            "stray_count": 2,
            "alert": False,
            "allowed_paths": [],
            "stray_files": ["sub/a.py", "sub/nested/b.py"],
        }
        expected_file = {
            "repo": toplevel,
            "stray_limit": 5,
            "stray_count": 1,
            "alert": False,
            "allowed_paths": ["sub/a.py"],
            "stray_files": ["sub/nested/b.py"],
        }
        expected_dot = {
            "repo": toplevel,
            "stray_limit": 5,
            "stray_count": 0,
            "alert": False,
            "allowed_paths": ["sub"],
            "stray_files": [],
        }
        # Act
        code_n, out_n, err_n = self._run_sprawl(["--repo", subdir, "--json"])
        code_f, out_f, err_f = self._run_sprawl(
            ["--repo", subdir, "--allowed", "a.py", "--json"]
        )
        code_d, out_d, err_d = self._run_sprawl(
            ["--repo", subdir, "--allowed", ".", "--json"]
        )
        # Assert
        self.assertEqual(code_n, 0, err_n)
        self.assertEqual(json.loads(out_n), expected_none)
        self.assertEqual(code_f, 0, err_f)
        self.assertEqual(json.loads(out_f), expected_file)
        self.assertEqual(code_d, 0, err_d)
        self.assertEqual(json.loads(out_d), expected_dot)

    def _check_porcelain_edge_cases_and_non_mutating(self) -> None:
        # Arrange
        multiline = "line1\nline2\nline3\nline4\nline5\n"
        repo = self._init_repo(
            "edge_repo",
            commit_files={
                "tracked_mod.txt": "orig\n",
                "both.txt": "orig\n",
                "deleted.txt": "bye\n",
                "old_name.txt": multiline,
                "allowed_dir/outside_old.txt": (
                    "alpha\nbeta\ngamma\ndelta\nepsilon\n"
                ),
                "allowed_dir/keep.txt": "clean\n",
            },
        )
        self._write_file(repo, "tracked_mod.txt", "worktree edit\n")
        self._write_file(repo, "both.txt", "staged edit\n")
        self._git(repo, "add", "both.txt")
        self._write_file(repo, "both.txt", "staged plus worktree edit\n")
        os.remove(os.path.join(repo, "deleted.txt"))
        self._git(repo, "mv", "old_name.txt", "allowed_dir/new_name.txt")
        self._git(repo, "mv", "allowed_dir/outside_old.txt", "moved_out.txt")
        self._write_file(repo, " lead.txt")
        self._write_file(repo, NON_ASCII_CONTROL_NAME)
        head_before = self._git(repo, "rev-parse", "HEAD")
        status_before = self._git(
            repo, "status", "--porcelain=v1", "-z", "-uall"
        )
        expected_strays = sorted(
            [
                " lead.txt",
                "both.txt",
                NON_ASCII_CONTROL_NAME,
                "deleted.txt",
                "moved_out.txt",
                "tracked_mod.txt",
            ]
        )
        expected_json = {
            "repo": os.path.realpath(repo),
            "stray_limit": 10,
            "stray_count": 6,
            "alert": False,
            "allowed_paths": ["allowed_dir"],
            "stray_files": expected_strays,
        }
        expected_escaped_line = f"stray_file {NON_ASCII_CONTROL_ESCAPED}"
        unborn_repo = self._init_repo("unborn_repo")
        self._write_file(unborn_repo, "unborn.txt")
        self._write_file(unborn_repo, "staged_new.txt")
        self._git(unborn_repo, "add", "staged_new.txt")
        expected_unborn = {
            "repo": os.path.realpath(unborn_repo),
            "stray_limit": 5,
            "stray_count": 2,
            "alert": False,
            "allowed_paths": [],
            "stray_files": ["staged_new.txt", "unborn.txt"],
        }
        # Act
        j_code, j_out, j_err = self._run_sprawl(
            [
                "--repo",
                repo,
                "--allowed",
                "allowed_dir",
                "--stray-limit",
                "10",
                "--json",
            ]
        )
        t_code, t_out, t_err = self._run_sprawl(
            [
                "--repo",
                repo,
                "--allowed",
                "allowed_dir",
                "--stray-limit",
                "10",
            ]
        )
        head_after = self._git(repo, "rev-parse", "HEAD")
        status_after = self._git(
            repo, "status", "--porcelain=v1", "-z", "-uall"
        )
        u_code, u_out, u_err = self._run_sprawl(
            ["--repo", unborn_repo, "--json"]
        )
        # Assert
        self.assertEqual(j_code, 0, j_err)
        self.assertEqual(j_err, "")
        self.assertTrue(j_out.isascii())
        self.assertEqual(json.loads(j_out), expected_json)
        self.assertEqual(t_code, 0, t_err)
        self.assertEqual(t_err, "")
        self.assertTrue(t_out.isascii())
        self.assertIn(expected_escaped_line, t_out.splitlines())
        self.assertEqual(head_after, head_before)
        self.assertEqual(status_after, status_before)
        self.assertEqual(u_code, 0, u_err)
        self.assertEqual(u_err, "")
        self.assertEqual(json.loads(u_out), expected_unborn)

    def _check_parser_and_run_seam(self) -> None:
        # Arrange
        repo = self._init_repo("seam_repo", commit_files={"base.txt": "ok\n"})
        self._write_file(repo, "extra.txt")
        sprawl_mod = self._sprawl_module()
        parser = argparse.ArgumentParser(prog="friction-telemetry")
        subparsers = parser.add_subparsers(dest="command", required=True)
        expected_count = 1
        # Act
        sub = sprawl_mod.add_parser(subparsers)
        sub.set_defaults(handler=sprawl_mod.run)
        args = parser.parse_args(["sprawl", "--repo", repo, "--json"])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = args.handler(args)
        # Assert
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out.getvalue())["stray_count"], expected_count)

    def test_Sprawl_CliAndCountSprawl_EnforcesContractAndCountsStrays(
        self,
    ) -> None:
        cases = (
            ("invalid_cli_flags_and_paths", self._check_invalid_cli_flags_and_paths),
            ("default_repo_and_stray_limit", self._check_default_repo_and_stray_limit),
            (
                "untracked_subdir_counts_individual_files_and_alerts",
                self._check_untracked_subdir_alerts,
            ),
            (
                "stray_count_equal_to_limit_does_not_alert",
                self._check_equal_limit_does_not_alert,
            ),
            (
                "segment_boundary_normalization_and_dot_allowed",
                self._check_segment_boundary_and_dot_allowed,
            ),
            (
                "subdir_repo_scopes_status_and_resolves_allowed",
                self._check_subdir_repo_scoping,
            ),
            (
                "porcelain_edge_cases_and_non_mutating",
                self._check_porcelain_edge_cases_and_non_mutating,
            ),
            ("seam_add_parser_and_run_entry_points", self._check_parser_and_run_seam),
        )
        for case_name, check in cases:
            with self.subTest(case=case_name):
                check()


if __name__ == "__main__":
    unittest.main()
