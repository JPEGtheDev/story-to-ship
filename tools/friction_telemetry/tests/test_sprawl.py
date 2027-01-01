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
import unittest.mock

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

    def _fake_git_status_run(self, status_stdout: bytes):
        real_run = subprocess.run

        def fake_run(cmd, *args, **kwargs):
            if "status" in cmd and "--porcelain" in cmd:
                return subprocess.CompletedProcess(
                    cmd, 0, stdout=status_stdout, stderr=b""
                )
            return real_run(cmd, *args, **kwargs)

        return fake_run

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

    def test_Sprawl_NegativeStrayLimit_ExitsTwo(self) -> None:
        # Arrange
        repo = self._init_repo("neg_limit_repo")
        expected_code = 2
        expected_out = ""
        expected_err_prefix = "friction-telemetry: error:"
        expected_traceback = "Traceback"

        # Act
        code, out, err = self._run_sprawl(
            ["--repo", repo, "--stray-limit", "-1"]
        )

        # Assert
        self.assertEqual(code, expected_code, err)
        self.assertEqual(out, expected_out)
        self.assertIn(expected_err_prefix, err)
        self.assertTrue(err.isascii())
        self.assertNotIn(expected_traceback, err)

    def test_Sprawl_NonIntStrayLimit_ExitsTwo(self) -> None:
        # Arrange
        repo = self._init_repo("nonint_limit_repo")
        expected_code = 2
        expected_out = ""
        expected_err_prefix = "friction-telemetry: error:"
        expected_traceback = "Traceback"

        # Act
        code, out, err = self._run_sprawl(
            ["--repo", repo, "--stray-limit", "abc"]
        )

        # Assert
        self.assertEqual(code, expected_code, err)
        self.assertEqual(out, expected_out)
        self.assertIn(expected_err_prefix, err)
        self.assertTrue(err.isascii())
        self.assertNotIn(expected_traceback, err)

    def test_CountSprawl_BoolStrayLimit_RaisesInputError(self) -> None:
        # Arrange
        repo = self._init_repo("bool_limit_repo")
        sprawl_mod = self._sprawl_module()
        schema_mod = self._load_module("ft_schema")
        expected_fragment = "stray_limit"

        # Act
        with self.assertRaises(schema_mod.InputError) as ctx:
            sprawl_mod.count_sprawl(repo, [], True)

        # Assert
        self.assertIn(expected_fragment, str(ctx.exception))

    def test_Sprawl_EmptyAllowedPath_ExitsTwo(self) -> None:
        # Arrange
        repo = self._init_repo("empty_allowed_repo")
        expected_code = 2
        expected_out = ""
        expected_err_prefix = "friction-telemetry: error:"
        expected_traceback = "Traceback"

        # Act
        code, out, err = self._run_sprawl(
            ["--repo", repo, "--allowed", ""]
        )

        # Assert
        self.assertEqual(code, expected_code, err)
        self.assertEqual(out, expected_out)
        self.assertIn(expected_err_prefix, err)
        self.assertTrue(err.isascii())
        self.assertNotIn(expected_traceback, err)

    def test_Sprawl_WhitespaceAllowedPath_ExitsTwo(self) -> None:
        # Arrange
        repo = self._init_repo("ws_allowed_repo")
        expected_code = 2
        expected_out = ""
        expected_err_prefix = "friction-telemetry: error:"
        expected_traceback = "Traceback"

        # Act
        code, out, err = self._run_sprawl(
            ["--repo", repo, "--allowed", "  "]
        )

        # Assert
        self.assertEqual(code, expected_code, err)
        self.assertEqual(out, expected_out)
        self.assertIn(expected_err_prefix, err)
        self.assertTrue(err.isascii())
        self.assertNotIn(expected_traceback, err)

    def test_Sprawl_EscapingAllowedPath_ExitsTwo(self) -> None:
        # Arrange
        repo = self._init_repo("esc_allowed_repo")
        expected_code = 2
        expected_out = ""
        expected_err_prefix = "friction-telemetry: error:"
        expected_traceback = "Traceback"

        # Act
        code, out, err = self._run_sprawl(
            ["--repo", repo, "--allowed", "../outside"]
        )

        # Assert
        self.assertEqual(code, expected_code, err)
        self.assertEqual(out, expected_out)
        self.assertIn(expected_err_prefix, err)
        self.assertTrue(err.isascii())
        self.assertNotIn(expected_traceback, err)

    def test_Sprawl_MissingRepo_ExitsTwo(self) -> None:
        # Arrange
        missing_dir = os.path.join(self._tmp_root, "does_not_exist")
        expected_code = 2
        expected_out = ""
        expected_err_prefix = "friction-telemetry: error:"
        expected_traceback = "Traceback"

        # Act
        code, out, err = self._run_sprawl(["--repo", missing_dir])

        # Assert
        self.assertEqual(code, expected_code, err)
        self.assertEqual(out, expected_out)
        self.assertIn(expected_err_prefix, err)
        self.assertTrue(err.isascii())
        self.assertNotIn(expected_traceback, err)

    def test_Sprawl_NonGitRepo_ExitsTwo(self) -> None:
        # Arrange
        non_git_dir = os.path.join(self._tmp_root, "plain_dir")
        os.makedirs(non_git_dir, exist_ok=True)
        expected_code = 2
        expected_out = ""
        expected_err_prefix = "friction-telemetry: error:"
        expected_traceback = "Traceback"

        # Act
        code, out, err = self._run_sprawl(["--repo", non_git_dir])

        # Assert
        self.assertEqual(code, expected_code, err)
        self.assertEqual(out, expected_out)
        self.assertIn(expected_err_prefix, err)
        self.assertTrue(err.isascii())
        self.assertNotIn(expected_traceback, err)

    def test_Sprawl_RegularFileRepo_ExitsTwo(self) -> None:
        # Arrange
        file_repo = self._write_file(self._tmp_root, "not_a_dir.txt", "hi\n")
        expected_code = 2
        expected_out = ""
        expected_err_prefix = "friction-telemetry: error:"
        expected_traceback = "Traceback"

        # Act
        code, out, err = self._run_sprawl(["--repo", file_repo])

        # Assert
        self.assertEqual(code, expected_code, err)
        self.assertEqual(out, expected_out)
        self.assertIn(expected_err_prefix, err)
        self.assertTrue(err.isascii())
        self.assertNotIn(expected_traceback, err)

    def test_Sprawl_EmptyRepoPath_ExitsTwo(self) -> None:
        # Arrange
        expected_code = 2
        expected_out = ""
        expected_err_prefix = "friction-telemetry: error:"
        expected_traceback = "Traceback"

        # Act
        code, out, err = self._run_sprawl(["--repo", ""])

        # Assert
        self.assertEqual(code, expected_code, err)
        self.assertEqual(out, expected_out)
        self.assertIn(expected_err_prefix, err)
        self.assertTrue(err.isascii())
        self.assertNotIn(expected_traceback, err)

    def test_Sprawl_AbsAllowedOutsideRepo_ExitsTwo(self) -> None:
        # Arrange
        repo = self._init_repo("abs_out_repo")
        outside_dir = os.path.join(self._tmp_root, "outside_dir")
        os.makedirs(outside_dir, exist_ok=True)
        expected_code = 2
        expected_out = ""
        expected_err_prefix = "friction-telemetry: error:"
        expected_traceback = "Traceback"

        # Act
        code, out, err = self._run_sprawl(
            ["--repo", repo, "--allowed", outside_dir]
        )

        # Assert
        self.assertEqual(code, expected_code, err)
        self.assertEqual(out, expected_out)
        self.assertIn(expected_err_prefix, err)
        self.assertTrue(err.isascii())
        self.assertNotIn(expected_traceback, err)

    def test_Sprawl_AbsAllowedSymlinkOutsideRepo_ExitsTwo(self) -> None:
        # Arrange
        repo = self._init_repo("abs_symlink_repo")
        outside_dir = os.path.join(self._tmp_root, "symlink_target")
        os.makedirs(outside_dir, exist_ok=True)
        link_path = os.path.join(repo, "escape_link")
        os.symlink(outside_dir, link_path)
        expected_code = 2
        expected_out = ""
        expected_err_prefix = "friction-telemetry: error:"
        expected_traceback = "Traceback"

        # Act
        code, out, err = self._run_sprawl(
            ["--repo", repo, "--allowed", link_path]
        )

        # Assert
        self.assertEqual(code, expected_code, err)
        self.assertEqual(out, expected_out)
        self.assertIn(expected_err_prefix, err)
        self.assertTrue(err.isascii())
        self.assertNotIn(expected_traceback, err)

    def test_Sprawl_RelativeAllowedSymlinkToOutsideTarget_NormalizedLexicallyWithoutDereference(
        self,
    ) -> None:
        # Arrange
        repo = self._init_repo("rel_symlink_repo")
        outside_dir = os.path.join(self._tmp_root, "rel_symlink_target")
        os.makedirs(outside_dir, exist_ok=True)
        link_path = os.path.join(repo, "escape_link")
        os.symlink(outside_dir, link_path)
        self._write_file(repo, "stray.txt")
        expected_code = 0
        expected_err = ""
        expected_allowed = ["escape_link"]
        expected_link_name = "escape_link"
        expected_strays = ["stray.txt"]

        # Act
        code, out, err = self._run_sprawl(
            ["--repo", repo, "--allowed", "escape_link", "--json"]
        )

        # Assert
        self.assertEqual(code, expected_code, err)
        self.assertEqual(err, expected_err)
        payload = json.loads(out)
        self.assertEqual(payload["allowed_paths"], expected_allowed)
        self.assertNotIn(expected_link_name, payload["stray_files"])
        self.assertEqual(payload["stray_files"], expected_strays)

    def test_Sprawl_SubdirRepoEscapingRelativeAllowed_ExitsTwo(self) -> None:
        # Arrange
        repo = self._init_repo("subdir_esc_repo", commit_files={"base.txt": "ok\n"})
        subdir = os.path.join(repo, "sub")
        os.makedirs(subdir, exist_ok=True)
        expected_code = 2
        expected_out = ""
        expected_err_prefix = "friction-telemetry: error:"
        expected_traceback = "Traceback"

        # Act
        code, out, err = self._run_sprawl(
            ["--repo", subdir, "--allowed", "../../outside"]
        )

        # Assert
        self.assertEqual(code, expected_code, err)
        self.assertEqual(out, expected_out)
        self.assertIn(expected_err_prefix, err)
        self.assertTrue(err.isascii())
        self.assertNotIn(expected_traceback, err)

    def test_Sprawl_DefaultRepoAndStrayLimit_UsesCwdAndLimitFive(self) -> None:
        # Arrange
        repo = self._init_repo("default_repo", commit_files={"base.txt": "ok\n"})
        self._write_file(repo, "stray.txt")
        expected_code = 0
        expected_err = ""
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
        self.assertEqual(code, expected_code, err)
        self.assertEqual(err, expected_err)
        self.assertEqual(json.loads(out), expected)

    def test_Sprawl_UntrackedSubdirExceedingLimit_CountsFilesAndAlerts(self) -> None:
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
        expected_code = 0
        expected_err = ""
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
        self.assertEqual(json_code, expected_code, json_err)
        self.assertEqual(json_err, expected_err)
        self.assertEqual(json.loads(json_out), expected_dict)
        self.assertEqual(text_code, expected_code, text_err)
        self.assertEqual(text_err, expected_err)
        self.assertEqual(text_out.splitlines(), expected_text_lines)

    def test_Sprawl_StrayCountEqualToLimit_DoesNotAlert(self) -> None:
        # Arrange
        repo = self._init_repo("equal_limit", commit_files={"base.txt": "ok\n"})
        files = [f"s{i}.txt" for i in range(1, 6)]
        for rel_path in files:
            self._write_file(repo, rel_path)
        limit = 5
        expected_code = 0
        expected_err = ""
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
        self.assertEqual(text_code, expected_code, text_err)
        self.assertEqual(text_err, expected_err)
        self.assertEqual(text_out.splitlines(), expected_text_lines)

    def test_Sprawl_ZeroStrayLimitWithStray_AlertsOnOneStray(self) -> None:
        # Arrange
        repo = self._init_repo("zero_limit", commit_files={"base.txt": "ok\n"})
        self._write_file(repo, "stray.txt")
        expected_code = 0
        expected_err = ""
        expected_lines = [
            "sprawl stray_count=1 stray_limit=0 alert=true",
            "stray_file stray.txt",
            "sprawl_alert stray_count=1 exceeds stray_limit=0",
        ]

        # Act
        code, out, err = self._run_sprawl(
            ["--repo", repo, "--stray-limit", "0"]
        )

        # Assert
        self.assertEqual(code, expected_code, err)
        self.assertEqual(err, expected_err)
        self.assertEqual(out.splitlines(), expected_lines)

    def test_Sprawl_ZeroStraysTextOutput_OmitsStrayFileAndAlertLines(self) -> None:
        # Arrange
        repo = self._init_repo("clean_repo", commit_files={"base.txt": "ok\n"})
        expected_code = 0
        expected_err = ""
        expected_lines = ["sprawl stray_count=0 stray_limit=5 alert=false"]

        # Act
        code, out, err = self._run_sprawl(["--repo", repo])

        # Assert
        self.assertEqual(code, expected_code, err)
        self.assertEqual(err, expected_err)
        self.assertEqual(out.splitlines(), expected_lines)

    def test_Sprawl_SegmentBoundaryAllowed_DoesNotMatchSiblingPrefix(self) -> None:
        # Arrange
        repo = self._init_repo("segment_norm", commit_files={"base.txt": "ok\n"})
        self._write_file(repo, "tools/ok.py")
        self._write_file(repo, "tools_extra/file.py")
        self._write_file(repo, "docs/guide.md")
        self._write_file(repo, "other/note.md")
        expected_code = 0
        expected_err = ""
        expected_boundary = {
            "repo": os.path.realpath(repo),
            "stray_limit": 5,
            "stray_count": 2,
            "alert": False,
            "allowed_paths": ["docs", "tools"],
            "stray_files": ["other/note.md", "tools_extra/file.py"],
        }

        # Act
        code, out, err = self._run_sprawl(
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

        # Assert
        self.assertEqual(code, expected_code, err)
        self.assertEqual(err, expected_err)
        self.assertEqual(json.loads(out), expected_boundary)

    def test_Sprawl_DotAllowed_AllowsEntireRepository(self) -> None:
        # Arrange
        repo = self._init_repo("dot_allowed", commit_files={"base.txt": "ok\n"})
        self._write_file(repo, "tools/ok.py")
        self._write_file(repo, "other/note.md")
        expected_code = 0
        expected_err = ""
        expected_dot = {
            "repo": os.path.realpath(repo),
            "stray_limit": 5,
            "stray_count": 0,
            "alert": False,
            "allowed_paths": ["."],
            "stray_files": [],
        }

        # Act
        code, out, err = self._run_sprawl(
            ["--repo", repo, "--allowed", ".", "--json"]
        )

        # Assert
        self.assertEqual(code, expected_code, err)
        self.assertEqual(err, expected_err)
        self.assertEqual(json.loads(out), expected_dot)

    def test_Sprawl_SubdirRepo_ScopesStatusAndResolvesAllowed(self) -> None:
        # Arrange
        repo = self._init_repo("scoped_repo", commit_files={"base.txt": "ok\n"})
        self._write_file(repo, "outside.txt")
        self._write_file(repo, "other/x.txt")
        self._write_file(repo, "sub/a.py")
        self._write_file(repo, "sub/nested/b.py")
        subdir = os.path.join(repo, "sub")
        toplevel = os.path.realpath(repo)
        expected_code = 0
        expected_err = ""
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
        self.assertEqual(code_n, expected_code, err_n)
        self.assertEqual(err_n, expected_err)
        self.assertEqual(json.loads(out_n), expected_none)
        self.assertEqual(code_f, expected_code, err_f)
        self.assertEqual(err_f, expected_err)
        self.assertEqual(json.loads(out_f), expected_file)
        self.assertEqual(code_d, expected_code, err_d)
        self.assertEqual(err_d, expected_err)
        self.assertEqual(json.loads(out_d), expected_dot)

    def test_Sprawl_SubdirRepoRelativeParentAllowed_ResolvesInsideToplevel(
        self,
    ) -> None:
        # Arrange
        repo = self._init_repo("parent_rel_repo", commit_files={"base.txt": "ok\n"})
        self._write_file(repo, "sub/a.py")
        self._write_file(repo, "sibling/s.py")
        subdir = os.path.join(repo, "sub")
        expected_code = 0
        expected_err = ""
        expected_json = {
            "repo": os.path.realpath(repo),
            "stray_limit": 5,
            "stray_count": 1,
            "alert": False,
            "allowed_paths": ["sibling"],
            "stray_files": ["sub/a.py"],
        }

        # Act
        code, out, err = self._run_sprawl(
            ["--repo", subdir, "--allowed", "../sibling", "--json"]
        )

        # Assert
        self.assertEqual(code, expected_code, err)
        self.assertEqual(err, expected_err)
        self.assertEqual(json.loads(out), expected_json)

    def test_Sprawl_AbsAllowedInsideRepo_ResolvesRelativeToToplevel(self) -> None:
        # Arrange
        repo = self._init_repo("abs_in_repo", commit_files={"base.txt": "ok\n"})
        self._write_file(repo, "allowed_dir/kept.txt")
        self._write_file(repo, "stray.txt")
        abs_allowed = os.path.join(repo, "allowed_dir")
        expected_code = 0
        expected_err = ""
        expected_json = {
            "repo": os.path.realpath(repo),
            "stray_limit": 5,
            "stray_count": 1,
            "alert": False,
            "allowed_paths": ["allowed_dir"],
            "stray_files": ["stray.txt"],
        }

        # Act
        code, out, err = self._run_sprawl(
            ["--repo", repo, "--allowed", abs_allowed, "--json"]
        )

        # Assert
        self.assertEqual(code, expected_code, err)
        self.assertEqual(err, expected_err)
        self.assertEqual(json.loads(out), expected_json)

    def test_Sprawl_BackslashAllowedOutsideCwd_MatchesLiteralRelativeFile(
        self,
    ) -> None:
        # Arrange
        repo = self._init_repo("bs_repo", commit_files={"base.txt": "ok\n"})
        self._write_file(repo, "\\foo.txt")
        self._write_file(repo, "stray.txt")
        outside_cwd = os.path.join(self._tmp_root, "outside_cwd")
        os.makedirs(outside_cwd, exist_ok=True)
        expected_code = 0
        expected_err = ""
        expected_json = {
            "repo": os.path.realpath(repo),
            "stray_limit": 5,
            "stray_count": 1,
            "alert": False,
            "allowed_paths": ["\\foo.txt"],
            "stray_files": ["stray.txt"],
        }
        saved_cwd = os.getcwd()

        # Act
        try:
            os.chdir(outside_cwd)
            code, out, err = self._run_sprawl(
                ["--repo", repo, "--allowed", "\\foo.txt", "--json"]
            )
        finally:
            os.chdir(saved_cwd)

        # Assert
        self.assertEqual(code, expected_code, err)
        self.assertEqual(err, expected_err)
        self.assertEqual(json.loads(out), expected_json)

    def test_Sprawl_PorcelainEdgeCases_ParsesPathsAndLeavesRepoUnchanged(
        self,
    ) -> None:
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
        expected_code = 0
        expected_err = ""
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

        # Assert
        self.assertEqual(j_code, expected_code, j_err)
        self.assertEqual(j_err, expected_err)
        self.assertTrue(j_out.isascii())
        self.assertEqual(json.loads(j_out), expected_json)
        self.assertEqual(t_code, expected_code, t_err)
        self.assertEqual(t_err, expected_err)
        self.assertTrue(t_out.isascii())
        self.assertIn(expected_escaped_line, t_out.splitlines())
        self.assertEqual(head_after, head_before)
        self.assertEqual(status_after, status_before)

    def test_Sprawl_UnbornRepo_CountsStagedAndUntrackedFiles(self) -> None:
        # Arrange
        unborn_repo = self._init_repo("unborn_repo")
        self._write_file(unborn_repo, "unborn.txt")
        self._write_file(unborn_repo, "staged_new.txt")
        self._git(unborn_repo, "add", "staged_new.txt")
        expected_code = 0
        expected_err = ""
        expected_unborn = {
            "repo": os.path.realpath(unborn_repo),
            "stray_limit": 5,
            "stray_count": 2,
            "alert": False,
            "allowed_paths": [],
            "stray_files": ["staged_new.txt", "unborn.txt"],
        }

        # Act
        u_code, u_out, u_err = self._run_sprawl(
            ["--repo", unborn_repo, "--json"]
        )

        # Assert
        self.assertEqual(u_code, expected_code, u_err)
        self.assertEqual(u_err, expected_err)
        self.assertEqual(json.loads(u_out), expected_unborn)

    def test_Sprawl_CopyRecord_ExtractsDestinationPath(self) -> None:
        # Arrange
        repo = self._init_repo("copy_rec_repo", commit_files={"old.txt": "x\n"})
        sprawl_mod = self._sprawl_module()
        fake_run = self._fake_git_status_run(b"C  new.txt\x00old.txt\x00")
        expected_code = 0
        expected_err = ""
        expected_strays = ["new.txt"]

        # Act
        with unittest.mock.patch.object(
            sprawl_mod.subprocess, "run", side_effect=fake_run
        ):
            code, out, err = self._run_sprawl(["--repo", repo, "--json"])

        # Assert
        self.assertEqual(code, expected_code, err)
        self.assertEqual(err, expected_err)
        self.assertEqual(json.loads(out)["stray_files"], expected_strays)

    def test_Sprawl_TruncatedCopyRecord_RaisesInputError(self) -> None:
        # Arrange
        repo = self._init_repo("trunc_copy_repo")
        sprawl_mod = self._sprawl_module()
        schema_mod = self._load_module("ft_schema")
        fake_run = self._fake_git_status_run(b"C  new.txt\x00")
        expected_fragment = "truncated rename/copy"

        # Act
        with unittest.mock.patch.object(
            sprawl_mod.subprocess, "run", side_effect=fake_run
        ):
            with self.assertRaises(schema_mod.InputError) as ctx:
                sprawl_mod.count_sprawl(repo, [], 5)

        # Assert
        self.assertIn(expected_fragment, str(ctx.exception))

    def test_Sprawl_MalformedStatusHeader_RaisesInputError(self) -> None:
        # Arrange
        repo = self._init_repo("bad_header_repo")
        sprawl_mod = self._sprawl_module()
        schema_mod = self._load_module("ft_schema")
        fake_run = self._fake_git_status_run(b"MMxbad.txt\x00")
        expected_fragment = "unexpected git status"

        # Act
        with unittest.mock.patch.object(
            sprawl_mod.subprocess, "run", side_effect=fake_run
        ):
            with self.assertRaises(schema_mod.InputError) as ctx:
                sprawl_mod.count_sprawl(repo, [], 5)

        # Assert
        self.assertIn(expected_fragment, str(ctx.exception))

    def test_Sprawl_ShortPorcelainRecord_RaisesInputErrorAndExitsTwo(
        self,
    ) -> None:
        # Arrange
        repo = self._init_repo("short_record_repo")
        sprawl_mod = self._sprawl_module()
        schema_mod = self._load_module("ft_schema")
        fake_run = self._fake_git_status_run(b"?? \x00")
        expected_code = 2
        expected_out = ""
        expected_err_prefix = "friction-telemetry: error:"
        expected_fragment = "unexpected git status"
        expected_traceback = "Traceback"

        # Act
        with unittest.mock.patch.object(
            sprawl_mod.subprocess, "run", side_effect=fake_run
        ):
            code, out, err = self._run_sprawl(["--repo", repo])
            with self.assertRaises(schema_mod.InputError) as ctx:
                sprawl_mod.count_sprawl(repo, [], 5)

        # Assert
        self.assertEqual(code, expected_code, err)
        self.assertEqual(out, expected_out)
        self.assertIn(expected_err_prefix, err)
        self.assertIn(expected_fragment, err)
        self.assertTrue(err.isascii())
        self.assertNotIn(expected_traceback, err)
        self.assertIn(expected_fragment, str(ctx.exception))

    def test_Sprawl_GitLaunchOsError_RaisesInputErrorAndExitsTwo(
        self,
    ) -> None:
        # Arrange
        repo = self._init_repo("git_oserror_repo")
        sprawl_mod = self._sprawl_module()
        schema_mod = self._load_module("ft_schema")
        expected_code = 2
        expected_out = ""
        expected_err_prefix = "friction-telemetry: error:"
        expected_fragment = "cannot run git in"
        expected_traceback = "Traceback"

        # Act
        with unittest.mock.patch.object(
            sprawl_mod.subprocess,
            "run",
            side_effect=OSError("git missing"),
        ):
            code, out, err = self._run_sprawl(["--repo", repo])
            with self.assertRaises(schema_mod.InputError) as ctx:
                sprawl_mod.count_sprawl(repo, [], 5)

        # Assert
        self.assertEqual(code, expected_code, err)
        self.assertEqual(out, expected_out)
        self.assertIn(expected_err_prefix, err)
        self.assertIn(expected_fragment, err)
        self.assertTrue(err.isascii())
        self.assertNotIn(expected_traceback, err)
        self.assertIn(expected_fragment, str(ctx.exception))

    def test_Sprawl_GitFailureEmptyStderr_FallsBackToStatusCodeDiagnostic(
        self,
    ) -> None:
        # Arrange
        repo = self._init_repo("empty_stderr_repo")
        sprawl_mod = self._sprawl_module()
        schema_mod = self._load_module("ft_schema")
        expected_code = 2
        expected_out = ""
        expected_err_prefix = "friction-telemetry: error:"
        expected_fragment = "git exited with status 128"
        expected_traceback = "Traceback"

        def fake_run(cmd, *args, **kwargs):
            return subprocess.CompletedProcess(
                cmd, 128, stdout=b"", stderr=b""
            )

        # Act
        with unittest.mock.patch.object(
            sprawl_mod.subprocess, "run", side_effect=fake_run
        ):
            code, out, err = self._run_sprawl(["--repo", repo])
            with self.assertRaises(schema_mod.InputError) as ctx:
                sprawl_mod.count_sprawl(repo, [], 5)

        # Assert
        self.assertEqual(code, expected_code, err)
        self.assertEqual(out, expected_out)
        self.assertIn(expected_err_prefix, err)
        self.assertIn(expected_fragment, err)
        self.assertTrue(err.isascii())
        self.assertNotIn(expected_traceback, err)
        self.assertIn(expected_fragment, str(ctx.exception))

    def test_Sprawl_EmptyGitToplevel_RaisesInputErrorAndExitsTwo(
        self,
    ) -> None:
        # Arrange
        repo = self._init_repo("empty_toplevel_repo")
        sprawl_mod = self._sprawl_module()
        schema_mod = self._load_module("ft_schema")
        real_run = subprocess.run
        expected_code = 2
        expected_out = ""
        expected_err_prefix = "friction-telemetry: error:"
        expected_fragment = "empty git toplevel"
        expected_traceback = "Traceback"

        def fake_run(cmd, *args, **kwargs):
            if "rev-parse" in cmd:
                return subprocess.CompletedProcess(
                    cmd, 0, stdout=b"\n", stderr=b""
                )
            return real_run(cmd, *args, **kwargs)

        # Act
        with unittest.mock.patch.object(
            sprawl_mod.subprocess, "run", side_effect=fake_run
        ):
            code, out, err = self._run_sprawl(["--repo", repo])
            with self.assertRaises(schema_mod.InputError) as ctx:
                sprawl_mod.count_sprawl(repo, [], 5)

        # Assert
        self.assertEqual(code, expected_code, err)
        self.assertEqual(out, expected_out)
        self.assertIn(expected_err_prefix, err)
        self.assertIn(expected_fragment, err)
        self.assertTrue(err.isascii())
        self.assertNotIn(expected_traceback, err)
        self.assertIn(expected_fragment, str(ctx.exception))

    def test_Sprawl_NulByteAllowedPath_ExitsTwoAndRaisesInputError(self) -> None:
        # Arrange
        repo = self._init_repo("nul_allowed_repo")
        sprawl_mod = self._sprawl_module()
        schema_mod = self._load_module("ft_schema")
        bad_allowed = "/bad\x00path"
        expected_code = 2
        expected_out = ""
        expected_err_prefix = "friction-telemetry: error:"
        expected_fragment = "invalid allowed path"
        expected_traceback = "Traceback"

        # Act
        code, out, err = self._run_sprawl(
            ["--repo", repo, "--allowed", bad_allowed]
        )
        with self.assertRaises(schema_mod.InputError) as ctx:
            sprawl_mod.count_sprawl(repo, [bad_allowed], 5)

        # Assert
        self.assertEqual(code, expected_code, err)
        self.assertEqual(out, expected_out)
        self.assertIn(expected_err_prefix, err)
        self.assertIn(expected_fragment, err)
        self.assertTrue(err.isascii())
        self.assertNotIn(expected_traceback, err)
        self.assertIn(expected_fragment, str(ctx.exception))

    def test_Sprawl_AddParserAndRunSeam_ExecutesSubcommand(self) -> None:
        # Arrange
        repo = self._init_repo("seam_repo", commit_files={"base.txt": "ok\n"})
        self._write_file(repo, "extra.txt")
        sprawl_mod = self._sprawl_module()
        parser = argparse.ArgumentParser(prog="friction-telemetry")
        subparsers = parser.add_subparsers(dest="command", required=True)
        expected_code = 0
        expected_count = 1

        # Act
        sub = sprawl_mod.add_parser(subparsers)
        sub.set_defaults(handler=sprawl_mod.run)
        args = parser.parse_args(["sprawl", "--repo", repo, "--json"])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = args.handler(args)

        # Assert
        self.assertEqual(code, expected_code)
        self.assertEqual(
            json.loads(out.getvalue())["stray_count"], expected_count
        )

    def test_Sprawl_MtimeBumpOnly_DoesNotModifyGitIndex(self) -> None:
        # Arrange
        repo = self._init_repo(
            "index_ro_repo", commit_files={"tracked.txt": "ok\n"}
        )
        tracked = os.path.join(repo, "tracked.txt")
        st = os.stat(tracked)
        os.utime(tracked, (st.st_atime, st.st_mtime + 10))
        index_path = os.path.join(repo, ".git", "index")
        with open(index_path, "rb") as handle:
            index_before = handle.read()
        expected_code = 0
        expected_err = ""
        expected_stray_count = 0

        # Act
        code, out, err = self._run_sprawl(["--repo", repo, "--json"])
        with open(index_path, "rb") as handle:
            index_after = handle.read()

        # Assert
        self.assertEqual(code, expected_code, err)
        self.assertEqual(err, expected_err)
        self.assertEqual(json.loads(out)["stray_count"], expected_stray_count)
        self.assertEqual(index_after, index_before)


if __name__ == "__main__":
    unittest.main()
