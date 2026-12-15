"""Unit tests for isolated workspace staging and snapshot capture."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.eval_runner.contracts import CaseSpec
from tools.eval_runner.scaffold import (
    ScaffoldError,
    StagedWorkspace,
    capture_snapshot,
    stage_workspace,
)


class _ScaffoldFixtureMixin:
    """Helpers for building temporary eval cases and workspace trees."""

    def _create_temp_dir(self) -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return Path(tmp.name)

    def _make_stage_inputs(
        self,
        scaffold_body: str,
        *,
        case_name: str = "sample-case",
    ) -> tuple[CaseSpec, Path, Path, Path]:
        root = self._create_temp_dir()
        case_dir = root / "cases" / case_name
        repo_root = root / "repo"
        base_tmp = root / "tmp"
        host_home = root / "host_home"
        case_dir.mkdir(parents=True, exist_ok=True)
        repo_root.mkdir(parents=True, exist_ok=True)
        base_tmp.mkdir(parents=True, exist_ok=True)
        host_home.mkdir(parents=True, exist_ok=True)
        (case_dir / "scaffold.sh").write_text(scaffold_body, encoding="utf-8")
        case = CaseSpec(
            name=case_name,
            schema_version="1.1",
            case_dir=str(case_dir),
            scaffold_script="scaffold.sh",
            prompt="Run the task.",
            max_turns=3,
            allowed_tools=("Read", "Bash"),
            graders=(),
        )
        return case, repo_root, base_tmp, host_home

    def _snapshot_tree(self, root: Path) -> dict[str, bytes]:
        entries: dict[str, bytes] = {}
        for path in sorted(root.rglob("*")):
            if path.is_file():
                entries[str(path.relative_to(root))] = path.read_bytes()
        return entries


class TestStageWorkspaceIsolation(_ScaffoldFixtureMixin, unittest.TestCase):
    """Verify per-run directory, environment, and source isolation."""

    def test_StageWorkspace_BaseTmpProvided_CreatesDistinctPerRunSubdirectories(self) -> None:
        # Arrange
        case, repo_root, base_tmp, host_home = self._make_stage_inputs(
            "#!/usr/bin/env bash\nset -eu\nprintf 'ready\\n' > ready.txt\n"
        )
        expected_base_tmp = base_tmp.resolve()

        # Act
        first = stage_workspace(
            case,
            repo_root=repo_root,
            base_tmp=base_tmp,
            host_home=host_home,
        )
        second = stage_workspace(
            case,
            repo_root=repo_root,
            base_tmp=base_tmp,
            host_home=host_home,
        )

        # Assert
        self.assertIsInstance(first, StagedWorkspace)
        self.assertEqual(first.run_root.parent.resolve(), expected_base_tmp)
        self.assertEqual(second.run_root.parent.resolve(), expected_base_tmp)
        self.assertNotEqual(first.run_root.resolve(), second.run_root.resolve())
        self.assertEqual(first.workspace_dir.parent.resolve(), first.run_root.resolve())
        self.assertEqual(first.home_dir.parent.resolve(), first.run_root.resolve())
        self.assertTrue(first.run_root.is_dir())
        self.assertTrue(first.workspace_dir.is_dir())
        self.assertTrue(first.home_dir.is_dir())

    def test_StageWorkspace_ScaffoldWritesParentGitignore_LandsInRunRootOnly(self) -> None:
        # Arrange
        case, repo_root, base_tmp, host_home = self._make_stage_inputs(
            "#!/usr/bin/env bash\nset -eu\nprintf '*\\n' > ../.gitignore\n"
        )
        expected_gitignore = "*\n"

        # Act
        staged = stage_workspace(
            case,
            repo_root=repo_root,
            base_tmp=base_tmp,
            host_home=host_home,
        )

        # Assert
        self.assertEqual(
            (staged.run_root / ".gitignore").read_text(encoding="utf-8"),
            expected_gitignore,
        )
        self.assertFalse((base_tmp / ".gitignore").exists())
        self.assertFalse((repo_root / ".gitignore").exists())
        self.assertFalse((Path(case.case_dir).parent / ".gitignore").exists())

    def test_StageWorkspace_ScaffoldChecksBinAndPath_PrependsWritableHomeBinDir(self) -> None:
        # Arrange
        case, repo_root, base_tmp, host_home = self._make_stage_inputs(
            "#!/usr/bin/env bash\n"
            "set -eu\n"
            "printf '%s' \"$PATH\" > path.txt\n"
            "printf 'ok\\n' > \"$HOME/bin/probe\"\n"
        )
        expected_bin_name = "bin"
        expected_probe = "ok\n"
        expected_writable = True
        original_path = os.environ.get("PATH", "")

        # Act
        staged = stage_workspace(
            case,
            repo_root=repo_root,
            base_tmp=base_tmp,
            host_home=host_home,
        )
        recorded_path = (staged.workspace_dir / "path.txt").read_text(encoding="utf-8")

        # Assert
        self.assertEqual(staged.bin_dir, staged.home_dir / expected_bin_name)
        self.assertTrue(staged.bin_dir.is_dir())
        self.assertEqual(os.access(staged.bin_dir, os.W_OK), expected_writable)
        self.assertEqual((staged.bin_dir / "probe").read_text(encoding="utf-8"), expected_probe)
        path_parts = recorded_path.split(os.pathsep)
        self.assertEqual(path_parts[0], str(staged.bin_dir))
        if original_path:
            self.assertEqual(os.pathsep.join(path_parts[1:]), original_path)

    def test_StageWorkspace_HostHasGeminiConfig_CreatesEmptyGeminiConfigDirectory(self) -> None:
        # Arrange
        case, repo_root, base_tmp, host_home = self._make_stage_inputs(
            "#!/usr/bin/env bash\nset -eu\n"
        )
        host_config = host_home / ".gemini" / "config"
        host_config.mkdir(parents=True)
        (host_config / "leaked.json").write_text("{}", encoding="utf-8")
        expected_entries: list[Path] = []

        # Act
        staged = stage_workspace(
            case,
            repo_root=repo_root,
            base_tmp=base_tmp,
            host_home=host_home,
        )
        config_dir = staged.home_dir / ".gemini" / "config"

        # Assert
        self.assertTrue(config_dir.is_dir())
        self.assertFalse(config_dir.is_symlink())
        self.assertEqual(list(config_dir.iterdir()), expected_entries)

    def test_StageWorkspace_ParentEnvHasAnthropicApiKey_UnsetsKeyInsideScaffold(self) -> None:
        # Arrange
        case, repo_root, base_tmp, host_home = self._make_stage_inputs(
            "#!/usr/bin/env bash\n"
            "set -eu\n"
            "if [ \"${ANTHROPIC_API_KEY+set}\" = \"set\" ]; then\n"
            "  printf 'SET\\n' > key_status.txt\n"
            "else\n"
            "  printf 'UNSET\\n' > key_status.txt\n"
            "fi\n"
        )
        expected_status = "UNSET"

        # Act
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "sk-ant-parent-secret"}):
            staged = stage_workspace(
                case,
                repo_root=repo_root,
                base_tmp=base_tmp,
                host_home=host_home,
            )

        # Assert
        self.assertEqual(
            (staged.workspace_dir / "key_status.txt").read_text(encoding="utf-8").strip(),
            expected_status,
        )

    def test_StageWorkspace_RelativeCaseDirShadowedInCwd_ResolvesAgainstRepoRoot(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        cwd_dir = root / "cwd"
        repo_root = root / "repo"
        base_tmp = root / "tmp"
        host_home = root / "host_home"
        rel_case_dir = Path("evals") / "rel-case"
        for d in (cwd_dir / rel_case_dir, repo_root / rel_case_dir, base_tmp, host_home):
            d.mkdir(parents=True, exist_ok=True)
        (cwd_dir / rel_case_dir / "scaffold.sh").write_text(
            "#!/usr/bin/env bash\nset -eu\nprintf 'from_cwd\\n' > origin.txt\n",
            encoding="utf-8",
        )
        (repo_root / rel_case_dir / "scaffold.sh").write_text(
            "#!/usr/bin/env bash\nset -eu\nprintf 'from_repo\\n' > origin.txt\n",
            encoding="utf-8",
        )
        case = CaseSpec(
            name="rel-case",
            schema_version="1.1",
            case_dir=str(rel_case_dir),
            scaffold_script="scaffold.sh",
            prompt="Run the task.",
            max_turns=3,
            allowed_tools=("Read", "Bash"),
            graders=(),
        )
        expected_origin = "from_repo\n"
        prev_cwd = Path.cwd()
        os.chdir(cwd_dir)
        self.addCleanup(os.chdir, prev_cwd)

        # Act
        staged = stage_workspace(
            case,
            repo_root=repo_root,
            base_tmp=base_tmp,
            host_home=host_home,
        )

        # Assert
        self.assertEqual(
            (staged.workspace_dir / "origin.txt").read_text(encoding="utf-8"),
            expected_origin,
        )

    def test_StageWorkspace_ScaffoldRunsInWorkspace_LeavesRepoRootAndCaseDirUnmodified(self) -> None:
        # Arrange
        case, repo_root, base_tmp, host_home = self._make_stage_inputs(
            "#!/usr/bin/env bash\n"
            "set -eu\n"
            "printf '*\\n' > ../.gitignore\n"
            "printf 'generated\\n' > generated.txt\n"
        )
        case_dir = Path(case.case_dir)
        (repo_root / "README.md").write_text("repo sentinel\n", encoding="utf-8")
        (case_dir / "prompt.md").write_text("case sentinel\n", encoding="utf-8")
        expected_repo_tree = self._snapshot_tree(repo_root)
        expected_case_tree = self._snapshot_tree(case_dir)

        # Act
        stage_workspace(
            case,
            repo_root=repo_root,
            base_tmp=base_tmp,
            host_home=host_home,
        )
        actual_repo_tree = self._snapshot_tree(repo_root)
        actual_case_tree = self._snapshot_tree(case_dir)

        # Assert
        self.assertEqual(actual_repo_tree, expected_repo_tree)
        self.assertEqual(actual_case_tree, expected_case_tree)


class TestStageWorkspaceAuthSymlinks(_ScaffoldFixtureMixin, unittest.TestCase):
    """Verify host auth configuration symlinking behavior."""

    def test_StageWorkspace_HostAuthEntriesPresent_SymlinksExactEntriesToHomeDir(self) -> None:
        # Arrange
        case, repo_root, base_tmp, host_home = self._make_stage_inputs(
            "#!/usr/bin/env bash\nset -eu\n"
        )
        antigravity_dir = host_home / ".gemini" / "antigravity-cli"
        antigravity_dir.mkdir(parents=True)
        (antigravity_dir / "auth.json").write_text("{}", encoding="utf-8")
        claude_dir = host_home / ".claude"
        claude_dir.mkdir(parents=True)
        (claude_dir / "settings.json").write_text("{}", encoding="utf-8")
        claude_json = host_home / ".claude.json"
        claude_json.write_text("{}", encoding="utf-8")
        auth_rel_paths = (".gemini/antigravity-cli", ".claude", ".claude.json")
        expected_targets = {rel: (host_home / rel).resolve() for rel in auth_rel_paths}

        # Act
        staged = stage_workspace(
            case,
            repo_root=repo_root,
            base_tmp=base_tmp,
            host_home=host_home,
        )

        # Assert
        for rel, expected_target in expected_targets.items():
            link_path = staged.home_dir / rel
            self.assertTrue(link_path.is_symlink())
            self.assertEqual(link_path.resolve(), expected_target)

    def test_StageWorkspace_HostHomeEmpty_SucceedsWithoutBrokenSymlinks(self) -> None:
        # Arrange
        case, repo_root, base_tmp, host_home = self._make_stage_inputs(
            "#!/usr/bin/env bash\nset -eu\n"
        )
        absent_auth_paths = (".gemini/antigravity-cli", ".claude", ".claude.json")

        # Act
        staged = stage_workspace(
            case,
            repo_root=repo_root,
            base_tmp=base_tmp,
            host_home=host_home,
        )

        # Assert
        self.assertTrue(staged.run_root.is_dir())
        for rel in absent_auth_paths:
            entry = staged.home_dir / rel
            self.assertFalse(entry.is_symlink())
            self.assertFalse(entry.exists())

    def test_StageWorkspace_RelativeHostHome_CreatesWorkingAbsoluteAuthSymlinks(self) -> None:
        # Arrange
        case, repo_root, base_tmp, _ = self._make_stage_inputs(
            "#!/usr/bin/env bash\nset -eu\n"
        )
        parent_dir = self._create_temp_dir()
        rel_host_home = Path("rel-host-home")
        claude_dir = parent_dir / rel_host_home / ".claude"
        claude_dir.mkdir(parents=True)
        expected_settings = '{"theme":"dark"}\n'
        (claude_dir / "settings.json").write_text(expected_settings, encoding="utf-8")
        prev_cwd = Path.cwd()
        os.chdir(parent_dir)
        self.addCleanup(os.chdir, prev_cwd)

        # Act
        staged = stage_workspace(
            case,
            repo_root=repo_root,
            base_tmp=base_tmp,
            host_home=rel_host_home,
        )
        staged_claude = staged.home_dir / ".claude"
        raw_link_target = os.readlink(staged_claude)

        # Assert
        self.assertTrue(staged_claude.is_symlink())
        self.assertTrue(Path(raw_link_target).is_absolute())
        self.assertEqual(
            (staged_claude / "settings.json").read_text(encoding="utf-8"),
            expected_settings,
        )


class TestStageWorkspaceErrors(_ScaffoldFixtureMixin, unittest.TestCase):
    """Verify error handling for failing or timed-out scaffold scripts."""

    def test_StageWorkspace_NonZeroScaffoldExit_RaisesScaffoldErrorWithCodeAndStderr(self) -> None:
        # Arrange
        expected_exit_code = "17"
        expected_stderr = "scaffold failed diagnostic"
        case, repo_root, base_tmp, host_home = self._make_stage_inputs(
            "#!/usr/bin/env bash\n"
            f"printf '%s\\n' '{expected_stderr}' >&2\n"
            f"exit {expected_exit_code}\n"
        )

        # Act & Assert
        with self.assertRaises(ScaffoldError) as ctx:
            stage_workspace(
                case,
                repo_root=repo_root,
                base_tmp=base_tmp,
                host_home=host_home,
            )
        error_message = str(ctx.exception)
        self.assertIn(expected_exit_code, error_message)
        self.assertIn(expected_stderr, error_message)

    def test_StageWorkspace_ScaffoldTimeout_RaisesScaffoldError(self) -> None:
        # Arrange
        timeout_seconds = 1
        case, repo_root, base_tmp, host_home = self._make_stage_inputs(
            "#!/usr/bin/env bash\nsleep 5\n"
        )

        # Act & Assert
        with self.assertRaises(ScaffoldError):
            stage_workspace(
                case,
                repo_root=repo_root,
                base_tmp=base_tmp,
                host_home=host_home,
                timeout_seconds=timeout_seconds,
            )

    def test_StageWorkspace_NonZeroScaffoldExit_DeletesRunRootOnError(self) -> None:
        # Arrange
        case, repo_root, base_tmp, host_home = self._make_stage_inputs(
            "#!/usr/bin/env bash\nexit 17\n"
        )
        expected_remaining_entries: list[Path] = []

        # Act & Assert
        with self.assertRaises(ScaffoldError):
            stage_workspace(
                case,
                repo_root=repo_root,
                base_tmp=base_tmp,
                host_home=host_home,
            )
        self.assertEqual(list(base_tmp.iterdir()), expected_remaining_entries)

    def test_StageWorkspace_MissingScaffoldScript_RaisesScaffoldError(self) -> None:
        # Arrange
        case, repo_root, base_tmp, host_home = self._make_stage_inputs(
            "#!/usr/bin/env bash\nset -eu\n"
        )
        (Path(case.case_dir) / "scaffold.sh").unlink()

        # Act & Assert
        with self.assertRaises(ScaffoldError):
            stage_workspace(
                case,
                repo_root=repo_root,
                base_tmp=base_tmp,
                host_home=host_home,
            )


class TestCaptureSnapshot(_ScaffoldFixtureMixin, unittest.TestCase):
    """Verify workspace file snapshot capture and traversal rejection."""

    def test_CaptureSnapshot_ReadableUtf8Files_ReturnsFilesContentMap(self) -> None:
        # Arrange
        workspace_dir = self._create_temp_dir()
        (workspace_dir / "a.txt").write_text("alpha\n", encoding="utf-8")
        sub_dir = workspace_dir / "sub"
        sub_dir.mkdir()
        (sub_dir / "b.txt").write_text("beta\n", encoding="utf-8")
        expected_snapshot = {
            "files": {
                "a.txt": "alpha\n",
                "sub/b.txt": "beta\n",
            }
        }

        # Act
        actual_snapshot = capture_snapshot(workspace_dir, ["a.txt", "sub/b.txt"])

        # Assert
        self.assertEqual(actual_snapshot, expected_snapshot)

    def test_CaptureSnapshot_AbsentFiles_OmitsMissingEntriesWithoutRaising(self) -> None:
        # Arrange
        workspace_dir = self._create_temp_dir()
        (workspace_dir / "present.txt").write_text("hello\n", encoding="utf-8")
        expected_snapshot = {"files": {"present.txt": "hello\n"}}

        # Act
        actual_snapshot = capture_snapshot(
            workspace_dir,
            ["present.txt", "missing.txt", "absent_dir/nested.txt"],
        )

        # Assert
        self.assertEqual(actual_snapshot, expected_snapshot)

    def test_CaptureSnapshot_UnreadableFile_OmitsEntryWithoutRaising(self) -> None:
        # Arrange
        workspace_dir = self._create_temp_dir()
        (workspace_dir / "readable.txt").write_text("ok\n", encoding="utf-8")
        locked_file = workspace_dir / "locked.txt"
        locked_file.write_text("secret\n", encoding="utf-8")
        locked_file.chmod(0o000)
        self.addCleanup(locked_file.chmod, 0o644)
        expected_snapshot = {"files": {"readable.txt": "ok\n"}}

        # Act
        actual_snapshot = capture_snapshot(workspace_dir, ["readable.txt", "locked.txt"])

        # Assert
        self.assertEqual(actual_snapshot, expected_snapshot)

    def test_CaptureSnapshot_InvalidUtf8BinaryFile_OmitsEntryWithoutRaising(self) -> None:
        # Arrange
        workspace_dir = self._create_temp_dir()
        (workspace_dir / "text.txt").write_text("valid\n", encoding="utf-8")
        (workspace_dir / "binary.bin").write_bytes(b"\xff\xfe\x80\x81")
        expected_snapshot = {"files": {"text.txt": "valid\n"}}

        # Act
        actual_snapshot = capture_snapshot(workspace_dir, ["text.txt", "binary.bin"])

        # Assert
        self.assertEqual(actual_snapshot, expected_snapshot)

    def test_CaptureSnapshot_RelativeParentTraversal_RaisesScaffoldError(self) -> None:
        # Arrange
        workspace_dir = self._create_temp_dir()
        traversal_paths = ["../secret.txt"]

        # Act & Assert
        with self.assertRaises(ScaffoldError):
            capture_snapshot(workspace_dir, traversal_paths)

    def test_CaptureSnapshot_AbsolutePath_RaisesScaffoldError(self) -> None:
        # Arrange
        workspace_dir = self._create_temp_dir()
        absolute_paths = ["/etc/hosts"]

        # Act & Assert
        with self.assertRaises(ScaffoldError):
            capture_snapshot(workspace_dir, absolute_paths)

    def test_CaptureSnapshot_EmptyRelPath_RaisesScaffoldError(self) -> None:
        # Arrange
        workspace_dir = self._create_temp_dir()
        empty_paths = [""]

        # Act & Assert
        with self.assertRaises(ScaffoldError):
            capture_snapshot(workspace_dir, empty_paths)

    def test_CaptureSnapshot_SymlinkEscapingWorkspace_RaisesScaffoldError(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        workspace_dir = root / "workspace"
        workspace_dir.mkdir()
        outside_file = root / "outside-secret.txt"
        outside_file.write_text("secret\n", encoding="utf-8")
        (workspace_dir / "escape.txt").symlink_to(outside_file)
        symlink_paths = ["escape.txt"]

        # Act & Assert
        with self.assertRaises(ScaffoldError):
            capture_snapshot(workspace_dir, symlink_paths)


class TestStagedWorkspaceCleanup(_ScaffoldFixtureMixin, unittest.TestCase):
    """Verify staged workspace cleanup with locked permissions and idempotency."""

    def test_StagedWorkspaceCleanup_Chmod000FileAndChmod500Dir_RemovesRunRootCompletely(self) -> None:
        # Arrange
        case, repo_root, base_tmp, host_home = self._make_stage_inputs(
            "#!/usr/bin/env bash\n"
            "set -eu\n"
            "mkdir -p locked_dir\n"
            "printf 'locked\\n' > locked_dir/secret.txt\n"
            "chmod 000 locked_dir/secret.txt\n"
            "chmod 500 locked_dir\n"
        )
        staged = stage_workspace(
            case,
            repo_root=repo_root,
            base_tmp=base_tmp,
            host_home=host_home,
        )
        run_root = staged.run_root
        expected_exists = False

        # Act
        staged.cleanup()

        # Assert
        self.assertEqual(run_root.exists(), expected_exists)

    def test_StagedWorkspaceCleanup_CalledTwice_IsIdempotent(self) -> None:
        # Arrange
        case, repo_root, base_tmp, host_home = self._make_stage_inputs(
            "#!/usr/bin/env bash\nset -eu\n"
        )
        staged = stage_workspace(
            case,
            repo_root=repo_root,
            base_tmp=base_tmp,
            host_home=host_home,
        )
        run_root = staged.run_root
        staged.cleanup()
        expected_exists = False

        # Act
        staged.cleanup()

        # Assert
        self.assertEqual(run_root.exists(), expected_exists)


if __name__ == "__main__":
    unittest.main()
