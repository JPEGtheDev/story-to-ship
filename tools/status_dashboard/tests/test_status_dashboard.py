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


class SanitizerTest(unittest.TestCase):
    def test_escape_link_and_ascii_rules(self):
        escape_cases = (
            (
                "<script>alert(1)</script>",
                "&lt;script&gt;alert(1)&lt;/script&gt;",
            ),
            ('a"b\'c&d', "a&quot;b&#x27;c&amp;d"),
            (None, ""),
            (5, "5"),
            ("caf\u00e9", "caf\u00e9"),
        )
        for value, expected in escape_cases:
            with self.subTest(esc=repr(value)):
                self.assertEqual(status_dashboard.esc(value), expected)

        allowed_links = (
            ("https://github.com/example/repo/pull/1",
             "https://github.com/example/repo/pull/1"),
            (" https://x.example/a?b=1&c=2 ",
             "https://x.example/a?b=1&c=2"),
            ("HTTP://X.EXAMPLE/", "HTTP://X.EXAMPLE/"),
            ("http://x.example", "http://x.example"),
            ("#section-1", "#section-1"),
            ("  #frag ", "#frag"),
        )
        for url, expected in allowed_links:
            with self.subTest(safe_link=repr(url)):
                self.assertEqual(status_dashboard.safe_link(url), expected)

        rejected_links = (
            "JavaScript:alert(1)",
            "javascript:alert(1)",
            " javascript:alert(1)",
            "data:text/html,<svg>",
            "vbscript:msgbox(1)",
            "//evil.example/x",
            "ftp://x.example",
            "mailto:a@b.example",
            "",
            "   ",
            None,
            5,
            "https:/x",
            "https:",
            "relative/path.html",
            "\tjava\nscript:alert(1)",
        )
        for url in rejected_links:
            with self.subTest(safe_link=repr(url)):
                self.assertIsNone(status_dashboard.safe_link(url))

        ascii_cases = (
            ("caf\u00e9", "caf&#233;"),
            ("a\u20acb", "a&#8364;b"),
            ("\U0001F600", "&#128512;"),
            ("plain <b>x</b>", "plain <b>x</b>"),
        )
        for html, expected in ascii_cases:
            with self.subTest(to_ascii=repr(html)):
                self.assertEqual(status_dashboard.to_ascii(html), expected)

        mixed = status_dashboard.to_ascii(
            "x \u00e9 \u20ac \U0001F600 <b>ok</b>"
        )
        with self.subTest(case="mixed string is ASCII"):
            self.assertTrue(mixed.isascii(), "to_ascii output must be ASCII")


class PageShellTest(unittest.TestCase):
    def _run(self, argv):
        """Run main() and return (exit code, stdout text, stderr text)."""
        stdout = io.StringIO()
        stderr = io.StringIO()
        try:
            code = status_dashboard.main(argv, stdout=stdout, stderr=stderr)
        except Exception as error:
            self.fail("main() raised %s" % ascii(error))
        return code, stdout.getvalue(), stderr.getvalue()

    def _read_ascii(self, path):
        """Return the written file decoded as ASCII, or fail the subTest."""
        if not os.path.isfile(path):
            self.fail("output file was not written: %s" % ascii(path))
        with open(path, "rb") as handle:
            raw = handle.read()
        try:
            return raw.decode("ascii")
        except UnicodeDecodeError as error:
            self.fail("output is not ASCII: %s" % ascii(error))

    def test_page_shell_title_and_out_paths(self):
        default_title = "Story-to-Ship Status Dashboard"
        with tempfile.TemporaryDirectory() as folder:

            def write_json(name, value):
                path = os.path.join(folder, name)
                with open(path, "w", encoding="utf-8") as handle:
                    json.dump(value, handle)
                return path

            empty = write_json("empty.json", {})
            board = write_json("board.json", {"page_title": "Board"})
            report = write_json("report.json", {"cases": {}})

            with self.subTest(case="shell"):
                out = os.path.join(folder, "shell.html")
                code, _, _ = self._run(["--status", empty, "--out", out])
                self.assertEqual(code, 0)
                text = self._read_ascii(out)
                lower = text.lower()
                self.assertTrue(text.startswith("<!DOCTYPE html>"))
                self.assertTrue(text.isascii())
                for needle in (
                    '<html lang="en">',
                    '<meta charset="utf-8">',
                    'name="viewport"',
                    "prefers-color-scheme: dark",
                    "prefers-color-scheme: light",
                    "system-ui",
                    "ui-monospace",
                    "overflow-x: auto",
                    "<style>",
                    "</style>",
                ):
                    self.assertIn(needle, lower)
                for banned in (
                    "<script",
                    "<link",
                    "@import",
                    "url(",
                    "http://",
                    "https://",
                ):
                    self.assertNotIn(banned, lower)

            with self.subTest(case="default title"):
                out = os.path.join(folder, "default.html")
                code, _, _ = self._run(["--status", empty, "--out", out])
                self.assertEqual(code, 0)
                text = self._read_ascii(out)
                self.assertIn("<title>%s</title>" % default_title, text)
                self.assertIn("<h1>%s</h1>" % default_title, text)

            with self.subTest(case="status title"):
                out = os.path.join(folder, "status_title.html")
                code, _, _ = self._run(["--status", board, "--out", out])
                self.assertEqual(code, 0)
                text = self._read_ascii(out)
                self.assertIn("<title>Board</title>", text)
                self.assertIn("<h1>Board</h1>", text)

            with self.subTest(case="--title wins over status title"):
                out = os.path.join(folder, "title_wins.html")
                code, _, _ = self._run(
                    ["--status", board, "--title", "My Board", "--out", out]
                )
                self.assertEqual(code, 0)
                text = self._read_ascii(out)
                self.assertIn("<title>My Board</title>", text)
                self.assertIn("<h1>My Board</h1>", text)
                self.assertNotIn("<title>Board</title>", text)
                self.assertNotIn("<h1>Board</h1>", text)

            with self.subTest(case="escaped title"):
                out = os.path.join(folder, "escaped.html")
                title = '<b>"x"</b> caf\u00e9'
                expected = "&lt;b&gt;&quot;x&quot;&lt;/b&gt; caf&#233;"
                code, _, _ = self._run(
                    ["--status", empty, "--title", title, "--out", out]
                )
                self.assertEqual(code, 0)
                text = self._read_ascii(out)
                self.assertIn("<title>%s</title>" % expected, text)
                self.assertIn("<h1>%s</h1>" % expected, text)
                self.assertNotIn("<b>", text)

            with self.subTest(case="eval report alone renders the shell"):
                out = os.path.join(folder, "eval_only.html")
                code, _, _ = self._run(["--eval-report", report, "--out", out])
                self.assertEqual(code, 0)
                text = self._read_ascii(out)
                self.assertIn("<title>%s</title>" % default_title, text)

            with self.subTest(case="missing parent folders are created"):
                out = os.path.join(folder, "a", "b", "c.html")
                code, _, _ = self._run(["--status", empty, "--out", out])
                self.assertEqual(code, 0)
                self.assertTrue(os.path.isfile(out))

            with self.subTest(case="relative --out with no folder part"):
                rel_folder = os.path.join(folder, "rel")
                os.mkdir(rel_folder)
                old_cwd = os.getcwd()
                try:
                    os.chdir(rel_folder)
                    code, _, _ = self._run(
                        ["--status", empty, "--out", "rel.html"]
                    )
                finally:
                    os.chdir(old_cwd)
                self.assertEqual(code, 0)
                self.assertTrue(
                    os.path.isfile(os.path.join(rel_folder, "rel.html"))
                )

            with self.subTest(case="trailing slash --out is rejected"):
                target = os.path.join(folder, "dir")
                code, stdout, stderr = self._run(
                    ["--status", empty, "--out", target + os.sep]
                )
                self.assertEqual(code, 2)
                self.assertEqual(stdout, "")
                self.assertTrue(stderr)
                self.assertTrue(stderr.isascii())
                self.assertIn("--out", stderr)
                self.assertFalse(os.path.exists(target))


if __name__ == "__main__":
    unittest.main()
