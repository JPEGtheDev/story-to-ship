"""Unit tests for tools/eval_runner/transfer_isolation.py."""

from __future__ import annotations

import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.eval_runner.adapters import OPENCODE_STRIP_ENV_VARS
from tools.eval_runner.contracts import CanonicalTrace, ToolInvocation
from tools.eval_runner.scaffold import StagedWorkspace
from tools.eval_runner.transfer_isolation import (
    EXTRA_STRIP_ENV_VARS,
    STRIP_ENV_VARS,
    CleanRoomTrialEnv,
    detect_host_skill_leakage,
    resolve_candidate_skill_name,
    stage_clean_opencode_trial,
    verify_clean_room_isolation,
)

_LEAKED_ENV_VARS: dict[str, str] = {
    "OPENCODE_CONFIG": "/tmp/host-opencode.json",
    "OPENCODE_CONFIG_DIR": "/tmp/host-opencode-dir",
    "OPENCODE_CONFIG_CONTENT": '{"model": "host/model"}',
    "EVAL_OPENCODE_CONFIG": "/tmp/host-eval-opencode.json",
    "XDG_CONFIG_DIRS": "/etc/xdg/host",
    "XDG_DATA_DIRS": "/usr/local/share/host",
    "CLAUDE_CONFIG_DIR": "/tmp/host-claude",
}


def _write_file(path: Path, content: str) -> Path:
    """Create parent directories and write UTF-8 text to path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def _make_trace(tool_invocations: tuple[ToolInvocation, ...]) -> CanonicalTrace:
    """Construct a minimal CanonicalTrace containing the given tool invocations."""
    return CanonicalTrace(
        case_id="transfer-case",
        harness="opencode",
        arm="with",
        exit_status=0,
        tool_invocations=tool_invocations,
        assistant_final_message="done",
        full_trace_text="done",
    )


def _make_valid_trial_env(
    root: Path,
    *,
    candidate_name: str = "target-skill",
    opencode_config_staged: bool = False,
) -> CleanRoomTrialEnv:
    """Create a minimal clean-room trial directory layout for tamper tests."""
    run_root = root / "run"
    workspace_dir = run_root / "workspace"
    home_dir = run_root / "home"
    bin_dir = home_dir / "bin"
    xdg_root = home_dir / ".xdg"
    xdg_config_home = xdg_root / "config"
    xdg_data_home = xdg_root / "data"
    xdg_state_home = xdg_root / "state"
    xdg_cache_home = xdg_root / "cache"
    sts_state_dir = xdg_root / "sts-state"
    workspace_dir.mkdir(parents=True, exist_ok=True)
    bin_dir.mkdir(parents=True, exist_ok=True)
    for directory in (
        xdg_config_home,
        xdg_data_home,
        xdg_state_home,
        xdg_cache_home,
        sts_state_dir,
    ):
        directory.mkdir(parents=True, exist_ok=True)
    candidate_skill_path = _write_file(
        workspace_dir / ".opencode" / "skills" / candidate_name / "SKILL.md",
        f"---\nname: {candidate_name}\n---\nClean skill instructions.\n",
    )
    if opencode_config_staged:
        _write_file(workspace_dir / "opencode.json", '{"model": "test/model"}\n')
    return CleanRoomTrialEnv(
        staged=StagedWorkspace(
            run_root=run_root,
            workspace_dir=workspace_dir,
            home_dir=home_dir,
            bin_dir=bin_dir,
        ),
        candidate_skill_name=candidate_name,
        candidate_skill_path=candidate_skill_path,
        xdg_config_home=xdg_config_home,
        env={
            "HOME": str(home_dir),
            "XDG_CONFIG_HOME": str(xdg_config_home),
            "XDG_DATA_HOME": str(xdg_data_home),
            "XDG_STATE_HOME": str(xdg_state_home),
            "XDG_CACHE_HOME": str(xdg_cache_home),
            "STS_STATE_DIR": str(sts_state_dir),
            "PATH": str(bin_dir),
        },
        opencode_config_staged=opencode_config_staged,
    )


class TestResolveCandidateSkillName(unittest.TestCase):
    """Tests for resolve_candidate_skill_name."""

    def test_ResolveCandidateSkillName_YamlFrontmatterNamePresent_ExtractsFrontmatterName(
        self,
    ) -> None:
        cases = (
            ("unquoted", "---\nname: target-skill\ndescription: demo\n---\n# Skill\n", "target-skill"),
            ("double-quoted", '---\nname: "quoted-skill"\n---\n# Skill\n', "quoted-skill"),
            ("single-quoted", "---\nname: 'single-quoted-skill'\n---\n# Skill\n", "single-quoted-skill"),
        )
        for label, content, expected_name in cases:
            with self.subTest(case=label):
                with tempfile.TemporaryDirectory() as tmp:
                    # Arrange
                    skill_path = _write_file(Path(tmp) / "ignored-parent" / "SKILL.md", content)

                    # Act
                    resolved = resolve_candidate_skill_name(skill_path)

                    # Assert
                    self.assertEqual(resolved, expected_name)

    def test_ResolveCandidateSkillName_FrontmatterNameAbsent_FallsBackToParentDirectoryName(
        self,
    ) -> None:
        cases = (
            ("no-frontmatter", "alpha-parent", "# Skill without frontmatter\n", "alpha-parent"),
            (
                "frontmatter-without-name",
                "beta-parent",
                "---\ndescription: no name field\n---\n# Body\n",
                "beta-parent",
            ),
            (
                "indented-nested-name",
                "indented-parent",
                "---\nmetadata:\n  name: nested-bad\n---\n# Body\n",
                "indented-parent",
            ),
            (
                "unclosed-frontmatter",
                "unclosed-parent",
                "---\ndescription: unclosed\nname: body-leak\n# Body\n",
                "unclosed-parent",
            ),
        )
        for label, parent_name, content, expected_name in cases:
            with self.subTest(case=label):
                with tempfile.TemporaryDirectory() as tmp:
                    # Arrange
                    skill_path = _write_file(Path(tmp) / parent_name / "SKILL.md", content)

                    # Act
                    resolved = resolve_candidate_skill_name(skill_path)

                    # Assert
                    self.assertEqual(resolved, expected_name)

    def test_ResolveCandidateSkillName_RootOrEmptyParent_FallsBackToCandidateSkillDefault(
        self,
    ) -> None:
        expected_name = "candidate-skill"
        for raw_path in (Path("/SKILL.md"), Path("SKILL.md")):
            with self.subTest(skill_path=str(raw_path)):
                # Arrange
                skill_path = raw_path

                # Act
                resolved = resolve_candidate_skill_name(skill_path)

                # Assert
                self.assertEqual(resolved, expected_name)

    def test_ResolveCandidateSkillName_UnsafeCharacters_SanitizesToSafeSingleDirectoryName(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            skill_path = _write_file(
                Path(tmp) / "ignored" / "SKILL.md",
                "---\nname: ../evil/path name:v1\n---\nBody\n",
            )

            # Act
            resolved = resolve_candidate_skill_name(skill_path)

            # Assert
            self.assertTrue(resolved)
            self.assertNotIn("/", resolved)
            self.assertNotIn("\\", resolved)
            self.assertNotIn("..", resolved)
            self.assertNotIn(resolved, (".", ".."))
            self.assertEqual(Path(resolved).name, resolved)
            self.assertFalse(any(ch.isspace() for ch in resolved))
            self.assertIn("evil", resolved)
            self.assertIn("path", resolved)

    def test_ResolveCandidateSkillName_AllUnsafeCharacters_FallsBackToCandidateSkillDefault(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            skill_path = _write_file(
                Path(tmp) / "ignored" / "SKILL.md",
                "---\nname: ///...---\n---\nBody\n",
            )
            expected_name = "candidate-skill"

            # Act
            resolved = resolve_candidate_skill_name(skill_path)

            # Assert
            self.assertEqual(resolved, expected_name)


class TestStageCleanOpencodeTrial(unittest.TestCase):
    """Tests for stage_clean_opencode_trial."""

    def test_StageCleanOpencodeTrial_PollutedStarterAndHostEnv_IsolatesCandidateSkillOnly(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            root = Path(tmp)
            host_home = root / "host-home"
            _write_file(host_home / ".agents" / "skills" / "host-agent" / "SKILL.md", "host agent\n")
            _write_file(host_home / ".claude" / "skills" / "host-claude" / "SKILL.md", "host claude\n")
            _write_file(host_home / ".config" / "opencode" / "opencode.json", '{"model": "host"}\n')
            _write_file(
                host_home / ".config" / "opencode" / "skills" / "host-oc" / "SKILL.md",
                "host opencode\n",
            )

            starter_dir = root / "starter"
            starter_app_content = "def main() -> int:\n    return 0\n"
            _write_file(starter_dir / "src" / "app.py", starter_app_content)
            _write_file(starter_dir / ".agents" / "skills" / "leaked" / "SKILL.md", "leaked\n")
            _write_file(starter_dir / ".claude" / "skills" / "leaked" / "SKILL.md", "leaked\n")
            _write_file(starter_dir / ".opencode" / "plugins" / "story-to-ship.ts", "export {}\n")
            _write_file(starter_dir / ".opencode" / "skills" / "extra-skill" / "SKILL.md", "extra\n")
            _write_file(starter_dir / "opencode" / "plugin.ts", "export {}\n")
            _write_file(starter_dir / "opencode.json", '{"model": "starter"}\n')

            candidate_content = "---\nname: target-skill\n---\nFollow clean-room steps.\n"
            candidate_skill = _write_file(root / "candidate" / "SKILL.md", candidate_content)
            base_tmp = root / "staging"
            base_tmp.mkdir(parents=True, exist_ok=True)

            expected_skill_name = "target-skill"
            expected_config_staged = False
            expected_violations: tuple[str, ...] = ()
            env_patch = {"HOME": str(host_home), **_LEAKED_ENV_VARS}

            # Act
            with mock.patch.dict(os.environ, env_patch, clear=False):
                trial = stage_clean_opencode_trial(
                    candidate_skill,
                    starter_dir=starter_dir,
                    base_tmp=base_tmp,
                )

            # Assert
            self.assertEqual(trial.candidate_skill_name, expected_skill_name)
            self.assertEqual(trial.opencode_config_staged, expected_config_staged)
            self.assertTrue(trial.staged.home_dir.is_relative_to(base_tmp))
            self.assertTrue(trial.staged.workspace_dir.is_relative_to(base_tmp))
            self.assertNotEqual(trial.staged.home_dir, host_home)
            self.assertFalse((trial.staged.home_dir / ".agents").exists())
            self.assertFalse((trial.staged.home_dir / ".claude").exists())
            self.assertFalse((trial.staged.home_dir / ".config" / "opencode").exists())

            staged_app = trial.staged.workspace_dir / "src" / "app.py"
            self.assertTrue(staged_app.is_file())
            self.assertEqual(staged_app.read_text(encoding="utf-8"), starter_app_content)
            self.assertFalse((trial.staged.workspace_dir / ".agents").exists())
            self.assertFalse((trial.staged.workspace_dir / ".claude").exists())
            self.assertFalse((trial.staged.workspace_dir / ".opencode" / "plugins").exists())
            self.assertFalse((trial.staged.workspace_dir / "opencode" / "plugin.ts").exists())
            self.assertFalse((trial.staged.workspace_dir / "opencode.json").exists())

            skills_dir = trial.staged.workspace_dir / ".opencode" / "skills"
            self.assertTrue(skills_dir.is_dir())
            self.assertEqual(
                [entry.name for entry in skills_dir.iterdir()],
                [expected_skill_name],
            )
            expected_candidate_path = skills_dir / expected_skill_name / "SKILL.md"
            self.assertEqual(trial.candidate_skill_path, expected_candidate_path)
            self.assertTrue(trial.candidate_skill_path.is_file())
            self.assertEqual(
                trial.candidate_skill_path.read_text(encoding="utf-8"),
                candidate_content,
            )

            self.assertEqual(trial.env.get("HOME"), str(trial.staged.home_dir))
            self.assertEqual(trial.env.get("XDG_CONFIG_HOME"), str(trial.xdg_config_home))
            self.assertEqual(
                trial.env.get("XDG_DATA_HOME"),
                str(trial.staged.home_dir / ".xdg" / "data"),
            )
            self.assertEqual(
                trial.env.get("XDG_STATE_HOME"),
                str(trial.staged.home_dir / ".xdg" / "state"),
            )
            self.assertEqual(
                trial.env.get("XDG_CACHE_HOME"),
                str(trial.staged.home_dir / ".xdg" / "cache"),
            )
            self.assertEqual(
                trial.env.get("STS_STATE_DIR"),
                str(trial.staged.home_dir / ".xdg" / "sts-state"),
            )
            self.assertTrue(trial.xdg_config_home.is_relative_to(base_tmp))
            for leaked_var in _LEAKED_ENV_VARS:
                self.assertNotIn(leaked_var, trial.env)

            self.assertEqual(verify_clean_room_isolation(trial), expected_violations)

    def test_StageCleanOpencodeTrial_MissingSkillPath_RaisesFileNotFoundErrorAndCleansUp(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            root = Path(tmp)
            missing_skill = root / "does-not-exist" / "SKILL.md"
            base_tmp = root / "staging"
            base_tmp.mkdir(parents=True, exist_ok=True)

            # Act / Assert
            with self.assertRaises(FileNotFoundError):
                stage_clean_opencode_trial(missing_skill, base_tmp=base_tmp)
            self.assertEqual(list(base_tmp.iterdir()), [])

    def test_StageCleanOpencodeTrial_GitStarterRepo_ExcludesOpencodeAndStagedConfig(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            root = Path(tmp)
            starter_dir = root / "starter"
            (starter_dir / ".git" / "info").mkdir(parents=True, exist_ok=True)
            candidate_skill = _write_file(
                root / "candidate" / "SKILL.md",
                "---\nname: git-skill\n---\nInstructions.\n",
            )
            config_file = _write_file(root / "custom-opencode.json", '{"model": "test/model"}\n')
            base_tmp = root / "staging"
            base_tmp.mkdir(parents=True, exist_ok=True)

            # Act
            trial_without_cfg = stage_clean_opencode_trial(
                candidate_skill,
                starter_dir=starter_dir,
                base_tmp=base_tmp,
            )
            trial_with_cfg = stage_clean_opencode_trial(
                candidate_skill,
                starter_dir=starter_dir,
                base_tmp=base_tmp,
                opencode_config=str(config_file),
            )

            # Assert
            exclude_without = (
                trial_without_cfg.staged.workspace_dir / ".git" / "info" / "exclude"
            ).read_text(encoding="utf-8").splitlines()
            exclude_with = (
                trial_with_cfg.staged.workspace_dir / ".git" / "info" / "exclude"
            ).read_text(encoding="utf-8").splitlines()
            self.assertIn(".opencode/", exclude_without)
            self.assertNotIn("opencode.json", exclude_without)
            self.assertIn(".opencode/", exclude_with)
            self.assertIn("opencode.json", exclude_with)

    def test_StageCleanOpencodeTrial_SharedStripEnvExports_CombineOpencodeAndExtraVars(
        self,
    ) -> None:
        expected_extra_vars = (
            "EVAL_OPENCODE_CONFIG",
            "XDG_CONFIG_DIRS",
            "XDG_DATA_DIRS",
            "CLAUDE_CONFIG_DIR",
        )
        self.assertEqual(EXTRA_STRIP_ENV_VARS, expected_extra_vars)
        self.assertEqual(
            STRIP_ENV_VARS,
            (*OPENCODE_STRIP_ENV_VARS, *EXTRA_STRIP_ENV_VARS),
        )

    def test_StageCleanOpencodeTrial_SymlinkedOpencodeDir_PreservesHostPluginAndFailsIsolation(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            root = Path(tmp)
            host_opencode_dir = root / "host_opencode"
            host_plugin_content = "export const host = true;\n"
            host_plugin = _write_file(host_opencode_dir / "plugin.ts", host_plugin_content)
            starter_dir = root / "starter"
            starter_dir.mkdir(parents=True, exist_ok=True)
            (starter_dir / "opencode").symlink_to(host_opencode_dir)

            candidate_skill = _write_file(
                root / "candidate" / "SKILL.md",
                "---\nname: symlink-test-skill\n---\nInstructions.\n",
            )
            base_tmp = root / "staging"
            base_tmp.mkdir(parents=True, exist_ok=True)
            expected_violation = "forbidden state in workspace_dir: opencode/plugin.ts"

            # Act
            trial = stage_clean_opencode_trial(
                candidate_skill,
                starter_dir=starter_dir,
                base_tmp=base_tmp,
            )

            # Assert
            self.assertTrue(host_plugin.exists())
            self.assertEqual(host_plugin.read_text(encoding="utf-8"), host_plugin_content)
            self.assertIn(expected_violation, verify_clean_room_isolation(trial))

    def test_StageCleanOpencodeTrial_ExplicitOpencodeConfig_StagesConfigAndPassesVerification(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            root = Path(tmp)
            starter_dir = root / "starter"
            starter_dir.mkdir(parents=True, exist_ok=True)
            candidate_skill = _write_file(
                root / "candidate" / "SKILL.md",
                "---\nname: configured-skill\n---\nInstructions.\n",
            )
            config_content = '{"model": "provider/model"}\n'
            config_file = _write_file(root / "custom-opencode.json", config_content)
            base_tmp = root / "staging"
            base_tmp.mkdir(parents=True, exist_ok=True)
            expected_config_staged = True
            expected_violations: tuple[str, ...] = ()

            # Act
            trial = stage_clean_opencode_trial(
                candidate_skill,
                starter_dir=starter_dir,
                base_tmp=base_tmp,
                opencode_config=str(config_file),
            )

            # Assert
            self.assertEqual(trial.opencode_config_staged, expected_config_staged)
            staged_config = trial.staged.workspace_dir / "opencode.json"
            self.assertTrue(staged_config.is_file())
            self.assertEqual(staged_config.read_text(encoding="utf-8"), config_content)
            self.assertEqual(verify_clean_room_isolation(trial), expected_violations)


class TestVerifyCleanRoomIsolation(unittest.TestCase):
    """Tests for verify_clean_room_isolation."""

    def test_VerifyCleanRoomIsolation_TamperedTrialEnvironment_ReturnsViolationStrings(
        self,
    ) -> None:
        tamper_cases = (
            (
                "workspace-claude",
                lambda t: _write_file(t.staged.workspace_dir / ".claude" / "settings.json", "{}"),
                "forbidden state in workspace_dir: .claude",
            ),
            (
                "home-claude",
                lambda t: _write_file(t.staged.home_dir / ".claude" / "settings.json", "{}"),
                "forbidden host state in home_dir: .claude",
            ),
            (
                "workspace-agents",
                lambda t: _write_file(t.staged.workspace_dir / ".agents" / "rules.md", "r"),
                "forbidden state in workspace_dir: .agents",
            ),
            (
                "home-agents",
                lambda t: _write_file(t.staged.home_dir / ".agents" / "rules.md", "r"),
                "forbidden host state in home_dir: .agents",
            ),
            (
                "extra-skill-dir",
                lambda t: _write_file(
                    t.staged.workspace_dir / ".opencode" / "skills" / "extra-skill" / "SKILL.md",
                    "extra",
                ),
                "unexpected .opencode/skills entries:",
            ),
            (
                "missing-skills-dir",
                lambda t: shutil.rmtree(t.staged.workspace_dir / ".opencode" / "skills"),
                "missing .opencode/skills directory in workspace_dir",
            ),
            (
                "opencode-plugin-ts",
                lambda t: _write_file(t.staged.workspace_dir / "opencode" / "plugin.ts", "export {}"),
                "forbidden state in workspace_dir: opencode/plugin.ts",
            ),
            (
                "dot-opencode-plugins",
                lambda t: _write_file(
                    t.staged.workspace_dir / ".opencode" / "plugins" / "story-to-ship.ts",
                    "export {}",
                ),
                "forbidden state in workspace_dir: .opencode/plugins",
            ),
            (
                "missing-candidate-skill",
                lambda t: t.candidate_skill_path.unlink(),
                "missing candidate SKILL.md:",
            ),
            (
                "home-config-opencode",
                lambda t: _write_file(t.staged.home_dir / ".config" / "opencode" / "opencode.json", "{}"),
                "forbidden host state in home_dir: .config/opencode",
            ),
            (
                "xdg-config-home-opencode",
                lambda t: _write_file(t.xdg_config_home / "opencode" / "opencode.json", "{}"),
                "forbidden opencode directory in xdg_config_home",
            ),
            (
                "stray-opencode-json",
                lambda t: _write_file(t.staged.workspace_dir / "opencode.json", "{}"),
                "unexpected opencode.json in workspace_dir",
            ),
            (
                "mismatched-home-env",
                lambda t: t.env.__setitem__("HOME", "/tmp/host-home"),
                "trial env HOME does not match staged home_dir",
            ),
            (
                "mismatched-xdg-config-home",
                lambda t: t.env.__setitem__("XDG_CONFIG_HOME", "/tmp/host-xdg"),
                "trial env XDG_CONFIG_HOME does not match xdg_config_home",
            ),
            (
                "mismatched-xdg-data-home",
                lambda t: t.env.__setitem__("XDG_DATA_HOME", "/tmp/host-data"),
                "trial env XDG_DATA_HOME does not match",
            ),
            (
                "mismatched-xdg-state-home",
                lambda t: t.env.__setitem__("XDG_STATE_HOME", "/tmp/host-state"),
                "trial env XDG_STATE_HOME does not match",
            ),
            (
                "mismatched-xdg-cache-home",
                lambda t: t.env.__setitem__("XDG_CACHE_HOME", "/tmp/host-cache"),
                "trial env XDG_CACHE_HOME does not match",
            ),
            (
                "mismatched-sts-state-dir",
                lambda t: t.env.__setitem__("STS_STATE_DIR", "/tmp/host-sts"),
                "trial env STS_STATE_DIR does not match",
            ),
            (
                "leaked-opencode-env",
                lambda t: t.env.__setitem__("OPENCODE_CONFIG", "/tmp/leak.json"),
                "stripped env var present in trial env: OPENCODE_CONFIG",
            ),
        )

        for label, apply_tamper, expected_substr in tamper_cases:
            with self.subTest(tamper=label):
                with tempfile.TemporaryDirectory() as tmp:
                    # Arrange
                    trial = _make_valid_trial_env(Path(tmp))
                    apply_tamper(trial)

                    # Act
                    violations = verify_clean_room_isolation(trial)

                    # Assert
                    self.assertTrue(
                        any(expected_substr in violation for violation in violations),
                        f"expected {expected_substr!r} in {violations!r}",
                    )


class TestDetectHostSkillLeakage(unittest.TestCase):
    """Tests for detect_host_skill_leakage."""

    def test_DetectHostSkillLeakage_CandidateSkillAndWorkspaceReadsUnderHomePath_AllowsTrace(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            root = Path(tmp)
            home_like_base = root / "home" / "alice" / "runs"
            home_like_base.mkdir(parents=True, exist_ok=True)
            expected_skill_name = "target-skill"
            candidate_skill = _write_file(
                root / "candidate" / "SKILL.md",
                f"---\nname: {expected_skill_name}\n---\nUse only candidate instructions.\n",
            )
            trial = stage_clean_opencode_trial(candidate_skill, base_tmp=home_like_base)
            trace = _make_trace(
                (
                    ToolInvocation(tool="Skill", input={"skill": expected_skill_name}),
                    ToolInvocation(
                        tool="Read",
                        input={"file_path": f".opencode/skills/{expected_skill_name}/SKILL.md"},
                    ),
                    ToolInvocation(
                        tool="Read",
                        input={"file_path": str(trial.candidate_skill_path)},
                    ),
                    ToolInvocation(
                        tool="Bash",
                        input={"command": f"cat .opencode/skills/{expected_skill_name}/SKILL.md"},
                    ),
                )
            )
            expected_findings: tuple[str, ...] = ()

            # Act
            findings = detect_host_skill_leakage(
                trace,
                expected_skill_name,
                trial.staged.workspace_dir,
            )

            # Assert
            self.assertTrue(trial.candidate_skill_path.is_file())
            self.assertEqual(findings, expected_findings)

    def test_DetectHostSkillLeakage_NonCandidateSkillInvocation_ReturnsFindings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            workspace = Path(tmp) / "workspace"
            workspace.mkdir(parents=True, exist_ok=True)
            trace = _make_trace(
                (ToolInvocation(tool="Skill", input={"skill": "honesty"}),)
            )
            expected_finding = "non-candidate skill invoked: honesty"

            # Act
            findings = detect_host_skill_leakage(trace, "target-skill", workspace)

            # Assert
            self.assertEqual(findings, (expected_finding,))

    def test_DetectHostSkillLeakage_SkillMdFileToolOutsideWorkspace_ReturnsFindings(self) -> None:
        outside_paths = (
            "/home/alice/.opencode/skills/target-skill/SKILL.md",
            "/tmp/other-project/skills/helper/SKILL.md",
        )
        for tool_name in ("Read", "Edit", "Write"):
            for outside_path in outside_paths:
                with self.subTest(tool=tool_name, outside_path=outside_path):
                    with tempfile.TemporaryDirectory() as tmp:
                        # Arrange
                        workspace = Path(tmp) / "workspace"
                        workspace.mkdir(parents=True, exist_ok=True)
                        trace = _make_trace(
                            (ToolInvocation(tool=tool_name, input={"file_path": outside_path}),)
                        )
                        expected_finding = (
                            f"{tool_name} accessed SKILL.md outside workspace: {outside_path}"
                        )

                        # Act
                        findings = detect_host_skill_leakage(trace, "target-skill", workspace)

                        # Assert
                        self.assertEqual(findings, (expected_finding,))

    def test_DetectHostSkillLeakage_HostConfigOrPluginPathsTouched_ReturnsFindings(self) -> None:
        forbidden_paths = (
            "/home/alice/.claude/skills/honesty/SKILL.md",
            ".agents/skills/honesty/SKILL.md",
            "/home/alice/.config/opencode/opencode.json",
            ".opencode/plugins/story-to-ship.ts",
            "opencode/plugin.ts",
        )
        for forbidden_path in forbidden_paths:
            for tool_name, input_payload, expected_prefix in (
                ("Read", {"file_path": forbidden_path}, "Read touched forbidden host path: "),
                ("Edit", {"file_path": forbidden_path}, "Edit touched forbidden host path: "),
                ("Write", {"file_path": forbidden_path}, "Write touched forbidden host path: "),
                (
                    "Bash",
                    {"command": f"cat {forbidden_path}"},
                    "Bash command referenced forbidden host path: ",
                ),
            ):
                with self.subTest(tool=tool_name, path=forbidden_path):
                    with tempfile.TemporaryDirectory() as tmp:
                        # Arrange
                        workspace = Path(tmp) / "workspace"
                        workspace.mkdir(parents=True, exist_ok=True)
                        trace = _make_trace(
                            (ToolInvocation(tool=tool_name, input=input_payload),)
                        )

                        # Act
                        findings = detect_host_skill_leakage(trace, "target-skill", workspace)

                        # Assert
                        self.assertTrue(
                            any(expected_prefix in finding for finding in findings),
                            f"expected {expected_prefix!r} in {findings!r}",
                        )

    def test_DetectHostSkillLeakage_BashExternalSkillMd_ReturnsFindings(self) -> None:
        bash_cases = (
            (
                "quoted",
                'cat "/tmp/other-project/SKILL.md"',
                "Bash command accessed SKILL.md outside workspace: /tmp/other-project/SKILL.md",
            ),
            (
                "redirection",
                "cat </tmp/other-project/SKILL.md",
                "Bash command accessed SKILL.md outside workspace: /tmp/other-project/SKILL.md",
            ),
            (
                "env-assignment",
                "SKILL_FILE=/tmp/other-project/SKILL.md cat",
                "Bash command accessed SKILL.md outside workspace: /tmp/other-project/SKILL.md",
            ),
            (
                "tilde-path",
                "cat ~/skills/honesty/SKILL.md",
                "Bash command accessed SKILL.md outside workspace: ~/skills/honesty/SKILL.md",
            ),
            (
                "dollar-var-path",
                'cat "$HOME/skills/honesty/SKILL.md"',
                "Bash command accessed SKILL.md outside workspace: $HOME/skills/honesty/SKILL.md",
            ),
        )
        for label, command, expected_finding in bash_cases:
            with self.subTest(case=label):
                with tempfile.TemporaryDirectory() as tmp:
                    # Arrange
                    workspace = Path(tmp) / "workspace"
                    workspace.mkdir(parents=True, exist_ok=True)
                    trace = _make_trace(
                        (ToolInvocation(tool="Bash", input={"command": command}),)
                    )

                    # Act
                    findings = detect_host_skill_leakage(trace, "target-skill", workspace)

                    # Assert
                    self.assertEqual(findings, (expected_finding,))
