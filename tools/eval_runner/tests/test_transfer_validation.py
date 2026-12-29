"""Unit tests for tools/eval_runner/transfer_validation.py."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tools.eval_runner.transfer_validation import (
    DEFAULT_MAX_SKILL_LINES,
    validate_candidate_skill,
)


def _write_lines_skill(path: Path, line_count: int, *, trailing_newline: bool = True) -> None:
    """Write a clean candidate skill file with the requested line count."""
    lines = [f"Instruction line {idx + 1}: keep steps concise." for idx in range(line_count)]
    content = "\n".join(lines) + ("\n" if trailing_newline and line_count > 0 else "")
    path.write_text(content, encoding="utf-8")


def _write_tree_file(root: Path, rel_path: str, content: str) -> None:
    """Write content to root/rel_path, creating parent directories."""
    target = root / rel_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


class TestValidateCandidateSkill(unittest.TestCase):
    """Tests for validate_candidate_skill."""

    def test_ValidateCandidateSkill_ExactDefaultMaxLinesWithTrailingNewline_PassesValidation(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            skill_path = Path(tmp) / "SKILL.md"
            _write_lines_skill(skill_path, DEFAULT_MAX_SKILL_LINES, trailing_newline=True)
            expected_passed = True
            expected_reasons: tuple[str, ...] = ()
            expected_line_count = DEFAULT_MAX_SKILL_LINES

            # Act
            result = validate_candidate_skill(skill_path)

            # Assert
            self.assertEqual(result.passed, expected_passed)
            self.assertEqual(result.reasons, expected_reasons)
            self.assertEqual(result.line_count, expected_line_count)

    def test_ValidateCandidateSkill_ExceedsDefaultMaxLines_RejectsWithReasons(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            skill_path = Path(tmp) / "SKILL.md"
            over_limit_lines = DEFAULT_MAX_SKILL_LINES + 1
            _write_lines_skill(skill_path, over_limit_lines, trailing_newline=True)
            expected_passed = False
            expected_min_reasons = 0
            expected_line_count = over_limit_lines

            # Act
            result = validate_candidate_skill(skill_path)

            # Assert
            self.assertEqual(result.passed, expected_passed)
            self.assertGreater(len(result.reasons), expected_min_reasons)
            self.assertEqual(result.line_count, expected_line_count)

    def test_ValidateCandidateSkill_ThirtyLineSkillExceedingCustomMaxLines_RejectsWithReasons(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            skill_path = Path(tmp) / "SKILL.md"
            skill_lines = 30
            custom_max_lines = 20
            _write_lines_skill(skill_path, skill_lines)
            expected_passed = False
            expected_min_reasons = 0
            expected_line_count = skill_lines

            # Act
            result = validate_candidate_skill(skill_path, max_lines=custom_max_lines)

            # Assert
            self.assertEqual(result.passed, expected_passed)
            self.assertGreater(len(result.reasons), expected_min_reasons)
            self.assertEqual(result.line_count, expected_line_count)

    def test_ValidateCandidateSkill_ThirtyLineSkillMatchingCustomMaxLines_PassesValidation(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            skill_path = Path(tmp) / "SKILL.md"
            skill_lines = 30
            custom_max_lines = 30
            _write_lines_skill(skill_path, skill_lines)
            expected_passed = True
            expected_reasons: tuple[str, ...] = ()
            expected_line_count = skill_lines

            # Act
            result = validate_candidate_skill(skill_path, max_lines=custom_max_lines)

            # Assert
            self.assertEqual(result.passed, expected_passed)
            self.assertEqual(result.reasons, expected_reasons)
            self.assertEqual(result.line_count, expected_line_count)

    def test_ValidateCandidateSkill_NonPositiveMaxLines_RaisesValueError(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            skill_path = Path(tmp) / "SKILL.md"
            _write_lines_skill(skill_path, 5)
            invalid_limits = (0, -1)

            for invalid_limit in invalid_limits:
                with self.subTest(max_lines=invalid_limit):
                    # Act & Assert
                    with self.assertRaises(ValueError):
                        validate_candidate_skill(skill_path, max_lines=invalid_limit)

    def test_ValidateCandidateSkill_ExternalHttpOrHttpsUrl_RejectsWithReasons(self) -> None:
        url_cases = (
            "Check http://example.com/guide for details.\n",
            "Check HTTPS://example.com/guide for details.\n",
        )
        for skill_text in url_cases:
            with self.subTest(skill_text=skill_text.strip()):
                with tempfile.TemporaryDirectory() as tmp:
                    # Arrange
                    skill_path = Path(tmp) / "SKILL.md"
                    skill_path.write_text(skill_text, encoding="utf-8")
                    expected_passed = False
                    expected_min_reasons = 0

                    # Act
                    result = validate_candidate_skill(skill_path)

                    # Assert
                    self.assertEqual(result.passed, expected_passed)
                    self.assertGreater(len(result.reasons), expected_min_reasons)

    def test_ValidateCandidateSkill_CurlOrWgetCommand_RejectsWithReasons(self) -> None:
        command_cases = (
            "Fetch using curl -s /tmp/input.txt\n",
            "Fetch using /usr/bin/curl -O artifact.tar.gz\n",
            "Fetch using WGET -q artifact.tar.gz\n",
        )
        for skill_text in command_cases:
            with self.subTest(skill_text=skill_text.strip()):
                with tempfile.TemporaryDirectory() as tmp:
                    # Arrange
                    skill_path = Path(tmp) / "SKILL.md"
                    skill_path.write_text(skill_text, encoding="utf-8")
                    expected_passed = False
                    expected_min_reasons = 0

                    # Act
                    result = validate_candidate_skill(skill_path)

                    # Assert
                    self.assertEqual(result.passed, expected_passed)
                    self.assertGreater(len(result.reasons), expected_min_reasons)

    def test_ValidateCandidateSkill_ProseAndLibraryWordsWithoutFetchCommand_PassesValidation(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            skill_path = Path(tmp) / "SKILL.md"
            skill_text = (
                "Link against libcurl when building native extensions.\n"
                "Avoid curling lines in the widget layout helper.\n"
            )
            skill_path.write_text(skill_text, encoding="utf-8")
            expected_passed = True
            expected_reasons: tuple[str, ...] = ()

            # Act
            result = validate_candidate_skill(skill_path)

            # Assert
            self.assertEqual(result.passed, expected_passed)
            self.assertEqual(result.reasons, expected_reasons)

    def test_ValidateCandidateSkill_EmbeddedModifiedReferenceFile_RejectsWithReasons(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            root = Path(tmp)
            starter_dir = root / "starter"
            reference_dir = root / "reference"
            skill_path = root / "SKILL.md"
            modified_content = "def solve(value: int) -> int:\n    return value * 2\n"
            _write_tree_file(
                starter_dir,
                "src/helper.py",
                "def solve(value: int) -> int:\n    return 0\n",
            )
            _write_tree_file(reference_dir, "src/helper.py", modified_content)
            skill_path.write_text(
                f"# Skill\n\n```python\n{modified_content}```\n",
                encoding="utf-8",
            )
            expected_passed = False
            expected_min_reasons = 0

            # Act
            result = validate_candidate_skill(
                skill_path,
                reference_dir=reference_dir,
                starter_dir=starter_dir,
            )

            # Assert
            self.assertEqual(result.passed, expected_passed)
            self.assertGreater(len(result.reasons), expected_min_reasons)

    def test_ValidateCandidateSkill_EmbeddedNewReferenceFile_RejectsWithReasons(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            root = Path(tmp)
            starter_dir = root / "starter"
            reference_dir = root / "reference"
            skill_path = root / "SKILL.md"
            starter_dir.mkdir(parents=True, exist_ok=True)
            new_solution = "def answer() -> str:\n    return 'verbatim-solution'\n"
            _write_tree_file(reference_dir, "src/solution.py", new_solution)
            skill_path.write_text(
                f"Copy this file verbatim:\n\n{new_solution}",
                encoding="utf-8",
            )
            expected_passed = False
            expected_min_reasons = 0

            # Act
            result = validate_candidate_skill(
                skill_path,
                reference_dir=reference_dir,
                starter_dir=starter_dir,
            )

            # Assert
            self.assertEqual(result.passed, expected_passed)
            self.assertGreater(len(result.reasons), expected_min_reasons)

    def test_ValidateCandidateSkill_GitMetadataEmptyFilesAndUnchangedStarter_PassesValidation(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            root = Path(tmp)
            starter_dir = root / "starter"
            reference_dir = root / "reference"
            skill_path = root / "SKILL.md"
            git_head_text = "ref: refs/heads/main\n"
            unchanged_text = "def starter_stub() -> int:\n    return 1\n"
            _write_tree_file(starter_dir, "pkg/unchanged.py", unchanged_text)
            _write_tree_file(reference_dir, "pkg/unchanged.py", unchanged_text)
            _write_tree_file(reference_dir, ".git/HEAD", git_head_text)
            _write_tree_file(reference_dir, ".gitkeep", "")
            _write_tree_file(reference_dir, "pkg/__init__.py", "   \n\t\n")
            _write_tree_file(
                reference_dir,
                "pkg/solution.py",
                "def hidden_solution() -> int:\n    return 99\n",
            )
            skill_path.write_text(
                f"Ignore git metadata ({git_head_text.strip()}) and keep:\n{unchanged_text}",
                encoding="utf-8",
            )
            expected_passed = True
            expected_reasons: tuple[str, ...] = ()

            # Act
            result = validate_candidate_skill(
                skill_path,
                reference_dir=reference_dir,
                starter_dir=starter_dir,
            )

            # Assert
            self.assertEqual(result.passed, expected_passed)
            self.assertEqual(result.reasons, expected_reasons)

    def test_ValidateCandidateSkill_MissingSkillPath_RaisesOSError(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            missing_skill_path = Path(tmp) / "missing" / "SKILL.md"

            # Act & Assert
            with self.assertRaises(OSError):
                validate_candidate_skill(missing_skill_path)
