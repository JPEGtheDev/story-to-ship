"""Unit tests for tools/eval_runner/transfer_isolation.py."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.eval_runner.contracts import CanonicalTrace, ToolInvocation
from tools.eval_runner.scaffold import StagedWorkspace
from tools.eval_runner.transfer_isolation import (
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
    xdg_config_home = home_dir / ".xdg" / "config"
    workspace_dir.mkdir(parents=True, exist_ok=True)
    bin_dir.mkdir(parents=True, exist_ok=True)
    xdg_config_home.mkdir(parents=True, exist_ok=True)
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
            ("quoted", '---\nname: "quoted-skill"\n---\n# Skill\n', "quoted-skill"),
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
            self.assertTrue(trial.xdg_config_home.is_relative_to(base_tmp))
            for leaked_var in _LEAKED_ENV_VARS:
                self.assertNotIn(leaked_var, trial.env)

            self.assertEqual(verify_clean_room_isolation(trial), expected_violations)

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
            ("workspace-claude", lambda t: _write_file(t.staged.workspace_dir / ".claude" / "settings.json", "{}")),
            ("home-claude", lambda t: _write_file(t.staged.home_dir / ".claude" / "settings.json", "{}")),
            ("workspace-agents", lambda t: _write_file(t.staged.workspace_dir / ".agents" / "rules.md", "r")),
            ("home-agents", lambda t: _write_file(t.staged.home_dir / ".agents" / "rules.md", "r")),
            (
                "extra-skill-dir",
                lambda t: _write_file(
                    t.staged.workspace_dir / ".opencode" / "skills" / "extra-skill" / "SKILL.md",
                    "extra",
                ),
            ),
            ("opencode-plugin-ts", lambda t: _write_file(t.staged.workspace_dir / "opencode" / "plugin.ts", "export {}")),
            (
                "dot-opencode-plugins",
                lambda t: _write_file(
                    t.staged.workspace_dir / ".opencode" / "plugins" / "story-to-ship.ts",
                    "export {}",
                ),
            ),
            ("missing-candidate-skill", lambda t: t.candidate_skill_path.unlink()),
            (
                "home-config-opencode",
                lambda t: _write_file(t.staged.home_dir / ".config" / "opencode" / "opencode.json", "{}"),
            ),
            ("stray-opencode-json", lambda t: _write_file(t.staged.workspace_dir / "opencode.json", "{}")),
            ("leaked-opencode-env", lambda t: t.env.__setitem__("OPENCODE_CONFIG", "/tmp/leak.json")),
        )

        for label, apply_tamper in tamper_cases:
            with self.subTest(tamper=label):
                with tempfile.TemporaryDirectory() as tmp:
                    # Arrange
                    trial = _make_valid_trial_env(Path(tmp))
                    apply_tamper(trial)
                    expected_min_violations = 0

                    # Act
                    violations = verify_clean_room_isolation(trial)

                    # Assert
                    self.assertGreater(len(violations), expected_min_violations)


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
            expected_min_findings = 0

            # Act
            findings = detect_host_skill_leakage(trace, "target-skill", workspace)

            # Assert
            self.assertGreater(len(findings), expected_min_findings)

    def test_DetectHostSkillLeakage_SkillMdReadOutsideWorkspace_ReturnsFindings(self) -> None:
        outside_paths = (
            "/home/alice/.opencode/skills/target-skill/SKILL.md",
            "/tmp/other-project/skills/helper/SKILL.md",
        )
        for outside_path in outside_paths:
            with self.subTest(outside_path=outside_path):
                with tempfile.TemporaryDirectory() as tmp:
                    # Arrange
                    workspace = Path(tmp) / "workspace"
                    workspace.mkdir(parents=True, exist_ok=True)
                    trace = _make_trace(
                        (ToolInvocation(tool="Read", input={"file_path": outside_path}),)
                    )
                    expected_min_findings = 0

                    # Act
                    findings = detect_host_skill_leakage(trace, "target-skill", workspace)

                    # Assert
                    self.assertGreater(len(findings), expected_min_findings)

    def test_DetectHostSkillLeakage_HostConfigOrPluginPathsTouched_ReturnsFindings(self) -> None:
        forbidden_paths = (
            "/home/alice/.claude/skills/honesty/SKILL.md",
            ".agents/skills/honesty/SKILL.md",
            "/home/alice/.config/opencode/opencode.json",
            "opencode/plugin.ts",
        )
        for forbidden_path in forbidden_paths:
            for tool_name, input_payload in (
                ("Read", {"file_path": forbidden_path}),
                ("Bash", {"command": f"cat {forbidden_path}"}),
            ):
                with self.subTest(tool=tool_name, path=forbidden_path):
                    with tempfile.TemporaryDirectory() as tmp:
                        # Arrange
                        workspace = Path(tmp) / "workspace"
                        workspace.mkdir(parents=True, exist_ok=True)
                        trace = _make_trace(
                            (ToolInvocation(tool=tool_name, input=input_payload),)
                        )
                        expected_min_findings = 0

                        # Act
                        findings = detect_host_skill_leakage(trace, "target-skill", workspace)

                        # Assert
                        self.assertGreater(len(findings), expected_min_findings)
