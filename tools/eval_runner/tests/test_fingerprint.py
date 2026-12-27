"""Unit tests for the eval runner configuration fingerprint."""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import socket
import tempfile
import unittest
from pathlib import Path
from typing import Any

from tools.eval_runner.contracts import CaseSpec
from tools.eval_runner.fingerprint import (
    build_fingerprint,
    diff_fingerprints,
    digest,
    hash_tree,
    merge_fingerprints,
)
from tools.eval_runner.judges import JudgeError

DIGEST_RE = re.compile(r"^sha256:[0-9a-f]{64}$")
GOLDEN_PAYLOAD_DIGEST = (
    "sha256:d6d3131b0e29f299b8baa92a4dd4b4226b325463dff8c2c672742f9bc3868cf9"
)
GOLDEN_TREE_DIGEST = (
    "sha256:33b7f20d281bbe208d22753ca657df303e6eeca188dff50cf9efd427ddbb9140"
)
EMPTY_MAPPING_DIGEST = (
    "sha256:44136fa355b3678a1146ad16f7e8649e94fb4fc21fe77e8310c060f61caaff8a"
)
NON_ASCII_TREE_DIGEST = (
    "sha256:64e24d0611a65f785c0ea00d0c1720fa495649b7ac769750ed8165e0e8f30cb1"
)
DANGLING_LINK_DIGEST = (
    "sha256:8807b00766c6458fec86b9055b7973bf6141df5683590fd1a7815dda137a922e"
)
OPENCODE_CONFIG_SHA256 = (
    "6f39480b93bd351dc32b494eb82a5d5ad422b65f65b56450c49c0448676146f3"
)
DEFAULT_TIMEOUT_SECONDS = 120


def _sha_hex(data: bytes) -> str:
    """Return the sha256 hex digest of raw bytes."""
    return hashlib.sha256(data).hexdigest()


def _write(path: Path, data: bytes) -> None:
    """Write bytes to path, creating parent folders."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def _at(value: Any, *keys: str) -> Any:
    """Return the nested value under keys, or None when a level is missing."""
    for key in keys:
        if not isinstance(value, dict):
            return None
        value = value.get(key)
    return value


def _keys(value: Any) -> list[str] | None:
    """Return the sorted keys of a mapping, or None when value is not a mapping."""
    return sorted(value) if isinstance(value, dict) else None


class _TempFixtureMixin:
    """Helpers for isolated temporary folders and a small repository layout."""

    def _create_temp_dir(self) -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return Path(tmp.name)

    def _make_repo(self, root: Path) -> None:
        """Create the repo files that feed the skill, case and grader entries."""
        _write(root / "skills" / "demo" / "SKILL.md", b"skill v1\n")
        _write(root / "tools" / "two_edit_runner" / "run.sh", b"echo run\n")
        _write(root / "README.md", b"readme v1\n")
        _write(root / "evals" / "alpha" / "prompt.md", b"prompt v1\n")
        _write(root / "evals" / "alpha" / "scaffold.sh", b"true\n")
        _write(root / "evals" / "alpha" / "graders" / "g1.md", b"grader v1\n")

    def _make_case(self, case_dir: str, name: str = "alpha") -> CaseSpec:
        """Build a CaseSpec pointing at case_dir."""
        return CaseSpec(
            name=name,
            schema_version="1.0",
            case_dir=case_dir,
            scaffold_script="scaffold.sh",
            prompt="prompt.md",
            max_turns=5,
            allowed_tools=("Read",),
            graders=(),
        )

    def _build(
        self,
        repo: Path,
        *,
        cases: tuple[CaseSpec, ...] = (),
        harness_models: dict[str, str | None] | None = None,
        judge: str = "none",
        judge_model: str | None = None,
        judge_url: str | None = None,
        timeout: int = DEFAULT_TIMEOUT_SECONDS,
        opencode_config: Path | None = None,
        env: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Call build_fingerprint with a plain env dict that names an empty HOME."""
        if env is None:
            env = {"HOME": str(self._create_temp_dir())}
        return build_fingerprint(
            repo_root=repo,
            cases=list(cases),
            harness_models=harness_models if harness_models is not None else {},
            judge=judge,
            judge_model=judge_model,
            timeout_seconds=timeout,
            opencode_config=opencode_config,
            env=env,
            judge_url=judge_url,
        )

    def _assert_digest(self, value: Any) -> None:
        """Assert value is a sha256 digest string in the fingerprint format."""
        self.assertRegex(str(value), DIGEST_RE)


class HashingTests(_TempFixtureMixin, unittest.TestCase):
    """Golden hashes and tree hashing rules."""

    def test_Digest_GoldenPayload_MatchesLiteral(self) -> None:
        # Arrange
        payload = {"b": 2, "a": "caf\u00e9"}
        # Act
        result = digest(payload)
        # Assert
        self.assertEqual(result, GOLDEN_PAYLOAD_DIGEST)

    def test_Digest_EmptyMapping_MatchesLiteral(self) -> None:
        # Arrange
        payload: dict[str, str] = {}
        # Act
        result = digest(payload)
        # Assert
        self.assertEqual(result, EMPTY_MAPPING_DIGEST)

    def test_HashTree_GoldenTree_MatchesLiteral(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        _write(root / "a.txt", b"one")
        _write(root / "sub" / "b.txt", b"two")
        # Act
        result = hash_tree(root)
        # Assert
        self.assertEqual(result, GOLDEN_TREE_DIGEST)

    def test_HashTree_ContentChanged_ChangesDigest(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        _write(root / "a.txt", b"one")
        before = hash_tree(root)
        self._assert_digest(before)
        # Act
        _write(root / "a.txt", b"one changed")
        after = hash_tree(root)
        # Assert
        self.assertNotEqual(after, before)

    def test_HashTree_FileRenamed_ChangesDigest(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        _write(root / "a.txt", b"one")
        before = hash_tree(root)
        self._assert_digest(before)
        # Act
        os.rename(root / "a.txt", root / "renamed.txt")
        after = hash_tree(root)
        # Assert
        self.assertNotEqual(after, before)

    def test_HashTree_IgnoredNames_LeaveDigestUnchanged(self) -> None:
        # Arrange
        clean = self._create_temp_dir()
        noisy = self._create_temp_dir()
        _write(clean / "a.txt", b"one")
        _write(noisy / "a.txt", b"one")
        _write(noisy / "__pycache__" / "mod.cpython-312.pyc", b"bytecode")
        _write(noisy / "stale.pyc", b"bytecode")
        _write(noisy / ".DS_Store", b"finder")
        _write(noisy / "node_modules" / "pkg" / "index.js", b"module.exports = 1")
        expected = hash_tree(clean)
        self._assert_digest(expected)
        # Act
        result = hash_tree(noisy)
        # Assert
        self.assertEqual(result, expected)

    def test_HashTree_SymlinkedFile_HashesTargetBytes(self) -> None:
        # Arrange
        real_root = self._create_temp_dir()
        link_root = self._create_temp_dir()
        target = self._create_temp_dir()
        _write(target / "real.txt", b"linked bytes")
        os.symlink(target / "real.txt", link_root / "link.txt")
        _write(real_root / "link.txt", b"linked bytes")
        expected = hash_tree(real_root)
        self._assert_digest(expected)
        # Act
        result = hash_tree(link_root)
        # Assert
        self.assertEqual(result, expected)

    def test_HashTree_SymlinkedFolder_HashesTargetFiles(self) -> None:
        # Arrange
        real_root = self._create_temp_dir()
        link_root = self._create_temp_dir()
        target = self._create_temp_dir()
        _write(target / "dir" / "f.txt", b"folder bytes")
        os.symlink(target / "dir", link_root / "linked")
        _write(real_root / "linked" / "f.txt", b"folder bytes")
        expected = hash_tree(real_root)
        self._assert_digest(expected)
        # Act
        result = hash_tree(link_root)
        # Assert
        self.assertEqual(result, expected)

    def test_HashTree_SymlinkLoop_Terminates(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        _write(root / "a.txt", b"one")
        os.symlink(root, root / "loop")
        # Act
        first = hash_tree(root)
        second = hash_tree(root)
        # Assert
        self._assert_digest(first)
        self.assertEqual(second, first)

    def test_HashTree_BrokenSymlink_RecordsLinkTarget(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        os.symlink("missing.txt", root / "dangling")
        # Act
        result = hash_tree(root)
        # Assert
        self.assertEqual(result, DANGLING_LINK_DIGEST)

    def test_HashTree_MissingRoot_EqualsEmptyDigest(self) -> None:
        # Arrange
        missing = self._create_temp_dir() / "does-not-exist"
        # Act
        result = hash_tree(missing)
        # Assert
        self.assertEqual(result, EMPTY_MAPPING_DIGEST)

    def test_HashTree_SpacedAndNonAsciiNames_MatchLiteral(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        name = "caf\u00e9 file.txt"
        _write(root / "my dir" / name, b"x")
        # Act
        result = hash_tree(root)
        # Assert
        self.assertEqual(result, NON_ASCII_TREE_DIGEST)

    def test_HashTree_NonRegularFiles_AreSkipped(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        plain = self._create_temp_dir()
        _write(root / "a.txt", b"one")
        _write(plain / "a.txt", b"one")
        expected = hash_tree(plain)
        self._assert_digest(expected)
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.addCleanup(sock.close)
        sock.bind(str(root / "control.sock"))
        # Act
        result = hash_tree(root)
        # Assert
        self.assertEqual(result, expected)

    def test_HashTree_SelfLoopingLink_RecordsLinkTarget(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        _write(root / "a.txt", b"one")
        os.symlink("loop", root / "loop")
        expected = digest({"a.txt": _sha_hex(b"one"), "loop": "link:loop"})
        # Act
        try:
            result = hash_tree(root)
        except OSError as error:
            self.fail(f"hash_tree raised {error!r} for a self-looping link")
        # Assert
        self.assertEqual(result, expected)

    def test_HashTree_LinkThroughFile_RecordsLinkTarget(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        _write(root / "f.txt", b"one")
        os.symlink("f.txt/x", root / "l")
        expected = digest({"f.txt": _sha_hex(b"one"), "l": "link:f.txt/x"})
        # Act
        try:
            result = hash_tree(root)
        except OSError as error:
            self.fail(f"hash_tree raised {error!r} for a link through a file")
        # Assert
        self.assertEqual(result, expected)

    def test_HashTree_FileNamedNodeModules_IsHashed(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        _write(root / "a.txt", b"one")
        _write(root / "node_modules", b"module bytes")
        expected = digest(
            {"a.txt": _sha_hex(b"one"), "node_modules": _sha_hex(b"module bytes")}
        )
        # Act
        result = hash_tree(root)
        # Assert
        self.assertEqual(result, expected)

    def test_HashTree_FileNamedPycache_IsHashed(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        _write(root / "a.txt", b"one")
        _write(root / "__pycache__", b"cache bytes")
        expected = digest(
            {"a.txt": _sha_hex(b"one"), "__pycache__": _sha_hex(b"cache bytes")}
        )
        # Act
        result = hash_tree(root)
        # Assert
        self.assertEqual(result, expected)

    def test_HashTree_FolderNamedPyc_IsHashedWithFiles(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        _write(root / "a.txt", b"one")
        _write(root / "x.pyc" / "inner.txt", b"inner bytes")
        expected = digest(
            {"a.txt": _sha_hex(b"one"), "x.pyc/inner.txt": _sha_hex(b"inner bytes")}
        )
        # Act
        result = hash_tree(root)
        # Assert
        self.assertEqual(result, expected)

    def test_HashTree_FolderNamedDsStore_IsHashedWithFiles(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        _write(root / "a.txt", b"one")
        _write(root / ".DS_Store" / "inner.txt", b"inner bytes")
        expected = digest(
            {
                "a.txt": _sha_hex(b"one"),
                ".DS_Store/inner.txt": _sha_hex(b"inner bytes"),
            }
        )
        # Act
        result = hash_tree(root)
        # Assert
        self.assertEqual(result, expected)


class BuildFingerprintTests(_TempFixtureMixin, unittest.TestCase):
    """Shape, skill, case, grader, judge and harness fields of build_fingerprint."""

    def test_BuildFingerprint_JudgeNone_HasExactShape(self) -> None:
        # Arrange
        repo = self._create_temp_dir()
        self._make_repo(repo)
        # Act
        fp = self._build(repo, timeout=90)  # explicit non-default timeout
        # Assert
        self.assertEqual(_keys(fp), ["cases", "global", "harnesses"])
        self.assertEqual(_keys(_at(fp, "global")), ["judge", "skill", "timeout"])
        self.assertEqual(_at(fp, "global", "timeout"), 90)
        self._assert_digest(_at(fp, "global", "skill"))
        self.assertEqual(_at(fp, "harnesses"), {})
        self.assertEqual(_at(fp, "cases"), {})

    def test_BuildFingerprint_SkillsFileAndRunnerEdited_ChangesSkillDigest(self) -> None:
        # Arrange
        repo = self._create_temp_dir()
        self._make_repo(repo)
        before = self._build(repo)
        self._assert_digest(_at(before, "global", "skill"))
        # Act
        _write(repo / "skills" / "demo" / "SKILL.md", b"skill v2\n")
        after_skill = self._build(repo)
        _write(repo / "tools" / "two_edit_runner" / "run.sh", b"echo changed\n")
        after_runner = self._build(repo)
        # Assert
        self.assertNotEqual(
            _at(after_skill, "global", "skill"), _at(before, "global", "skill")
        )
        self.assertNotEqual(
            _at(after_runner, "global", "skill"), _at(after_skill, "global", "skill")
        )

    def test_BuildFingerprint_UnrelatedReadmeEdited_KeepsSkillDigest(self) -> None:
        # Arrange
        repo = self._create_temp_dir()
        self._make_repo(repo)
        before = self._build(repo)
        self._assert_digest(_at(before, "global", "skill"))
        # Act
        _write(repo / "README.md", b"readme v2\n")
        after = self._build(repo)
        # Assert
        self.assertEqual(_at(after, "global", "skill"), _at(before, "global", "skill"))

    def test_BuildFingerprint_GraderEdited_ChangesGraderOnly(self) -> None:
        # Arrange
        repo = self._create_temp_dir()
        self._make_repo(repo)
        case = self._make_case(str(repo / "evals" / "alpha"))
        before = self._build(repo, cases=(case,))
        self._assert_digest(_at(before, "cases", "alpha", "grader"))
        self._assert_digest(_at(before, "cases", "alpha", "case"))
        # Act
        _write(repo / "evals" / "alpha" / "graders" / "g1.md", b"grader v2\n")
        after = self._build(repo, cases=(case,))
        # Assert
        self.assertNotEqual(
            _at(after, "cases", "alpha", "grader"),
            _at(before, "cases", "alpha", "grader"),
        )
        self.assertEqual(
            _at(after, "cases", "alpha", "case"),
            _at(before, "cases", "alpha", "case"),
        )

    def test_BuildFingerprint_PromptEdited_ChangesCaseOnly(self) -> None:
        # Arrange
        repo = self._create_temp_dir()
        self._make_repo(repo)
        case = self._make_case(str(repo / "evals" / "alpha"))
        before = self._build(repo, cases=(case,))
        self._assert_digest(_at(before, "cases", "alpha", "case"))
        self._assert_digest(_at(before, "cases", "alpha", "grader"))
        # Act
        _write(repo / "evals" / "alpha" / "prompt.md", b"prompt v2\n")
        after = self._build(repo, cases=(case,))
        # Assert
        self.assertNotEqual(
            _at(after, "cases", "alpha", "case"),
            _at(before, "cases", "alpha", "case"),
        )
        self.assertEqual(
            _at(after, "cases", "alpha", "grader"),
            _at(before, "cases", "alpha", "grader"),
        )

    def test_BuildFingerprint_RelativeCaseDir_ResolvesAgainstRepoRoot(self) -> None:
        # Arrange
        repo = self._create_temp_dir()
        self._make_repo(repo)
        relative_case = self._make_case("evals/alpha")
        absolute_case = self._make_case(str(repo / "evals" / "alpha"))
        # Act
        relative_fp = self._build(repo, cases=(relative_case,))
        absolute_fp = self._build(repo, cases=(absolute_case,))
        # Assert
        self._assert_digest(_at(relative_fp, "cases", "alpha", "case"))
        self.assertEqual(
            _at(relative_fp, "cases", "alpha"),
            _at(absolute_fp, "cases", "alpha"),
        )

    def test_BuildFingerprint_JudgeNone_HasNoJudgeModel(self) -> None:
        # Arrange
        repo = self._create_temp_dir()
        self._make_repo(repo)
        # Act
        fp = self._build(repo, judge="none", judge_model=None)
        # Assert
        self.assertEqual(_at(fp, "global", "judge"), "none")
        self.assertEqual(_keys(_at(fp, "global")), ["judge", "skill", "timeout"])

    def test_BuildFingerprint_JudgeClaudeNoModel_RecordsDefaultHaiku(self) -> None:
        # Arrange
        repo = self._create_temp_dir()
        self._make_repo(repo)
        expected_model = "haiku"
        # Act
        fp = self._build(repo, judge="claude", judge_model=None)
        # Assert
        self.assertEqual(_at(fp, "global", "judge"), "claude")
        self.assertEqual(_at(fp, "global", "judge_model"), expected_model)

    def test_BuildFingerprint_JudgeAgyNoModel_RecordsDefaultHydrogen(self) -> None:
        # Arrange
        repo = self._create_temp_dir()
        self._make_repo(repo)
        expected_model = "Gemini 4 Hydrogen (Low)"
        # Act
        fp = self._build(repo, judge="agy", judge_model=None)
        # Assert
        self.assertEqual(_at(fp, "global", "judge"), "agy")
        self.assertEqual(_at(fp, "global", "judge_model"), expected_model)

    def test_BuildFingerprint_HarnessModelUnset_IsOmitted(self) -> None:
        # Arrange
        repo = self._create_temp_dir()
        self._make_repo(repo)
        # Act
        fp = self._build(repo, harness_models={"claude": None, "opencode": "m-1"})
        # Assert
        self.assertEqual(_at(fp, "harnesses", "claude"), {})
        self.assertEqual(_at(fp, "harnesses", "opencode"), {"model": "m-1"})

    def test_BuildFingerprint_ClaudeEnvVariables_EachRecorded(self) -> None:
        # Arrange
        repo = self._create_temp_dir()
        self._make_repo(repo)
        env = {
            "HOME": str(self._create_temp_dir()),
            "ANTHROPIC_MODEL": "env-model-x",
            "CLAUDE_CODE_EFFORT_LEVEL": "high",
            "MAX_THINKING_TOKENS": "8000",
            "CLAUDE_CODE_MAX_OUTPUT_TOKENS": "16000",
            "CLAUDE_CODE_SUBAGENT_MODEL": "sub-model-x",
            "ANTHROPIC_DEFAULT_OPUS_MODEL": "opus-alias-x",
            "ANTHROPIC_DEFAULT_SONNET_MODEL": "sonnet-alias-x",
            "ANTHROPIC_DEFAULT_HAIKU_MODEL": "haiku-alias-x",
        }
        expected_entry = {
            "model": "sonnet",
            "env_model": "env-model-x",
            "reasoning_effort": "high",
            "max_thinking_tokens": "8000",
            "max_output_tokens": "16000",
            "subagent_model": "sub-model-x",
            "opus_alias": "opus-alias-x",
            "sonnet_alias": "sonnet-alias-x",
            "haiku_alias": "haiku-alias-x",
        }
        # Act
        fp = self._build(repo, harness_models={"claude": "sonnet"}, env=env)
        # Assert
        self.assertEqual(_at(fp, "harnesses", "claude"), expected_entry)

    def test_BuildFingerprint_EmptyClaudeEnvVariable_IsOmitted(self) -> None:
        # Arrange
        repo = self._create_temp_dir()
        self._make_repo(repo)
        env = {
            "HOME": str(self._create_temp_dir()),
            "ANTHROPIC_MODEL": "",
            "CLAUDE_CODE_EFFORT_LEVEL": "",
        }
        # Act
        fp = self._build(repo, harness_models={"claude": "sonnet"}, env=env)
        # Assert
        self.assertEqual(_at(fp, "harnesses", "claude"), {"model": "sonnet"})

    def test_BuildFingerprint_Settings_ReadsAllowlistedKeysOnly(self) -> None:
        # Arrange
        repo = self._create_temp_dir()
        self._make_repo(repo)
        home = self._create_temp_dir()
        settings = {
            "model": "opus-settings",
            "effortLevel": "high",
            "alwaysThinkingEnabled": True,
            "apiKeyHelper": "echo helper-secret-0002",
            "env": {
                "ANTHROPIC_MODEL": "env-model-s",
                "CLAUDE_CODE_SUBAGENT_MODEL": "sub-s",
                "ANTHROPIC_API_KEY": "sk-test-invented-0001",
            },
        }
        _write(home / ".claude" / "settings.json", json.dumps(settings).encode("utf-8"))
        env = {"HOME": str(home)}
        # Act
        fp = self._build(repo, harness_models={"claude": "sonnet"}, env=env)
        entry = _at(fp, "harnesses", "claude")
        # Assert
        self.assertEqual(_at(entry, "model"), "sonnet")
        self.assertEqual(_at(entry, "settings_model"), "opus-settings")
        self.assertEqual(_at(entry, "settings_effort"), "high")
        self.assertIs(_at(entry, "settings_thinking"), True)
        self.assertEqual(
            _keys(_at(entry, "settings_env")),
            ["ANTHROPIC_MODEL", "CLAUDE_CODE_SUBAGENT_MODEL"],
        )
        rendered = json.dumps(fp, sort_keys=True)
        self.assertNotIn("sk-test-invented-0001", rendered)
        self.assertNotIn("ANTHROPIC_API_KEY", rendered)
        self.assertNotIn("helper-secret-0002", rendered)
        self.assertNotIn("apiKeyHelper", rendered)

    def test_BuildFingerprint_SettingsAbsentOrUnreadable_IsSkipped(self) -> None:
        # Arrange
        repo = self._create_temp_dir()
        self._make_repo(repo)
        absent_home = self._create_temp_dir()
        broken_home = self._create_temp_dir()
        _write(broken_home / ".claude" / "settings.json", b"{not json")
        # Act
        absent_fp = self._build(
            repo,
            harness_models={"claude": "sonnet"},
            env={"HOME": str(absent_home)},
        )
        broken_fp = self._build(
            repo,
            harness_models={"claude": "sonnet"},
            env={"HOME": str(broken_home)},
        )
        # Assert
        self.assertEqual(_at(absent_fp, "harnesses", "claude"), {"model": "sonnet"})
        self.assertEqual(_at(broken_fp, "harnesses", "claude"), {"model": "sonnet"})

    def test_BuildFingerprint_OpencodeConfig_HashRecorded(self) -> None:
        # Arrange
        repo = self._create_temp_dir()
        self._make_repo(repo)
        config_dir = self._create_temp_dir()
        config_path = config_dir / "opencode.json"
        _write(config_path, b"config-bytes")
        # Act
        fp = self._build(
            repo,
            harness_models={"opencode": None},
            opencode_config=config_path,
        )
        # Assert
        self.assertEqual(
            _at(fp, "harnesses", "opencode"),
            {"opencode_config": OPENCODE_CONFIG_SHA256},
        )
        self.assertEqual(_sha_hex(b"config-bytes"), OPENCODE_CONFIG_SHA256)

    def test_BuildFingerprint_ClaudeJudge_RecordsJudgePrefixedFieldsInGlobal(self) -> None:
        # Arrange
        repo = self._create_temp_dir()
        self._make_repo(repo)
        home = self._create_temp_dir()
        _write(home / ".claude" / "settings.json", json.dumps({"effortLevel": "high"}).encode("utf-8"))
        env = {"HOME": str(home), "ANTHROPIC_DEFAULT_HAIKU_MODEL": "haiku-alias-x"}
        expected_judge_fields = {
            "judge_haiku_alias": "haiku-alias-x",
            "judge_settings_effort": "high",
        }
        # Act
        fp = self._build(repo, harness_models={"agy": None}, judge="claude", env=env)
        # Assert
        global_section = _at(fp, "global")
        for name, expected_value in expected_judge_fields.items():
            with self.subTest(field=name):
                self.assertEqual(_at(global_section, name), expected_value)

    def test_BuildFingerprint_ClaudeConfigDir_ReplacesHomeSettings(self) -> None:
        # Arrange
        repo = self._create_temp_dir()
        self._make_repo(repo)
        home = self._create_temp_dir()
        config_dir = self._create_temp_dir()
        _write(home / ".claude" / "settings.json", json.dumps({"effortLevel": "low"}).encode("utf-8"))
        _write(config_dir / "settings.json", json.dumps({"effortLevel": "high"}).encode("utf-8"))
        env = {"HOME": str(home), "CLAUDE_CONFIG_DIR": str(config_dir)}
        expected_effort = "high"
        # Act
        fp = self._build(repo, harness_models={"claude": "sonnet"}, env=env)
        # Assert
        self.assertEqual(_at(fp, "harnesses", "claude", "settings_effort"), expected_effort)

    def test_BuildFingerprint_EverySkillEntryEdited_ChangesSkillDigest(self) -> None:
        # Arrange
        repo = self._create_temp_dir()
        self._make_repo(repo)
        entry_edits = (
            (".agents", ".agents/config.md"),
            (".claude-plugin", ".claude-plugin/plugin.json"),
            (".mcp.json", ".mcp.json"),
            ("agents", "agents/reviewer.md"),
            ("commands", "commands/run.md"),
            ("hooks", "hooks/hooks.json"),
            ("opencode", "opencode/config.json"),
            ("package.json", "package.json"),
            ("scripts", "scripts/build.sh"),
            ("skills", "skills/demo/SKILL.md"),
            ("tools/two_edit_runner", "tools/two_edit_runner/run.sh"),
        )
        for _entry, relative_path in entry_edits:
            _write(repo / relative_path, b"v1\n")
        previous = self._build(repo)

        # Act & Assert
        for entry, relative_path in entry_edits:
            with self.subTest(entry=entry):
                _write(repo / relative_path, b"v2\n")
                current = self._build(repo)
                previous_skill = _at(previous, "global", "skill")
                previous = current
                self.assertNotEqual(_at(current, "global", "skill"), previous_skill)

    def test_BuildFingerprint_JudgeAgyWithClaudeSettings_HasNoJudgeSettingFields(self) -> None:
        # Arrange
        repo = self._create_temp_dir()
        self._make_repo(repo)
        home = self._create_temp_dir()
        _write(home / ".claude" / "settings.json", json.dumps({"effortLevel": "high"}).encode("utf-8"))
        env = {"HOME": str(home)}
        expected_global_keys = ["judge", "judge_model", "skill", "timeout"]

        # Act
        fp = self._build(repo, judge="agy", judge_model=None, env=env)

        # Assert
        self.assertEqual(_keys(_at(fp, "global")), expected_global_keys)

    def test_BuildFingerprint_EmptyClaudeConfigDir_FallsBackToHomeSettings(self) -> None:
        # Arrange
        repo = self._create_temp_dir()
        self._make_repo(repo)
        home = self._create_temp_dir()
        _write(home / ".claude" / "settings.json", json.dumps({"effortLevel": "low"}).encode("utf-8"))
        env = {"HOME": str(home), "CLAUDE_CONFIG_DIR": ""}
        expected_effort = "low"

        # Act
        fp = self._build(repo, harness_models={"claude": "sonnet"}, env=env)

        # Assert
        self.assertEqual(_at(fp, "harnesses", "claude", "settings_effort"), expected_effort)

    def test_BuildFingerprint_LocalJudgeWithUrlCredentials_RecordsDefaultModelAndSanitizedUrl(
        self,
    ) -> None:
        # Arrange
        repo = self._create_temp_dir()
        self._make_repo(repo)
        raw_url = "http://user:secret@127.0.0.1:8080/v1?token=abc#frag"
        expected_judge = "local"
        expected_model = "default"
        expected_url = "http://127.0.0.1:8080/v1"
        # Act
        fp = self._build(repo, judge="local", judge_url=raw_url)
        # Assert
        self.assertEqual(_at(fp, "global", "judge"), expected_judge)
        self.assertEqual(_at(fp, "global", "judge_model"), expected_model)
        self.assertEqual(_at(fp, "global", "judge_url"), expected_url)

    def test_BuildFingerprint_LocalJudgeExplicitModel_RecordsModelAndUrl(
        self,
    ) -> None:
        # Arrange
        repo = self._create_temp_dir()
        self._make_repo(repo)
        judge_url = "http://127.0.0.1:8080"
        expected_model = "local-qwen"
        expected_url = "http://127.0.0.1:8080"
        # Act
        fp = self._build(
            repo,
            judge="local",
            judge_model=expected_model,
            judge_url=judge_url,
        )
        # Assert
        self.assertEqual(_at(fp, "global", "judge_model"), expected_model)
        self.assertEqual(_at(fp, "global", "judge_url"), expected_url)

    def test_BuildFingerprint_LocalJudgeWithoutUrl_OmitsJudgeUrlAndRecordsDefaultModel(
        self,
    ) -> None:
        # Arrange
        repo = self._create_temp_dir()
        self._make_repo(repo)
        expected_keys = ["judge", "judge_model", "skill", "timeout"]
        expected_judge = "local"
        expected_model = "default"
        # Act
        fp = self._build(repo, judge="local", judge_url=None)
        global_section = _at(fp, "global")
        # Assert
        self.assertEqual(_keys(global_section), expected_keys)
        self.assertEqual(_at(global_section, "judge"), expected_judge)
        self.assertEqual(_at(global_section, "judge_model"), expected_model)

    def test_BuildFingerprint_NonLocalJudgeWithUrl_PreservesGlobalKeys(
        self,
    ) -> None:
        # Arrange
        repo = self._create_temp_dir()
        self._make_repo(repo)
        judge_url = "http://127.0.0.1:8080"
        expected_keys = {
            "none": ["judge", "skill", "timeout"],
            "claude": ["judge", "judge_model", "skill", "timeout"],
            "agy": ["judge", "judge_model", "skill", "timeout"],
        }
        # Act
        actual_keys = {
            judge_name: _keys(
                _at(
                    self._build(repo, judge=judge_name, judge_url=judge_url),
                    "global",
                )
            )
            for judge_name in expected_keys
        }
        # Assert
        self.assertEqual(actual_keys, expected_keys)

    def test_BuildFingerprint_LocalJudgeInvalidUrl_RaisesJudgeErrorWithoutCredentials(
        self,
    ) -> None:
        # Arrange
        repo = self._create_temp_dir()
        self._make_repo(repo)
        bad_url = "ftp://user:secret@127.0.0.1:8080"
        leaked_tokens = ("user:secret", "user", "secret")
        # Act & Assert
        with self.assertRaises(JudgeError) as ctx:
            self._build(repo, judge="local", judge_url=bad_url)
        message = str(ctx.exception)
        for token in leaked_tokens:
            self.assertNotIn(token, message)


class DiffFingerprintTests(_TempFixtureMixin, unittest.TestCase):
    """Field naming and one-sided rules of diff_fingerprints."""

    def test_DiffFingerprint_GlobalField_IsNamed(self) -> None:
        # Arrange
        saved = {"global": {"skill": "s", "judge": "none", "timeout": 120}}
        current = {"global": {"skill": "s", "judge": "none", "timeout": 300}}
        # Act
        result = diff_fingerprints(saved, current)
        # Assert
        self.assertEqual(result, ["timeout"])

    def test_DiffFingerprint_HarnessField_IsNamedWithHarness(self) -> None:
        # Arrange
        saved = {"harnesses": {"claude": {"model": "sonnet"}}}
        current = {"harnesses": {"claude": {"model": "opus"}}}
        # Act
        result = diff_fingerprints(saved, current)
        # Assert
        self.assertEqual(result, ["model (claude)"])

    def test_DiffFingerprint_CaseField_IsNamedWithCase(self) -> None:
        # Arrange
        saved = {"cases": {"alpha": {"case": "h1", "grader": "h2"}}}
        current = {"cases": {"alpha": {"case": "h1", "grader": "h3"}}}
        # Act
        result = diff_fingerprints(saved, current)
        # Assert
        self.assertEqual(result, ["grader (case alpha)"])

    def test_DiffFingerprint_FieldOnOneSide_IsCounted(self) -> None:
        # Arrange
        saved = {
            "global": {"skill": "s", "timeout": 120, "judge_model": "m"},
            "harnesses": {"claude": {"model": "a", "env_model": "b"}},
        }
        current = {
            "global": {"skill": "s", "timeout": 120},
            "harnesses": {"claude": {"model": "a"}},
        }
        # Act
        result = diff_fingerprints(saved, current)
        # Assert
        self.assertEqual(result, ["env_model (claude)", "judge_model"])

    def test_DiffFingerprint_HarnessOrCaseOnOneSide_IsIgnored(self) -> None:
        # Arrange
        saved = {
            "harnesses": {
                "claude": {"model": "a"},
                "opencode": {"model": "x"},
            },
            "cases": {"alpha": {"case": "h1", "grader": "h2"}},
        }
        current = {
            "harnesses": {"claude": {"model": "b"}},
            "cases": {"beta": {"case": "h9", "grader": "h8"}},
        }
        # Act
        result = diff_fingerprints(saved, current)
        # Assert
        self.assertEqual(result, ["model (claude)"])

    def test_DiffFingerprint_TemperatureUnsetVsSet_NamesTemperatureClaude(self) -> None:
        # Arrange
        saved = {"harnesses": {"claude": {"model": "m"}}}
        current = {"harnesses": {"claude": {"model": "m", "temperature": 0.2}}}
        # Act
        result = diff_fingerprints(saved, current)
        # Assert
        self.assertEqual(result, ["temperature (claude)"])

    def test_DiffFingerprint_LocalJudgeUrlChanged_NamesJudgeUrl(self) -> None:
        # Arrange
        repo = self._create_temp_dir()
        self._make_repo(repo)
        saved = self._build(repo, judge="local", judge_url="http://127.0.0.1:8080")
        current = self._build(repo, judge="local", judge_url="http://127.0.0.1:9090")
        expected_diff = ["judge_url"]
        # Act
        result = diff_fingerprints(saved, current)
        # Assert
        self.assertEqual(result, expected_diff)


class MergeFingerprintTests(unittest.TestCase):
    """Name-adding rules and non-mutation of merge_fingerprints."""

    def test_MergeFingerprint_CurrentOnlyNames_AddedAndSavedKept(self) -> None:
        # Arrange
        saved = {
            "global": {"skill": "s", "timeout": 120},
            "harnesses": {"claude": {"model": "a"}},
            "cases": {"alpha": {"case": "h1", "grader": "h2"}},
        }
        current = {
            "global": {"skill": "s", "timeout": 120},
            "harnesses": {
                "claude": {"model": "b"},
                "opencode": {"model": "x"},
            },
            "cases": {
                "alpha": {"case": "h9", "grader": "h9"},
                "beta": {"case": "h3", "grader": "h4"},
            },
        }
        expected = {
            "global": {"skill": "s", "timeout": 120},
            "harnesses": {
                "claude": {"model": "a"},
                "opencode": {"model": "x"},
            },
            "cases": {
                "alpha": {"case": "h1", "grader": "h2"},
                "beta": {"case": "h3", "grader": "h4"},
            },
        }
        # Act
        result = merge_fingerprints(saved, current)
        # Assert
        self.assertEqual(result, expected)

    def test_MergeFingerprint_Inputs_NotMutated(self) -> None:
        # Arrange
        saved = {
            "global": {"skill": "s"},
            "harnesses": {"claude": {"model": "a"}},
            "cases": {"alpha": {"case": "h1", "grader": "h2"}},
        }
        current = {
            "global": {"skill": "s"},
            "harnesses": {"opencode": {"model": "x"}},
            "cases": {"beta": {"case": "h3", "grader": "h4"}},
        }
        saved_before = copy.deepcopy(saved)
        current_before = copy.deepcopy(current)
        # Act
        result = merge_fingerprints(saved, current)
        # Assert
        self.assertIn("beta", _at(result, "cases") or {})
        self.assertEqual(saved, saved_before)
        self.assertEqual(current, current_before)


if __name__ == "__main__":
    unittest.main()
