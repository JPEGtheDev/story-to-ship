"""Unit and CLI tests for tools.eval_runner.manifest and export --seal / verify."""

from __future__ import annotations

import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

from tools.eval_runner.checkpoint import CheckpointStore
from tools.eval_runner.contracts import (
    SCHEMA_VERSION,
    CanonicalTrace,
    CheckpointRecord,
    GraderResult,
    RunKey,
    ToolInvocation,
)
from tools.eval_runner.export import (
    EXIT_ERROR,
    EXIT_OK,
    EXIT_REFUSED,
    main as export_main,
)
from tools.eval_runner.manifest import (
    MANIFEST_FILENAME,
    ManifestError,
    seal_directory,
    verify_directory,
)

REPO_ROOT = Path(__file__).resolve().parents[3]

DEFAULT_CASE_ID = "case-a"
DEFAULT_HARNESS = "claude"
DEFAULT_ARM = "with"
DEFAULT_TIMESTAMP = "2026-12-29T06:00:00Z"
SECRET_PATTERN = "sk-ant-testsecret1234567890"
ENV_SECRET_NAME = "MY_API_TOKEN"
ENV_SECRET_VALUE = "my_super_secret_token_987654"


class _ManifestFixtureMixin:
    """Helpers for building sealed export fixtures and running CLI commands."""

    def _make_clean_record(
        self,
        *,
        case_id: str = DEFAULT_CASE_ID,
        harness: str = DEFAULT_HARNESS,
        arm: str = DEFAULT_ARM,
        run_index: int = 0,
        passed: bool = True,
    ) -> CheckpointRecord:
        run_key = RunKey(
            case_id=case_id,
            harness=harness,
            arm=arm,
            run_index=run_index,
            judge="none",
        )
        trace = CanonicalTrace(
            case_id=case_id,
            harness=harness,
            arm=arm,
            exit_status=0,
            tool_invocations=(
                ToolInvocation(tool="Read", input={"file_path": "README.md"}),
            ),
            assistant_final_message="ok",
            full_trace_text="ok",
            rate_limited=False,
            timed_out=False,
            workspace_snapshot=None,
            duration_seconds=0.05,
            schema_version=SCHEMA_VERSION,
            http_error=None,
        )
        grader_results = (
            GraderResult(
                name="check-0",
                grader_type="regex",
                passed=passed,
                skipped=False,
                details="",
                votes=(),
            ),
        )
        return CheckpointRecord(
            run_key=run_key,
            trace=trace,
            grader_results=grader_results,
            score=1.0 if passed else 0.0,
            passed=passed,
            unscored=False,
            timestamp=DEFAULT_TIMESTAMP,
            schema_version=SCHEMA_VERSION,
        )

    def _write_checkpoint(
        self,
        checkpoint_dir: Path,
        records: list[CheckpointRecord],
    ) -> None:
        store = CheckpointStore(checkpoint_dir)
        for record in records:
            store.append(record)

    def _write_export_json(
        self,
        path: Path,
        *,
        case_name: str = DEFAULT_CASE_ID,
        passed: bool = True,
    ) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "cases": [
                {
                    "name": case_name,
                    "arms": {"with": [{"passed": passed}]},
                }
            ]
        }
        path.write_text(
            json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=True) + "\n",
            encoding="ascii",
        )

    def _seal_or_fail(
        self,
        directory: Path,
        filenames: list[str] | None = None,
    ) -> Path:
        try:
            return seal_directory(directory, filenames=filenames)
        except ManifestError as exc:
            self.fail(f"unexpected ManifestError during seal_directory: {exc}")

    def _run_cli(self, argv: list[str]) -> tuple[int, str, str]:
        stdout = io.StringIO()
        stderr = io.StringIO()
        exit_code = export_main(argv, stdout=stdout, stderr=stderr)
        stdout_text = stdout.getvalue()
        stderr_text = stderr.getvalue()
        stdout_text.encode("ascii")
        stderr_text.encode("ascii")
        return exit_code, stdout_text, stderr_text

    def _read_ascii_json(self, path: Path) -> dict[str, object]:
        raw_bytes = path.read_bytes()
        text = raw_bytes.decode("ascii")
        return json.loads(text)

    def _flip_hex_char(self, hex_value: str) -> str:
        replacement = "1" if hex_value[0] != "1" else "0"
        return replacement + hex_value[1:]

    def _flip_one_byte(self, path: Path) -> None:
        raw = bytearray(path.read_bytes())
        for idx, byte in enumerate(raw):
            if byte == ord("a"):
                raw[idx] = ord("b")
                path.write_bytes(bytes(raw))
                return
            if byte == ord("t"):
                raw[idx] = ord("f")
                path.write_bytes(bytes(raw))
                return
        raw[0] = ord(" ") if raw[0] != ord(" ") else ord("{")
        path.write_bytes(bytes(raw))


class TestSealAndVerifyCli(_ManifestFixtureMixin, unittest.TestCase):
    """Verify export --seal and verify CLI subcommands."""

    def test_ExportMain_SingleFileWithSeal_WritesPureAsciiManifestAndVerifies(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_dir = root / "out"
            out_file = out_dir / "with.json"
            self._write_checkpoint(cp_dir, [self._make_clean_record(arm="with")])
            expected_exit = EXIT_OK
            expected_algorithm = "sha256"
            expected_filename = out_file.name
            expected_hex_length = 64
            expected_entry_count = 1

            # Act
            export_exit, _export_out, export_err = self._run_cli(
                [
                    "export",
                    "--checkpoint-dir",
                    str(cp_dir),
                    "--output",
                    str(out_file),
                    "--arm",
                    "with",
                    "--seal",
                ]
            )
            verify_exit, _verify_out, verify_err = self._run_cli(
                ["verify", str(out_dir)]
            )

            # Assert
            self.assertEqual(export_exit, expected_exit, export_err)
            self.assertTrue(out_file.is_file())
            manifest_path = out_dir / MANIFEST_FILENAME
            self.assertTrue(manifest_path.is_file())
            manifest_doc = self._read_ascii_json(manifest_path)
            self.assertEqual(manifest_doc.get("algorithm"), expected_algorithm)
            entries = manifest_doc.get("entries")
            self.assertIsInstance(entries, list)
            self.assertEqual(len(entries), expected_entry_count)
            entry = entries[0]
            self.assertEqual(entry.get("file"), expected_filename)
            expected_sha256 = hashlib.sha256(out_file.read_bytes()).hexdigest()
            self.assertEqual(entry.get("sha256"), expected_sha256)
            manifest_sha256 = manifest_doc.get("manifest_sha256")
            self.assertIsInstance(manifest_sha256, str)
            self.assertEqual(len(manifest_sha256), expected_hex_length)
            self.assertEqual(verify_exit, expected_exit, verify_err)

    def test_ExportMain_DirectoryOutputBothArmsWithSeal_SealsBothAndVerifiesSubprocess(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_dir = root / "bundle"
            out_dir.mkdir()
            self._write_checkpoint(
                cp_dir,
                [
                    self._make_clean_record(arm="with", run_index=0),
                    self._make_clean_record(arm="without", run_index=0),
                ],
            )
            expected_exit = EXIT_OK
            expected_file_count = 2
            expected_algorithm = "sha256"

            # Act
            with_exit, _with_out, with_err = self._run_cli(
                [
                    "export",
                    "--checkpoint-dir",
                    str(cp_dir),
                    "--output",
                    str(out_dir),
                    "--arm",
                    "with",
                    "--seal",
                ]
            )
            without_exit, _without_out, without_err = self._run_cli(
                [
                    "export",
                    "--checkpoint-dir",
                    str(cp_dir),
                    "--output",
                    str(out_dir),
                    "--arm",
                    "without",
                    "--seal",
                ]
            )
            verify_exit, _verify_out, verify_err = self._run_cli(
                ["verify", str(out_dir)]
            )
            proc = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "tools.eval_runner.export",
                    "verify",
                    str(out_dir),
                ],
                cwd=REPO_ROOT,
                capture_output=True,
                timeout=30,
                check=False,
            )

            # Assert
            self.assertEqual(with_exit, expected_exit, with_err)
            self.assertEqual(without_exit, expected_exit, without_err)
            artifact_files = sorted(
                path.name
                for path in out_dir.iterdir()
                if path.name != MANIFEST_FILENAME and path.suffix == ".json"
            )
            self.assertEqual(len(artifact_files), expected_file_count)
            manifest_doc = self._read_ascii_json(out_dir / MANIFEST_FILENAME)
            self.assertEqual(manifest_doc.get("algorithm"), expected_algorithm)
            entries = manifest_doc.get("entries")
            self.assertIsInstance(entries, list)
            listed_files = sorted(str(item["file"]) for item in entries)
            self.assertEqual(listed_files, artifact_files)
            self.assertEqual(verify_exit, expected_exit, verify_err)
            proc.stdout.decode("ascii")
            proc.stderr.decode("ascii")
            self.assertEqual(
                proc.returncode,
                expected_exit,
                proc.stderr.decode("ascii"),
            )


class TestManifestTamperDetection(_ManifestFixtureMixin, unittest.TestCase):
    """Verify 1-byte tampering of artifacts and manifest.json is rejected."""

    def test_Verify_OneByteModifiedInExportedJson_ExitsNonZeroNamingFile(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            out_dir = root / "sealed"
            exported_name = "export-a.json"
            exported_file = out_dir / exported_name
            self._write_export_json(exported_file)
            self._seal_or_fail(out_dir)
            self._flip_one_byte(exported_file)
            expected_ok_exit = EXIT_OK
            expected_failure_codes = (EXIT_REFUSED, EXIT_ERROR)

            # Act
            ok, message = verify_directory(out_dir)
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["verify", str(out_dir)]
            )

            # Assert
            self.assertFalse(ok)
            self.assertIn(exported_name, message)
            self.assertNotEqual(exit_code, expected_ok_exit)
            self.assertIn(exit_code, expected_failure_codes)
            self.assertIn(exported_name, stderr_text)

    def test_Verify_OneByteModifiedInEntrySha256_ExitsNonZero(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            out_dir = root / "sealed"
            self._write_export_json(out_dir / "export-a.json")
            manifest_path = self._seal_or_fail(out_dir)
            doc = self._read_ascii_json(manifest_path)
            entries = doc["entries"]
            self.assertIsInstance(entries, list)
            entries[0]["sha256"] = self._flip_hex_char(str(entries[0]["sha256"]))
            manifest_path.write_text(
                json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=True) + "\n",
                encoding="ascii",
            )
            expected_ok_exit = EXIT_OK
            expected_reason = "manifest_sha256 mismatch"

            # Act
            ok, message = verify_directory(out_dir)
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["verify", str(out_dir)]
            )

            # Assert
            self.assertFalse(ok)
            self.assertIn(expected_reason, message)
            self.assertNotEqual(exit_code, expected_ok_exit)
            self.assertIn(expected_reason, stderr_text)

    def test_Verify_OneByteModifiedInManifestSha256_ExitsNonZero(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            out_dir = root / "sealed"
            self._write_export_json(out_dir / "export-a.json")
            manifest_path = self._seal_or_fail(out_dir)
            doc = self._read_ascii_json(manifest_path)
            doc["manifest_sha256"] = self._flip_hex_char(str(doc["manifest_sha256"]))
            manifest_path.write_text(
                json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=True) + "\n",
                encoding="ascii",
            )
            expected_ok_exit = EXIT_OK
            expected_reason = "manifest_sha256 mismatch"

            # Act
            ok, message = verify_directory(out_dir)
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["verify", str(out_dir)]
            )

            # Assert
            self.assertFalse(ok)
            self.assertIn(expected_reason, message)
            self.assertNotEqual(exit_code, expected_ok_exit)
            self.assertIn(expected_reason, stderr_text)

    def test_Verify_OneWhitespaceByteModifiedInManifest_ExitsNonZero(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            out_dir = root / "sealed"
            self._write_export_json(out_dir / "export-a.json")
            manifest_path = self._seal_or_fail(out_dir)
            raw = manifest_path.read_bytes()
            tampered_raw = raw.replace(b": ", b":\t", 1)
            self.assertNotEqual(tampered_raw, raw)
            manifest_path.write_bytes(tampered_raw)
            expected_ok_exit = EXIT_OK
            expected_reason = "canonical formatting"

            # Act
            ok, message = verify_directory(out_dir)
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["verify", str(out_dir)]
            )

            # Assert
            self.assertFalse(ok)
            self.assertIn(expected_reason, message)
            self.assertNotEqual(exit_code, expected_ok_exit)
            self.assertIn(expected_reason, stderr_text)

    def test_Verify_ModifiedEntryFileNameInManifest_ExitsNonZero(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            out_dir = root / "sealed"
            self._write_export_json(out_dir / "export-a.json")
            manifest_path = self._seal_or_fail(out_dir)
            doc = self._read_ascii_json(manifest_path)
            entries = doc["entries"]
            self.assertIsInstance(entries, list)
            entries[0]["file"] = "renamed-a.json"
            manifest_path.write_text(
                json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=True) + "\n",
                encoding="ascii",
            )
            expected_ok_exit = EXIT_OK
            expected_reason = "manifest_sha256 mismatch"

            # Act
            ok, message = verify_directory(out_dir)
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["verify", str(out_dir)]
            )

            # Assert
            self.assertFalse(ok)
            self.assertIn(expected_reason, message)
            self.assertNotEqual(exit_code, expected_ok_exit)
            self.assertIn(expected_reason, stderr_text)

    def test_Verify_ModifiedAlgorithmInManifest_ExitsNonZero(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            out_dir = root / "sealed"
            self._write_export_json(out_dir / "export-a.json")
            manifest_path = self._seal_or_fail(out_dir)
            doc = self._read_ascii_json(manifest_path)
            doc["algorithm"] = "sha512"
            manifest_path.write_text(
                json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=True) + "\n",
                encoding="ascii",
            )
            expected_ok_exit = EXIT_OK
            expected_reason = "unsupported algorithm"

            # Act
            ok, message = verify_directory(out_dir)
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["verify", str(out_dir)]
            )

            # Assert
            self.assertFalse(ok)
            self.assertIn(expected_reason, message)
            self.assertNotEqual(exit_code, expected_ok_exit)
            self.assertIn(expected_reason, stderr_text)


class TestManifestStructuralAndFilesystemErrors(
    _ManifestFixtureMixin,
    unittest.TestCase,
):
    """Verify structural, filesystem, and schema validation checks."""

    def test_Verify_MissingManifestFile_ExitsNonZeroNamingManifest(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            out_dir = root / "unsealed"
            self._write_export_json(out_dir / "export-a.json")
            expected_ok_exit = EXIT_OK
            expected_filename = MANIFEST_FILENAME

            # Act
            ok, message = verify_directory(out_dir)
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["verify", str(out_dir)]
            )

            # Assert
            self.assertFalse(ok)
            self.assertIn(expected_filename, message)
            self.assertNotEqual(exit_code, expected_ok_exit)
            self.assertIn(expected_filename, stderr_text)

    def test_Verify_MissingListedExportedFile_ExitsNonZeroNamingMissingFile(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            out_dir = root / "sealed"
            missing_name = "export-a.json"
            exported_file = out_dir / missing_name
            self._write_export_json(exported_file)
            self._seal_or_fail(out_dir)
            exported_file.unlink()
            expected_ok_exit = EXIT_OK

            # Act
            ok, message = verify_directory(out_dir)
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["verify", str(out_dir)]
            )

            # Assert
            self.assertFalse(ok)
            self.assertIn(missing_name, message)
            self.assertNotEqual(exit_code, expected_ok_exit)
            self.assertIn(missing_name, stderr_text)

    def test_Verify_ExtraUnsealedFileAddedAfterSealing_ExitsNonZeroNamingExtraFile(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            out_dir = root / "sealed"
            self._write_export_json(out_dir / "export-a.json")
            self._seal_or_fail(out_dir)
            extra_name = "extra-unsealed.json"
            self._write_export_json(out_dir / extra_name, case_name="case-b")
            expected_ok_exit = EXIT_OK

            # Act
            ok, message = verify_directory(out_dir)
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["verify", str(out_dir)]
            )

            # Assert
            self.assertFalse(ok)
            self.assertIn(extra_name, message)
            self.assertNotEqual(exit_code, expected_ok_exit)
            self.assertIn(extra_name, stderr_text)

    def test_ExportMain_NonJsonFilePresentDuringSeal_FailsWithoutWritingManifest(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_dir = root / "out"
            out_dir.mkdir()
            unexpected_name = "notes.txt"
            (out_dir / unexpected_name).write_text("stray file\n", encoding="ascii")
            out_file = out_dir / "with.json"
            self._write_checkpoint(cp_dir, [self._make_clean_record()])
            expected_ok_exit = EXIT_OK

            # Act
            exit_code, _stdout_text, stderr_text = self._run_cli(
                [
                    "export",
                    "--checkpoint-dir",
                    str(cp_dir),
                    "--output",
                    str(out_file),
                    "--arm",
                    "with",
                    "--seal",
                ]
            )

            # Assert
            self.assertNotEqual(exit_code, expected_ok_exit)
            self.assertTrue(stderr_text.strip())
            self.assertFalse((out_dir / MANIFEST_FILENAME).exists())

    def test_SealDirectory_NonJsonFilePresent_RaisesManifestErrorWithoutWritingManifest(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            out_dir = root / "out"
            self._write_export_json(out_dir / "export-a.json")
            unexpected_name = "notes.txt"
            (out_dir / unexpected_name).write_text("stray file\n", encoding="ascii")
            expected_reason = "unexpected non-json file"

            # Act & Assert
            with self.assertRaises(ManifestError) as ctx:
                seal_directory(out_dir)
            self.assertIn(expected_reason, str(ctx.exception))
            self.assertIn(unexpected_name, str(ctx.exception))
            self.assertFalse((out_dir / MANIFEST_FILENAME).exists())

    def test_Verify_CorruptNonJsonManifest_ExitsNonZeroNamingManifest(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            out_dir = root / "corrupt"
            self._write_export_json(out_dir / "export-a.json")
            (out_dir / MANIFEST_FILENAME).write_text("{corrupt-json", encoding="ascii")
            expected_ok_exit = EXIT_OK
            expected_filename = MANIFEST_FILENAME
            expected_reason = "corrupt"

            # Act
            ok, message = verify_directory(out_dir)
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["verify", str(out_dir)]
            )

            # Assert
            self.assertFalse(ok)
            self.assertIn(expected_filename, message)
            self.assertIn(expected_reason, message.lower())
            self.assertNotEqual(exit_code, expected_ok_exit)
            self.assertIn(expected_filename, stderr_text)
            self.assertIn(expected_reason, stderr_text.lower())

    def test_Verify_ExtraTopLevelKeyInManifest_ExitsNonZero(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            out_dir = root / "sealed"
            self._write_export_json(out_dir / "export-a.json")
            manifest_path = self._seal_or_fail(out_dir)
            doc = self._read_ascii_json(manifest_path)
            doc["unexpected_top_key"] = "tamper"
            manifest_path.write_text(
                json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=True) + "\n",
                encoding="ascii",
            )
            expected_ok_exit = EXIT_OK
            expected_reason = "top-level keys"

            # Act
            ok, message = verify_directory(out_dir)
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["verify", str(out_dir)]
            )

            # Assert
            self.assertFalse(ok)
            self.assertIn(expected_reason, message)
            self.assertNotEqual(exit_code, expected_ok_exit)
            self.assertIn(expected_reason, stderr_text)

    def test_Verify_ExtraEntryKeyInManifest_ExitsNonZero(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            out_dir = root / "sealed"
            self._write_export_json(out_dir / "export-a.json")
            manifest_path = self._seal_or_fail(out_dir)
            doc = self._read_ascii_json(manifest_path)
            entries = doc["entries"]
            self.assertIsInstance(entries, list)
            entries[0]["unexpected_entry_key"] = "tamper"
            manifest_path.write_text(
                json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=True) + "\n",
                encoding="ascii",
            )
            expected_ok_exit = EXIT_OK
            expected_reason = "exact keys"

            # Act
            ok, message = verify_directory(out_dir)
            exit_code, _stdout_text, stderr_text = self._run_cli(
                ["verify", str(out_dir)]
            )

            # Assert
            self.assertFalse(ok)
            self.assertIn(expected_reason, message)
            self.assertNotEqual(exit_code, expected_ok_exit)
            self.assertIn(expected_reason, stderr_text)

    def test_SealDirectory_PathTraversalFilename_RaisesManifestError(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            out_dir = root / "out"
            self._write_export_json(out_dir / "export-a.json")
            self._write_export_json(root / "evil.json")
            invalid_name = "../evil.json"
            expected_reason = "invalid artifact filename"

            # Act & Assert
            with self.assertRaises(ManifestError) as ctx:
                seal_directory(out_dir, filenames=[invalid_name])
            self.assertIn(expected_reason, str(ctx.exception))
            self.assertFalse((out_dir / MANIFEST_FILENAME).exists())

    def test_SealDirectory_SubdirectoryPresentOnDisk_RaisesManifestError(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            out_dir = root / "out"
            self._write_export_json(out_dir / "sub" / "a.json")
            invalid_name = "sub/a.json"
            expected_reason = "unexpected non-file entry"

            # Act & Assert
            with self.assertRaises(ManifestError) as ctx:
                seal_directory(out_dir, filenames=[invalid_name])
            self.assertIn(expected_reason, str(ctx.exception))
            self.assertFalse((out_dir / MANIFEST_FILENAME).exists())

    def test_SealDirectory_DuplicateFilename_RaisesManifestError(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            out_dir = root / "out"
            self._write_export_json(out_dir / "export-a.json")
            duplicate_names = ["export-a.json", "export-a.json"]
            expected_reason = "duplicate filename"

            # Act & Assert
            with self.assertRaises(ManifestError) as ctx:
                seal_directory(out_dir, filenames=duplicate_names)
            self.assertIn(expected_reason, str(ctx.exception))
            self.assertFalse((out_dir / MANIFEST_FILENAME).exists())

    def test_SealDirectory_SymlinkArtifact_RaisesManifestError(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            out_dir = root / "out"
            out_dir.mkdir()
            target_file = root / "outside.json"
            self._write_export_json(target_file)
            (out_dir / "link.json").symlink_to(target_file)
            expected_reason = "symlink"

            # Act & Assert
            with self.assertRaises(ManifestError) as ctx:
                seal_directory(out_dir)
            self.assertIn(expected_reason, str(ctx.exception))
            self.assertFalse((out_dir / MANIFEST_FILENAME).exists())

    def test_VerifyDirectory_ManifestWithPathTraversal_RejectsManifest(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            out_dir = root / "sealed"
            self._write_export_json(out_dir / "export-a.json")
            self._write_export_json(root / "evil.json")
            manifest_path = self._seal_or_fail(out_dir)
            doc = self._read_ascii_json(manifest_path)
            entries = doc["entries"]
            self.assertIsInstance(entries, list)
            entries[0]["file"] = "../evil.json"
            manifest_path.write_text(
                json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=True) + "\n",
                encoding="ascii",
            )
            expected_reason = "invalid artifact filename"

            # Act
            ok, message = verify_directory(out_dir)

            # Assert
            self.assertFalse(ok)
            self.assertIn(expected_reason, message)

    def test_VerifyDirectory_ManifestWithSubdirectoryPath_RejectsManifest(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            out_dir = root / "sealed"
            self._write_export_json(out_dir / "export-a.json")
            manifest_path = self._seal_or_fail(out_dir)
            doc = self._read_ascii_json(manifest_path)
            entries = doc["entries"]
            self.assertIsInstance(entries, list)
            entries[0]["file"] = "sub/export-a.json"
            manifest_path.write_text(
                json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=True) + "\n",
                encoding="ascii",
            )
            expected_reason = "invalid artifact filename"

            # Act
            ok, message = verify_directory(out_dir)

            # Assert
            self.assertFalse(ok)
            self.assertIn(expected_reason, message)

    def test_VerifyDirectory_ManifestWithDuplicateEntries_RejectsManifest(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            out_dir = root / "sealed"
            self._write_export_json(out_dir / "export-a.json")
            manifest_path = self._seal_or_fail(out_dir)
            doc = self._read_ascii_json(manifest_path)
            entries = doc["entries"]
            self.assertIsInstance(entries, list)
            entries.append(dict(entries[0]))
            manifest_path.write_text(
                json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=True) + "\n",
                encoding="ascii",
            )
            expected_reason = "duplicate entry"

            # Act
            ok, message = verify_directory(out_dir)

            # Assert
            self.assertFalse(ok)
            self.assertIn(expected_reason, message)

    def test_VerifyDirectory_SymlinkExportedFile_RejectsManifest(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            out_dir = root / "sealed"
            target_file = root / "outside.json"
            self._write_export_json(target_file)
            exported_file = out_dir / "export-a.json"
            self._write_export_json(exported_file)
            self._seal_or_fail(out_dir)
            exported_file.unlink()
            exported_file.symlink_to(target_file)
            expected_reason = "symlink"

            # Act
            ok, message = verify_directory(out_dir)

            # Assert
            self.assertFalse(ok)
            self.assertIn(expected_reason, message)

    def test_SealDirectory_MissingAndSymlinkDirectory_RaisesManifestError(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            missing_dir = root / "missing"
            real_dir = root / "real"
            self._write_export_json(real_dir / "export-a.json")
            link_dir = root / "link"
            link_dir.symlink_to(real_dir)
            expected_missing_reason = "does not exist"
            expected_symlink_reason = "must not be a symlink"

            # Act & Assert
            with self.assertRaises(ManifestError) as missing_ctx:
                seal_directory(missing_dir)
            self.assertIn(expected_missing_reason, str(missing_ctx.exception))

            with self.assertRaises(ManifestError) as symlink_ctx:
                seal_directory(link_dir)
            self.assertIn(expected_symlink_reason, str(symlink_ctx.exception))

            ok_missing, msg_missing = verify_directory(missing_dir)
            self.assertFalse(ok_missing)
            self.assertIn(expected_missing_reason, msg_missing)

            ok_link, msg_link = verify_directory(link_dir)
            self.assertFalse(ok_link)
            self.assertIn(expected_symlink_reason, msg_link)

    def test_SealAndVerify_SymlinkManifestJson_Rejected(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            out_dir = root / "out"
            self._write_export_json(out_dir / "export-a.json")
            outside_manifest = root / "outside-manifest.json"
            outside_manifest.write_text("{}\n", encoding="ascii")
            (out_dir / MANIFEST_FILENAME).symlink_to(outside_manifest)
            expected_reason = "symlink"

            # Act & Assert
            with self.assertRaises(ManifestError) as seal_ctx:
                seal_directory(out_dir)
            self.assertIn(expected_reason, str(seal_ctx.exception))

            ok, msg = verify_directory(out_dir)
            self.assertFalse(ok)
            self.assertIn(expected_reason, msg)

    def test_SealDirectory_EmptyDirectory_RaisesManifestError(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            empty_dir = root / "empty"
            empty_dir.mkdir()
            expected_reason = "no .json files"

            # Act & Assert
            with self.assertRaises(ManifestError) as ctx:
                seal_directory(empty_dir, filenames=None)
            self.assertIn(expected_reason, str(ctx.exception))
            self.assertFalse((empty_dir / MANIFEST_FILENAME).exists())

    def test_SealDirectory_ExplicitFilenamesEdgeCases_RaiseManifestError(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            out_dir = root / "out"
            self._write_export_json(out_dir / "a.json")
            self._write_export_json(out_dir / "b.json")
            cases: list[tuple[str, Path, Any, str]] = [
                ("missing file", out_dir, ["missing.json"], "missing artifact"),
                ("unsealed extra", out_dir, ["a.json"], "unsealed file"),
                ("str filenames", out_dir, "a.json", "sequence of filenames"),
                ("subdir name", out_dir, ["sub/a.json"], "invalid artifact filename"),
                ("empty list", out_dir, [], "at least one filename"),
                ("manifest listed", out_dir, [MANIFEST_FILENAME], MANIFEST_FILENAME),
            ]

            for label, target_dir, filenames, expected_reason in cases:
                with self.subTest(case=label):
                    # Act & Assert
                    with self.assertRaises(ManifestError) as ctx:
                        seal_directory(target_dir, filenames=filenames)
                    self.assertIn(expected_reason, str(ctx.exception))
                    self.assertFalse((target_dir / MANIFEST_FILENAME).exists())

    def test_VerifyDirectory_ParseAndSchemaEdgeCases_RejectsManifest(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cases = [
                ("NaN constant", '{"algorithm": "sha256", "entries": [], "manifest_sha256": NaN}', "corrupt"),
                ("Infinity constant", '{"algorithm": "sha256", "entries": [], "manifest_sha256": Infinity}', "corrupt"),
                ("non-object JSON", "[]\n", "top-level value must be a JSON object"),
                (
                    "empty entries",
                    json.dumps(
                        {
                            "algorithm": "sha256",
                            "entries": [],
                            "manifest_sha256": "0" * 64,
                        }
                    ),
                    "non-empty list",
                ),
                (
                    "invalid manifest_sha256",
                    json.dumps(
                        {
                            "algorithm": "sha256",
                            "entries": [{"file": "export-a.json", "sha256": "0" * 64}],
                            "manifest_sha256": "not-hex",
                        }
                    ),
                    "invalid manifest_sha256",
                ),
                (
                    "invalid entry sha256",
                    json.dumps(
                        {
                            "algorithm": "sha256",
                            "entries": [{"file": "export-a.json", "sha256": "Z" * 64}],
                            "manifest_sha256": "0" * 64,
                        }
                    ),
                    "invalid sha256",
                ),
            ]
            for idx, (label, raw_manifest, expected_reason) in enumerate(cases):
                with self.subTest(case=label):
                    case_dir = root / f"case-{idx}"
                    self._write_export_json(case_dir / "export-a.json")
                    (case_dir / MANIFEST_FILENAME).write_text(raw_manifest, encoding="ascii")

                    # Act
                    ok, message = verify_directory(case_dir)

                    # Assert
                    self.assertFalse(ok)
                    self.assertIn(expected_reason, message)


class TestManifestRedactionAndAtomicity(_ManifestFixtureMixin, unittest.TestCase):
    """Verify secret filename refusal/redaction and atomic manifest replacement."""

    def test_SealDirectory_FilenameWithSecretPattern_RefusesAndRedactsError(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            out_dir = root / "out"
            secret_file = out_dir / f"{SECRET_PATTERN}.json"
            self._write_export_json(secret_file)
            expected_reason = "refusing filename containing secret"

            # Act & Assert
            with self.assertRaises(ManifestError) as ctx:
                seal_directory(out_dir)
            self.assertIn(expected_reason, str(ctx.exception))
            self.assertNotIn(SECRET_PATTERN, str(ctx.exception))
            self.assertFalse((out_dir / MANIFEST_FILENAME).exists())

    def test_ExportMain_FilenameWithEnvSecret_RefusesAndRedactsCliOutput(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            cp_dir = root / "cp"
            out_dir = root / "out"
            out_file = out_dir / f"{ENV_SECRET_VALUE}.json"
            self._write_checkpoint(cp_dir, [self._make_clean_record()])
            expected_exit = EXIT_REFUSED

            # Act
            with mock.patch.dict(os.environ, {ENV_SECRET_NAME: ENV_SECRET_VALUE}):
                exit_code, stdout_text, stderr_text = self._run_cli(
                    [
                        "export",
                        "--checkpoint-dir",
                        str(cp_dir),
                        "--output",
                        str(out_file),
                        "--arm",
                        "with",
                        "--seal",
                    ]
                )

            # Assert
            self.assertEqual(exit_code, expected_exit)
            self.assertTrue(stderr_text.strip())
            self.assertNotIn(ENV_SECRET_VALUE, stderr_text)
            self.assertNotIn(ENV_SECRET_VALUE, stdout_text)
            self.assertFalse(out_file.exists())
            self.assertFalse((out_dir / MANIFEST_FILENAME).exists())

    def test_SealDirectory_OsReplaceRaisesOSError_LeavesNoTempFiles(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            out_dir = root / "out"
            exported_file = out_dir / "export-a.json"
            self._write_export_json(exported_file)
            expected_error = "simulated replace failure"
            expected_remaining = [exported_file]

            # Act & Assert
            with (
                mock.patch("os.replace", side_effect=OSError(expected_error)),
                self.assertRaises(ManifestError) as ctx,
            ):
                seal_directory(out_dir)
            self.assertIn(expected_error, str(ctx.exception))
            self.assertEqual(list(out_dir.iterdir()), expected_remaining)


if __name__ == "__main__":
    unittest.main()
