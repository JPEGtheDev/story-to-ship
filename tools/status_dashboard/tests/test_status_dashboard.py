"""Tests for argument parsing and exit 2 on invalid invocations."""

import io
import json
import os
import sys
import tempfile
import unittest

MODULE_FOLDER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if MODULE_FOLDER not in sys.path:
    sys.path.insert(0, MODULE_FOLDER)

import status_dashboard  # noqa: E402

DATA_FLAGS = ("--status", "--eval-report", "--telemetry")
ALL_FLAGS = (
    "--out",
    "--status",
    "--eval-report",
    "--telemetry",
    "--title",
    "--json",
)


class ArgumentParsingTest(unittest.TestCase):
    def test_invalid_invocations_exit_2_and_valid_run_writes_file(self):
        with tempfile.TemporaryDirectory() as folder:
            status = os.path.join(folder, "status.json")
            with open(status, "w", encoding="utf-8") as handle:
                json.dump({"page_title": "T"}, handle)
            out = os.path.join(folder, "out.html")

            error_cases = (
                ("only --out, no data input", ["--out", out], DATA_FLAGS),
                ("missing --out", ["--status", status], ("--out",)),
                (
                    "unknown flag",
                    ["--status", status, "--out", out, "--bogus"],
                    ("--bogus",),
                ),
                (
                    "repeated --status",
                    ["--status", status, "--status", status, "--out", out],
                    ("--status",),
                ),
                (
                    "abbreviation of --eval-report",
                    ["--eval", "x.json", "--out", out],
                    ("--eval",),
                ),
                (
                    "--out with no value",
                    ["--status", status, "--out"],
                    ("--out",),
                ),
            )

            for label, argv, expected_mentions in error_cases:
                for extra in ([], ["--json"]):
                    case_argv = argv + extra
                    with self.subTest(case=label, json=bool(extra)):
                        stdout = io.StringIO()
                        stderr = io.StringIO()
                        code = status_dashboard.main(
                            case_argv, stdout=stdout, stderr=stderr
                        )
                        err = stderr.getvalue()
                        self.assertEqual(code, 2)
                        self.assertEqual(stdout.getvalue(), "")
                        self.assertTrue(err, "stderr must be non-empty")
                        self.assertTrue(err.isascii(), "stderr must be ASCII")
                        self.assertTrue(
                            any(text in err for text in expected_mentions),
                            "stderr must name the offending argument: %r"
                            % (err,),
                        )
                        self.assertFalse(
                            os.path.exists(out),
                            "--out must not be written on an error",
                        )

            with self.subTest(case="--help"):
                stdout = io.StringIO()
                stderr = io.StringIO()
                code = status_dashboard.main(
                    ["--help"], stdout=stdout, stderr=stderr
                )
                text = stdout.getvalue() + stderr.getvalue()
                self.assertEqual(code, 0)
                self.assertTrue(text.isascii(), "help text must be ASCII")
                for flag in ALL_FLAGS:
                    self.assertIn(flag, text)

            with self.subTest(case="--out=x form with --json"):
                stdout = io.StringIO()
                stderr = io.StringIO()
                code = status_dashboard.main(
                    ["--status", status, "--out=" + out, "--json"],
                    stdout=stdout,
                    stderr=stderr,
                )
                self.assertEqual(code, 0)
                self.assertTrue(os.path.exists(out))


BAD_INPUT_CASES = (
    ("nonexistent path", None, DATA_FLAGS),
    ("empty file", b"", DATA_FLAGS),
    ("invalid UTF-8", b"\xff\xfe{", DATA_FLAGS),
    ("UTF-8 BOM before JSON", b"\xef\xbb\xbf{}", DATA_FLAGS),
    ("malformed JSON", b"{", DATA_FLAGS),
    ("NaN constant", b'{"a": NaN}', DATA_FLAGS),
    ("Infinity constant", b'{"a": Infinity}', DATA_FLAGS),
    ("lone surrogate escape", b'{"a": "\\ud800"}', DATA_FLAGS),
    ("deeply nested JSON", b"[" * 100000 + b"]" * 100000, DATA_FLAGS),
    ("top-level list", b"[]", DATA_FLAGS),
    ("top-level number", b"3", DATA_FLAGS),
    ("unreadable file", "unreadable", DATA_FLAGS),
    (
        "eval report without by_harness or cases",
        b'{"schema_version": "1"}',
        ("--eval-report",),
    ),
)


class InputLoadingTest(unittest.TestCase):
    def test_bad_inputs_exit_2_and_good_inputs_load(self):
        with tempfile.TemporaryDirectory() as folder:
            counter = 0

            def fresh_paths():
                nonlocal counter
                counter += 1
                input_path = os.path.join(folder, "input-%d.json" % counter)
                out = os.path.join(folder, "out-%d.html" % counter)
                return input_path, out

            for label, payload, flags in BAD_INPUT_CASES:
                for flag in flags:
                    for extra in ([], ["--json"]):
                        input_path, out = fresh_paths()
                        unreadable = payload == "unreadable"
                        if payload is not None and not unreadable:
                            with open(input_path, "wb") as handle:
                                handle.write(payload)
                        case = "%s %s json=%s" % (label, flag, bool(extra))
                        with self.subTest(case=case):
                            if unreadable:
                                is_root = hasattr(os, "geteuid") and (
                                    os.geteuid() == 0
                                )
                                if is_root:
                                    self.skipTest("root ignores file modes")
                                with open(input_path, "wb") as handle:
                                    handle.write(b"{}")
                                os.chmod(input_path, 0o000)
                            try:
                                stdout = io.StringIO()
                                stderr = io.StringIO()
                                code = status_dashboard.main(
                                    [flag, input_path, "--out", out] + extra,
                                    stdout=stdout,
                                    stderr=stderr,
                                )
                                err = stderr.getvalue()
                                self.assertEqual(code, 2)
                                self.assertEqual(stdout.getvalue(), "")
                                self.assertTrue(
                                    err, "stderr must be non-empty"
                                )
                                self.assertTrue(
                                    err.isascii(), "stderr must be ASCII"
                                )
                                self.assertIn(
                                    ascii(input_path)[1:-1],
                                    err,
                                    "stderr must name the file",
                                )
                                self.assertNotIn(
                                    "Traceback",
                                    err,
                                    "stderr must not carry a traceback",
                                )
                                self.assertFalse(
                                    os.path.exists(out),
                                    "--out must not be written on an error",
                                )
                            finally:
                                if unreadable:
                                    os.chmod(input_path, 0o600)

            good_cases = (
                ("status object", "--status", b'{"page_title": "T"}', None),
                ("telemetry object", "--telemetry", b"{}", None),
                (
                    "eval report by_harness",
                    "--eval-report",
                    b'{"summary": {"by_harness": {}}}',
                    None,
                ),
                (
                    "eval report cases",
                    "--eval-report",
                    b'{"cases": {}}',
                    None,
                ),
                (
                    "status in non-ASCII folder",
                    "--status",
                    b'{"page_title": "T"}',
                    "caf\u00e9",
                ),
            )
            for label, flag, payload, subfolder in good_cases:
                input_path, out = fresh_paths()
                if subfolder is not None:
                    input_folder = os.path.join(folder, subfolder)
                    os.makedirs(input_folder, exist_ok=True)
                    input_path = os.path.join(input_folder, "input.json")
                    out = os.path.join(input_folder, "out.html")
                with open(input_path, "wb") as handle:
                    handle.write(payload)
                with self.subTest(case=label):
                    stdout = io.StringIO()
                    stderr = io.StringIO()
                    code = status_dashboard.main(
                        [flag, input_path, "--out", out],
                        stdout=stdout,
                        stderr=stderr,
                    )
                    self.assertEqual(code, 0)
                    self.assertEqual(stdout.getvalue(), "")
                    self.assertEqual(stderr.getvalue(), "")
                    self.assertTrue(os.path.exists(out), "--out must exist")


if __name__ == "__main__":
    unittest.main()
