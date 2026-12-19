"""Unit tests for tools.story_cost.jsonl_io strict and recoverable readers."""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.story_cost.jsonl_io import (  # noqa: E402
    InputError,
    classify_json_error,
    read_json_object,
    read_jsonl,
)


def _make_json_decode_error(raw: str) -> json.JSONDecodeError:
    """Produce a real json.JSONDecodeError for classify_json_error tests."""
    try:
        json.loads(raw)
    except json.JSONDecodeError as exc:
        return exc
    raise AssertionError(f"Expected JSONDecodeError for {raw!r}")


class TestClassifyJsonError(unittest.TestCase):
    """Tests for classify_json_error classification rules."""

    def test_ClassifyJsonError_LastNonblankTruncatedObject_ReturnsEofTruncation(
        self,
    ) -> None:
        # Arrange
        raw_line = '{"story_id": "737"'
        exc = _make_json_decode_error(raw_line)
        expected_kind = "eof_truncation"

        # Act
        actual_kind = classify_json_error(raw_line, True, exc)

        # Assert
        self.assertEqual(actual_kind, expected_kind)

    def test_ClassifyJsonError_MidFileTruncatedObject_ReturnsSyntaxError(self) -> None:
        # Arrange
        raw_line = '{"story_id": "737"'
        exc = _make_json_decode_error(raw_line)
        expected_kind = "syntax_error"

        # Act
        actual_kind = classify_json_error(raw_line, False, exc)

        # Assert
        self.assertEqual(actual_kind, expected_kind)

    def test_ClassifyJsonError_RecursionError_ReturnsRecursionError(self) -> None:
        # Arrange
        raw_line = "[" * 100
        exc = RecursionError("maximum recursion depth exceeded")
        expected_kind = "recursion_error"

        # Act
        actual_kind = classify_json_error(raw_line, True, exc)

        # Assert
        self.assertEqual(actual_kind, expected_kind)

    def test_ClassifyJsonError_UnicodeDecodeError_ReturnsDecodeError(self) -> None:
        # Arrange
        raw_line = ""
        exc = UnicodeDecodeError("utf-8", b"\xff\xfe", 0, 1, "invalid start byte")
        expected_kind = "decode_error"

        # Act
        actual_kind = classify_json_error(raw_line, False, exc)

        # Assert
        self.assertEqual(actual_kind, expected_kind)


class TestReadJsonlValidAndFileErrors(unittest.TestCase):
    """Tests for read_jsonl valid parsing, immutability, and file-level errors."""

    def test_ReadJsonl_ValidMultiLineWithBlankLines_ReturnsRecordsAndLeavesFileUnchanged(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "valid.jsonl"
            raw_bytes = b'{"a": 1}\n\n   \n{"b": "two"}\n'
            path.write_bytes(raw_bytes)
            before_stat = path.stat()
            expected_records = [{"a": 1}, {"b": "two"}]
            expected_diagnostics: list[object] = []

            # Act
            records, diagnostics = read_jsonl(path)
            after_bytes = path.read_bytes()
            after_stat = path.stat()

            # Assert
            self.assertEqual(records, expected_records)
            self.assertEqual(diagnostics, expected_diagnostics)
            self.assertEqual(after_bytes, raw_bytes)
            self.assertEqual(after_stat.st_mtime_ns, before_stat.st_mtime_ns)

    def test_ReadJsonl_MissingFile_RaisesInputErrorNamingPath(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "does_not_exist.jsonl"
            expected_path = str(path)

            # Act
            with self.assertRaises(InputError) as ctx:
                read_jsonl(path)

            # Assert
            self.assertIn(expected_path, ctx.exception.message)
            self.assertTrue(ctx.exception.message.isascii())

    def test_ReadJsonl_DirectoryPath_RaisesInputErrorNamingPath(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir)
            expected_path = str(path)

            # Act
            with self.assertRaises(InputError) as ctx:
                read_jsonl(path)

            # Assert
            self.assertIn(expected_path, ctx.exception.message)
            self.assertTrue(ctx.exception.message.isascii())

    def test_ReadJsonl_ZeroByteFile_RaisesInputErrorNamingPath(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "empty.jsonl"
            path.write_bytes(b"")
            expected_path = str(path)

            # Act
            with self.assertRaises(InputError) as ctx:
                read_jsonl(path)

            # Assert
            self.assertIn(expected_path, ctx.exception.message)

    def test_ReadJsonl_WhitespaceOnlyFile_RaisesInputErrorNamingPath(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "whitespace.jsonl"
            path.write_bytes(b"   \n\t\n  \r\n")
            expected_path = str(path)

            # Act
            with self.assertRaises(InputError) as ctx:
                read_jsonl(path)

            # Assert
            self.assertIn(expected_path, ctx.exception.message)

    def test_ReadJsonl_PermissionDeniedParentDir_RaisesInputError(self) -> None:
        # Arrange
        if os.geteuid() == 0:
            self.skipTest("chmod 0o000 does not restrict root")
        with tempfile.TemporaryDirectory() as tmp_dir:
            locked_dir = Path(tmp_dir) / "locked"
            locked_dir.mkdir()
            path = locked_dir / "data.jsonl"
            path.write_text('{"a": 1}\n', encoding="utf-8")
            os.chmod(locked_dir, 0o000)
            try:
                # Act & Assert
                with self.assertRaises(InputError) as ctx:
                    read_jsonl(path)
                self.assertIn(str(path), ctx.exception.message)
                self.assertTrue(ctx.exception.message.isascii())
            finally:
                os.chmod(locked_dir, 0o700)

    def test_ReadJsonl_Utf8NbspLine_ClassifiesAsSyntaxErrorInsteadOfBlank(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            only_nbsp = Path(tmp_dir) / "only_nbsp.jsonl"
            only_nbsp.write_bytes(b"\xc2\xa0\n")
            trailing_nbsp = Path(tmp_dir) / "trailing_nbsp.jsonl"
            trailing_nbsp.write_bytes(b'{"a": 1}\n\xc2\xa0\n')

            # Act & Assert standalone NBSP strict + recover
            with self.assertRaises(InputError) as strict_ctx:
                read_jsonl(only_nbsp, recover=False)
            assert strict_ctx.exception.diagnostic is not None
            self.assertEqual(strict_ctx.exception.diagnostic.kind, "syntax_error")

            with self.assertRaises(InputError):
                read_jsonl(only_nbsp, recover=True)

            # Act & Assert trailing NBSP recover
            records, diagnostics = read_jsonl(trailing_nbsp, recover=True)
            self.assertEqual(records, [{"a": 1}])
            self.assertEqual(len(diagnostics), 1)
            self.assertEqual(diagnostics[0].kind, "syntax_error")

    def test_ReadJsonl_NonAsciiPath_EscapesDiagnosticAndErrorToPlainAscii(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "caf\u00e9.jsonl"
            path.write_text('{"ok": 1}\n{bad}\n', encoding="utf-8")

            # Act
            records, diagnostics = read_jsonl(path, recover=True)

            # Assert
            self.assertEqual(records, [{"ok": 1}])
            self.assertEqual(len(diagnostics), 1)
            self.assertTrue(diagnostics[0].path.isascii())
            self.assertIn("caf?.jsonl", diagnostics[0].path)

            with self.assertRaises(InputError) as ctx:
                read_jsonl(path, recover=False)
            self.assertTrue(ctx.exception.message.isascii())
            self.assertIn("caf?.jsonl", ctx.exception.message)


class TestReadJsonlStrictAndRecover(unittest.TestCase):
    """Tests for read_jsonl strict failure diagnostics and recover=True behavior."""

    def test_ReadJsonl_EofTruncatedWithoutTrailingBlanksStrict_RaisesInputErrorWithEofDiagnostic(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "truncated.jsonl"
            path.write_text('{"ok": 1}\n{"cut": ', encoding="utf-8")
            expected_path = str(path)
            expected_line = 2
            expected_kind = "eof_truncation"

            # Act
            with self.assertRaises(InputError) as ctx:
                read_jsonl(path, recover=False)

            # Assert
            diag = ctx.exception.diagnostic
            self.assertIsNotNone(diag)
            assert diag is not None
            self.assertEqual(diag.kind, expected_kind)
            self.assertEqual(diag.line, expected_line)
            self.assertEqual(diag.path, expected_path)

    def test_ReadJsonl_EofTruncatedWithTrailingBlanksStrict_RaisesInputErrorWithEofDiagnostic(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "truncated_blanks.jsonl"
            path.write_text('{"ok": 1}\n{"cut": \n\n  \n', encoding="utf-8")
            expected_path = str(path)
            expected_line = 2
            expected_kind = "eof_truncation"

            # Act
            with self.assertRaises(InputError) as ctx:
                read_jsonl(path, recover=False)

            # Assert
            diag = ctx.exception.diagnostic
            self.assertIsNotNone(diag)
            assert diag is not None
            self.assertEqual(diag.kind, expected_kind)
            self.assertEqual(diag.line, expected_line)
            self.assertEqual(diag.path, expected_path)

    def test_ReadJsonl_EofTruncatedWithoutTrailingBlanksRecover_SkipsLineAndPreservesFile(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "truncated_recover.jsonl"
            raw_bytes = b'{"ok": 1}\n{"cut": '
            path.write_bytes(raw_bytes)
            before_stat = path.stat()
            expected_records = [{"ok": 1}]
            expected_diag_count = 1
            expected_kind = "eof_truncation"
            expected_line = 2
            expected_path = str(path)

            # Act
            records, diagnostics = read_jsonl(path, recover=True)
            after_bytes = path.read_bytes()
            after_stat = path.stat()

            # Assert
            self.assertEqual(records, expected_records)
            self.assertEqual(len(diagnostics), expected_diag_count)
            self.assertEqual(diagnostics[0].kind, expected_kind)
            self.assertEqual(diagnostics[0].line, expected_line)
            self.assertEqual(diagnostics[0].path, expected_path)
            self.assertEqual(after_bytes, raw_bytes)
            self.assertEqual(after_stat.st_mtime_ns, before_stat.st_mtime_ns)

    def test_ReadJsonl_EofTruncatedWithTrailingBlanksRecover_SkipsLineAndPreservesFile(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "truncated_blanks_recover.jsonl"
            raw_bytes = b'{"ok": 1}\n{"cut": \n\n  \n'
            path.write_bytes(raw_bytes)
            before_stat = path.stat()
            expected_records = [{"ok": 1}]
            expected_diag_count = 1
            expected_kind = "eof_truncation"
            expected_line = 2
            expected_path = str(path)

            # Act
            records, diagnostics = read_jsonl(path, recover=True)
            after_bytes = path.read_bytes()
            after_stat = path.stat()

            # Assert
            self.assertEqual(records, expected_records)
            self.assertEqual(len(diagnostics), expected_diag_count)
            self.assertEqual(diagnostics[0].kind, expected_kind)
            self.assertEqual(diagnostics[0].line, expected_line)
            self.assertEqual(diagnostics[0].path, expected_path)
            self.assertEqual(after_bytes, raw_bytes)
            self.assertEqual(after_stat.st_mtime_ns, before_stat.st_mtime_ns)

    def test_ReadJsonl_MidFileSyntaxErrorStrict_RaisesInputErrorWithSyntaxDiagnostic(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "mid_syntax.jsonl"
            path.write_text('{"ok": 1}\n{bad_json}\n{"ok": 2}\n', encoding="utf-8")
            expected_kind = "syntax_error"
            expected_line = 2
            expected_path = str(path)

            # Act
            with self.assertRaises(InputError) as ctx:
                read_jsonl(path, recover=False)

            # Assert
            diag = ctx.exception.diagnostic
            self.assertIsNotNone(diag)
            assert diag is not None
            self.assertEqual(diag.kind, expected_kind)
            self.assertEqual(diag.line, expected_line)
            self.assertEqual(diag.path, expected_path)

    def test_ReadJsonl_LastNonblankNonTruncatedSyntaxError_ClassifiesAsSyntaxError(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "last_syntax.jsonl"
            path.write_text('{"a": 1}\n{bad: 1}\n', encoding="utf-8")
            expected_kind = "syntax_error"
            expected_line = 2

            # Act
            with self.assertRaises(InputError) as ctx:
                read_jsonl(path, recover=False)

            # Assert
            diag = ctx.exception.diagnostic
            self.assertIsNotNone(diag)
            assert diag is not None
            self.assertEqual(diag.kind, expected_kind)
            self.assertEqual(diag.line, expected_line)

    def test_ReadJsonl_MidFileSyntaxErrorRecover_SkipsBadLineAndReturnsValidRecords(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "mid_syntax_recover.jsonl"
            path.write_text('{"ok": 1}\n{bad_json}\n{"ok": 2}\n', encoding="utf-8")
            expected_records = [{"ok": 1}, {"ok": 2}]
            expected_diag_count = 1
            expected_kind = "syntax_error"
            expected_line = 2
            expected_path = str(path)

            # Act
            records, diagnostics = read_jsonl(path, recover=True)

            # Assert
            self.assertEqual(records, expected_records)
            self.assertEqual(len(diagnostics), expected_diag_count)
            self.assertEqual(diagnostics[0].kind, expected_kind)
            self.assertEqual(diagnostics[0].line, expected_line)
            self.assertEqual(diagnostics[0].path, expected_path)

    def test_ReadJsonl_NonObjectJsonLineStrict_RaisesInputErrorWithNonObjectDiagnostic(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "non_object.jsonl"
            path.write_text('{"ok": 1}\n[1, 2]\n', encoding="utf-8")
            expected_kind = "non_object"
            expected_line = 2
            expected_path = str(path)

            # Act
            with self.assertRaises(InputError) as ctx:
                read_jsonl(path, recover=False)

            # Assert
            diag = ctx.exception.diagnostic
            self.assertIsNotNone(diag)
            assert diag is not None
            self.assertEqual(diag.kind, expected_kind)
            self.assertEqual(diag.line, expected_line)
            self.assertEqual(diag.path, expected_path)

    def test_ReadJsonl_NonObjectJsonLineRecover_SkipsNonObjectLinesWithDiagnostics(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "non_object_recover.jsonl"
            path.write_text('{"ok": 1}\n[1, 2]\n"text"\n{"ok": 2}\n', encoding="utf-8")
            expected_records = [{"ok": 1}, {"ok": 2}]
            expected_diag_count = 2
            expected_kinds = ["non_object", "non_object"]
            expected_lines = [2, 3]
            expected_path = str(path)

            # Act
            records, diagnostics = read_jsonl(path, recover=True)

            # Assert
            self.assertEqual(records, expected_records)
            self.assertEqual(len(diagnostics), expected_diag_count)
            self.assertEqual([d.kind for d in diagnostics], expected_kinds)
            self.assertEqual([d.line for d in diagnostics], expected_lines)
            self.assertTrue(all(d.path == expected_path for d in diagnostics))

    def test_ReadJsonl_DeepNestingRecursionErrorStrict_RaisesInputErrorWithRecursionDiagnostic(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "recursion.jsonl"
            deep_line = "[" * 100000
            path.write_text(f'{{"ok": 1}}\n{deep_line}\n', encoding="utf-8")
            expected_kind = "recursion_error"
            expected_line = 2
            expected_path = str(path)

            # Act
            with self.assertRaises(InputError) as ctx:
                read_jsonl(path, recover=False)

            # Assert
            diag = ctx.exception.diagnostic
            self.assertIsNotNone(diag)
            assert diag is not None
            self.assertEqual(diag.kind, expected_kind)
            self.assertEqual(diag.line, expected_line)
            self.assertEqual(diag.path, expected_path)

    def test_ReadJsonl_DeepNestingRecursionErrorRecover_SkipsLineAndReturnsValidRecord(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "recursion_recover.jsonl"
            deep_line = "[" * 100000
            path.write_text(f'{{"ok": 1}}\n{deep_line}\n', encoding="utf-8")
            expected_records = [{"ok": 1}]
            expected_diag_count = 1
            expected_kind = "recursion_error"
            expected_line = 2
            expected_path = str(path)

            # Act
            records, diagnostics = read_jsonl(path, recover=True)

            # Assert
            self.assertEqual(records, expected_records)
            self.assertEqual(len(diagnostics), expected_diag_count)
            self.assertEqual(diagnostics[0].kind, expected_kind)
            self.assertEqual(diagnostics[0].line, expected_line)
            self.assertEqual(diagnostics[0].path, expected_path)

    def test_ReadJsonl_InvalidUtf8BytesStrict_RaisesInputErrorWithDecodeDiagnostic(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "bad_utf8.jsonl"
            path.write_bytes(b'{"ok":1}\n\xff\xfe\n')
            expected_kind = "decode_error"
            expected_line = 2
            expected_path = str(path)

            # Act
            with self.assertRaises(InputError) as ctx:
                read_jsonl(path, recover=False)

            # Assert
            diag = ctx.exception.diagnostic
            self.assertIsNotNone(diag)
            assert diag is not None
            self.assertEqual(diag.kind, expected_kind)
            self.assertEqual(diag.line, expected_line)
            self.assertEqual(diag.path, expected_path)

    def test_ReadJsonl_InvalidUtf8BytesRecover_SkipsLineAndReturnsValidRecord(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "bad_utf8_recover.jsonl"
            path.write_bytes(b'{"ok":1}\n\xff\xfe\n')
            expected_records = [{"ok": 1}]
            expected_diag_count = 1
            expected_kind = "decode_error"
            expected_line = 2
            expected_path = str(path)

            # Act
            records, diagnostics = read_jsonl(path, recover=True)

            # Assert
            self.assertEqual(records, expected_records)
            self.assertEqual(len(diagnostics), expected_diag_count)
            self.assertEqual(diagnostics[0].kind, expected_kind)
            self.assertEqual(diagnostics[0].line, expected_line)
            self.assertEqual(diagnostics[0].path, expected_path)

    def test_ReadJsonl_AllLinesMalformedRecover_RaisesInputError(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "all_bad.jsonl"
            path.write_text('[1, 2]\n{bad}\n{"cut": \n', encoding="utf-8")
            expected_path = str(path)

            # Act
            with self.assertRaises(InputError) as ctx:
                read_jsonl(path, recover=True)

            # Assert
            self.assertIn(expected_path, ctx.exception.message)


class TestReadJsonObject(unittest.TestCase):
    """Tests for read_json_object single-object reader."""

    def test_ReadJsonObject_ValidJsonObject_ReturnsParsedDictAndLeavesFileUnchanged(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "meta.json"
            raw_bytes = b'{"agentType": "story-coordinator", "parentAgentId": "root"}\n'
            path.write_bytes(raw_bytes)
            before_stat = path.stat()
            expected_dict = {
                "agentType": "story-coordinator",
                "parentAgentId": "root",
            }

            # Act
            actual_dict = read_json_object(path)
            after_bytes = path.read_bytes()
            after_stat = path.stat()

            # Assert
            self.assertEqual(actual_dict, expected_dict)
            self.assertEqual(after_bytes, raw_bytes)
            self.assertEqual(after_stat.st_mtime_ns, before_stat.st_mtime_ns)

    def test_ReadJsonObject_MissingFile_RaisesInputErrorNamingPath(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "missing.json"
            expected_path = str(path)

            # Act
            with self.assertRaises(InputError) as ctx:
                read_json_object(path)

            # Assert
            self.assertIn(expected_path, ctx.exception.message)

    def test_ReadJsonObject_MalformedJson_RaisesInputErrorNamingPath(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "malformed.json"
            path.write_text('{"agentType": ', encoding="utf-8")
            expected_path = str(path)

            # Act
            with self.assertRaises(InputError) as ctx:
                read_json_object(path)

            # Assert
            self.assertIn(expected_path, ctx.exception.message)

    def test_ReadJsonObject_NonObjectJson_RaisesInputErrorNamingPath(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "array.json"
            path.write_text("[1, 2]", encoding="utf-8")
            expected_path = str(path)

            # Act
            with self.assertRaises(InputError) as ctx:
                read_json_object(path)

            # Assert
            self.assertIn(expected_path, ctx.exception.message)

    def test_ReadJsonObject_InvalidUtf8_RaisesInputErrorNamingPath(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "bad_utf8.json"
            path.write_bytes(b"\xff\xfe\xfd")
            expected_path = str(path)

            # Act
            with self.assertRaises(InputError) as ctx:
                read_json_object(path)

            # Assert
            self.assertIn(expected_path, ctx.exception.message)

    def test_ReadJsonObject_DirectoryPath_RaisesInputErrorNamingPath(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir)

            # Act
            with self.assertRaises(InputError) as ctx:
                read_json_object(path)

            # Assert
            self.assertIn(str(path), ctx.exception.message)
            self.assertTrue(ctx.exception.message.isascii())

    def test_ReadJsonObject_ZeroByteFile_RaisesInputErrorNamingPath(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "empty.json"
            path.write_bytes(b"")

            # Act
            with self.assertRaises(InputError) as ctx:
                read_json_object(path)

            # Assert
            self.assertIn(str(path), ctx.exception.message)

    def test_ReadJsonObject_DeepNestingRecursionError_RaisesInputErrorNamingPath(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "deep.json"
            path.write_text("[" * 100000, encoding="utf-8")

            # Act
            with self.assertRaises(InputError) as ctx:
                read_json_object(path)

            # Assert
            self.assertIn(str(path), ctx.exception.message)

    def test_ReadJsonObject_PermissionDeniedParentDir_RaisesInputError(self) -> None:
        # Arrange
        if os.geteuid() == 0:
            self.skipTest("chmod 0o000 does not restrict root")
        with tempfile.TemporaryDirectory() as tmp_dir:
            locked_dir = Path(tmp_dir) / "locked"
            locked_dir.mkdir()
            path = locked_dir / "meta.json"
            path.write_text('{"ok": 1}', encoding="utf-8")
            os.chmod(locked_dir, 0o000)
            try:
                # Act & Assert
                with self.assertRaises(InputError) as ctx:
                    read_json_object(path)
                self.assertIn(str(path), ctx.exception.message)
                self.assertTrue(ctx.exception.message.isascii())
            finally:
                os.chmod(locked_dir, 0o700)

    def test_ReadJsonObject_NonAsciiPath_EscapesErrorToPlainAscii(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "caf\u00e9.json"
            path.write_text("{bad", encoding="utf-8")

            # Act
            with self.assertRaises(InputError) as ctx:
                read_json_object(path)

            # Assert
            self.assertTrue(ctx.exception.message.isascii())
            self.assertIn("caf?.json", ctx.exception.message)


if __name__ == "__main__":
    unittest.main()
