from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
TOOL_DIR = os.path.dirname(TESTS_DIR)
sys.path.insert(0, TOOL_DIR)

SCRIPT_PATH = os.path.join(TOOL_DIR, "friction_telemetry.py")
ENV_LOG_NAME = "STS_TELEMETRY_LOG"
HEX_DIGITS = frozenset("0123456789abcdef")

BASE_OPTIONS: tuple[tuple[str, str], ...] = (
    ("--session-id", "sess-1"),
    ("--skill", "testing"),
    ("--polarity", "hurt"),
    ("--restriction", "mild"),
    ("--kind", "extra_turns"),
    ("--summary", "Extra turn before the test ran."),
)


def claim_argv(
    out: str | None,
    *,
    drop: tuple[str, ...] = (),
    replace: dict[str, str] | None = None,
    extra: list[str] | None = None,
) -> list[str]:
    """Build a claim command line from the valid base options."""
    argv = ["claim"]
    if out is not None:
        argv += ["--out", out]
    for name, value in BASE_OPTIONS:
        if name in drop:
            continue
        if replace is not None and name in replace:
            value = replace[name]
        argv += [name, value]
    argv += extra or []
    return argv


class ClaimTestCase(unittest.TestCase):
    """Base class: temp directory, environment and CLI-driving helpers.

    Modules under test are imported at run time through load_module.
    """

    def setUp(self) -> None:
        self._saved_env = os.environ.pop(ENV_LOG_NAME, None)
        self._tmp_root = tempfile.mkdtemp(prefix="ft test ")

    def tearDown(self) -> None:
        shutil.rmtree(self._tmp_root, ignore_errors=True)
        if self._saved_env is not None:
            os.environ[ENV_LOG_NAME] = self._saved_env

    def load_module(self, name: str):
        try:
            __import__(name)
        except ImportError as exc:
            self.fail(f"module {name} is missing: {exc}")
        return sys.modules[name]

    def claim_module(self):
        return self.load_module("ft_claim")

    def schema(self):
        return self.load_module("ft_schema")

    def cli(self):
        return self.load_module("friction_telemetry")

    def make_dir(self, *parts: str) -> str:
        path = os.path.join(self._tmp_root, *parts)
        os.makedirs(path, exist_ok=True)
        return path

    def out_path(self, name: str = "claims.jsonl") -> str:
        return os.path.join(self._tmp_root, name)

    def write_bytes(self, name: str, data: bytes) -> str:
        path = os.path.join(self._tmp_root, name)
        with open(path, "wb") as handle:
            handle.write(data)
        return path

    def run_main(self, argv: list[str]) -> tuple[int, str, str]:
        """Drive main(argv); return (exit code, stdout, stderr)."""
        self.claim_module()
        cli = self.cli()
        out = io.StringIO()
        err = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(argv)
        return code, out.getvalue(), err.getvalue()

    def assert_rejected(
        self, code: int, out: str, err: str, out_path: str | None
    ) -> None:
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertTrue(err, "stderr must name the problem")
        self.assertTrue(err.isascii(), "stderr must be plain ASCII")
        self.assertTrue(
            err.startswith("usage") or err.startswith("friction-telemetry:"),
            err,
        )
        self.assertNotIn("Traceback", err)
        if out_path is not None:
            self.assertFalse(
                os.path.exists(out_path), "no file may be created"
            )

    def assert_one_valid_claim_line(self, path: str) -> dict:
        schema = self.schema()
        with open(path, "rb") as handle:
            data = handle.read()
        self.assertTrue(data.endswith(b"\n"), "line must end with newline")
        self.assertEqual(data.count(b"\n"), 1, "exactly one line expected")
        rows = schema.read_jsonl(path, schema.validate_claim)
        self.assertEqual(len(rows), 1)
        return rows[0][1]


class ClaimSuccessTests(ClaimTestCase):
    def test_claim_success_appends_exact_fields_line(self) -> None:
        # Arrange
        out = self.out_path()
        argv = claim_argv(
            out,
            extra=["--evidence-id", "evt-1", "--evidence-id", "evt-2"],
        )
        # Act
        code, _stdout, err = self.run_main(argv)
        # Assert
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        obj = self.assert_one_valid_claim_line(out)
        self.assertEqual(obj["schema_version"], "1")
        claim_id = obj["claim_id"]
        self.assertEqual(len(claim_id), 32)
        self.assertTrue(set(claim_id) <= HEX_DIGITS, claim_id)
        self.assertEqual(
            obj,
            {
                "schema_version": "1",
                "claim_id": claim_id,
                "session_id": "sess-1",
                "polarity": "hurt",
                "restriction_level": "mild",
                "friction_kind": "extra_turns",
                "skill": "testing",
                "summary": "Extra turn before the test ran.",
                "evidence_ids": ["evt-1", "evt-2"],
            },
        )

    def test_claim_success_line_is_canonical_json_encoding(self) -> None:
        # Arrange
        out = self.out_path()
        argv = claim_argv(out, extra=["--evidence-id", "evt-1"])
        # Act
        code, _stdout, _err = self.run_main(argv)
        # Assert
        self.assertEqual(code, 0)
        with open(out, "rb") as handle:
            raw = handle.read()
        obj = json.loads(raw.decode("ascii"))
        expected = (
            json.dumps(
                obj,
                ensure_ascii=True,
                separators=(",", ":"),
                sort_keys=True,
            )
            + "\n"
        ).encode("ascii")
        self.assertEqual(raw, expected)

    def test_claim_success_stdout_is_claim_id_and_newline(self) -> None:
        # Arrange
        out = self.out_path()
        argv = claim_argv(out, extra=["--evidence-id", "evt-1"])
        # Act
        code, stdout, err = self.run_main(argv)
        # Assert
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        obj = self.assert_one_valid_claim_line(out)
        self.assertEqual(stdout, obj["claim_id"] + "\n")

    def test_claim_no_evidence_id_gives_empty_evidence_list(self) -> None:
        # Arrange
        out = self.out_path()
        argv = claim_argv(out)
        # Act
        code, _stdout, _err = self.run_main(argv)
        # Assert
        self.assertEqual(code, 0)
        obj = self.assert_one_valid_claim_line(out)
        self.assertEqual(obj["evidence_ids"], [])

    def test_claim_without_suggested_change_omits_key(self) -> None:
        # Arrange
        out = self.out_path()
        argv = claim_argv(out)
        # Act
        code, _stdout, _err = self.run_main(argv)
        # Assert
        self.assertEqual(code, 0)
        obj = self.assert_one_valid_claim_line(out)
        self.assertNotIn("suggested_change", obj)

    def test_claim_with_suggested_change_keeps_text(self) -> None:
        # Arrange
        out = self.out_path()
        argv = claim_argv(
            out,
            extra=["--suggested-change", "Reword the gate message."],
        )
        # Act
        code, _stdout, _err = self.run_main(argv)
        # Assert
        self.assertEqual(code, 0)
        obj = self.assert_one_valid_claim_line(out)
        self.assertEqual(obj["suggested_change"], "Reword the gate message.")

    def test_claim_two_runs_append_two_lines_first_unchanged(self) -> None:
        # Arrange
        out = self.out_path()
        argv = claim_argv(out, extra=["--evidence-id", "evt-1"])
        code_one, _stdout_one, _err_one = self.run_main(argv)
        with open(out, "rb") as handle:
            first_bytes = handle.read()
        # Act
        code_two, _stdout_two, _err_two = self.run_main(argv)
        # Assert
        self.assertEqual(code_one, 0)
        self.assertEqual(code_two, 0)
        with open(out, "rb") as handle:
            data = handle.read()
        self.assertTrue(data.startswith(first_bytes))
        self.assertEqual(data.count(b"\n"), 2)
        schema = self.schema()
        rows = schema.read_jsonl(out, schema.validate_claim)
        self.assertEqual(len(rows), 2)
        self.assertNotEqual(rows[0][1]["claim_id"], rows[1][1]["claim_id"])

    def test_claim_existing_file_without_trailing_newline_gets_newline(
        self,
    ) -> None:
        # Arrange
        old = b'{"truncated":'
        out = self.write_bytes("claims.jsonl", old)
        argv = claim_argv(out, extra=["--evidence-id", "evt-1"])
        # Act
        code, _stdout, _err = self.run_main(argv)
        # Assert
        self.assertEqual(code, 0)
        with open(out, "rb") as handle:
            data = handle.read()
        self.assertTrue(data.startswith(old + b"\n"), data)
        new_line = data[len(old) + 1:]
        self.assertTrue(new_line.endswith(b"\n"))
        self.assertEqual(new_line.count(b"\n"), 1)
        obj = json.loads(new_line.decode("ascii"))
        self.assertEqual(obj["schema_version"], "1")
        self.assertEqual(obj["evidence_ids"], ["evt-1"])

    def test_claim_out_symlink_appends_to_target(self) -> None:
        # Arrange
        target = self.write_bytes("target.jsonl", b"")
        link = self.out_path("link.jsonl")
        os.symlink(target, link)
        argv = claim_argv(link)
        # Act
        code, _stdout, _err = self.run_main(argv)
        # Assert
        self.assertEqual(code, 0)
        self.assertTrue(os.path.islink(link))
        obj = self.assert_one_valid_claim_line(target)
        self.assertEqual(obj["skill"], "testing")

    def test_claim_out_in_spaced_unicode_directory_works(self) -> None:
        # Arrange
        directory = self.make_dir("ft sp\u00e4ce")
        out = os.path.join(directory, "claims.jsonl")
        argv = claim_argv(out)
        # Act
        code, _stdout, _err = self.run_main(argv)
        # Assert
        self.assertEqual(code, 0)
        self.assert_one_valid_claim_line(out)

    def test_claim_script_from_other_directory_with_cdpath(self) -> None:
        # Arrange
        out = self.out_path()
        elsewhere = self.make_dir("elsewhere")
        env = dict(os.environ)
        env["CDPATH"] = self._tmp_root
        env.pop(ENV_LOG_NAME, None)
        argv = [
            sys.executable,
            "-B",
            SCRIPT_PATH,
            *claim_argv(out, extra=["--evidence-id", "evt-1"]),
        ]
        # Act
        result = subprocess.run(
            argv,
            cwd=elsewhere,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        # Assert
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertTrue(result.stdout.isascii())
        obj = self.assert_one_valid_claim_line(out)
        self.assertEqual(result.stdout, obj["claim_id"] + "\n")


class ClaimRejectTests(ClaimTestCase):
    def test_claim_bad_polarity_exits_two_and_writes_nothing(self) -> None:
        # Arrange
        out = self.out_path()
        argv = claim_argv(out, replace={"--polarity": "bogus"})
        # Act
        code, stdout, err = self.run_main(argv)
        # Assert
        self.assert_rejected(code, stdout, err, out)

    def test_claim_bad_restriction_exits_two_and_writes_nothing(self) -> None:
        # Arrange
        out = self.out_path()
        argv = claim_argv(out, replace={"--restriction": "extreme"})
        # Act
        code, stdout, err = self.run_main(argv)
        # Assert
        self.assert_rejected(code, stdout, err, out)

    def test_claim_bad_kind_exits_two_and_writes_nothing(self) -> None:
        # Arrange
        out = self.out_path()
        argv = claim_argv(out, replace={"--kind": "not_a_kind"})
        # Act
        code, stdout, err = self.run_main(argv)
        # Assert
        self.assert_rejected(code, stdout, err, out)

    def test_claim_missing_summary_exits_two_and_writes_nothing(self) -> None:
        # Arrange
        out = self.out_path()
        argv = claim_argv(out, drop=("--summary",))
        # Act
        code, stdout, err = self.run_main(argv)
        # Assert
        self.assert_rejected(code, stdout, err, out)

    def test_claim_missing_out_exits_two_with_usage(self) -> None:
        # Arrange
        argv = claim_argv(None)
        # Act
        code, stdout, err = self.run_main(argv)
        # Assert
        self.assertEqual(code, 2)
        self.assertEqual(stdout, "")
        self.assertTrue(err.isascii(), "stderr must be plain ASCII")
        self.assertTrue(err.startswith("usage"), err)
        self.assertIn("friction-telemetry: error:", err)

    def test_claim_non_ascii_text_option_exits_two_and_writes_nothing(
        self,
    ) -> None:
        cases = (
            ("summary", {"--summary": "R\u00e9sum\u00e9 pass"}, ()),
            ("skill", {"--skill": "t\u00e9sting"}, ()),
            ("suggested-change", {}, ("--suggested-change", "Caf\u00e9")),
            ("session-id", {"--session-id": "s\u00e9ss"}, ()),
            ("evidence-id", {}, ("--evidence-id", "\u00e9vt-1")),
        )
        for label, replace, extra in cases:
            with self.subTest(option=label):
                out = self.out_path(f"{label}.jsonl")
                argv = claim_argv(out, replace=replace, extra=list(extra))
                code, stdout, err = self.run_main(argv)
                self.assert_rejected(code, stdout, err, out)
                self.assertIn(label, err)
                self.assertIn("non-ASCII", err)

    def test_claim_empty_summary_exits_two_and_writes_nothing(self) -> None:
        # Arrange
        out = self.out_path()
        argv = claim_argv(out, replace={"--summary": ""})
        # Act
        code, stdout, err = self.run_main(argv)
        # Assert
        self.assert_rejected(code, stdout, err, out)

    def test_claim_empty_session_id_exits_two_and_writes_nothing(self) -> None:
        # Arrange
        out = self.out_path()
        argv = claim_argv(out, replace={"--session-id": ""})
        # Act
        code, stdout, err = self.run_main(argv)
        # Assert
        self.assert_rejected(code, stdout, err, out)

    def test_claim_whitespace_only_required_text_exits_two(self) -> None:
        # Arrange
        options = ("--summary", "--skill", "--session-id")
        blanks = ("   ", "\t")
        for option in options:
            for blank in blanks:
                with self.subTest(option=option, blank=blank):
                    name = f"{option.lstrip('-')}-{ord(blank[0])}.jsonl"
                    out = self.out_path(name)
                    argv = claim_argv(out, replace={option: blank})
                    # Act
                    code, stdout, err = self.run_main(argv)
                    # Assert
                    self.assert_rejected(code, stdout, err, out)
                    self.assertIn(option, err)
                    self.assertEqual(err.count("\n"), 1)

    def test_claim_out_parent_is_regular_file_exits_two(self) -> None:
        # Arrange
        blocker = self.write_bytes("blocker", b"x")
        out = os.path.join(blocker, "claims.jsonl")
        argv = claim_argv(out)
        # Act
        code, stdout, err = self.run_main(argv)
        # Assert
        self.assert_rejected(code, stdout, err, None)
        self.assertEqual(
            err, f"friction-telemetry: error: {out}: cannot write file\n"
        )
        with open(blocker, "rb") as handle:
            self.assertEqual(handle.read(), b"x")

    def test_claim_out_is_directory_exits_two(self) -> None:
        # Arrange
        directory = self.make_dir("claims-dir")
        argv = claim_argv(directory)
        # Act
        code, stdout, err = self.run_main(argv)
        # Assert
        self.assert_rejected(code, stdout, err, None)
        self.assertEqual(
            err,
            f"friction-telemetry: error: {directory}: cannot write file\n",
        )
        self.assertEqual(os.listdir(directory), [])

    def test_claim_out_parent_missing_exits_two(self) -> None:
        # Arrange
        out = os.path.join(self._tmp_root, "missing", "claims.jsonl")
        argv = claim_argv(out)
        # Act
        code, stdout, err = self.run_main(argv)
        # Assert
        self.assert_rejected(code, stdout, err, None)
        self.assertEqual(
            err, f"friction-telemetry: error: {out}: cannot write file\n"
        )
        self.assertFalse(
            os.path.exists(os.path.join(self._tmp_root, "missing"))
        )


if __name__ == "__main__":
    unittest.main()
