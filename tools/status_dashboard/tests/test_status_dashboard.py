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


if __name__ == "__main__":
    unittest.main()
