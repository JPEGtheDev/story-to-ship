"""Tests for the saved run configuration and its check on resume (run_state)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
import uuid
from pathlib import Path
from typing import Any
from unittest import mock

try:
    import fcntl
except ImportError:  # Non-POSIX platforms: the users lock is not taken.
    fcntl = None

from tools.eval_runner.checkpoint import (
    CHECKPOINT_FILENAME,
    LOCK_FILENAME,
    CheckpointError,
    CheckpointStore,
)
from tools.eval_runner.contracts import (
    SCHEMA_VERSION,
    CanonicalTrace,
    CheckpointRecord,
    GraderResult,
    RunKey,
    ToolInvocation,
)
from tools.eval_runner.run_state import USERS_LOCK_FILENAME, open_run_state

META_FILENAME = "checkpoint.meta.json"
META_SCHEMA_VERSION = 1
DEEP_NESTING_DEPTH = 100000
REPO_ROOT = Path(__file__).resolve().parents[3]
CHILD_TIMEOUT_SECONDS = 60
CHILD_OK = "OK"
CHILD_ERROR_PREFIX = "ERROR"

# A child process tries to open the run folder and reports OK or the error type.
# argv: output folder, "resume" or "no_resume", path to a JSON fingerprint file,
# and an optional CLI run cap (an integer; absent means no cap).
CHILD_SCRIPT = """
import json
import sys
from pathlib import Path

from tools.eval_runner.checkpoint import CheckpointStore
from tools.eval_runner.run_state import open_run_state

output_dir, mode, fingerprint_path = sys.argv[1], sys.argv[2], sys.argv[3]
cli_max_runs = int(sys.argv[4]) if len(sys.argv) > 4 else None
fingerprint = json.loads(Path(fingerprint_path).read_text(encoding="utf-8"))
try:
    with open_run_state(
        CheckpointStore(Path(output_dir)),
        fingerprint,
        no_resume=mode == "no_resume",
        cli_max_runs=cli_max_runs,
    ):
        print("OK")
except Exception as exc:
    print(f"ERROR {type(exc).__name__}: {exc}")
"""


class TestOpenRunState(unittest.TestCase):
    """Verify the saved configuration check when a run folder is opened."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.output_dir = self.root / "out"
        self.output_dir.mkdir()

    # ----- helpers -------------------------------------------------------

    def _fingerprint(
        self,
        *,
        skill: str = "sha256:skill-a",
        timeout: int = 300,
        harnesses: tuple[str, ...] = ("claude",),
        cases: tuple[str, ...] = ("case-alpha",),
    ) -> dict[str, Any]:
        return {
            "global": {"skill": skill, "judge": "none", "timeout": timeout},
            "harnesses": {name: {"model": f"model-{name}"} for name in harnesses},
            "cases": {
                name: {"case": f"sha256:case-{name}", "grader": f"sha256:grader-{name}"}
                for name in cases
            },
        }

    def _write_meta(
        self,
        fingerprint: dict[str, Any] | None,
        *,
        max_runs: int | None = None,
        raw_text: str | None = None,
    ) -> None:
        if raw_text is not None:
            text = raw_text
        else:
            payload = {
                "schema_version": META_SCHEMA_VERSION,
                "fingerprint": fingerprint,
                "max_runs": max_runs,
            }
            text = json.dumps(payload, sort_keys=True, indent=2) + "\n"
        (self.output_dir / META_FILENAME).write_text(text, encoding="utf-8")

    def _read_meta(self) -> dict[str, Any]:
        meta_path = self.output_dir / META_FILENAME
        self.assertTrue(meta_path.is_file(), f"expected {META_FILENAME} in the run folder")
        try:
            return json.loads(meta_path.read_text(encoding="utf-8"))
        except ValueError:
            self.fail(f"{META_FILENAME} in the run folder is not valid JSON")

    def _finished_record(self, case_id: str = "case-alpha") -> CheckpointRecord:
        run_key = RunKey(
            case_id=case_id,
            harness="claude",
            arm="with",
            run_index=0,
            judge="none",
        )
        trace = CanonicalTrace(
            case_id=case_id,
            harness="claude",
            arm="with",
            exit_status=0,
            tool_invocations=(ToolInvocation(tool="Read", input={"file_path": "README.md"}),),
            assistant_final_message="ok",
            full_trace_text="assistant: ok",
            rate_limited=False,
            timed_out=False,
            workspace_snapshot=None,
            duration_seconds=0.01,
            schema_version=SCHEMA_VERSION,
        )
        return CheckpointRecord(
            run_key=run_key,
            trace=trace,
            grader_results=(
                GraderResult(
                    name="check-ok",
                    grader_type="regex",
                    passed=True,
                    skipped=False,
                    details="ok",
                    votes=(),
                ),
            ),
            score=1.0,
            passed=True,
            unscored=False,
            timestamp="2026-12-15T06:00:00Z",
            schema_version=SCHEMA_VERSION,
        )

    def _start_line(self, case_id: str = "case-alpha") -> str:
        run_key = RunKey(
            case_id=case_id,
            harness="claude",
            arm="with",
            run_index=0,
            judge="none",
        )
        return json.dumps(
            {
                "run_key": run_key.to_dict(),
                "timestamp": "2026-12-25T00:00:00Z",
                "status": "started",
            },
            separators=(",", ":"),
        )

    def _write_checkpoint_text(self, text: str) -> None:
        (self.output_dir / CHECKPOINT_FILENAME).write_text(text, encoding="utf-8")

    def _checkpoint_path(self) -> Path:
        return self.output_dir / CHECKPOINT_FILENAME

    def _temp_meta_files(self) -> list[str]:
        return sorted(path.name for path in self.output_dir.glob(".checkpoint.meta.json.*.tmp"))

    def _folder_snapshot(self) -> dict[str, bytes]:
        """Return the bytes of every file in the run folder, keyed by file name."""
        return {
            path.name: path.read_bytes()
            for path in sorted(self.output_dir.iterdir())
            if path.is_file()
        }

    def _open_capturing(self, fingerprint: dict[str, Any]) -> BaseException | None:
        """Open the run state on resume and return whatever it raised, or None."""
        try:
            with open_run_state(CheckpointStore(self.output_dir), fingerprint, no_resume=False):
                pass
        except Exception as exc:
            return exc
        return None

    def _shared_lock_refused(self, lock_path: Path) -> bool:
        """Return True when a non-blocking shared flock on lock_path is refused."""
        fd = os.open(lock_path, os.O_RDWR)
        try:
            fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        finally:
            os.close(fd)
        return False

    def _run_child(
        self,
        mode: str,
        fingerprint: dict[str, Any],
        cli_max_runs: int | None = None,
    ) -> tuple[str, str]:
        """Run a child process that opens the folder; return its stdout and stderr."""
        fingerprint_path = self.root / f"child-fingerprint-{uuid.uuid4().hex}.json"
        fingerprint_path.write_text(json.dumps(fingerprint), encoding="utf-8")
        cap_args = [] if cli_max_runs is None else [str(cli_max_runs)]
        child = subprocess.Popen(
            [
                sys.executable,
                "-B",
                "-c",
                CHILD_SCRIPT,
                str(self.output_dir),
                mode,
                str(fingerprint_path),
                *cap_args,
            ],
            cwd=str(REPO_ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            stdout, stderr = child.communicate(timeout=CHILD_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            child.kill()
            child.communicate()
            self.fail("child process did not exit within the timeout")
        return stdout.strip(), stderr

    # ----- fresh folder and meta contents --------------------------------

    def test_OpenRunState_FreshFolder_WritesMetaWithFingerprintAndNoCap(self) -> None:
        # Arrange
        store = CheckpointStore(self.output_dir)
        fingerprint = self._fingerprint()
        expected_keys = {"schema_version", "fingerprint", "max_runs"}
        expected_max_runs = None

        # Act
        with open_run_state(store, fingerprint, no_resume=False) as state:
            yielded_max_runs = state.max_runs

        # Assert
        self.assertIsNone(yielded_max_runs)
        meta = self._read_meta()
        self.assertEqual(set(meta), expected_keys)
        self.assertEqual(meta["schema_version"], META_SCHEMA_VERSION)
        self.assertEqual(meta["fingerprint"], fingerprint)
        self.assertEqual(meta["max_runs"], expected_max_runs)
        self.assertEqual(self._temp_meta_files(), [])

    def test_OpenRunState_ResumeWithSameFingerprint_KeepsSavedMaxRuns(self) -> None:
        # Arrange
        fingerprint = self._fingerprint()
        self._write_meta(fingerprint, max_runs=3)
        CheckpointStore(self.output_dir).append(self._finished_record())
        expected_max_runs = 3

        # Act
        with open_run_state(CheckpointStore(self.output_dir), fingerprint, no_resume=False) as state:
            yielded_max_runs = state.max_runs

        # Assert
        self.assertEqual(yielded_max_runs, expected_max_runs)
        meta = self._read_meta()
        self.assertEqual(meta["fingerprint"], fingerprint)
        self.assertEqual(meta["max_runs"], expected_max_runs)

    def test_OpenRunState_ResumeWithNullSavedMaxRuns_YieldsNoCap(self) -> None:
        # Arrange
        fingerprint = self._fingerprint()
        self._write_meta(fingerprint, max_runs=None)
        CheckpointStore(self.output_dir).append(self._finished_record())
        expected_max_runs = None

        # Act
        with open_run_state(CheckpointStore(self.output_dir), fingerprint, no_resume=False) as state:
            yielded_max_runs = state.max_runs

        # Assert
        self.assertEqual(yielded_max_runs, expected_max_runs)
        self.assertIsNone(self._read_meta()["max_runs"])

    # ----- refusals with finished runs or without meta -------------------

    def test_OpenRunState_CheckpointWithoutMeta_RaisesAndChangesNothing(self) -> None:
        # Arrange
        CheckpointStore(self.output_dir).append(self._finished_record())
        checkpoint_bytes = self._checkpoint_path().read_bytes()
        expected_message_part = "written without a configuration fingerprint"

        # Act
        with self.assertRaises(CheckpointError) as raised:
            with open_run_state(
                CheckpointStore(self.output_dir), self._fingerprint(), no_resume=False
            ):
                pass

        # Assert
        self.assertIn(expected_message_part, str(raised.exception))
        self.assertEqual(self._checkpoint_path().read_bytes(), checkpoint_bytes)
        self.assertFalse((self.output_dir / META_FILENAME).exists())

    def test_OpenRunState_FingerprintDiffersWithFinishedRuns_RaisesNamingFieldsAndWritesNothing(
        self,
    ) -> None:
        # Arrange
        saved = self._fingerprint(skill="sha256:skill-a", timeout=300)
        current = self._fingerprint(skill="sha256:skill-b", timeout=600)
        self._write_meta(saved)
        CheckpointStore(self.output_dir).append(self._finished_record())
        meta_bytes = (self.output_dir / META_FILENAME).read_bytes()
        expected_message = (
            f"configuration differs from the checkpoint in {self.output_dir}: "
            "changed fields: skill, timeout. Use a new --output-dir, or --no-resume "
            "to start over, which deletes the finished runs."
        )

        # Act
        with self.assertRaises(CheckpointError) as raised:
            with open_run_state(CheckpointStore(self.output_dir), current, no_resume=False):
                pass

        # Assert
        self.assertEqual(str(raised.exception), expected_message)
        self.assertEqual((self.output_dir / META_FILENAME).read_bytes(), meta_bytes)

    def test_OpenRunState_FingerprintDiffersWithOnlyStartRecord_ReplacesMetaKeepingSavedMaxRuns(
        self,
    ) -> None:
        # Arrange
        self._write_meta(self._fingerprint(timeout=100), max_runs=4)
        self._write_checkpoint_text(self._start_line() + "\n")
        current = self._fingerprint(timeout=300)
        expected_max_runs = 4

        # Act
        with open_run_state(CheckpointStore(self.output_dir), current, no_resume=False) as state:
            yielded_max_runs = state.max_runs

        # Assert
        self.assertEqual(yielded_max_runs, expected_max_runs)
        meta = self._read_meta()
        self.assertEqual(meta["fingerprint"], current)
        self.assertEqual(meta["max_runs"], expected_max_runs)

    def test_OpenRunState_FingerprintDiffersWithOnlyStartRecord_ReplaceFailureRaisesAndKeepsOldMeta(
        self,
    ) -> None:
        # Arrange
        self._write_meta(self._fingerprint(timeout=100), max_runs=2)
        self._write_checkpoint_text(self._start_line() + "\n")
        meta_bytes = (self.output_dir / META_FILENAME).read_bytes()
        current = self._fingerprint(timeout=300)

        # Act
        with mock.patch("os.replace", side_effect=OSError("simulated replace failure")):
            with self.assertRaises(CheckpointError):
                with open_run_state(CheckpointStore(self.output_dir), current, no_resume=False):
                    pass

        # Assert
        self.assertEqual((self.output_dir / META_FILENAME).read_bytes(), meta_bytes)
        self.assertEqual(self._temp_meta_files(), [])

    def test_OpenRunState_UnreadableMetaOnResume_RaisesNamingMetaFileAndKeepsIt(self) -> None:
        # Arrange
        raw_meta = "{not-json"
        self._write_meta(None, raw_text=raw_meta)
        meta_bytes = (self.output_dir / META_FILENAME).read_bytes()
        expected_name = META_FILENAME

        # Act
        with self.assertRaises(CheckpointError) as raised:
            with open_run_state(CheckpointStore(self.output_dir), self._fingerprint(), no_resume=False):
                pass

        # Assert
        self.assertIn(expected_name, str(raised.exception))
        self.assertEqual((self.output_dir / META_FILENAME).read_bytes(), meta_bytes)

    def test_OpenRunState_NoResumeWithCorruptCheckpointAndMeta_ResetsCheckpointAndWritesNewMeta(
        self,
    ) -> None:
        # Arrange
        self._write_meta(None, raw_text="{not-json-meta")
        self._write_checkpoint_text("{not-json-line\n")
        current = self._fingerprint()

        # Act
        with open_run_state(CheckpointStore(self.output_dir), current, no_resume=True) as state:
            yielded_max_runs = state.max_runs

        # Assert
        self.assertIsNone(yielded_max_runs)
        checkpoint_path = self._checkpoint_path()
        self.assertTrue(
            not checkpoint_path.exists() or checkpoint_path.read_bytes() == b"",
            "no_resume must reset the checkpoint",
        )
        meta = self._read_meta()
        self.assertEqual(meta["fingerprint"], current)
        self.assertIsNone(meta["max_runs"])

    def test_OpenRunState_ChangedTimeoutRefusalWithLeftoverMetaTemp_KeepsEveryFileUnchanged(
        self,
    ) -> None:
        # Arrange
        self._write_meta(self._fingerprint(timeout=100))
        CheckpointStore(self.output_dir).append(self._finished_record())
        (self.output_dir / LOCK_FILENAME).touch()
        (self.output_dir / USERS_LOCK_FILENAME).touch()
        leftover = self.output_dir / ".checkpoint.meta.json.zz.tmp"
        leftover.write_bytes(b"partial")
        snapshot_before = self._folder_snapshot()
        current = self._fingerprint(timeout=600)
        expected_leftover_name = leftover.name

        # Act
        captured = self._open_capturing(current)

        # Assert
        self.assertIsInstance(captured, CheckpointError, msg=f"raised {captured!r}")
        self.assertEqual(self._folder_snapshot(), snapshot_before)
        self.assertIn(expected_leftover_name, self._temp_meta_files())

    def test_OpenRunState_MetaFingerprintWrongShape_RaisesNamingMetaFileAndKeepsIt(self) -> None:
        # Arrange
        payload = {
            "schema_version": META_SCHEMA_VERSION,
            "fingerprint": {"global": 3},
            "max_runs": None,
        }
        self._write_meta(None, raw_text=json.dumps(payload, sort_keys=True, indent=2) + "\n")
        meta_bytes = (self.output_dir / META_FILENAME).read_bytes()
        expected_name = META_FILENAME

        # Act
        captured = self._open_capturing(self._fingerprint())

        # Assert
        self.assertIsInstance(captured, CheckpointError, msg=f"raised {captured!r}")
        self.assertIn(expected_name, str(captured))
        self.assertEqual((self.output_dir / META_FILENAME).read_bytes(), meta_bytes)

    def test_OpenRunState_MetaDeeplyNested_RaisesNamingMetaFileAndKeepsIt(self) -> None:
        # Arrange
        nesting = "[" * DEEP_NESTING_DEPTH + "]" * DEEP_NESTING_DEPTH
        raw_meta = '{"schema_version": 1, "fingerprint": ' + nesting + ', "max_runs": null}\n'
        self._write_meta(None, raw_text=raw_meta)
        meta_bytes = (self.output_dir / META_FILENAME).read_bytes()
        expected_name = META_FILENAME

        # Act
        captured = self._open_capturing(self._fingerprint())

        # Assert
        self.assertIsInstance(captured, CheckpointError, msg=f"raised {captured!r}")
        self.assertIn(expected_name, str(captured))
        self.assertEqual((self.output_dir / META_FILENAME).read_bytes(), meta_bytes)

    def test_OpenRunState_MetaWithoutMaxRunsKey_RaisesNamingMetaFileAndKeepsIt(self) -> None:
        # Arrange
        payload = {
            "schema_version": META_SCHEMA_VERSION,
            "fingerprint": self._fingerprint(),
        }
        self._write_meta(None, raw_text=json.dumps(payload, sort_keys=True, indent=2) + "\n")
        meta_bytes = (self.output_dir / META_FILENAME).read_bytes()
        expected_name = META_FILENAME

        # Act
        captured = self._open_capturing(self._fingerprint())

        # Assert
        self.assertIsInstance(captured, CheckpointError, msg=f"raised {captured!r}")
        self.assertIn(expected_name, str(captured))
        self.assertEqual((self.output_dir / META_FILENAME).read_bytes(), meta_bytes)

    def test_OpenRunState_MetaWithNegativeMaxRuns_RaisesNamingMetaFileAndKeepsIt(self) -> None:
        # Arrange
        self._write_meta(self._fingerprint(), max_runs=-1)
        meta_bytes = (self.output_dir / META_FILENAME).read_bytes()
        expected_name = META_FILENAME

        # Act
        captured = self._open_capturing(self._fingerprint())

        # Assert
        self.assertIsInstance(captured, CheckpointError, msg=f"raised {captured!r}")
        self.assertIn(expected_name, str(captured))
        self.assertEqual((self.output_dir / META_FILENAME).read_bytes(), meta_bytes)

    def test_OpenRunState_MetaWithZeroMaxRuns_RaisesNamingMetaFileAndKeepsIt(self) -> None:
        # Arrange
        self._write_meta(self._fingerprint(), max_runs=0)
        meta_bytes = (self.output_dir / META_FILENAME).read_bytes()
        expected_name = META_FILENAME

        # Act
        captured = self._open_capturing(self._fingerprint())

        # Assert
        self.assertIsInstance(captured, CheckpointError, msg=f"raised {captured!r}")
        self.assertIn(expected_name, str(captured))
        self.assertEqual((self.output_dir / META_FILENAME).read_bytes(), meta_bytes)

    def test_OpenRunState_MetaWrongSchemaVersion_RaisesNamingMetaFileAndKeepsIt(self) -> None:
        # Arrange
        payload = {
            "schema_version": META_SCHEMA_VERSION + 1,
            "fingerprint": self._fingerprint(),
            "max_runs": None,
        }
        self._write_meta(None, raw_text=json.dumps(payload, sort_keys=True, indent=2) + "\n")
        meta_bytes = (self.output_dir / META_FILENAME).read_bytes()
        expected_name = META_FILENAME

        # Act
        captured = self._open_capturing(self._fingerprint())

        # Assert
        self.assertIsInstance(captured, CheckpointError, msg=f"raised {captured!r}")
        self.assertIn(expected_name, str(captured))
        self.assertEqual((self.output_dir / META_FILENAME).read_bytes(), meta_bytes)

    def test_OpenRunState_MetaWithStringMaxRuns_RaisesNamingMetaFileAndKeepsIt(self) -> None:
        # Arrange
        payload = {
            "schema_version": META_SCHEMA_VERSION,
            "fingerprint": self._fingerprint(),
            "max_runs": "5",
        }
        self._write_meta(None, raw_text=json.dumps(payload, sort_keys=True, indent=2) + "\n")
        meta_bytes = (self.output_dir / META_FILENAME).read_bytes()
        expected_name = META_FILENAME

        # Act
        captured = self._open_capturing(self._fingerprint())

        # Assert
        self.assertIsInstance(captured, CheckpointError, msg=f"raised {captured!r}")
        self.assertIn(expected_name, str(captured))
        self.assertEqual((self.output_dir / META_FILENAME).read_bytes(), meta_bytes)

    # ----- merge and temp-file handling ----------------------------------

    def test_OpenRunState_AddedHarnessAndCaseOnResume_MergesIntoSavedMeta(self) -> None:
        # Arrange
        saved = self._fingerprint(harnesses=("claude",), cases=("case-alpha",))
        current = self._fingerprint(
            harnesses=("claude", "agy"),
            cases=("case-alpha", "case-beta"),
        )
        self._write_meta(saved)
        expected_harnesses = {"claude", "agy"}
        expected_cases = {"case-alpha", "case-beta"}

        # Act
        with open_run_state(CheckpointStore(self.output_dir), current, no_resume=False):
            pass

        # Assert
        meta = self._read_meta()
        self.assertEqual(set(meta["fingerprint"]["harnesses"]), expected_harnesses)
        self.assertEqual(set(meta["fingerprint"]["cases"]), expected_cases)
        self.assertEqual(meta["fingerprint"]["harnesses"]["claude"], saved["harnesses"]["claude"])

    def test_OpenRunState_LeftoverMetaTempFile_IsRemovedWhileLocked(self) -> None:
        # Arrange
        fingerprint = self._fingerprint()
        self._write_meta(fingerprint)
        leftover = self.output_dir / ".checkpoint.meta.json.leftover.tmp"
        leftover.write_text("partial", encoding="utf-8")

        # Act
        with open_run_state(CheckpointStore(self.output_dir), fingerprint, no_resume=False):
            pass

        # Assert
        self.assertFalse(leftover.exists())
        self.assertEqual(self._read_meta()["fingerprint"], fingerprint)

    # ----- users lock across processes -----------------------------------

    def test_OpenRunState_FingerprintDiffersNoFinishedRunsAndOtherProcessUsesFolder_RaisesConfigurationDiffers(
        self,
    ) -> None:
        # Arrange
        saved = self._fingerprint(timeout=300)
        current = self._fingerprint(timeout=600)
        expected_child_prefix = f"{CHILD_ERROR_PREFIX} CheckpointError: configuration differs"

        # Act
        with open_run_state(CheckpointStore(self.output_dir), saved, no_resume=False):
            child_stdout, child_stderr = self._run_child("resume", current)

        # Assert
        self.assertTrue(
            child_stdout.startswith(expected_child_prefix),
            f"stdout={child_stdout!r} stderr={child_stderr!r}",
        )
        self.assertEqual(self._read_meta()["fingerprint"], saved)

    def test_OpenRunState_NoResumeWhileAnotherProcessUsesFolder_RaisesCheckpointError(self) -> None:
        # Arrange
        fingerprint = self._fingerprint()
        expected_child_prefix = f"{CHILD_ERROR_PREFIX} CheckpointError"

        # Act
        with open_run_state(CheckpointStore(self.output_dir), fingerprint, no_resume=False):
            child_stdout, child_stderr = self._run_child("no_resume", fingerprint)

        # Assert
        self.assertTrue(
            child_stdout.startswith(expected_child_prefix),
            f"stdout={child_stdout!r} stderr={child_stderr!r}",
        )

    def test_OpenRunState_ResumeWhileNoResumeHolderActive_RaisesCheckpointError(self) -> None:
        # Arrange
        fingerprint = self._fingerprint()
        expected_child_prefix = f"{CHILD_ERROR_PREFIX} CheckpointError"

        # Act
        with open_run_state(CheckpointStore(self.output_dir), fingerprint, no_resume=True):
            child_stdout, child_stderr = self._run_child("resume", fingerprint)

        # Assert
        self.assertTrue(
            child_stdout.startswith(expected_child_prefix),
            f"stdout={child_stdout!r} stderr={child_stderr!r}",
        )

    def test_OpenRunState_UsersLockHeldUntilContextExits_OtherProcessAllowedAfterExit(self) -> None:
        # Arrange
        fingerprint = self._fingerprint()
        expected_refused_prefix = f"{CHILD_ERROR_PREFIX} CheckpointError"
        expected_allowed = "OK"

        # Act
        with open_run_state(CheckpointStore(self.output_dir), fingerprint, no_resume=False):
            refused_stdout, refused_stderr = self._run_child("no_resume", fingerprint)
        allowed_stdout, allowed_stderr = self._run_child("no_resume", fingerprint)

        # Assert
        self.assertTrue(
            refused_stdout.startswith(expected_refused_prefix),
            f"stdout={refused_stdout!r} stderr={refused_stderr!r}",
        )
        self.assertEqual(allowed_stdout, expected_allowed, msg=allowed_stderr)

    # ----- run cap (max_runs) and its users lock ---------------------------

    def test_OpenRunState_CliCapOnFreshFolder_YieldsCapAndSavesIt(self) -> None:
        # Arrange
        fingerprint = self._fingerprint()
        cli_max_runs = 5
        expected_max_runs = 5

        # Act
        with open_run_state(
            CheckpointStore(self.output_dir), fingerprint, no_resume=False, cli_max_runs=cli_max_runs
        ) as state:
            yielded_max_runs = state.max_runs

        # Assert
        self.assertEqual(yielded_max_runs, expected_max_runs)
        self.assertEqual(self._read_meta()["max_runs"], expected_max_runs)

    def test_OpenRunState_SavedCapTighterThanCli_YieldsSavedCapAndKeepsIt(self) -> None:
        # Arrange
        fingerprint = self._fingerprint()
        self._write_meta(fingerprint, max_runs=3)
        cli_max_runs = 10
        expected_max_runs = 3

        # Act
        with open_run_state(
            CheckpointStore(self.output_dir), fingerprint, no_resume=False, cli_max_runs=cli_max_runs
        ) as state:
            yielded_max_runs = state.max_runs

        # Assert
        self.assertEqual(yielded_max_runs, expected_max_runs)
        self.assertEqual(self._read_meta()["max_runs"], expected_max_runs)

    def test_OpenRunState_CliCapTighterThanSaved_YieldsCliCapAndSavesIt(self) -> None:
        # Arrange
        fingerprint = self._fingerprint()
        self._write_meta(fingerprint, max_runs=10)
        cli_max_runs = 5
        expected_max_runs = 5

        # Act
        with open_run_state(
            CheckpointStore(self.output_dir), fingerprint, no_resume=False, cli_max_runs=cli_max_runs
        ) as state:
            yielded_max_runs = state.max_runs

        # Assert
        self.assertEqual(yielded_max_runs, expected_max_runs)
        self.assertEqual(self._read_meta()["max_runs"], expected_max_runs)

    def test_OpenRunState_CliCapTighterThanSavedWithFinishedRuns_YieldsCliCapAndSavesIt(self) -> None:
        # Arrange
        fingerprint = self._fingerprint()
        self._write_meta(fingerprint, max_runs=10)
        CheckpointStore(self.output_dir).append(self._finished_record())
        cli_max_runs = 4
        expected_max_runs = 4

        # Act
        with open_run_state(
            CheckpointStore(self.output_dir), fingerprint, no_resume=False, cli_max_runs=cli_max_runs
        ) as state:
            yielded_max_runs = state.max_runs

        # Assert
        self.assertEqual(yielded_max_runs, expected_max_runs)
        self.assertEqual(self._read_meta()["max_runs"], expected_max_runs)

    def test_OpenRunState_LooserCliCapWithFinishedRuns_KeepsSavedCap(self) -> None:
        # Arrange
        fingerprint = self._fingerprint()
        self._write_meta(fingerprint, max_runs=2)
        CheckpointStore(self.output_dir).append(self._finished_record())
        cli_max_runs = 10
        expected_max_runs = 2

        # Act
        with open_run_state(
            CheckpointStore(self.output_dir), fingerprint, no_resume=False, cli_max_runs=cli_max_runs
        ) as state:
            yielded_max_runs = state.max_runs

        # Assert
        self.assertEqual(yielded_max_runs, expected_max_runs)
        self.assertEqual(self._read_meta()["max_runs"], expected_max_runs)

    def test_OpenRunState_NoResumeWithSavedCapAndCli_IgnoresSavedCapAndYieldsCli(self) -> None:
        # Arrange
        fingerprint = self._fingerprint()
        self._write_meta(fingerprint, max_runs=3)
        cli_max_runs = 7
        expected_max_runs = 7

        # Act
        with open_run_state(
            CheckpointStore(self.output_dir), fingerprint, no_resume=True, cli_max_runs=cli_max_runs
        ) as state:
            yielded_max_runs = state.max_runs

        # Assert
        self.assertEqual(yielded_max_runs, expected_max_runs)
        self.assertEqual(self._read_meta()["max_runs"], expected_max_runs)

    def test_OpenRunState_NoResumeWithSavedCapAndNoCli_YieldsNoCap(self) -> None:
        # Arrange
        fingerprint = self._fingerprint()
        self._write_meta(fingerprint, max_runs=3)
        expected_max_runs = None

        # Act
        with open_run_state(CheckpointStore(self.output_dir), fingerprint, no_resume=True) as state:
            yielded_max_runs = state.max_runs

        # Assert
        self.assertEqual(yielded_max_runs, expected_max_runs)
        self.assertIsNone(self._read_meta()["max_runs"])

    def test_OpenRunState_SavedCapWithoutCli_TakesExclusiveUsersLock(self) -> None:
        # Arrange
        fingerprint = self._fingerprint()
        self._write_meta(fingerprint, max_runs=5)
        expected_child_prefix = f"{CHILD_ERROR_PREFIX} CheckpointError"

        # Act
        with open_run_state(CheckpointStore(self.output_dir), fingerprint, no_resume=False):
            child_stdout, child_stderr = self._run_child("resume", fingerprint)

        # Assert
        self.assertTrue(
            child_stdout.startswith(expected_child_prefix),
            f"stdout={child_stdout!r} stderr={child_stderr!r}",
        )

    @unittest.skipUnless(fcntl is not None, "fcntl is POSIX-only")
    def test_OpenRunState_CliCapOnFreshFolder_TakesExclusiveUsersLock(self) -> None:
        # Arrange
        fingerprint = self._fingerprint()
        cli_max_runs = 5
        users_lock_path = self.output_dir / USERS_LOCK_FILENAME
        expected_shared_refused = True

        # Act
        with open_run_state(
            CheckpointStore(self.output_dir), fingerprint, no_resume=False, cli_max_runs=cli_max_runs
        ):
            actual_shared_refused = self._shared_lock_refused(users_lock_path)

        # Assert
        self.assertEqual(actual_shared_refused, expected_shared_refused)

    def test_OpenRunState_NoCapOnEitherSide_OtherUncappedProcessShares(self) -> None:
        # Arrange
        fingerprint = self._fingerprint()
        expected_allowed = "OK"

        # Act
        with open_run_state(CheckpointStore(self.output_dir), fingerprint, no_resume=False):
            child_stdout, child_stderr = self._run_child("resume", fingerprint)

        # Assert
        self.assertEqual(child_stdout, expected_allowed, msg=child_stderr)


if __name__ == "__main__":
    unittest.main()
