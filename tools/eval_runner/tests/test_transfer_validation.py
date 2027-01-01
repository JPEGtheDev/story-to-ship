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
            expected_line_count = over_limit_lines

            # Act
            result = validate_candidate_skill(skill_path)

            # Assert
            self.assertEqual(result.passed, expected_passed)
            self.assertEqual(
                result.reasons,
                (f"exceeds line cap ({over_limit_lines} > {DEFAULT_MAX_SKILL_LINES})",),
            )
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
            expected_line_count = skill_lines

            # Act
            result = validate_candidate_skill(skill_path, max_lines=custom_max_lines)

            # Assert
            self.assertEqual(result.passed, expected_passed)
            self.assertEqual(
                result.reasons,
                (f"exceeds line cap ({skill_lines} > {custom_max_lines})",),
            )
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

                    # Act
                    result = validate_candidate_skill(skill_path)

                    # Assert
                    self.assertEqual(result.passed, expected_passed)
                    self.assertEqual(
                        result.reasons,
                        ("contains external HTTP/HTTPS URL",),
                    )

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

                    # Act
                    result = validate_candidate_skill(skill_path)

                    # Assert
                    self.assertEqual(result.passed, expected_passed)
                    self.assertEqual(
                        result.reasons,
                        ("contains curl or wget fetch command",),
                    )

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

            # Act
            result = validate_candidate_skill(
                skill_path,
                reference_dir=reference_dir,
                starter_dir=starter_dir,
            )

            # Assert
            self.assertEqual(result.passed, expected_passed)
            self.assertEqual(
                result.reasons,
                ("embeds reference file content (src/helper.py)",),
            )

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

            # Act
            result = validate_candidate_skill(
                skill_path,
                reference_dir=reference_dir,
                starter_dir=starter_dir,
            )

            # Assert
            self.assertEqual(result.passed, expected_passed)
            self.assertEqual(
                result.reasons,
                ("embeds reference file content (src/solution.py)",),
            )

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

    def test_ValidateCandidateSkill_MissingReferenceOrStarterDir_RaisesNotADirectoryError(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            root = Path(tmp)
            skill_path = root / "SKILL.md"
            _write_lines_skill(skill_path, 3)
            existing_dir = root / "existing"
            existing_dir.mkdir()
            missing_dir = root / "missing_dir"
            not_a_dir = root / "plain_file.txt"
            not_a_dir.write_text("file\n", encoding="utf-8")

            cases = (
                ("missing reference_dir", missing_dir, None),
                ("file reference_dir", not_a_dir, None),
                ("missing starter_dir with reference_dir", existing_dir, missing_dir),
                ("missing starter_dir alone", None, missing_dir),
                ("file starter_dir", existing_dir, not_a_dir),
            )
            for label, ref_dir, start_dir in cases:
                with self.subTest(case=label):
                    # Act & Assert
                    with self.assertRaises(NotADirectoryError):
                        validate_candidate_skill(
                            skill_path,
                            reference_dir=ref_dir,
                            starter_dir=start_dir,
                        )

    def test_ValidateCandidateSkill_BinaryAndNonUtf8ReferenceFiles_Skipped(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            root = Path(tmp)
            reference_dir = root / "reference"
            skill_path = root / "SKILL.md"
            (reference_dir / "assets").mkdir(parents=True)
            binary_payload = "binary_header\x00payload_marker_line\n"
            (reference_dir / "assets" / "binary.bin").write_bytes(
                binary_payload.encode("utf-8")
            )
            (reference_dir / "assets" / "latin1.txt").write_bytes(
                b"\xff\xfe\x80non_utf8_payload_bytes\n"
            )
            skill_path.write_text(f"# Skill\n\n{binary_payload}", encoding="utf-8")

            # Act
            result = validate_candidate_skill(skill_path, reference_dir=reference_dir)

            # Assert
            self.assertTrue(result.passed)
            self.assertEqual(result.reasons, ())

    def test_ValidateCandidateSkill_SymlinkReferenceFile_Skipped(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            root = Path(tmp)
            outside_file = root / "outside_secret.py"
            reference_dir = root / "reference"
            (reference_dir / "src").mkdir(parents=True)
            skill_path = root / "SKILL.md"
            secret_content = "def symlinked_secret() -> int:\n    return 42\n"
            outside_file.write_text(secret_content, encoding="utf-8")
            (reference_dir / "src" / "linked.py").symlink_to(outside_file)
            skill_path.write_text(f"# Skill\n\n{secret_content}", encoding="utf-8")

            # Act
            result = validate_candidate_skill(skill_path, reference_dir=reference_dir)

            # Assert
            self.assertTrue(result.passed)
            self.assertEqual(result.reasons, ())

    def test_ValidateCandidateSkill_StarterDirNone_RejectsEmbeddedAndAllowsClean(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            root = Path(tmp)
            reference_dir = root / "reference"
            embedded_skill = root / "embedded_SKILL.md"
            clean_skill = root / "clean_SKILL.md"
            ref_content = "def answer_without_starter() -> int:\n    return 77\n"
            _write_tree_file(reference_dir, "pkg/answer.py", ref_content)
            embedded_skill.write_text(f"# Skill\n\n{ref_content}", encoding="utf-8")
            _write_lines_skill(clean_skill, 3)

            # Act
            embedded_result = validate_candidate_skill(
                embedded_skill,
                reference_dir=reference_dir,
                starter_dir=None,
            )
            clean_result = validate_candidate_skill(
                clean_skill,
                reference_dir=reference_dir,
                starter_dir=None,
            )

            # Assert
            self.assertFalse(embedded_result.passed)
            self.assertEqual(
                embedded_result.reasons,
                ("embeds reference file content (pkg/answer.py)",),
            )
            self.assertTrue(clean_result.passed)
            self.assertEqual(clean_result.reasons, ())

    def test_ValidateCandidateSkill_CrlfReferenceMatchesLfCandidate_RejectsWithReason(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            root = Path(tmp)
            reference_dir = root / "reference"
            skill_path = root / "SKILL.md"
            (reference_dir / "src").mkdir(parents=True)
            (reference_dir / "src" / "crlf.py").write_bytes(
                b"def crlf_helper() -> int:\r\n    return 7\r\n"
            )
            skill_path.write_text(
                "# Skill\n\ndef crlf_helper() -> int:\n    return 7\n",
                encoding="utf-8",
            )

            # Act
            result = validate_candidate_skill(skill_path, reference_dir=reference_dir)

            # Assert
            self.assertFalse(result.passed)
            self.assertEqual(
                result.reasons,
                ("embeds reference file content (src/crlf.py)",),
            )

    def test_ValidateCandidateSkill_ShortSingleLineReference_MatchesExactLineOnly(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Arrange
            root = Path(tmp)
            reference_dir = root / "reference"
            short_token = "SHORT_TOKEN"
            _write_tree_file(reference_dir, "short.txt", f"  {short_token}  \n")

            exact_skill = root / "exact_SKILL.md"
            exact_skill.write_text(f"# Skill\n  {short_token}  \n", encoding="utf-8")

            midline_skill = root / "midline_SKILL.md"
            midline_skill.write_text(
                f"# Skill\nMention {short_token} in prose.\n",
                encoding="utf-8",
            )

            # Act
            exact_result = validate_candidate_skill(exact_skill, reference_dir=reference_dir)
            midline_result = validate_candidate_skill(midline_skill, reference_dir=reference_dir)

            # Assert
            self.assertFalse(exact_result.passed)
            self.assertEqual(
                exact_result.reasons,
                ("embeds reference file content (short.txt)",),
            )
            self.assertTrue(midline_result.passed)
            self.assertEqual(midline_result.reasons, ())
