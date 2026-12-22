"""Tests for the status dashboard CLI: arguments, inputs and rendering."""

import errno
import io
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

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

# Code for "python -c": runs main() in a fresh interpreter. Extra statements
# (each ending in a semicolon) go between the two parts. The parts are joined,
# never %-formatted, so a percent sign in the checkout path is harmless.
CHILD_CODE_HEAD = (
    "import os, sys; sys.path.insert(0, "
    + ascii(MODULE_FOLDER)
    + "); import status_dashboard; "
)
CHILD_CODE_TAIL = " sys.exit(status_dashboard.main(sys.argv[1:]))"
SUBPROCESS_TIMEOUT = 60


def setUpModule():
    """Keep color and text encoding settings of the caller out of the runs.

    Child processes copy os.environ, so one patch covers them and the
    in-process runs alike; the original environment is restored afterwards.
    Children always run in UTF-8 mode with no stream encoding override.
    """
    patcher = mock.patch.dict(
        os.environ, {"NO_COLOR": "1", "PYTHONUTF8": "1"}
    )
    patcher.start()
    unittest.addModuleCleanup(patcher.stop)
    os.environ.pop("FORCE_COLOR", None)
    os.environ.pop("PYTHONIOENCODING", None)
    os.environ["PYTHON_COLORS"] = "0"


def _utf8_name(text):
    """Return text as a file name that holds its UTF-8 bytes in any locale."""
    return os.fsdecode(text.encode("utf-8"))


def _child_argv(argv, prefix=""):
    """Return the command line that runs main(argv) in a fresh interpreter."""
    code = CHILD_CODE_HEAD + prefix + CHILD_CODE_TAIL
    return [sys.executable, "-B", "-c", code] + list(argv)


def _error_lines(text):
    """Return the lines of text that carry the tool's error message."""
    return [line for line in text.splitlines() if "error:" in line]


class ArgumentParsingTest(unittest.TestCase):
    def test_invalid_invocations_exit_2_and_valid_run_writes_file(self):
        with tempfile.TemporaryDirectory() as folder:
            status = _write_json(
                os.path.join(folder, "status.json"), {"page_title": "T"}
            )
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
                    ("--eval x.json",),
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
                        lines = _error_lines(err)
                        self.assertEqual(len(lines), 1, err)
                        for text in expected_mentions:
                            self.assertIn(
                                text,
                                lines[0],
                                "the error line must name the offending "
                                "argument",
                            )
                        self.assertFalse(
                            os.path.exists(out),
                            "--out must not be written on an error",
                        )

    def test_help_lists_every_flag_in_ascii_and_exits_0(self):
        stdout = io.StringIO()
        stderr = io.StringIO()
        code = status_dashboard.main(["--help"], stdout=stdout, stderr=stderr)
        text = stdout.getvalue() + stderr.getvalue()
        self.assertEqual(code, 0)
        self.assertTrue(text.isascii(), "help text must be ASCII")
        for flag in ALL_FLAGS:
            self.assertIn(flag, text)

    def test_out_equals_form_with_json_writes_the_page(self):
        with tempfile.TemporaryDirectory() as folder:
            status = _write_json(
                os.path.join(folder, "status.json"), {"page_title": "T"}
            )
            out = os.path.join(folder, "out.html")
            code = status_dashboard.main(
                ["--status", status, "--out=" + out, "--json"],
                stdout=io.StringIO(),
                stderr=io.StringIO(),
            )
            self.assertEqual(code, 0)
            self.assertTrue(os.path.exists(out))

    def test_argument_errors_are_one_escaped_ascii_line(self):
        stderr = io.StringIO()
        code = status_dashboard.main(
            ["--out", "x.html", "--bo\x1bgus\nzz", "\u00e9"],
            stdout=io.StringIO(),
            stderr=stderr,
        )
        text = stderr.getvalue()
        self.assertEqual(code, 2)
        self.assertTrue(text.isascii())
        self.assertEqual(len(_error_lines(text)), 1, ascii(text))
        controls = [c for c in text if ord(c) < 32 and c != "\n"]
        self.assertEqual(controls, [], ascii(text))
        self.assertIn("\\x1bgus\\x0azz", text)


BAD_INPUT_CASES = (
    ("nonexistent path", None, DATA_FLAGS),
    ("empty file", b"", DATA_FLAGS),
    ("invalid UTF-8", b"\xff\xfe{", DATA_FLAGS),
    ("UTF-8 byte order mark (BOM) before JSON", b"\xef\xbb\xbf{}", DATA_FLAGS),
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


def _fresh_paths_in(folder):
    """Return a function that gives a new (input path, out path) each call."""
    counter = 0

    def fresh_paths():
        nonlocal counter
        counter += 1
        input_path = os.path.join(folder, "input-%d.json" % counter)
        out = os.path.join(folder, "out-%d.html" % counter)
        return input_path, out

    return fresh_paths


class InputLoadingTest(unittest.TestCase):
    def test_bad_inputs_exit_2_naming_the_file(self):
        with tempfile.TemporaryDirectory() as folder:
            fresh_paths = _fresh_paths_in(folder)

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

    def test_good_inputs_load_and_write_the_page(self):
        with tempfile.TemporaryDirectory() as folder:
            fresh_paths = _fresh_paths_in(folder)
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
                    _utf8_name("caf\u00e9"),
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
    def test_esc_escapes_markup_and_quotes(self):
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

    def test_safe_link_keeps_only_http_https_and_fragment_links(self):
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

    def test_to_ascii_turns_non_ascii_into_character_references(self):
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


class _RenderTestCase(unittest.TestCase):
    """Shared helpers: run main() and read the written page as ASCII."""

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

    def _assert_input_rejected(self, folder, flag, payload, field):
        """Run flag with payload as its input; expect exit 2 naming field.

        The input file has a fixed name, so only the error text itself can
        carry the field name once the file path is cut out of it.
        """
        bad = _write_json(os.path.join(folder, "bad-input.json"), payload)
        out = os.path.join(folder, "bad-input.html")
        code, stdout, stderr = self._run([flag, bad, "--out", out])
        self.assertEqual(code, 2)
        self.assertEqual(stdout, "")
        self.assertTrue(stderr, "stderr must be non-empty")
        self.assertTrue(stderr.isascii(), "stderr must be ASCII")
        shown_path = ascii(bad)[1:-1]
        self.assertIn(shown_path, stderr)
        self.assertIn(field, stderr.replace(shown_path, ""))
        self.assertFalse(
            os.path.exists(out), "--out must not be written on an error"
        )


class PageShellTest(_RenderTestCase):
    DEFAULT_TITLE = "Story-to-Ship Status Dashboard"

    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.folder = scratch.name
        self.empty = _write_json(os.path.join(self.folder, "empty.json"), {})
        self.board = _write_json(
            os.path.join(self.folder, "board.json"), {"page_title": "Board"}
        )
        self.report = _write_json(
            os.path.join(self.folder, "report.json"), {"cases": {}}
        )

    def _render(self, name, argv):
        """Run main() with argv plus --out name; return the page text."""
        out = os.path.join(self.folder, name)
        code, _, _ = self._run(argv + ["--out", out])
        self.assertEqual(code, 0)
        return self._read_ascii(out)

    def test_page_is_a_self_contained_html_shell(self):
        text = self._render("shell.html", ["--status", self.empty])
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

    def test_eval_report_alone_renders_the_shell(self):
        text = self._render("eval_only.html", ["--eval-report", self.report])
        self.assertIn("<title>%s</title>" % self.DEFAULT_TITLE, text)

    def test_default_title_without_any_title_input(self):
        text = self._render("default.html", ["--status", self.empty])
        self.assertIn("<title>%s</title>" % self.DEFAULT_TITLE, text)
        self.assertIn("<h1>%s</h1>" % self.DEFAULT_TITLE, text)

    def test_status_page_title_is_used(self):
        text = self._render("status_title.html", ["--status", self.board])
        self.assertIn("<title>Board</title>", text)
        self.assertIn("<h1>Board</h1>", text)

    def test_title_flag_wins_over_status_page_title(self):
        text = self._render(
            "title_wins.html",
            ["--status", self.board, "--title", "My Board"],
        )
        self.assertIn("<title>My Board</title>", text)
        self.assertIn("<h1>My Board</h1>", text)
        self.assertNotIn("<title>Board</title>", text)
        self.assertNotIn("<h1>Board</h1>", text)

    def test_title_is_escaped_and_ascii(self):
        title = '<b>"x"</b> caf\u00e9'
        expected = "&lt;b&gt;&quot;x&quot;&lt;/b&gt; caf&#233;"
        text = self._render(
            "escaped.html", ["--status", self.empty, "--title", title]
        )
        self.assertIn("<title>%s</title>" % expected, text)
        self.assertIn("<h1>%s</h1>" % expected, text)
        self.assertNotIn("<b>", text)

    def test_out_creates_missing_parent_folders(self):
        out = os.path.join(self.folder, "a", "b", "c.html")
        code, _, _ = self._run(["--status", self.empty, "--out", out])
        self.assertEqual(code, 0)
        self.assertTrue(os.path.isfile(out))

    def test_out_with_no_folder_part_lands_in_the_working_folder(self):
        rel_folder = os.path.join(self.folder, "rel")
        os.mkdir(rel_folder)
        old_cwd = os.getcwd()
        try:
            os.chdir(rel_folder)
            code, _, _ = self._run(
                ["--status", self.empty, "--out", "rel.html"]
            )
        finally:
            os.chdir(old_cwd)
        self.assertEqual(code, 0)
        self.assertTrue(os.path.isfile(os.path.join(rel_folder, "rel.html")))

    def test_out_with_a_trailing_slash_is_rejected(self):
        target = os.path.join(self.folder, "dir")
        code, stdout, stderr = self._run(
            ["--status", self.empty, "--out", target + os.sep]
        )
        self.assertEqual(code, 2)
        self.assertEqual(stdout, "")
        self.assertTrue(stderr)
        self.assertTrue(stderr.isascii())
        self.assertIn("--out", stderr)
        self.assertFalse(os.path.exists(target))


# (label, status payload, field name stderr must name)
_STATUS_TYPE_ERRORS = (
    ("ready_to_merge is a string", {"ready_to_merge": "x"},
     "ready_to_merge"),
    ("ready_to_merge entry is a number", {"ready_to_merge": [1]},
     "ready_to_merge"),
    ("open_questions is a mapping", {"open_questions": {"a": 1}},
     "open_questions"),
    ("open_questions entry is a string", {"open_questions": ["x"]},
     "open_questions"),
    ("waiting_on_runners is a string",
     {"waiting_on_runners": "x"}, "waiting_on_runners"),
    ("waiting_on_runners entry is a number",
     {"waiting_on_runners": [5]}, "waiting_on_runners"),
    ("as_of is a number", {"as_of": 5}, "as_of"),
    ("working is a list", {"working": ["x"]}, "working"),
    ("options entry is a number",
     {"open_questions": [{"id": "Q1", "options": [1]}]},
     "options"),
    ("pr_number is a list",
     {"ready_to_merge": [{"pr_number": [1]}]}, "pr_number"),
    ("pr_number is a mapping",
     {"ready_to_merge": [{"pr_number": {"n": 1}}]}, "pr_number"),
)


class StatusCardsTest(_RenderTestCase):
    def test_status_cards_render_escaped_text_and_safe_links(self):
        card_headings = (
            "Ready to merge",
            "Open questions",
            "Waiting on runners",
            "Working",
            "Needs you",
        )
        fixture_a = {
            "page_title": "Board",
            "as_of": "2026-12-19",
            "working": "Working text",
            "needs_you": "Needs text",
            "ready_to_merge": [
                {
                    "pr_number": 1,
                    "pr_url": "JavaScript:alert(1)",
                    "repo": "repo-a",
                    "story": "story-a",
                    "summary": "<script>alert(1)</script>",
                    "verification": "verify-a",
                    "harness": "claude",
                },
                {
                    "pr_number": "2",
                    "pr_url": " https://github.com/example/repo/pull/1 ",
                    "summary": "plain summary",
                },
            ],
            "open_questions": [
                {
                    "id": "Q1",
                    "story": "story-q",
                    "topic": "topic-q",
                    "question": "Question text?",
                    "options": ["Opt A", "Opt B"],
                    "recommendation": "Rec text",
                    "status": "open",
                    "harness": "agy",
                    "class": "preference",
                    "why_not_settled": "why text",
                    "context_text": "ctx text",
                    "context_url": "data:text/html,<svg>",
                    "context_link_label": "ctx label",
                },
                {
                    "id": "Q2",
                    "question": "Second?",
                    "options": "single option string",
                    "context_url": "#q1",
                },
            ],
            "waiting_on_runners": [
                "runner one",
                {"text": "runner two", "harness": "opencode"},
            ],
        }
        link_url = "https://github.com/example/repo/pull/1"

        with tempfile.TemporaryDirectory() as folder:
            status_a = _write_json(
                os.path.join(folder, "status_a.json"), fixture_a
            )
            report = _write_json(
                os.path.join(folder, "report.json"), {"cases": {}}
            )
            empty = _write_json(os.path.join(folder, "empty.json"), {})

            with self.subTest(case="fixture A escaping and links"):
                out = os.path.join(folder, "fixture_a.html")
                code, _, _ = self._run(["--status", status_a, "--out", out])
                self.assertEqual(code, 0)
                text = self._read_ascii(out)
                self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", text)
                self.assertIn("JavaScript:alert(1)", text)
                self.assertIn("data:text/html,&lt;svg&gt;", text)
                self.assertNotIn("<script", text.lower())
                hrefs = re.findall(r'href="([^"]*)"', text)
                for href in hrefs:
                    self.assertTrue(
                        href.startswith(("https://", "http://", "#")),
                        "unsafe href value: %s" % ascii(href),
                    )
                self.assertIn(link_url, hrefs)
                self.assertIn("#q1", hrefs)
                anchor = re.search(
                    r'<a [^>]*href="%s"[^>]*>' % re.escape(link_url), text
                )
                self.assertIsNotNone(anchor, "valid PR link must be an <a>")
                self.assertIn('rel="noopener noreferrer"', anchor.group(0))

            with self.subTest(case="fixture A headings and values"):
                out = os.path.join(folder, "fixture_a_values.html")
                code, _, _ = self._run(["--status", status_a, "--out", out])
                self.assertEqual(code, 0)
                text = self._read_ascii(out)
                for heading in card_headings:
                    self.assertIn("<h2>%s</h2>" % heading, text)
                for needle in (
                    "2026-12-19",
                    "Working text",
                    "Needs text",
                    "repo-a",
                    "story-a",
                    "verify-a",
                    "claude",
                    "Q1",
                    "topic-q",
                    "Question text?",
                    "Opt A",
                    "Opt B",
                    "Rec text",
                    "agy",
                    "preference",
                    "why text",
                    "ctx text",
                    "ctx label",
                    "single option string",
                    "runner one",
                    "runner two",
                    "opencode",
                ):
                    self.assertIn(needle, text)

            with self.subTest(case="eval report alone has no card headings"):
                out = os.path.join(folder, "eval_only.html")
                code, _, _ = self._run(["--eval-report", report, "--out", out])
                self.assertEqual(code, 0)
                text = self._read_ascii(out)
                for heading in card_headings:
                    self.assertNotIn("<h2>%s</h2>" % heading, text)

            with self.subTest(case="empty status object"):
                out = os.path.join(folder, "empty_status.html")
                code, _, _ = self._run(["--status", empty, "--out", out])
                self.assertEqual(code, 0)
                text = self._read_ascii(out)
                for heading in (
                    "Ready to merge",
                    "Open questions",
                    "Waiting on runners",
                ):
                    self.assertNotIn("<h2>%s</h2>" % heading, text)

            with self.subTest(case="entries with no id or question"):
                sparse = _write_json(
                    os.path.join(folder, "sparse.json"),
                    {
                        "ready_to_merge": [{}],
                        "open_questions": [{}],
                        "waiting_on_runners": [],
                    },
                )
                out = os.path.join(folder, "sparse.html")
                code, _, _ = self._run(["--status", sparse, "--out", out])
                self.assertEqual(code, 0)
                self._read_ascii(out)

    def test_wrong_typed_status_fields_exit_2_naming_the_field(self):
        with tempfile.TemporaryDirectory() as folder:
            for label, payload, field in _STATUS_TYPE_ERRORS:
                with self.subTest(case=label):
                    self._assert_input_rejected(
                        folder, "--status", payload, field
                    )


def _write_json(path, value):
    """Write value as JSON to path and return path."""
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(value, handle)
    return path


def _eval_report_s():
    """Fixture report S (sonnet-smoke) with summary, cases and one skip."""
    with_arm = {
        "runs": 1,
        "scored_runs": 1,
        "unscored_runs": 0,
        "passed_runs": 1,
        "pass_rate": 1.0,
        "mean_score": 0.9,
    }
    without_arm = {
        "runs": 1,
        "scored_runs": 1,
        "unscored_runs": 0,
        "passed_runs": 0,
        "pass_rate": 0.0,
        "mean_score": 0.5,
    }
    unscored_arm = {
        "runs": 1,
        "scored_runs": 0,
        "unscored_runs": 1,
        "passed_runs": 0,
        "pass_rate": None,
        "mean_score": None,
    }
    return {
        "schema_version": "1",
        "timestamp": "2026-12-18T00:00:00Z",
        "threshold": 0.8,
        "meets_threshold": True,
        "total_runs": 4,
        "skipped_cases": ["case-x"],
        "summary": {
            "by_harness": {
                "agy": {
                    "runs": 2,
                    "scored_runs": 2,
                    "unscored_runs": 0,
                    "passed_runs": 2,
                    "pass_rate": 1.0,
                    "mean_score": 0.95,
                    "ablation_delta": 0.1,
                },
                "claude": {
                    "runs": 2,
                    "scored_runs": 0,
                    "unscored_runs": 2,
                    "passed_runs": 0,
                    "pass_rate": None,
                    "mean_score": None,
                    "ablation_delta": None,
                },
            }
        },
        "cases": {
            "case-a": {
                "agy": {
                    "with": with_arm,
                    "without": without_arm,
                    "ablation_delta": 0.4,
                }
            },
            "case-b": {
                "claude": {
                    "with": unscored_arm,
                    "ablation_delta": None,
                }
            },
        },
    }


def _eval_report_n():
    """Fixture report N (neon-smoke): summary only, no cases."""
    return {
        "schema_version": "1",
        "timestamp": "2026-12-19T00:00:00Z",
        "threshold": 1.0,
        "meets_threshold": False,
        "total_runs": 1,
        "skipped_cases": [],
        "summary": {
            "by_harness": {
                "agy": {
                    "runs": 1,
                    "scored_runs": 1,
                    "unscored_runs": 0,
                    "passed_runs": 0,
                    "pass_rate": 0.0,
                    "mean_score": 0.25,
                    "ablation_delta": -0.2,
                }
            }
        },
    }


def _eval_payload_base():
    """A valid eval report; type-error cases mutate one field of it."""
    return {
        "schema_version": "1",
        "timestamp": "2026-12-18T00:00:00Z",
        "threshold": 0.8,
        "meets_threshold": True,
        "total_runs": 4,
        "skipped_cases": ["case-x"],
        "summary": {
            "by_harness": {
                "agy": {
                    "runs": 2,
                    "scored_runs": 2,
                    "unscored_runs": 0,
                    "passed_runs": 2,
                    "pass_rate": 1.0,
                    "mean_score": 0.95,
                    "ablation_delta": 0.1,
                }
            }
        },
        "cases": {
            "case-a": {
                "agy": {
                    "with": {
                        "runs": 1,
                        "scored_runs": 1,
                        "unscored_runs": 0,
                        "passed_runs": 1,
                        "pass_rate": 1.0,
                        "mean_score": 0.9,
                    }
                }
            }
        },
    }


def _set_path(payload, path, value):
    node = payload
    for key in path[:-1]:
        node = node[key]
    node[path[-1]] = value


# (label, path to the field, bad value, field name stderr must name)
_EVAL_TYPE_ERRORS = (
    ("timestamp is a number", ("timestamp",), 5, "timestamp"),
    ("threshold is a string", ("threshold",), "x", "threshold"),
    ("meets_threshold is an int", ("meets_threshold",), 1,
     "meets_threshold"),
    ("total_runs is a string", ("total_runs",), "4", "total_runs"),
    ("skipped_cases is a string", ("skipped_cases",), "case-x",
     "skipped_cases"),
    ("skipped_cases entry is a number", ("skipped_cases",), [1],
     "skipped_cases"),
    ("summary.by_harness is an array", ("summary", "by_harness"), [],
     "by_harness"),
    ("by_harness entry is a string", ("summary", "by_harness", "agy"), "x",
     "by_harness"),
    ("runs is a string", ("summary", "by_harness", "agy", "runs"), "2",
     "runs"),
    ("pass_rate is a string", ("summary", "by_harness", "agy", "pass_rate"),
     "1.0", "pass_rate"),
    ("pass_rate is a bool", ("summary", "by_harness", "agy", "pass_rate"),
     True, "pass_rate"),
    ("ablation_delta is a list",
     ("summary", "by_harness", "agy", "ablation_delta"), [],
     "ablation_delta"),
    ("cases is an array", ("cases",), [], "cases"),
    ("a case is a list", ("cases", "case-a"), [], "cases"),
    ("a harness entry under a case is a number",
     ("cases", "case-a", "agy"), 5, "cases"),
    ("a case is null", ("cases", "case-a"), None, "cases.case-a"),
    ("a harness entry under a case is null",
     ("cases", "case-a", "agy"), None, "cases.case-a.agy"),
    ("a by_harness entry is null", ("summary", "by_harness", "agy"), None,
     "summary.by_harness.agy"),
    ("an arm is null", ("cases", "case-a", "agy", "with"), None,
     "cases.case-a.agy.with"),
    ("an arm pass_rate is a string",
     ("cases", "case-a", "agy", "with", "pass_rate"), "x",
     "cases.case-a.agy.with.pass_rate"),
    ("an arm runs is a string",
     ("cases", "case-a", "agy", "with", "runs"), "1",
     "cases.case-a.agy.with.runs"),
    ("a case ablation_delta is a string",
     ("cases", "case-a", "agy", "ablation_delta"), "x",
     "cases.case-a.agy.ablation_delta"),
)


# Untrusted text that must reach the page escaped, and its escaped form.
_MARKUP = "<script>alert(1)</script>"
_MARKUP_ESCAPED = "&lt;script&gt;alert(1)&lt;/script&gt;"


def _table_rows(text):
    return re.findall(r"<tr[^>]*>.*?</tr>", text, re.S)


class EvalPanelTest(_RenderTestCase):
    def test_eval_matrix_labels_and_values(self):
        with tempfile.TemporaryDirectory() as folder:
            s_path = os.path.join(folder, "sonnet-smoke.json")
            n_path = os.path.join(folder, "neon-smoke.json")
            _write_json(s_path, _eval_report_s())
            _write_json(n_path, _eval_report_n())
            status_path = os.path.join(folder, "status.json")
            _write_json(status_path, {})

            def render(name, reports, extra=()):
                """Run main() with the given reports; return its results."""
                out = os.path.join(folder, name + ".html")
                argv = []
                for report in reports:
                    argv += ["--eval-report", report]
                argv += list(extra) + ["--out", out]
                code, stdout, stderr = self._run(argv)
                return code, stdout, stderr, out

            with self.subTest(case="two reports: labels and values"):
                code, _, _, out = render("both", [s_path, n_path])
                self.assertEqual(code, 0)
                text = self._read_ascii(out)
                self.assertIn("<h2>Eval pass rates</h2>", text)
                self.assertIn("<td>agy (sonnet-smoke)</td>", text)
                self.assertIn("<td>agy (neon-smoke)</td>", text)
                self.assertIn("<td>claude</td>", text)
                self.assertNotIn("<td>agy</td>", text)
                rows = _table_rows(text)
                s_needed = (
                    "<td>agy (sonnet-smoke)</td>",
                    "<td>100%</td>",
                    "<td>0.95</td>",
                    "<td>+0.10</td>",
                )
                n_needed = (
                    "<td>agy (neon-smoke)</td>",
                    "<td>0%</td>",
                    "<td>0.25</td>",
                    "<td>-0.20</td>",
                )
                self.assertTrue(
                    any(all(x in r for x in s_needed) for r in rows),
                    "sonnet-smoke agy summary row is missing a value",
                )
                self.assertTrue(
                    any(all(x in r for x in n_needed) for r in rows),
                    "neon-smoke agy summary row is missing a value",
                )
                claude_rows = [
                    r
                    for r in rows
                    if "<td>claude</td>" in r
                    and r.count("<td>UNSCORED</td>") == 2
                    and "<td>n/a</td>" in r
                ]
                self.assertTrue(
                    claude_rows,
                    "claude summary row must show UNSCORED twice and n/a",
                )

            with self.subTest(case="meta lines for both reports"):
                code, _, _, out = render("meta", [s_path, n_path])
                self.assertEqual(code, 0)
                text = self._read_ascii(out)
                self.assertIn(
                    "sonnet-smoke: timestamp 2026-12-18T00:00:00Z; "
                    "threshold 0.80; meets threshold yes; total runs 4; "
                    "skipped cases case-x",
                    text,
                )
                self.assertIn(
                    "neon-smoke: timestamp 2026-12-19T00:00:00Z; "
                    "threshold 1.00; meets threshold no; total runs 1; "
                    "skipped cases none",
                    text,
                )

            with self.subTest(case="single report: no stem in labels"):
                code, _, _, out = render("s_only", [s_path])
                self.assertEqual(code, 0)
                text = self._read_ascii(out)
                self.assertIn("<td>agy</td>", text)
                cells = re.findall(r"<td>([^<]*)</td>", text)
                self.assertFalse(
                    any("(sonnet-smoke)" in cell for cell in cells),
                    "a single report must not use a stem label",
                )

            with self.subTest(case="single report: cases table"):
                code, _, _, out = render("s_cases", [s_path])
                self.assertEqual(code, 0)
                text = self._read_ascii(out)
                for expected in (
                    "<h3>Cases</h3>",
                    "<th>Case</th>",
                    "<th>Harness</th>",
                    "<th>with</th>",
                    "<th>without</th>",
                    "<th>Ablation delta</th>",
                    "<td>100% (1/1, 0.90)</td>",
                    "<td>0% (0/1, 0.50)</td>",
                    "<td>+0.40</td>",
                ):
                    self.assertIn(expected, text)
                case_b_rows = [r for r in _table_rows(text)
                               if "<td>case-b</td>" in r]
                self.assertTrue(
                    any(
                        all(
                            x in r
                            for x in (
                                "<td>claude</td>",
                                "<td>UNSCORED</td>",
                                "<td>-</td>",
                                "<td>n/a</td>",
                            )
                        )
                        for r in case_b_rows
                    ),
                    "case-b claude row must show UNSCORED, -, and n/a",
                )

            with self.subTest(case="single report: two table wrappers"):
                code, _, _, out = render("s_wrap", [s_path])
                self.assertEqual(code, 0)
                text = self._read_ascii(out)
                self.assertGreaterEqual(
                    text.count('<div class="table-wrap">'), 2
                )

            with self.subTest(case="same stem in two folders"):
                a_dir = os.path.join(folder, "a")
                b_dir = os.path.join(folder, "b")
                os.makedirs(a_dir)
                os.makedirs(b_dir)
                a_path = os.path.join(a_dir, "x.json")
                b_path = os.path.join(b_dir, "x.json")
                _write_json(a_path, _eval_report_s())
                _write_json(b_path, _eval_report_s())
                code, _, _, out = render("same_stem", [a_path, b_path])
                self.assertEqual(code, 0)
                text = self._read_ascii(out)
                self.assertIn("<td>agy (x)</td>", text)
                self.assertIn("<td>agy (x #2)</td>", text)

            with self.subTest(case="non-ASCII stem"):
                cafe_path = os.path.join(
                    folder, _utf8_name("caf\u00e9-smoke.json")
                )
                _write_json(cafe_path, _eval_report_s())
                code, _, _, out = render("cafe", [cafe_path, n_path])
                self.assertEqual(code, 0)
                text = self._read_ascii(out)
                self.assertIn("<td>agy (caf&#233;-smoke)</td>", text)

            with self.subTest(case="report with only cases"):
                cases_only = os.path.join(folder, "cases_only.json")
                _write_json(
                    cases_only,
                    {
                        "cases": {
                            "c": {
                                "h": {
                                    "with": {
                                        "runs": 1,
                                        "scored_runs": 1,
                                        "unscored_runs": 0,
                                        "passed_runs": 1,
                                        "pass_rate": 1.0,
                                        "mean_score": 1.0,
                                    }
                                }
                            }
                        }
                    },
                )
                code, _, _, out = render("cases_only", [cases_only])
                self.assertEqual(code, 0)
                text = self._read_ascii(out)
                self.assertIn("<h3>Cases</h3>", text)
                self.assertNotIn("<th>Runs</th>", text)

            with self.subTest(case="no --eval-report: no eval panel"):
                code, _, _, out = render(
                    "no_eval", [], extra=["--status", status_path]
                )
                self.assertEqual(code, 0)
                text = self._read_ascii(out)
                self.assertNotIn("<h2>Eval pass rates</h2>", text)

    def test_eval_markup_in_names_is_escaped(self):
        stats = {
            "runs": 1,
            "scored_runs": 1,
            "unscored_runs": 0,
            "passed_runs": 1,
            "pass_rate": 1.0,
            "mean_score": 0.9,
        }
        report = {
            "summary": {"by_harness": {_MARKUP: dict(stats)}},
            "cases": {_MARKUP: {_MARKUP: {"with": dict(stats)}}},
        }
        with tempfile.TemporaryDirectory() as folder:
            path = _write_json(os.path.join(folder, "markup.json"), report)
            out = os.path.join(folder, "markup.html")
            code, _, _ = self._run(["--eval-report", path, "--out", out])
            self.assertEqual(code, 0)
            text = self._read_ascii(out)
            self.assertIn("<td>%s</td>" % _MARKUP_ESCAPED, text)
            self.assertNotIn("<script", text.lower())

    def test_wrong_typed_eval_fields_exit_2_naming_the_field(self):
        with tempfile.TemporaryDirectory() as folder:
            for label, path, value, field in _EVAL_TYPE_ERRORS:
                with self.subTest(case=label):
                    payload = _eval_payload_base()
                    _set_path(payload, path, value)
                    self._assert_input_rejected(
                        folder, "--eval-report", payload, field
                    )


_TEL_A = {
    "sessions": [
        {
            "session_id": "s1",
            "harness": "agy",
            "event_count": 10,
            "span_seconds": 120.5,
            "compaction": 1,
            "restart": 0,
            "gate_denied": 3,
            "gate_allowed": 7,
            "skill_load": 2,
            "tool_error": 1,
            "quota_exhausted": 1,
            "quota_exhausted_by_tier": {"premium": 1},
            "early_gate_denial_rate": 0.1,
            "late_gate_denial_rate": 0.3,
            "drift_delta": 0.2,
        }
    ],
    "skills": {
        "skill-a": {
            "verified": {
                "helped": 2,
                "hurt": 1,
                "neutral": 0,
                "restriction_counts": {"gate": 2},
                "friction_kind_counts": {"quota": 1},
                "evidence_ids": ["e1", "e2"],
            },
            "subjective": {
                "count": 4,
                "restriction_counts": {"gate": 3},
                "friction_kind_counts": {"restart": 2},
            },
            "invalid_evidence_claims": 1,
        }
    },
}

_TEL_B = {
    "sessions": [
        {"session_id": "s1", "harness": "claude", "event_count": 5}
    ],
    "skills": {
        "skill-a": {
            "verified": {
                "helped": 1,
                "hurt": 0,
                "neutral": 2,
                "restriction_counts": {"gate": 1, "hook": 1},
                "friction_kind_counts": {},
                "evidence_ids": ["e2", "e3"],
            },
            "subjective": {
                "count": 1,
                "restriction_counts": {"lint": 1},
                "friction_kind_counts": {"restart": 1},
            },
            "invalid_evidence_claims": 2,
        },
        "skill-b": {"verified": {"hurt": 1}},
    },
}

_TEL_ROW_A = [
    "a", "s1", "agy", "10", "120.5", "1", "0", "3", "7", "2", "1", "1",
    "premium=1", "0.10", "0.30", "+0.20",
]
_TEL_ROW_B = [
    "b", "s1", "claude", "5", "-", "0", "0", "0", "0", "0", "0", "0",
    "-", "-", "-", "-",
]
_TEL_VERIFIED_A = [
    "skill-a", "3", "1", "2", "gate=3, hook=1", "quota=1", "e1, e2, e3", "3",
]
_TEL_VERIFIED_B = ["skill-b", "0", "1", "0", "-", "-", "-", "0"]
_TEL_SUBJECTIVE_A = ["skill-a", "5", "gate=3, lint=1", "restart=3"]
_TEL_SUBJECTIVE_B = ["skill-b", "0", "-", "-"]


def _telemetry_base():
    """Return one valid telemetry payload to mutate in type-error cases."""
    return {
        "sessions": [
            {
                "session_id": "s1",
                "harness": "agy",
                "event_count": 1,
                "span_seconds": 1.5,
                "quota_exhausted_by_tier": {"premium": 1},
                "early_gate_denial_rate": 0.1,
                "late_gate_denial_rate": 0.2,
                "drift_delta": 0.1,
            }
        ],
        "skills": {
            "skill-a": {
                "verified": {
                    "helped": 1,
                    "hurt": 0,
                    "neutral": 0,
                    "restriction_counts": {"gate": 1},
                    "friction_kind_counts": {"quota": 1},
                    "evidence_ids": ["e1"],
                },
                "subjective": {
                    "count": 1,
                    "restriction_counts": {"gate": 1},
                    "friction_kind_counts": {"restart": 1},
                },
                "invalid_evidence_claims": 0,
            }
        },
    }


def _telemetry_type_errors():
    """Return (label, mutate, field) for each wrong-typed telemetry field."""
    return (
        ("sessions a mapping",
         lambda p: p.update(sessions={}), "sessions"),
        ("a session entry a string",
         lambda p: p.update(sessions=["x"]), "sessions"),
        ("session_id 5",
         lambda p: p["sessions"][0].update(session_id=5), "session_id"),
        ("event_count a string",
         lambda p: p["sessions"][0].update(event_count="10"), "event_count"),
        ("event_count a bool",
         lambda p: p["sessions"][0].update(event_count=True), "event_count"),
        ("span_seconds a string",
         lambda p: p["sessions"][0].update(span_seconds="x"), "span_seconds"),
        ("early_gate_denial_rate a string",
         lambda p: p["sessions"][0].update(early_gate_denial_rate="0.1"),
         "early_gate_denial_rate"),
        ("quota_exhausted_by_tier a list",
         lambda p: p["sessions"][0].update(quota_exhausted_by_tier=[]),
         "quota_exhausted_by_tier"),
        ("quota_exhausted_by_tier value a string",
         lambda p: p["sessions"][0].update(
             quota_exhausted_by_tier={"premium": "1"}),
         "quota_exhausted_by_tier"),
        ("skills a list",
         lambda p: p.update(skills=[]), "skills"),
        ("a skill entry a string",
         lambda p: p["skills"].update({"skill-a": "x"}), "skill-a"),
        ("a skill entry null",
         lambda p: p["skills"].update({"skill-a": None}), "skills.skill-a"),
        ("a session entry null",
         lambda p: p.update(sessions=[None]), "sessions[0]"),
        ("verified a list",
         lambda p: p["skills"]["skill-a"].update(verified=[]), "verified"),
        ("helped a string",
         lambda p: p["skills"]["skill-a"]["verified"].update(helped="2"),
         "helped"),
        ("hurt a float",
         lambda p: p["skills"]["skill-a"]["verified"].update(hurt=1.5),
         "hurt"),
        ("restriction_counts value a string",
         lambda p: p["skills"]["skill-a"]["verified"].update(
             restriction_counts={"gate": "2"}),
         "restriction_counts"),
        ("evidence_ids a string",
         lambda p: p["skills"]["skill-a"]["verified"].update(
             evidence_ids="e1"),
         "evidence_ids"),
        ("evidence_ids holds an int",
         lambda p: p["skills"]["skill-a"]["verified"].update(
             evidence_ids=[1]),
         "evidence_ids"),
        ("subjective count a string",
         lambda p: p["skills"]["skill-a"]["subjective"].update(count="4"),
         "count"),
        ("invalid_evidence_claims a string",
         lambda p: p["skills"]["skill-a"].update(
             invalid_evidence_claims="1"),
         "invalid_evidence_claims"),
    )


def _data_cells(rows):
    """Return the td cell texts of each row that has data cells."""
    result = []
    for row in rows:
        cells = re.findall(r"<td>([^<]*)</td>", row)
        if cells:
            result.append(cells)
    return result


def _section(text, heading):
    """Return the text from heading to the end of its table, or ''."""
    start = text.find(heading)
    if start < 0:
        return ""
    end = text.find("</table>", start)
    if end < 0:
        return text[start:]
    return text[start:end]


class TelemetryPanelTest(_RenderTestCase):
    def test_telemetry_merge_and_split_tables(self):
        with tempfile.TemporaryDirectory() as folder:
            a_path = os.path.join(folder, "a.json")
            b_path = os.path.join(folder, "b.json")
            _write_json(a_path, _TEL_A)
            _write_json(b_path, _TEL_B)

            def render(name, extra):
                """Run main() with extra argv; return (code, text, out)."""
                out = os.path.join(folder, name + ".html")
                code, _, _ = self._run(extra + ["--out", out])
                text = self._read_ascii(out) if os.path.isfile(out) else ""
                return code, text, out

            with self.subTest(case="both files: exit, heading and meta"):
                code, text, _ = render(
                    "both", ["--telemetry", a_path, "--telemetry", b_path]
                )
                self.assertEqual(code, 0)
                self.assertIn("<h2>Friction telemetry</h2>", text)
                self.assertIn("a: 1 sessions, 1 skills", text)
                self.assertIn("b: 1 sessions, 2 skills", text)

            with self.subTest(case="both files: session rows"):
                code, text, _ = render(
                    "both_rows",
                    ["--telemetry", a_path, "--telemetry", b_path],
                )
                self.assertEqual(code, 0)
                sessions = _data_cells(_table_rows(
                    _section(text, "<h3>Sessions</h3>")))
                self.assertEqual(sessions, [_TEL_ROW_A, _TEL_ROW_B])
                self.assertEqual(
                    [row[1] for row in sessions], ["s1", "s1"],
                    "equal session ids from two files must both appear",
                )

            with self.subTest(case="both files: verified rows"):
                code, text, _ = render(
                    "both_verified",
                    ["--telemetry", a_path, "--telemetry", b_path],
                )
                self.assertEqual(code, 0)
                verified = _data_cells(_table_rows(
                    _section(text, "<h3>Skills (verified)</h3>")))
                self.assertEqual(verified, [_TEL_VERIFIED_A, _TEL_VERIFIED_B])

            with self.subTest(case="both files: subjective split"):
                code, text, _ = render(
                    "both_subjective",
                    ["--telemetry", a_path, "--telemetry", b_path],
                )
                self.assertEqual(code, 0)
                subjective = _data_cells(_table_rows(
                    _section(text, "<h3>Skills (subjective)</h3>")))
                self.assertEqual(
                    subjective, [_TEL_SUBJECTIVE_A, _TEL_SUBJECTIVE_B])
                verified_text = _section(text, "<h3>Skills (verified)</h3>")
                verified_cells = [
                    cell for row in _data_cells(_table_rows(verified_text))
                    for cell in row
                ]
                self.assertNotIn("5", verified_cells)
                self.assertNotIn("lint", verified_text)
                self.assertNotIn("restart", verified_text)

            with self.subTest(case="same stem in two folders"):
                x_dir = os.path.join(folder, "x")
                y_dir = os.path.join(folder, "y")
                os.makedirs(x_dir)
                os.makedirs(y_dir)
                x_path = os.path.join(x_dir, "t.json")
                y_path = os.path.join(y_dir, "t.json")
                _write_json(x_path, _TEL_A)
                _write_json(y_path, _TEL_A)
                code, text, _ = render(
                    "same_stem", ["--telemetry", x_path, "--telemetry", y_path]
                )
                self.assertEqual(code, 0)
                self.assertIn("t: 1 sessions, 1 skills", text)
                self.assertIn("t #2: 1 sessions, 1 skills", text)
                sessions = _data_cells(_table_rows(
                    _section(text, "<h3>Sessions</h3>")))
                self.assertEqual([row[0] for row in sessions], ["t", "t #2"])
                self.assertEqual([row[1] for row in sessions], ["s1", "s1"])
                verified = _data_cells(_table_rows(
                    _section(text, "<h3>Skills (verified)</h3>")))
                skill_a = [row for row in verified if row[0] == "skill-a"]
                self.assertEqual(len(skill_a), 1)
                self.assertEqual(skill_a[0][1], "4")

            with self.subTest(case="empty input and unknown fields"):
                empty = os.path.join(folder, "empty", "t.json")
                os.makedirs(os.path.dirname(empty))
                _write_json(empty, {})
                code, text, _ = render("empty", ["--telemetry", empty])
                self.assertEqual(code, 0)
                self.assertIn("<h2>Friction telemetry</h2>", text)
                self.assertIn("t: 0 sessions, 0 skills", text)
                self.assertNotIn("<h3>Sessions</h3>", text)
                self.assertNotIn("<h3>Skills", text)
                unknown = os.path.join(folder, "unknown", "t.json")
                os.makedirs(os.path.dirname(unknown))
                _write_json(unknown, {"extra": 1})
                code, text, _ = render("extra", ["--telemetry", unknown])
                self.assertEqual(code, 0)
                self.assertIn("t: 0 sessions, 0 skills", text)
                _write_json(unknown, {
                    "extra": 1,
                    "sessions": [{"session_id": "s1", "unknown_key": "x"}],
                })
                code, text, _ = render(
                    "unknown_session", ["--telemetry", unknown]
                )
                self.assertEqual(code, 0)
                self.assertIn("t: 1 sessions, 0 skills", text)
                self.assertIn("<h3>Sessions</h3>", text)

            with self.subTest(case="no --telemetry: no friction panel"):
                eval_path = os.path.join(folder, "eval.json")
                _write_json(eval_path, _eval_report_s())
                status_path = os.path.join(folder, "status.json")
                _write_json(status_path, {})
                code, text, _ = render(
                    "eval_only", ["--eval-report", eval_path]
                )
                self.assertEqual(code, 0)
                self.assertNotIn("<h2>Friction telemetry</h2>", text)
                code, text, _ = render(
                    "status_only", ["--status", status_path]
                )
                self.assertEqual(code, 0)
                self.assertNotIn("<h2>Friction telemetry</h2>", text)

            with self.subTest(case="non-ASCII stem is escaped"):
                cafe_path = os.path.join(folder, _utf8_name("caf\u00e9.json"))
                _write_json(cafe_path, _TEL_A)
                code, text, _ = render(
                    "cafe", ["--telemetry", cafe_path]
                )
                self.assertEqual(code, 0)
                self.assertIn("<td>caf&#233;</td>", text)
                self.assertTrue(text.isascii())

            with self.subTest(case="both files: table wrappers"):
                code, text, _ = render(
                    "wrap", ["--telemetry", a_path, "--telemetry", b_path]
                )
                self.assertEqual(code, 0)
                self.assertGreaterEqual(
                    text.count('<div class="table-wrap">'), 3
                )

    def test_telemetry_markup_in_names_is_escaped(self):
        payload = {
            "sessions": [{"session_id": _MARKUP, "harness": _MARKUP}],
            "skills": {_MARKUP: {"verified": {"helped": 1}}},
        }
        with tempfile.TemporaryDirectory() as folder:
            path = _write_json(os.path.join(folder, "markup.json"), payload)
            out = os.path.join(folder, "markup.html")
            code, _, _ = self._run(["--telemetry", path, "--out", out])
            self.assertEqual(code, 0)
            text = self._read_ascii(out)
            sessions = _data_cells(
                _table_rows(_section(text, "<h3>Sessions</h3>"))
            )
            self.assertEqual(sessions[0][1:3], [_MARKUP_ESCAPED] * 2)
            verified = _data_cells(
                _table_rows(_section(text, "<h3>Skills (verified)</h3>"))
            )
            self.assertEqual(verified[0][0], _MARKUP_ESCAPED)
            self.assertNotIn("<script", text.lower())

    def test_wrong_typed_telemetry_fields_exit_2_naming_the_field(self):
        with tempfile.TemporaryDirectory() as folder:
            for label, mutate, field in _telemetry_type_errors():
                with self.subTest(case=label):
                    payload = _telemetry_base()
                    mutate(payload)
                    self._assert_input_rejected(
                        folder, "--telemetry", payload, field
                    )


_MARKUP_AND = _MARKUP + " & more"
_MARKUP_AND_ESCAPED = _MARKUP_ESCAPED + " &amp; more"
_STEM = "<u>stem&"
_STEM_ESCAPED = "&lt;u&gt;stem&amp;"


class MetaParagraphEscapingTest(_RenderTestCase):
    """Text in the grey meta paragraphs comes from the inputs: escape it."""

    def _render(self, flag, payload, file_name="input.json"):
        with tempfile.TemporaryDirectory() as folder:
            path = _write_json(os.path.join(folder, file_name), payload)
            out = os.path.join(folder, "page.html")
            code, _, err = self._run([flag, path, "--out", out])
            self.assertEqual((code, err), (0, ""))
            return self._read_ascii(out)

    def _meta_paragraphs(self, page):
        return re.findall(r'<p class="meta">(.*?)</p>', page)

    def test_status_as_of_is_escaped(self):
        page = self._render("--status", {"as_of": _MARKUP_AND})
        self.assertIn(
            '<p class="meta">As of %s</p>' % _MARKUP_AND_ESCAPED, page
        )
        self.assertNotIn("<script", page.lower())

    def test_eval_timestamp_skipped_cases_and_file_stem_are_escaped(self):
        report = {
            "cases": {},
            "timestamp": _MARKUP_AND,
            "skipped_cases": [_MARKUP_AND, "plain"],
        }
        page = self._render("--eval-report", report, _STEM + ".json")
        meta = " ".join(self._meta_paragraphs(page))
        self.assertIn(_STEM_ESCAPED, meta)
        self.assertIn("timestamp " + _MARKUP_AND_ESCAPED, meta)
        self.assertIn("skipped cases %s, plain" % _MARKUP_AND_ESCAPED, meta)
        self.assertNotIn("<script", page.lower())
        self.assertNotIn("<u>", page.lower())

    def test_telemetry_file_stem_is_escaped(self):
        page = self._render("--telemetry", {}, _STEM + ".json")
        meta = " ".join(self._meta_paragraphs(page))
        self.assertIn(_STEM_ESCAPED + ": 0 sessions, 0 skills", meta)
        self.assertNotIn("<u>", page.lower())


def _status_board():
    """Return the status fixture for --json cases: 2, 2 and 1 items."""
    return {
        "page_title": "Status page",
        "as_of": "2026-12-19",
        "working": "Working text",
        "needs_you": "Needs text",
        "ready_to_merge": [
            {"pr_number": 1, "summary": "first"},
            {"pr_number": 2, "summary": "second"},
        ],
        "open_questions": [
            {
                "id": "Q1",
                "question": "Question one?",
                "options": ["Opt A", "Opt B"],
            },
            {
                "id": "Q2",
                "question": "Question two?",
                "options": "single option",
            },
        ],
        "waiting_on_runners": ["runner one"],
    }


def _run_main_in_subprocess(argv, hash_seed, lc_all):
    """Run main() in a fresh interpreter with explicit env; return result."""
    env = dict(os.environ)
    env["PYTHONHASHSEED"] = str(hash_seed)
    env["LC_ALL"] = lc_all
    return subprocess.run(
        _child_argv(argv),
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=SUBPROCESS_TIMEOUT,
        check=False,
    )


def _read_bytes(path):
    with open(path, "rb") as handle:
        return handle.read()


class JsonSummaryTest(_RenderTestCase):
    BOARD_JSON = (
        '{"sections": {"eval": {"items": 2}, "status": {"items": 5}, '
        '"telemetry": {"items": 1}}, "title": "Board"}\n'
    )

    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.folder = scratch.name
        self.status_path = os.path.join(self.folder, "status.json")
        self.eval_path = os.path.join(self.folder, "eval.json")
        tel_path = os.path.join(self.folder, "telemetry.json")
        _write_json(self.status_path, _status_board())
        _write_json(self.eval_path, _eval_report_s())
        _write_json(tel_path, _TEL_A)
        self.board_argv = [
            "--status", self.status_path,
            "--eval-report", self.eval_path,
            "--telemetry", tel_path,
            "--title", "Board",
            "--json",
        ]

    def test_summary_of_status_eval_and_telemetry_with_title(self):
        out = os.path.join(self.folder, "board.html")
        code, stdout, stderr = self._run(self.board_argv + ["--out", out])
        self.assertEqual(code, 0)
        self.assertEqual(stdout, self.BOARD_JSON)
        self.assertEqual(stderr, "")
        self._read_ascii(out)

    def test_summary_of_an_eval_report_alone(self):
        out = os.path.join(self.folder, "eval_only.html")
        code, stdout, stderr = self._run(
            ["--eval-report", self.eval_path, "--out", out, "--json"]
        )
        self.assertEqual(code, 0)
        self.assertEqual(
            stdout,
            '{"sections": {"eval": {"items": 2}}, '
            '"title": "Story-to-Ship Status Dashboard"}\n',
        )
        self._read_ascii(out)

    def test_summary_of_an_empty_status_object_counts_0_items(self):
        empty_path = os.path.join(self.folder, "empty_status.json")
        _write_json(empty_path, {})
        out = os.path.join(self.folder, "empty_status.html")
        code, stdout, stderr = self._run(
            ["--status", empty_path, "--out", out, "--json"]
        )
        self.assertEqual(code, 0)
        self.assertEqual(
            stdout,
            '{"sections": {"status": {"items": 0}}, '
            '"title": "Story-to-Ship Status Dashboard"}\n',
        )
        self._read_ascii(out)

    def test_summary_escapes_a_non_ascii_title_and_page_uses_references(self):
        uni_path = os.path.join(self.folder, "unicode_status.json")
        _write_json(
            uni_path,
            {
                "page_title": "T\u00e9",
                "ready_to_merge": [{"summary": "caf\u00e9"}],
            },
        )
        out = os.path.join(self.folder, "unicode.html")
        code, stdout, stderr = self._run(
            ["--status", uni_path, "--out", out, "--json"]
        )
        self.assertEqual(code, 0)
        self.assertTrue(stdout.isascii(), "stdout must be ASCII")
        self.assertIn("\\u00e9", stdout)
        self.assertEqual(
            stdout,
            '{"sections": {"status": {"items": 1}}, '
            '"title": "T\\u00e9"}\n',
        )
        html = self._read_ascii(out)
        self.assertIn("caf&#233;", html)
        self.assertIn("<title>T&#233;</title>", html)

    def test_no_json_flag_prints_nothing(self):
        out = os.path.join(self.folder, "plain.html")
        code, stdout, stderr = self._run(
            self.board_argv[:-1] + ["--out", out]
        )
        self.assertEqual(code, 0)
        self.assertEqual(stdout, "")
        self._read_ascii(out)

    def test_in_process_runs_are_byte_identical(self):
        htmls = []
        stdouts = []
        for name in ("first", "second"):
            sub = os.path.join(self.folder, name)
            os.mkdir(sub)
            out = os.path.join(sub, "page.html")
            code, stdout, stderr = self._run(self.board_argv + ["--out", out])
            self.assertEqual(code, 0)
            htmls.append(_read_bytes(out))
            stdouts.append(stdout)
        self.assertEqual(htmls[0], htmls[1])
        self.assertEqual(stdouts[0], stdouts[1])
        self.assertEqual(stdouts[0], self.BOARD_JSON)

    def test_subprocess_runs_are_byte_identical(self):
        runs = ((1, "C"), (2, "C.UTF-8"))
        htmls = []
        stdouts = []
        for index, (seed, lc_all) in enumerate(runs):
            out = os.path.join(self.folder, "sub-%d.html" % index)
            proc = _run_main_in_subprocess(
                self.board_argv + ["--out", out], seed, lc_all
            )
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(proc.stderr, b"")
            htmls.append(_read_bytes(out))
            stdouts.append(proc.stdout)
        time.sleep(1.1)
        out = os.path.join(self.folder, "sub-2.html")
        proc = _run_main_in_subprocess(
            self.board_argv + ["--out", out], 1, "C"
        )
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(proc.stderr, b"")
        htmls.append(_read_bytes(out))
        stdouts.append(proc.stdout)
        self.assertEqual(htmls[0], htmls[1])
        self.assertEqual(htmls[0], htmls[2])
        self.assertEqual(stdouts[0], stdouts[1])
        self.assertEqual(stdouts[0], stdouts[2])
        self.assertEqual(stdouts[0], self.BOARD_JSON.encode("ascii"))

    def test_error_run_with_json_prints_nothing(self):
        missing = os.path.join(self.folder, "missing.json")
        out = os.path.join(self.folder, "error.html")
        code, stdout, stderr = self._run(
            ["--status", missing, "--out", out, "--json"]
        )
        self.assertEqual(code, 2)
        self.assertEqual(stdout, "")
        self.assertTrue(stderr, "stderr must be non-empty")
        self.assertFalse(
            os.path.exists(out),
            "--out must not be written on an error",
        )


class _BrokenStdout:
    """A stdout whose writes fail as if the reader closed the pipe."""

    def write(self, text):
        raise BrokenPipeError

    def flush(self):
        pass


class OutTargetTest(_RenderTestCase):
    def test_unsafe_out_targets_are_rejected(self):
        with tempfile.TemporaryDirectory() as folder:

            def make_case(name):
                """Create a case folder with valid status and telemetry."""
                case = os.path.join(folder, name)
                os.mkdir(case)
                status = _write_json(
                    os.path.join(case, "status.json"), {"page_title": "T"}
                )
                telemetry = _write_json(
                    os.path.join(case, "telemetry.json"), {}
                )
                return case, status, telemetry

            def is_ascii(text):
                return text.isascii()

            with self.subTest(case="--out is the --status file"):
                _, status, _ = make_case("same-path")
                before = _read_bytes(status)
                code, stdout, stderr = self._run(
                    ["--status", status, "--out", status]
                )
                self.assertEqual(code, 2)
                self.assertEqual(stdout, "")
                self.assertTrue(is_ascii(stderr))
                self.assertIn("--out", stderr)
                self.assertEqual(_read_bytes(status), before)

            with self.subTest(case="--out is a hard link to --status"):
                case, status, _ = make_case("hard-link")
                out = os.path.join(case, "hard.html")
                os.link(status, out)
                before = _read_bytes(status)
                code, _stdout, stderr = self._run(
                    ["--status", status, "--out", out]
                )
                self.assertEqual(code, 2)
                self.assertTrue(is_ascii(stderr))
                self.assertIn("--out", stderr)
                self.assertEqual(_read_bytes(status), before)
                self.assertEqual(_read_bytes(out), before)

            with self.subTest(case="--out is a symlink to the --status file"):
                case, status, _ = make_case("link-to-status")
                out = os.path.join(case, "link.html")
                os.symlink(status, out)
                before = _read_bytes(status)
                code, _stdout, stderr = self._run(
                    ["--status", status, "--out", out]
                )
                self.assertEqual(code, 2)
                self.assertTrue(is_ascii(stderr))
                self.assertIn("--out", stderr)
                self.assertEqual(_read_bytes(status), before)
                self.assertTrue(os.path.islink(out))

            with self.subTest(case="--out is a symlink to --telemetry"):
                case, status, telemetry = make_case("link-to-telemetry")
                out = os.path.join(case, "link.html")
                os.symlink(telemetry, out)
                before = _read_bytes(telemetry)
                code, _stdout, stderr = self._run(
                    [
                        "--status",
                        status,
                        "--telemetry",
                        telemetry,
                        "--out",
                        out,
                    ]
                )
                self.assertEqual(code, 2)
                self.assertTrue(is_ascii(stderr))
                self.assertIn("--out", stderr)
                self.assertEqual(_read_bytes(telemetry), before)

            with self.subTest(case="--out is an existing directory"):
                case, status, _ = make_case("directory")
                out = os.path.join(case, "outdir")
                os.mkdir(out)
                code, _stdout, stderr = self._run(
                    ["--status", status, "--out", out]
                )
                self.assertEqual(code, 2)
                self.assertTrue(is_ascii(stderr))
                self.assertIn("--out", stderr)
                self.assertTrue(os.path.isdir(out))
                self.assertEqual(os.listdir(out), [])

            with self.subTest(case="--out is a named pipe"):
                case, status, _ = make_case("named-pipe")
                out = os.path.join(case, "pipe.html")
                os.mkfifo(out)
                try:
                    proc = subprocess.run(
                        _child_argv(["--status", status, "--out", out]),
                        timeout=SUBPROCESS_TIMEOUT,
                        capture_output=True,
                    )
                except subprocess.TimeoutExpired:
                    self.fail("run with a named pipe --out did not finish")
                self.assertEqual(proc.returncode, 2)
                self.assertTrue(proc.stderr.isascii())
                self.assertIn(b"--out", proc.stderr)
                self.assertTrue(stat.S_ISFIFO(os.stat(out).st_mode))

            with self.subTest(case="parent of --out is a regular file"):
                case, status, _ = make_case("file-parent")
                parent = os.path.join(case, "FILE")
                with open(parent, "wb") as handle:
                    handle.write(b"keep")
                out = os.path.join(parent, "sub", "out.html")
                code, _stdout, stderr = self._run(
                    ["--status", status, "--out", out]
                )
                self.assertEqual(code, 2)
                self.assertTrue(is_ascii(stderr))
                self.assertIn("--out", stderr)
                self.assertEqual(_read_bytes(parent), b"keep")

            if os.geteuid() != 0:
                with self.subTest(case="parent folder is not writable"):
                    case, status, _ = make_case("read-only-parent")
                    parent = os.path.join(case, "locked")
                    os.mkdir(parent)
                    out = os.path.join(parent, "out.html")
                    os.chmod(parent, 0o555)
                    try:
                        code, _stdout, stderr = self._run(
                            ["--status", status, "--out", out]
                        )
                    finally:
                        os.chmod(parent, 0o755)
                    self.assertEqual(code, 2)
                    self.assertTrue(is_ascii(stderr))
                    self.assertIn("--out", stderr)
                    self.assertFalse(os.path.exists(out))

    def test_out_targets_that_look_odd_but_are_safe_are_written(self):
        with tempfile.TemporaryDirectory() as folder:
            status = _write_json(
                os.path.join(folder, "status.json"), {"page_title": "T"}
            )
            telemetry = _write_json(os.path.join(folder, "tel.json"), {})

            with self.subTest(case="same telemetry file passed twice"):
                out = os.path.join(folder, "twice.html")
                code, _stdout, stderr = self._run(
                    [
                        "--status",
                        status,
                        "--telemetry",
                        telemetry,
                        "--telemetry",
                        telemetry,
                        "--out",
                        out,
                    ]
                )
                self.assertEqual(code, 0, stderr)
                self.assertTrue(os.path.isfile(out))

            with self.subTest(case="--out goes up through an existing folder"):
                os.mkdir(os.path.join(folder, "there"))
                out = os.path.join(folder, "there", "..", "up.html")
                code, _stdout, stderr = self._run(
                    ["--status", status, "--out", out]
                )
                self.assertEqual(code, 0, stderr)
                self.assertTrue(
                    os.path.isfile(os.path.join(folder, "up.html"))
                )

    def test_stdout_closed_early_with_json_still_exits_0(self):
        with tempfile.TemporaryDirectory() as folder:
            status = _write_json(
                os.path.join(folder, "status.json"), {"page_title": "T"}
            )
            out = os.path.join(folder, "out.html")
            stderr = io.StringIO()
            try:
                code = status_dashboard.main(
                    ["--status", status, "--out", out, "--json"],
                    stdout=_BrokenStdout(),
                    stderr=stderr,
                )
            except Exception as error:
                self.fail("main() raised %s" % ascii(error))
            self.assertEqual(code, 0)
            self.assertTrue(os.path.isfile(out))

    def test_out_through_a_missing_folder_or_a_dot_last_part_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            status = _write_json(
                os.path.join(folder, "v.json"), {"page_title": "T"}
            )
            before = _read_bytes(status)
            fifo = os.path.join(folder, "pipe")
            os.mkfifo(fifo)
            os.mkdir(os.path.join(folder, "real-folder"))

            cases = (
                ("input reached through a missing folder",
                 os.path.join(folder, "missing", "..", "v.json")),
                ("named pipe reached through a missing folder",
                 os.path.join(folder, "missing", "..", "pipe")),
                ("folder reached through a missing folder",
                 os.path.join(folder, "missing", "..", "real-folder")),
                ("relative path through a missing folder",
                 os.path.join("missing", "..", "v.json")),
                ("final part is a dot",
                 os.path.join(folder, "newdir", ".")),
                ("final part is two dots",
                 os.path.join(folder, "newdir", "..")),
            )
            for label, out in cases:
                with self.subTest(case=label):
                    old = os.getcwd()
                    os.chdir(folder)
                    try:
                        code, stdout, stderr = self._run(
                            ["--status", status, "--out", out]
                        )
                    finally:
                        os.chdir(old)
                    self.assertEqual(code, 2)
                    self.assertEqual(stdout, "")
                    self.assertTrue(stderr.isascii())
                    self.assertIn("--out", stderr)
                    self.assertEqual(_read_bytes(status), before)
                    self.assertTrue(stat.S_ISFIFO(os.stat(fifo).st_mode))
                    self.assertFalse(
                        os.path.exists(os.path.join(folder, "newdir"))
                    )


    def _out_case(self, folder):
        """Create v.json and notes.txt in folder; return their paths."""
        status = _write_json(
            os.path.join(folder, "v.json"), {"page_title": "T"}
        )
        notes = os.path.join(folder, "notes.txt")
        with open(notes, "wb") as handle:
            handle.write(b"precious\n")
        return status, notes

    def _run_in(self, folder, status, out):
        """Run main() from folder with --out as typed; return the result."""
        old = os.getcwd()
        os.chdir(folder)
        try:
            return self._run(["--status", status, "--out", out])
        finally:
            os.chdir(old)

    def test_a_dangling_symbolic_link_as_out_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            status, _notes = self._out_case(folder)
            link = os.path.join(folder, "dangling.html")
            os.symlink("missing-target.html", link)
            code, stdout, stderr = self._run(
                ["--status", status, "--out", link]
            )
            self.assertEqual(code, 2)
            self.assertEqual(stdout, "")
            self.assertIn("is a symbolic link", stderr)
            self.assertTrue(os.path.islink(link))
            self.assertEqual(os.readlink(link), "missing-target.html")
            self.assertFalse(
                os.path.lexists(os.path.join(folder, "missing-target.html"))
            )

    def test_a_symbolic_link_to_a_regular_file_as_out_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            status, notes = self._out_case(folder)
            link = os.path.join(folder, "link.html")
            os.symlink("notes.txt", link)
            code, stdout, stderr = self._run(
                ["--status", status, "--out", link]
            )
            self.assertEqual(code, 2)
            self.assertEqual(stdout, "")
            self.assertIn("is a symbolic link", stderr)
            self.assertEqual(_read_bytes(notes), b"precious\n")
            self.assertEqual(os.readlink(link), "notes.txt")
            self.assertEqual(
                sorted(os.listdir(folder)),
                ["link.html", "notes.txt", "v.json"],
            )

    def test_a_link_whose_target_cannot_be_resolved_keeps_the_file(self):
        targets = (
            "nope/../notes.txt",
            "loop/../notes.txt",
            "v.json/../notes.txt",
            "notes.txt/",
        )
        for target in targets:
            with self.subTest(target=target):
                with tempfile.TemporaryDirectory() as folder:
                    status, notes = self._out_case(folder)
                    os.symlink("loop", os.path.join(folder, "loop"))
                    link = os.path.join(folder, "lk")
                    os.symlink(target, link)
                    code, stdout, stderr = self._run(
                        ["--status", status, "--out", link]
                    )
                    self.assertEqual(code, 2)
                    self.assertEqual(stdout, "")
                    self.assertTrue(stderr.isascii())
                    self.assertIn("--out", stderr)
                    self.assertEqual(_read_bytes(notes), b"precious\n")
                    self.assertEqual(os.readlink(link), target)

    def test_a_folder_link_that_cannot_be_resolved_keeps_the_file(self):
        with tempfile.TemporaryDirectory() as folder:
            status, notes = self._out_case(folder)
            os.symlink("nope/..", os.path.join(folder, "dlk"))
            out = os.path.join(folder, "dlk", "notes.txt")
            code, stdout, stderr = self._run(
                ["--status", status, "--out", out]
            )
            self.assertEqual(code, 2)
            self.assertEqual(stdout, "")
            self.assertIn("--out", stderr)
            self.assertEqual(_read_bytes(notes), b"precious\n")

    def test_a_link_in_the_folder_part_to_a_real_folder_is_allowed(self):
        with tempfile.TemporaryDirectory() as folder:
            status, _notes = self._out_case(folder)
            os.mkdir(os.path.join(folder, "realdir"))
            os.symlink("realdir", os.path.join(folder, "rlk"))
            out = os.path.join(folder, "rlk", "o.html")
            code, _stdout, stderr = self._run(
                ["--status", status, "--out", out]
            )
            self.assertEqual(code, 0, stderr)
            self.assertTrue(
                self._read_ascii(
                    os.path.join(folder, "realdir", "o.html")
                ).startswith("<!DOCTYPE html>")
            )

    def test_missing_folder_then_dotdot_to_an_input_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            status, _notes = self._out_case(folder)
            before = _read_bytes(status)
            code, stdout, stderr = self._run_in(
                folder, "v.json", os.path.join("missing", "..", "v.json")
            )
            self.assertEqual(code, 2)
            self.assertEqual(stdout, "")
            self.assertIn("same file as input", stderr)
            self.assertEqual(_read_bytes(status), before)

    def test_missing_folder_then_dotdot_writes_next_to_the_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            self._out_case(folder)
            code, _stdout, stderr = self._run_in(
                folder, "v.json", os.path.join("missing", "..", "o.html")
            )
            self.assertEqual(code, 0, stderr)
            self.assertTrue(
                self._read_ascii(
                    os.path.join(folder, "o.html")
                ).startswith("<!DOCTYPE html>")
            )
            self.assertTrue(os.path.isdir(os.path.join(folder, "missing")))

    def test_a_loop_before_dotdot_exits_2_with_the_system_message(self):
        with tempfile.TemporaryDirectory() as folder:
            status, notes = self._out_case(folder)
            os.symlink("loop", os.path.join(folder, "loop"))
            out = os.path.join(folder, "loop", "..", "notes.txt")
            code, stdout, stderr = self._run(
                ["--status", status, "--out", out]
            )
            self.assertEqual(code, 2)
            self.assertEqual(stdout, "")
            self.assertEqual(
                stderr,
                "status-dashboard: error: --out %s: %s\n"
                % (ascii(out), os.strerror(errno.ELOOP)),
            )
            self.assertEqual(_read_bytes(notes), b"precious\n")

    def test_an_unreadable_folder_before_a_file_name_is_refused(self):
        if os.geteuid() == 0:
            self.skipTest("a folder with mode 0 is readable by root")
        with tempfile.TemporaryDirectory() as folder:
            status, notes = self._out_case(folder)
            locked = os.path.join(folder, "locked")
            os.mkdir(locked)
            os.chmod(locked, 0)
            try:
                code, stdout, stderr = self._run(
                    ["--status", status, "--out",
                     os.path.join(locked, "o.html")]
                )
            finally:
                os.chmod(locked, 0o755)
            self.assertEqual(code, 2)
            self.assertEqual(stdout, "")
            self.assertIn("--out", stderr)
            self.assertEqual(_read_bytes(notes), b"precious\n")
            self.assertEqual(os.listdir(locked), [])

    def test_an_unreadable_folder_before_dotdot_is_refused(self):
        if os.geteuid() == 0:
            self.skipTest("a folder with mode 0 is readable by root")
        with tempfile.TemporaryDirectory() as folder:
            status, notes = self._out_case(folder)
            locked = os.path.join(folder, "locked")
            os.mkdir(locked)
            os.chmod(locked, 0)
            out = os.path.join(locked, "..", "notes.txt")
            try:
                code, stdout, stderr = self._run(
                    ["--status", status, "--out", out]
                )
            finally:
                os.chmod(locked, 0o755)
            self.assertEqual(code, 2)
            self.assertEqual(stdout, "")
            self.assertEqual(
                stderr,
                "status-dashboard: error: --out %s: %s\n"
                % (ascii(out), os.strerror(errno.EACCES)),
            )
            self.assertEqual(_read_bytes(notes), b"precious\n")

    def test_a_file_as_a_parent_folder_is_refused(self):
        for tail in (("..", "o.html"), ("o.html",)):
            with self.subTest(tail=tail):
                with tempfile.TemporaryDirectory() as folder:
                    status, _notes = self._out_case(folder)
                    before = _read_bytes(status)
                    out = os.path.join(folder, "v.json", *tail)
                    code, stdout, stderr = self._run(
                        ["--status", status, "--out", out]
                    )
                    self.assertEqual(code, 2)
                    self.assertEqual(stdout, "")
                    self.assertIn("--out", stderr)
                    self.assertEqual(_read_bytes(status), before)
                    self.assertFalse(
                        os.path.exists(os.path.join(folder, "o.html"))
                    )

    def test_a_refused_output_path_names_the_system_reason(self):
        with tempfile.TemporaryDirectory() as folder:
            status, notes = self._out_case(folder)
            os.symlink("missing", os.path.join(folder, "lk"))
            link_folder = os.path.join(folder, "lk", "sub")
            out = os.path.join(link_folder, "o.html")
            with self.assertRaises(OSError) as raised:
                os.makedirs(link_folder, exist_ok=True)
            reason = raised.exception.strerror
            code, stdout, stderr = self._run(
                ["--status", status, "--out", out]
            )
            self.assertEqual(code, 2)
            self.assertEqual(stdout, "")
            self.assertEqual(
                stderr,
                "status-dashboard: error: --out %s: %s\n"
                % (ascii(out), reason),
            )
            self.assertFalse(os.path.lexists(os.path.join(folder, "missing")))
            self.assertEqual(_read_bytes(notes), b"precious\n")


class AtomicWriteTest(_RenderTestCase):
    def test_write_is_atomic_with_normal_mode_and_no_leftovers(self):
        with tempfile.TemporaryDirectory() as folder:
            inputs = os.path.join(folder, "inputs")
            os.mkdir(inputs)
            status = _write_json(
                os.path.join(inputs, "status.json"), {"page_title": "Atomic"}
            )

            def make_folder(name):
                """Create and return an empty folder under the test folder."""
                path = os.path.join(folder, name)
                os.mkdir(path)
                return path

            def run_with_umask(umask_text, out):
                """Run main() in a child process with the given umask."""
                return subprocess.run(
                    _child_argv(
                        ["--status", status, "--out", out],
                        prefix="os.umask(%s);" % umask_text,
                    ),
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    check=False,
                    timeout=SUBPROCESS_TIMEOUT,
                )

            with self.subTest(case="new file mode with umask 022"):
                out_dir = make_folder("new-022")
                out = os.path.join(out_dir, "page.html")
                result = run_with_umask("0o022", out)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(
                    stat.S_IMODE(os.stat(out).st_mode), 0o644
                )

            with self.subTest(case="new file mode with umask 077"):
                out_dir = make_folder("new-077")
                out = os.path.join(out_dir, "page.html")
                result = run_with_umask("0o077", out)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(
                    stat.S_IMODE(os.stat(out).st_mode), 0o600
                )

            with self.subTest(case="success leaves no temporary files"):
                out_dir = make_folder("clean")
                out = os.path.join(out_dir, "page.html")
                code, _stdout, _stderr = self._run(
                    ["--status", status, "--out", out]
                )
                self.assertEqual(code, 0)
                self.assertEqual(os.listdir(out_dir), [os.path.basename(out)])

            with self.subTest(case="replace failure keeps the old file"):
                out_dir = make_folder("replace-fail")
                out = os.path.join(out_dir, "page.html")
                with open(out, "wb") as handle:
                    handle.write(b"OLD")
                with mock.patch.object(
                    status_dashboard.os, "replace",
                    side_effect=OSError("boom"),
                ):
                    code, stdout, stderr = self._run(
                        ["--status", status, "--out", out]
                    )
                self.assertEqual(code, 2)
                self.assertEqual(stdout, "")
                self.assertTrue(stderr.isascii())
                self.assertEqual(
                    stderr,
                    "status-dashboard: error: --out %s: "
                    "cannot write the file\n" % ascii(out),
                )
                self.assertEqual(_read_bytes(out), b"OLD")
                self.assertEqual(
                    os.listdir(out_dir), [os.path.basename(out)]
                )

            with self.subTest(case="write failure keeps the old file"):
                out_dir = make_folder("fsync-fail")
                out = os.path.join(out_dir, "page.html")
                with open(out, "wb") as handle:
                    handle.write(b"OLD")
                with mock.patch.object(
                    status_dashboard.os, "fsync",
                    side_effect=OSError("boom"),
                ):
                    code, _stdout, stderr = self._run(
                        ["--status", status, "--out", out]
                    )
                self.assertEqual(code, 2)
                self.assertTrue(stderr.isascii())
                self.assertEqual(
                    stderr,
                    "status-dashboard: error: --out %s: "
                    "cannot write the file\n" % ascii(out),
                )
                self.assertEqual(_read_bytes(out), b"OLD")
                self.assertEqual(os.listdir(out_dir), [os.path.basename(out)])

            with self.subTest(case="overwrite replaces the old file"):
                out_dir = make_folder("overwrite")
                out = os.path.join(out_dir, "page.html")
                with open(out, "wb") as handle:
                    handle.write(b"OLD")
                code, _stdout, _stderr = self._run(
                    ["--status", status, "--out", out]
                )
                self.assertEqual(code, 0)
                self.assertTrue(
                    self._read_ascii(out).startswith("<!DOCTYPE html>")
                )
                self.assertEqual(os.listdir(out_dir), [os.path.basename(out)])


class WrapperScriptTest(unittest.TestCase):
    """The shell wrapper must start the module from any calling context."""

    WRAPPER = os.path.join(MODULE_FOLDER, "status-dashboard.sh")
    MODULE_SOURCE = os.path.join(MODULE_FOLDER, "status_dashboard.py")
    WRAPPER_FOLDER_NAME = os.path.basename(MODULE_FOLDER)
    RUN_SCRIPT = os.path.join(MODULE_FOLDER, "tests", "run.sh")

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.scratch = folder.name

    def _new_case(self, name):
        """Make a folder with a valid status input; return (status, out)."""
        folder = os.path.join(self.scratch, name)
        os.mkdir(folder)
        status = _write_json(
            os.path.join(folder, "status.json"), {"page_title": "T"}
        )
        return status, os.path.join(folder, "out.html")

    def _make_folder(self, name):
        """Make and return an empty folder under the scratch folder."""
        folder = os.path.join(self.scratch, name)
        os.mkdir(folder)
        return folder

    def _run_process(self, argv, env=None, cwd=None):
        return subprocess.run(
            argv,
            capture_output=True,
            env=env,
            cwd=cwd,
            check=False,
            timeout=SUBPROCESS_TIMEOUT,
        )

    def _run_wrapper(self, command, case, env=None, cwd=None):
        """Run command (a list that starts the wrapper) on a fresh case.

        The status and out arguments are appended, the run must write the
        page, and the process result is returned.
        """
        status, out = self._new_case(case)
        result = self._run_process(
            command + ["--status", status, "--out", out], env=env, cwd=cwd
        )
        self._assert_page_written(result, out)
        return result

    def _in_process_code(self, argv):
        """Return the exit code main() gives for argv, run in this process."""
        return status_dashboard.main(
            argv, stdout=io.StringIO(), stderr=io.StringIO()
        )

    def _assert_page_written(self, result, out):
        stderr_tail = ascii(result.stderr[-300:])
        self.assertEqual(result.returncode, 0, stderr_tail)
        self.assertTrue(os.path.isfile(out), "output file was not written")
        with open(out, "rb") as handle:
            page = handle.read()
        self.assertTrue(page.startswith(b"<!DOCTYPE html>"))

    def test_direct_run(self):
        self._run_wrapper(["sh", self.WRAPPER], "direct")

    def test_exported_cdpath_does_not_redirect_the_wrapper_folder(self):
        # With CDPATH set, a relative wrapper folder resolves first to the
        # decoy folder, which holds no status_dashboard.py.
        cdpath_root = os.path.join(self.scratch, "cdpath root")
        decoy = os.path.join(cdpath_root, self.WRAPPER_FOLDER_NAME)
        os.makedirs(decoy)
        relative_wrapper = os.path.join(
            self.WRAPPER_FOLDER_NAME, "status-dashboard.sh"
        )
        result = self._run_wrapper(
            ["sh", relative_wrapper],
            "cdpath",
            env=dict(os.environ, CDPATH=cdpath_root),
            cwd=os.path.dirname(MODULE_FOLDER),
        )
        self.assertNotIn(cdpath_root.encode("utf-8"), result.stdout)

    def _run_wrapper_without_stderr(self, argv):
        """Run the wrapper with descriptor 2 closed by the calling shell."""
        return self._run_process(
            ["sh", "-c", 'exec sh "$@" 2>&-', "caller", self.WRAPPER] + argv
        )

    def test_valid_run_with_a_closed_stderr_exits_0(self):
        status, out = self._new_case("closed-stderr-valid")
        result = self._run_wrapper_without_stderr(
            ["--status", status, "--out", out]
        )
        self._assert_page_written(result, out)

    def test_error_run_with_a_closed_stderr_exits_2(self):
        _, out = self._new_case("closed-stderr-error")
        result = self._run_wrapper_without_stderr(["--out", out])
        self.assertEqual(result.returncode, 2)
        self.assertFalse(os.path.exists(out))

    def test_unrelated_working_directory(self):
        self._run_wrapper(
            ["sh", self.WRAPPER],
            "cwd",
            cwd=self._make_folder("unrelated cwd"),
        )

    def test_run_through_a_symlink(self):
        link = os.path.join(
            self._make_folder("link holder"), "dashboard-link.sh"
        )
        os.symlink(self.WRAPPER, link)
        self._run_wrapper([link], "symlink")

    def test_run_through_chained_symlinks(self):
        # The first link is relative and points into a folder with a
        # space; the second link is absolute and points at the real
        # wrapper. Both hops must be followed.
        absolute_folder = self._make_folder("ln dir")
        relative_folder = self._make_folder("rl")
        os.symlink(self.WRAPPER, os.path.join(absolute_folder, "l.sh"))
        relative_link = os.path.join(relative_folder, "r.sh")
        os.symlink("../ln dir/l.sh", relative_link)
        self._run_wrapper(
            ["sh", relative_link],
            "chained",
            cwd=self._make_folder("chain cwd"),
        )

    def test_copy_in_a_folder_with_spaces_and_non_ascii(self):
        copy_folder = os.path.join(
            self._make_folder("wrapper copy"),
            _utf8_name("dash board \u00e9"),
        )
        os.mkdir(copy_folder)
        copy_wrapper = os.path.join(copy_folder, "status-dashboard.sh")
        shutil.copy2(self.WRAPPER, copy_wrapper)
        shutil.copy2(
            self.MODULE_SOURCE,
            os.path.join(copy_folder, "status_dashboard.py"),
        )
        # Run through sh: a temp folder mounted noexec cannot start it.
        self._run_wrapper(["sh", copy_wrapper], "spaces")

    def test_tmpdir_with_a_space_is_left_empty(self):
        tmp_folder = self._make_folder("tmp dir")
        self._run_wrapper(
            ["sh", self.WRAPPER],
            "tmpdir",
            env=dict(os.environ, TMPDIR=tmp_folder),
        )
        self.assertEqual(os.listdir(tmp_folder), [])

    def test_exit_status_passes_through(self):
        for argv in ([], ["--bogus"]):
            with self.subTest(argv=argv):
                expected = self._in_process_code(argv)
                result = self._run_process(["sh", self.WRAPPER] + argv)
                self.assertEqual(result.returncode, expected)

    def test_wrapper_is_executable_with_a_shell_shebang(self):
        self.assertTrue(os.access(self.WRAPPER, os.X_OK))
        with open(self.WRAPPER, "rb") as handle:
            self.assertEqual(handle.readline(), b"#!/bin/sh\n")

    @unittest.skipIf(
        shutil.which("shellcheck") is None, "shellcheck is not installed"
    )
    def test_shell_scripts_pass_shellcheck(self):
        for script in (self.WRAPPER, self.RUN_SCRIPT):
            with self.subTest(script=os.path.basename(script)):
                result = self._run_process(["shellcheck", script])
                self.assertEqual(
                    result.returncode, 0, ascii(result.stdout[-300:])
                )

    def test_script_paths_that_begin_with_a_dash_are_read_as_paths(self):
        # A path operand that starts with "-" must reach dirname and readlink
        # as a path, never as an option. The cases run from the scratch
        # (parent) folder, so every path is relative and begins with "-".
        dash_folder = self._make_folder("-d")
        shutil.copy2(
            self.WRAPPER, os.path.join(dash_folder, "status-dashboard.sh")
        )
        shutil.copy2(
            self.MODULE_SOURCE,
            os.path.join(dash_folder, "status_dashboard.py"),
        )
        link_folder = self._make_folder("-l")
        os.symlink(
            os.path.join("..", "-d", "status-dashboard.sh"),
            os.path.join(link_folder, "link.sh"),
        )
        tests_folder = os.path.join(dash_folder, "tests")
        os.mkdir(tests_folder)
        shutil.copy2(self.RUN_SCRIPT, os.path.join(tests_folder, "run.sh"))
        with open(
            os.path.join(tests_folder, "test_stub.py"), "w", encoding="ascii"
        ) as handle:
            handle.write(
                "import unittest\n\n\n"
                "class StubTest(unittest.TestCase):\n"
                "    def test_stub(self):\n"
                "        self.assertTrue(True)\n"
            )
        # A folder named exactly "-": "cd -- -" would mean the previous
        # directory, so the wrapper must treat it as a folder.
        bare_folder = self._make_folder("-")
        shutil.copy2(
            self.WRAPPER, os.path.join(bare_folder, "status-dashboard.sh")
        )
        shutil.copy2(
            self.MODULE_SOURCE,
            os.path.join(bare_folder, "status_dashboard.py"),
        )
        os.symlink("status-dashboard.sh", os.path.join(bare_folder, "link.sh"))
        cases = (
            ("copy", ["sh", "--", "-d/status-dashboard.sh", "--help"]),
            ("symlink", ["sh", "--", "-l/link.sh", "--help"]),
            ("run-script", ["sh", "--", "-d/tests/run.sh"]),
            (
                "bare-dash copy",
                ["sh", "--", "-/status-dashboard.sh", "--help"],
            ),
            ("bare-dash symlink", ["sh", "--", "-/link.sh", "--help"]),
        )
        decoy = self._make_folder("decoy")
        base_env = {k: v for k, v in os.environ.items() if k != "OLDPWD"}
        envs = (
            ("OLDPWD unset", base_env),
            ("OLDPWD set", dict(base_env, OLDPWD=decoy)),
        )
        for name, argv in cases:
            for env_name, env in envs:
                with self.subTest(case=name, env=env_name):
                    result = self._run_process(
                        argv, env=env, cwd=self.scratch
                    )
                    stderr_tail = ascii(result.stderr[-300:])
                    self.assertEqual(result.returncode, 0, stderr_tail)
                    if name == "run-script":
                        self.assertIn(b"Ran 1 test", result.stderr)
                    else:
                        self.assertIn(b"usage", result.stdout.lower())


class RobustnessTest(_RenderTestCase):
    """Bad numbers, bad keys, bad field types and stdout failures."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        self.out = os.path.join(self.folder, "page.html")

    def _input(self, name, raw):
        path = os.path.join(self.folder, name)
        with open(path, "wb") as handle:
            handle.write(raw)
        return path

    def _child(self, argv, prefix="", **kwargs):
        return subprocess.run(
            _child_argv(argv, prefix),
            timeout=SUBPROCESS_TIMEOUT,
            check=False,
            **kwargs,
        )

    def _assert_plain_error(self, stderr, *mentions):
        self.assertTrue(stderr.isascii(), ascii(stderr))
        controls = [
            char
            for char in stderr
            if (ord(char) < 32 and char != "\n") or ord(char) == 127
        ]
        self.assertEqual(controls, [], ascii(stderr))
        lines = _error_lines(stderr)
        self.assertTrue(lines, "no error line in " + ascii(stderr))
        for text in mentions:
            self.assertTrue(
                any(text in line for line in lines),
                "%r is not named on an error line: %s" % (text, ascii(stderr)),
            )

    def test_non_ascii_and_control_keys_are_escaped_in_errors(self):
        keys = {
            "accented": "\\u00e9",
            "escape sequence": "\\u001b[31m",
            "astral": "\\ud83d\\ude00",
            "newline": "x\\ny",
        }
        for label, key in keys.items():
            with self.subTest(case=label):
                raw = ('{"cases": {"%s": 5}}' % key).encode("ascii")
                path = self._input("bad-key.json", raw)
                code, _, err = self._run(
                    ["--eval-report", path, "--out", self.out]
                )
                self.assertEqual(code, 2)
                self._assert_plain_error(err, "bad-key.json", "cases.")
                self.assertNotIn("\x1b", err)
                self.assertEqual(err.count("\n"), 1)

    def test_unusable_numbers_exit_2_naming_the_field(self):
        big = "1" + "0" * 400
        cases = (
            (
                "huge pass_rate",
                "--eval-report",
                '{"summary": {"by_harness": {"h": {"pass_rate": %s}}}}' % big,
                "summary.by_harness.h.pass_rate",
            ),
            (
                "huge span_seconds",
                "--telemetry",
                '{"sessions": [{"span_seconds": %s}]}' % big,
                "sessions[0].span_seconds",
            ),
            (
                "huge threshold",
                "--eval-report",
                '{"cases": {}, "threshold": %s}' % big,
                "threshold",
            ),
            (
                "overflowing exponent",
                "--eval-report",
                '{"cases": {}, "threshold": 1e999}',
                "threshold",
            ),
            (
                "negative overflowing exponent",
                "--telemetry",
                '{"sessions": [{"drift_delta": -1e999}]}',
                "sessions[0].drift_delta",
            ),
            (
                "unrelated field",
                "--telemetry",
                '{"extra": [1, {"deep": 1e999}]}',
                "extra[1].deep",
            ),
        )
        for label, flag, text, field in cases:
            with self.subTest(case=label):
                path = self._input("numbers-case.json", text.encode("ascii"))
                code, _, err = self._run([flag, path, "--out", self.out])
                self.assertEqual(code, 2)
                self._assert_plain_error(err, "numbers-case.json", field)
                self.assertFalse(os.path.exists(self.out))
        with self.subTest(case="subprocess shows no traceback"):
            text = '{"cases": {}, "threshold": %s}' % big
            path = self._input("numbers-case.json", text.encode("ascii"))
            result = self._child(
                ["--eval-report", path, "--out", self.out],
                capture_output=True,
            )
            self.assertEqual(result.returncode, 2)
            self.assertNotIn(b"Traceback", result.stderr)

    def _run_into_a_closed_pipe(self, argv):
        """Run main(argv) with stdout closed on the reader side.

        The child waits for stdin to close, so the pipe is already broken
        when it writes. Stderr goes to a file, so every wait is bounded.
        Return (exit status, stderr bytes).
        """
        err_path = os.path.join(self.folder, "child-stderr.txt")
        with open(err_path, "wb") as err_file:
            child = subprocess.Popen(
                _child_argv(argv, "sys.stdin.read();"),
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=err_file,
            )
            try:
                child.stdout.close()
                child.stdin.close()
                status = child.wait(timeout=SUBPROCESS_TIMEOUT)
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait()
        return status, _read_bytes(err_path)

    def test_json_to_a_closed_pipe_exits_0_quietly(self):
        path = self._input("pipe-case.json", b'{"cases": {}}')
        status, err = self._run_into_a_closed_pipe(
            ["--eval-report", path, "--out", self.out, "--json"]
        )
        self.assertEqual(status, 0)
        self.assertEqual(err, b"")
        self.assertTrue(os.path.isfile(self.out))

    def test_json_to_a_full_device_exits_2_with_a_diagnostic(self):
        if not os.path.exists("/dev/full"):
            self.skipTest("/dev/full is not available")
        path = self._input("full-case.json", b'{"cases": {}}')
        with open("/dev/full", "wb") as full:
            result = self._child(
                ["--eval-report", path, "--out", self.out, "--json"],
                stdout=full,
                stderr=subprocess.PIPE,
            )
        self.assertEqual(result.returncode, 2)
        err = result.stderr.decode("ascii")
        self._assert_plain_error(err, "--json")
        self.assertNotIn("Traceback", err)
        self.assertNotIn("Exception ignored", err)
        self.assertTrue(os.path.isfile(self.out))

    def test_json_with_a_closed_stdout_exits_2_with_a_diagnostic(self):
        path = self._input("closed-case.json", b'{"cases": {}}')
        result = self._child(
            ["--eval-report", path, "--out", self.out, "--json"],
            prefix="os.close(1);",
            stderr=subprocess.PIPE,
        )
        self.assertEqual(result.returncode, 2)
        err = result.stderr.decode("ascii")
        self._assert_plain_error(err, "--json")
        self.assertNotIn("Traceback", err)
        self.assertTrue(os.path.isfile(self.out))

    def test_json_with_stdout_closed_before_start_exits_2(self):
        path = self._input("closed-first.json", b'{"cases": {}}')
        result = self._child(
            ["--eval-report", path, "--out", self.out, "--json"],
            preexec_fn=lambda: os.close(1),
            stderr=subprocess.PIPE,
        )
        self.assertEqual(result.returncode, 2)
        err = result.stderr.decode("ascii")
        self._assert_plain_error(err, "--json")
        self.assertNotIn("Traceback", err)
        self.assertTrue(os.path.isfile(self.out))

    def test_forced_color_adds_no_escape_to_help_or_usage(self):
        env = dict(os.environ, FORCE_COLOR="1")
        env.pop("NO_COLOR", None)
        env.pop("PYTHON_COLORS", None)
        for label, argv in (("help", ["--help"]), ("bad flag", ["--bogus"])):
            with self.subTest(case=label):
                result = self._child(
                    argv,
                    env=env,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                )
                self.assertNotIn(b"\x1b", result.stdout)
                self.assertNotIn(b"\x1b", result.stderr)

    def test_a_valid_run_with_a_closed_stderr_writes_the_page(self):
        path = self._input("closed-stderr.json", b"{}")
        result = self._child(
            ["--status", path, "--out", self.out],
            preexec_fn=lambda: os.close(2),
        )
        self.assertEqual(result.returncode, 0)
        self.assertTrue(os.path.isfile(self.out))

    def test_an_error_with_a_closed_stderr_still_exits_2(self):
        path = self._input("closed-stderr-bad.json", b"[]")
        result = self._child(
            ["--status", path, "--out", self.out],
            preexec_fn=lambda: os.close(2),
        )
        self.assertEqual(result.returncode, 2)
        self.assertFalse(os.path.exists(self.out))

    def _full_device(self):
        """Return /dev/full opened for writing; skip when it is absent."""
        if not os.path.exists("/dev/full"):
            self.skipTest("/dev/full is not available")
        handle = open("/dev/full", "wb")
        self.addCleanup(handle.close)
        return handle

    def _run_with_stderr_into_a_closed_pipe(self, argv):
        """Run main(argv) with stderr closed on the reader side; return status.

        The child waits for stdin to close, so the pipe is already broken
        when it writes. Stdout goes to the null device.
        """
        child = subprocess.Popen(
            _child_argv(argv, "sys.stdin.read();"),
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        try:
            child.stderr.close()
            child.stdin.close()
            return child.wait(timeout=SUBPROCESS_TIMEOUT)
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()

    def test_error_run_with_stderr_on_a_full_device_exits_2(self):
        full = self._full_device()
        path = self._input("full-stderr.json", b"[]")
        result = self._child(
            ["--status", path, "--out", self.out],
            stdout=subprocess.DEVNULL,
            stderr=full,
        )
        self.assertEqual(result.returncode, 2)
        self.assertFalse(os.path.exists(self.out))

    def test_error_run_with_stderr_in_a_closed_pipe_exits_2(self):
        path = self._input("pipe-stderr.json", b"[]")
        status = self._run_with_stderr_into_a_closed_pipe(
            ["--status", path, "--out", self.out]
        )
        self.assertEqual(status, 2)
        self.assertFalse(os.path.exists(self.out))

    def test_unknown_flag_with_both_streams_on_a_full_device_exits_2(self):
        full = self._full_device()
        result = self._child(["--bogus"], stdout=full, stderr=full)
        self.assertEqual(result.returncode, 2)

    def test_help_with_both_streams_on_a_full_device_exits_2(self):
        full = self._full_device()
        result = self._child(["--help"], stdout=full, stderr=full)
        self.assertEqual(result.returncode, 2)

    def test_json_with_both_streams_on_a_full_device_exits_2(self):
        full = self._full_device()
        path = self._input("full-both.json", b"{}")
        result = self._child(
            ["--status", path, "--out", self.out, "--json"],
            stdout=full,
            stderr=full,
        )
        self.assertEqual(result.returncode, 2)
        self.assertTrue(os.path.isfile(self.out))

    def test_input_that_is_not_a_regular_file_exits_2_without_waiting(self):
        fifo = os.path.join(self.folder, "no-writer.json")
        try:
            os.mkfifo(fifo)
        except (AttributeError, OSError):
            self.skipTest("named pipes are not available")
        cases = (("a named pipe", fifo), ("a device", os.devnull))
        for label, path in cases:
            for flag in DATA_FLAGS:
                with self.subTest(case=label, flag=flag):
                    result = self._child(
                        [flag, path, "--out", self.out],
                        stdin=subprocess.DEVNULL,
                        stderr=subprocess.PIPE,
                    )
                    self.assertEqual(result.returncode, 2)
                    err = result.stderr.decode("ascii")
                    self._assert_plain_error(err, flag)
                    self.assertFalse(os.path.exists(self.out))

    def test_input_symlink_to_a_regular_file_is_accepted(self):
        real = self._input("real-status.json", b"{}")
        link = os.path.join(self.folder, "link-status.json")
        os.symlink(real, link)
        code, _, err = self._run(["--status", link, "--out", self.out])
        self.assertEqual(code, 0, err)

    def test_help_to_a_closed_pipe_exits_0_quietly(self):
        status, err = self._run_into_a_closed_pipe(["--help"])
        self.assertEqual(status, 0)
        self.assertEqual(err, b"")

    def test_help_to_a_full_device_exits_2_with_a_diagnostic(self):
        if not os.path.exists("/dev/full"):
            self.skipTest("/dev/full is not available")
        with open("/dev/full", "wb") as full:
            result = self._child(
                ["--help"], stdout=full, stderr=subprocess.PIPE
            )
        self.assertEqual(result.returncode, 2)
        err = result.stderr.decode("ascii")
        self._assert_plain_error(err, "stdout")
        self.assertNotIn("Traceback", err)
        self.assertNotIn("Exception ignored", err)

    def test_help_with_a_closed_stdout_exits_0(self):
        result = self._child(
            ["--help"],
            preexec_fn=lambda: os.close(1),
            stderr=subprocess.PIPE,
        )
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, b"")

    def test_a_rate_or_score_too_large_to_render_is_rejected(self):
        cases = (
            ("pass_rate in by_harness", "pass_rate", 1.7e308,
             "summary.by_harness.claude.pass_rate"),
            ("negative pass_rate", "pass_rate", -1.7e308,
             "summary.by_harness.claude.pass_rate"),
            ("mean_score", "mean_score", 1e301,
             "summary.by_harness.claude.mean_score"),
            ("ablation_delta", "ablation_delta", 1e301,
             "summary.by_harness.claude.ablation_delta"),
        )
        for label, key, number, field in cases:
            with self.subTest(case=label):
                report = {"summary": {"by_harness": {"claude": {key: number}}}}
                path = self._input(
                    "huge-rate.json", json.dumps(report).encode("ascii")
                )
                code, _, err = self._run(
                    ["--eval-report", path, "--out", self.out]
                )
                self.assertEqual(code, 2)
                self._assert_plain_error(err, field)
                self.assertFalse(os.path.exists(self.out))
        with self.subTest(case="a large but renderable rate is accepted"):
            report = {
                "summary": {"by_harness": {"claude": {"pass_rate": 1e300}}}
            }
            path = self._input("big-rate.json", json.dumps(report).encode())
            code, _, _ = self._run(["--eval-report", path, "--out", self.out])
            self.assertEqual(code, 0)

    def test_a_huge_key_over_many_numbers_stays_within_a_memory_bound(self):
        try:
            import resource
        except ImportError:
            self.skipTest("the resource module is not available")
        key = "k" * 100000
        numbers = ",".join(["1"] * 3000)
        raw = ('{"%s": [%s, 1e999]}' % (key, numbers)).encode("ascii")
        path = self._input("wide-key-memory.json", raw)
        code = (
            "import resource, sys; sys.path.insert(0, "
            + ascii(MODULE_FOLDER)
            + "); import status_dashboard\n"
            "try:\n"
            "    status_dashboard.load_json_input(sys.argv[1], '--status')\n"
            "except status_dashboard.InputError:\n"
            "    pass\n"
            "print(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)\n"
        )
        result = subprocess.run(
            [sys.executable, "-B", "-c", code, path],
            capture_output=True,
            timeout=SUBPROCESS_TIMEOUT,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        peak = int(result.stdout)
        if sys.platform == "darwin":
            peak //= 1024
        # A walk that keeps a full path per child needs about 300 MB here;
        # an interpreter that holds only the input needs about 20 MB.
        self.assertLess(peak, 90 * 1024, "peak %d KB" % peak)

    def test_a_huge_key_over_many_numbers_names_the_offending_path(self):
        key = "k" * 100000
        numbers = ",".join(["1"] * 3000)
        raw = ('{"%s": [%s, 1e999]}' % (key, numbers)).encode("ascii")
        path = self._input("wide-key.json", raw)
        code, _, err = self._run(["--status", path, "--out", self.out])
        self.assertEqual(code, 2)
        self.assertIn("[3000]", err)
        with self.subTest(case="path reaches nested keys and indexes"):
            raw = b'{"a": {"b": [1, {"c": [0, 1e999]}]}}'
            path = self._input("nested.json", raw)
            code, _, err = self._run(["--status", path, "--out", self.out])
            self.assertEqual(code, 2)
            self.assertIn("a.b[1].c[1]", err)

    def test_a_symlink_loop_as_out_exits_2_and_changes_nothing(self):
        path = self._input("loop-case.json", b'{"cases": {}}')
        first = os.path.join(self.folder, "loop-a")
        second = os.path.join(self.folder, "loop-b")
        os.symlink(second, first)
        os.symlink(first, second)
        code, out, err = self._run(["--eval-report", path, "--out", first])
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self._assert_plain_error(err, "--out")
        self.assertIn("is a symbolic link", err)
        self.assertTrue(os.path.islink(first))
        self.assertTrue(os.path.islink(second))
        self.assertEqual(os.readlink(first), second)
        self.assertEqual(os.readlink(second), first)
        solo = os.path.join(self.folder, "loop")
        os.symlink("loop", solo)
        code, out, err = self._run(["--eval-report", path, "--out", solo])
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self._assert_plain_error(err, "--out")
        self.assertIn("is a symbolic link", err)
        self.assertEqual(os.readlink(solo), "loop")

    def test_status_text_fields_must_be_strings(self):
        cases = (
            ("ready summary", {"ready_to_merge": [{"summary": 123}]},
             "ready_to_merge[0].summary"),
            ("ready story", {"ready_to_merge": [{"story": ["x"]}]},
             "ready_to_merge[0].story"),
            ("ready pr_url", {"ready_to_merge": [{"pr_url": {"a": 1}}]},
             "ready_to_merge[0].pr_url"),
            ("ready second item", {"ready_to_merge": [{}, {"repo": 5}]},
             "ready_to_merge[1].repo"),
            ("question topic", {"open_questions": [{"topic": 1}]},
             "open_questions[0].topic"),
            ("question class", {"open_questions": [{"class": []}]},
             "open_questions[0].class"),
            ("question id", {"open_questions": [{"id": ["Q"]}]},
             "open_questions[0].id"),
            ("question context_url", {"open_questions": [{"context_url": 3}]},
             "open_questions[0].context_url"),
            ("runner text", {"waiting_on_runners": [{"text": 4}]},
             "waiting_on_runners[0].text"),
            ("options", {"open_questions": [{"options": 7}]},
             "open_questions[0].options"),
            ("pr_number", {"ready_to_merge": [{"pr_number": True}]},
             "ready_to_merge[0].pr_number"),
        )
        for label, status, field in cases:
            with self.subTest(case=label):
                path = self._input(
                    "wrong-types.json", json.dumps(status).encode("ascii")
                )
                code, _, err = self._run(
                    ["--status", path, "--out", self.out]
                )
                self.assertEqual(code, 2)
                self._assert_plain_error(err, "wrong-types.json", field)
                self.assertFalse(os.path.exists(self.out))
        with self.subTest(case="id as an integer is accepted"):
            path = self._input(
                "good-ids.json", b'{"open_questions": [{"id": 4}]}'
            )
            code, _, _ = self._run(["--status", path, "--out", self.out])
            self.assertEqual(code, 0)

    def test_empty_status_file_renders_a_status_panel(self):
        path = self._input("blank-board.json", b"{}")
        code, out, err = self._run(
            ["--status", path, "--out", self.out, "--json"]
        )
        self.assertEqual((code, err), (0, ""))
        page = self._read_ascii(self.out)
        self.assertIn("<h2>Status</h2>", page)
        self.assertIn("No status items.", page)
        self.assertEqual(
            json.loads(out)["sections"], {"status": {"items": 0}}
        )

    def test_repeated_flags_exit_2_naming_the_flag(self):
        path = self._input("board.json", b"{}")
        other = os.path.join(self.folder, "other.html")
        cases = (
            ("--status", ["--out", self.out, "--status", path]),
            ("--out", ["--out", self.out, "--out", other]),
            ("--title", ["--out", self.out, "--title", "a", "--title", "b"]),
        )
        for flag, extra in cases:
            with self.subTest(case=flag):
                code, _, err = self._run(["--status", path] + extra)
                self.assertEqual(code, 2)
                self._assert_plain_error(err, flag)
                self.assertFalse(os.path.exists(self.out))
                self.assertFalse(os.path.exists(other))

    def test_page_style_wraps_long_card_text_and_loads_nothing_external(self):
        path = self._input("board.json", b"{}")
        code, _, _ = self._run(["--status", path, "--out", self.out])
        self.assertEqual(code, 0)
        page = self._read_ascii(self.out).lower()
        self.assertIn("overflow-wrap: anywhere", page)
        for banned in ("<script", "<link", "@import", "http://", "https://"):
            self.assertNotIn(banned, page)


def _sweep_status():
    """Return a small valid status with every field set once."""
    return {
        "page_title": "Board",
        "as_of": "2026-12-19",
        "working": "Working text",
        "needs_you": "Needs text",
        "ready_to_merge": [
            {
                "pr_number": 1,
                "pr_url": "https://example.test/pull/1",
                "repo": "repo-a",
                "story": "story-a",
                "summary": "summary",
                "verification": "verified",
                "harness": "claude",
            }
        ],
        "open_questions": [
            {
                "id": "Q1",
                "story": "story-q",
                "topic": "topic-q",
                "question": "Question?",
                "options": ["A", "B"],
                "recommendation": "A",
                "status": "open",
                "harness": "agy",
                "class": "preference",
                "why_not_settled": "why",
                "context_text": "context",
                "context_url": "https://example.test/c",
                "context_link_label": "label",
            }
        ],
        "waiting_on_runners": [
            {"text": "runner", "harness": "agy"},
            "runner two",
        ],
    }


def _sweep_eval_report():
    """Return a small valid eval report with both arms and a delta."""
    report = _eval_payload_base()
    arm = dict(report["cases"]["case-a"]["agy"]["with"])
    report["cases"]["case-a"]["agy"]["without"] = arm
    report["cases"]["case-a"]["agy"]["ablation_delta"] = 0.1
    return report


def _sweep_replacements():
    """Return (label, value) pairs; a huge number is written as raw text."""
    return (
        ("null", None),
        ("true", True),
        ("zero", 0),
        ("minus one", -1),
        ("huge number", "__HUGE_NUMBER__"),
        ("string", "text"),
        ("empty list", []),
        ("list", ["x"]),
        ("empty object", {}),
        ("object", {"k": "x"}),
    )


def _sweep_paths(value, prefix=()):
    """Return the path of every value inside value, containers included."""
    paths = []
    if isinstance(value, dict):
        children = value.items()
    elif isinstance(value, list):
        children = enumerate(value)
    else:
        return paths
    for key, child in children:
        paths.append(prefix + (key,))
        paths.extend(_sweep_paths(child, prefix + (key,)))
    return paths


class InputSweepTest(_RenderTestCase):
    """Every field of every input kind, set to every kind of bad value."""

    def test_no_field_value_ends_in_a_traceback_or_a_wrong_status(self):
        documents = (
            ("--status", _sweep_status()),
            ("--eval-report", _sweep_eval_report()),
            ("--telemetry", _telemetry_base()),
        )
        count = 0
        with tempfile.TemporaryDirectory() as folder:
            input_path = os.path.join(folder, "input.json")
            out = os.path.join(folder, "page.html")
            for flag, base in documents:
                for path in _sweep_paths(base):
                    for label, value in _sweep_replacements():
                        payload = json.loads(json.dumps(base))
                        _set_path(payload, path, value)
                        text = json.dumps(payload).replace(
                            '"__HUGE_NUMBER__"', "1e999"
                        )
                        with open(input_path, "w", encoding="ascii") as file:
                            file.write(text)
                        count += 1
                        where = "%s %s = %s" % (flag, path, label)
                        with self.subTest(case=where):
                            code, stdout, stderr = self._run(
                                [flag, input_path, "--out", out]
                            )
                            self.assertIn(code, (0, 2))
                            self.assertTrue(stderr.isascii())
                            self.assertNotIn("Traceback", stderr)
                            self.assertEqual(stdout, "")
                            if code == 0:
                                self._read_ascii(out)
        self.assertGreater(count, 900)


class RemovedTestNamesTest(unittest.TestCase):
    def test_removed_test_names_do_not_return(self):
        retired = (
            "test_out_that_resolves_elsewhere"
            + "_than_it_names_is_refused",
            "test_a_symbolic_link_loop_as_out"
            + "_is_refused",
        )
        found = []
        for value in list(globals().values()):
            if not (
                isinstance(value, type)
                and issubclass(value, unittest.TestCase)
            ):
                continue
            for name in dir(value):
                if name in retired:
                    found.append("%s.%s" % (value.__name__, name))
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main()
