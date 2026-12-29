"""Unit tests for tools/eval_runner/trace_extractor.py."""

from __future__ import annotations

import contextlib
import io
import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.eval_runner.contracts import CanonicalTrace, ToolInvocation
from tools.eval_runner.redact import REDACTED
from tools.eval_runner.trace_extractor import (
    extract_trace_markdown,
    main,
    render_canonical_trace_to_markdown,
    render_opencode_jsonl_to_markdown,
)


def _find_required(case: unittest.TestCase, text: str, needle: str) -> int:
    """Return index of needle in text, failing via AssertionError if absent."""
    case.assertIn(needle, text)
    return text.find(needle)


class TestRenderOpencodeJsonlToMarkdown(unittest.TestCase):
    """Tests for render_opencode_jsonl_to_markdown."""

    def test_RenderOpencodeJsonlToMarkdown_ValidEventStream_RendersChronologicalAsciiMarkdownAndCounts(
        self,
    ) -> None:
        # Arrange
        source_name = "demo-session.jsonl"
        user_marker = "Inspect greet.sh"
        read_path = "greet.sh"
        read_output = "echo hello from greet"
        bash_cmd = "false"
        bash_error = "bash state failure"
        tool_result_marker = "tool result payload marker"
        assistant_marker = "Summary complete"
        stream_error_marker = "stream error detail"
        events = [
            {
                "type": "user",
                "message": {"role": "user", "content": f"{user_marker} \u2014 step one"},
            },
            {
                "type": "tool_use",
                "part": {
                    "tool": "read",
                    "state": {
                        "input": {"filePath": read_path},
                        "output": read_output,
                    },
                },
            },
            {
                "type": "tool_use",
                "part": {
                    "tool": "bash",
                    "state": {
                        "input": {"command": bash_cmd},
                        "error": bash_error,
                    },
                },
            },
            {
                "type": "tool_result",
                "content": tool_result_marker,
            },
            {
                "type": "text",
                "part": {"text": f"{assistant_marker} \u2014 done"},
            },
            {
                "type": "error",
                "error": {"message": stream_error_marker},
            },
        ]
        raw_jsonl = "\n".join(
            json.dumps(event, ensure_ascii=False) for event in events
        )
        expected_parsed_events = 6
        expected_skipped_lines = 0
        expected_tool_calls = 2
        expected_errors = 2
        expected_read_tool = "Read"
        expected_bash_tool = "Bash"
        events_count_re = re.compile(r"events\D{1,12}\b6\b", re.IGNORECASE)
        tools_count_re = re.compile(
            r"tool(?:s|_calls|\s+calls)\D{1,12}\b2\b", re.IGNORECASE
        )
        errors_count_re = re.compile(r"errors?\D{1,12}\b2\b", re.IGNORECASE)

        # Act
        result = render_opencode_jsonl_to_markdown(
            raw_jsonl,
            source_name=source_name,
            env={},
        )

        # Assert
        self.assertTrue(result.markdown)
        self.assertTrue(result.markdown.isascii())
        self.assertEqual(result.parsed_events, expected_parsed_events)
        self.assertEqual(result.skipped_truncated_lines, expected_skipped_lines)
        self.assertEqual(result.tool_calls, expected_tool_calls)
        self.assertEqual(result.errors, expected_errors)
        self.assertIn(source_name, result.markdown)
        self.assertIn(expected_read_tool, result.markdown)
        self.assertIn(expected_bash_tool, result.markdown)
        self.assertIn(bash_cmd, result.markdown)
        self.assertIn(read_output, result.markdown)
        self.assertIn(bash_error, result.markdown)
        self.assertRegex(result.markdown, events_count_re)
        self.assertRegex(result.markdown, tools_count_re)
        self.assertRegex(result.markdown, errors_count_re)
        pos_user = _find_required(self, result.markdown, user_marker)
        pos_read = _find_required(self, result.markdown, read_path)
        pos_bash = _find_required(self, result.markdown, bash_error)
        pos_result = _find_required(self, result.markdown, tool_result_marker)
        pos_text = _find_required(self, result.markdown, assistant_marker)
        pos_error = _find_required(self, result.markdown, stream_error_marker)
        self.assertLess(pos_user, pos_read)
        self.assertLess(pos_read, pos_bash)
        self.assertLess(pos_bash, pos_result)
        self.assertLess(pos_result, pos_text)
        self.assertLess(pos_text, pos_error)

    def test_RenderOpencodeJsonlToMarkdown_SecretsAndNonAsciiEnvSecrets_RedactedBeforeAsciiConversion(
        self,
    ) -> None:
        # Arrange
        anthropic_token = "sk-ant-" + "Inv3nt3d" * 3
        github_token = "ghp_" + "Ab1Cd2Ef3" * 4
        ascii_key_secret = "key-value-ascii-12345"
        ascii_token_secret = "tok-value-ascii-67890"
        non_ascii_secret_prefix = "prefix-leak-"
        non_ascii_secret_suffix = "-secret-99"
        non_ascii_secret = f"{non_ascii_secret_prefix}\u00e9clair{non_ascii_secret_suffix}"
        non_ascii_pw_prefix = "pw-leak-"
        non_ascii_pw_suffix = "-hidden-pass"
        non_ascii_password = f"{non_ascii_pw_prefix}\u2603{non_ascii_pw_suffix}"
        public_value = "harmless-visible-value"
        env = {
            "SERVICE_API_KEY": ascii_key_secret,
            "AUTH_TOKEN": ascii_token_secret,
            "CUSTOM_SECRET": non_ascii_secret,
            "DB_PASSWORD": non_ascii_password,
            "PUBLIC_LABEL": public_value,
        }
        raw_jsonl = "\n".join(
            [
                json.dumps(
                    {
                        "type": "user",
                        "message": {
                            "content": f"Check {anthropic_token} and {public_value}"
                        },
                    },
                    ensure_ascii=False,
                ),
                json.dumps(
                    {
                        "type": "tool_use",
                        "part": {
                            "tool": "bash",
                            "state": {
                                "input": {"command": f"echo {github_token}"},
                                "output": f"{ascii_key_secret} {non_ascii_secret}",
                                "error": ascii_token_secret,
                            },
                        },
                    },
                    ensure_ascii=False,
                ),
                json.dumps(
                    {
                        "type": "text",
                        "part": {"text": f"Password was {non_ascii_password}"},
                    },
                    ensure_ascii=False,
                ),
            ]
        )
        forbidden_fragments = (
            anthropic_token,
            github_token,
            ascii_key_secret,
            ascii_token_secret,
            non_ascii_secret,
            non_ascii_secret_prefix,
            non_ascii_secret_suffix,
            non_ascii_password,
            non_ascii_pw_prefix,
            non_ascii_pw_suffix,
        )

        # Act
        result = render_opencode_jsonl_to_markdown(raw_jsonl, env=env)

        # Assert
        self.assertTrue(result.markdown)
        self.assertTrue(result.markdown.isascii())
        self.assertIn(REDACTED, result.markdown)
        self.assertIn(public_value, result.markdown)
        for fragment in forbidden_fragments:
            self.assertNotIn(fragment, result.markdown)

    def test_RenderOpencodeJsonlToMarkdown_HostHomeEnvSymlinkAndOsUserPaths_RedactedWithoutRawLeak(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_root = Path(tmp_dir)
            real_home = tmp_root / "real-home"
            real_home.mkdir()
            symlink_home = tmp_root / "link-home"
            symlink_home.symlink_to(real_home)
            explicit_home = "/opt/custom/sandbox-home"
            env_home = "/srv/env-home"
            linux_user_home = "/home/bob"
            macos_user_home = "/Users/carol"
            raw_jsonl = "\n".join(
                [
                    json.dumps(
                        {
                            "type": "tool_use",
                            "part": {
                                "tool": "read",
                                "state": {
                                    "input": {
                                        "filePath": f"{explicit_home}/repo/alpha.py"
                                    },
                                    "output": f"env path: {env_home}/repo/beta.py",
                                },
                            },
                        }
                    ),
                    json.dumps(
                        {
                            "type": "text",
                            "part": {
                                "text": (
                                    f"real={real_home}/work/gamma.py "
                                    f"link={symlink_home}/work/delta.py "
                                    f"linux={linux_user_home}/src/one.py "
                                    f"macos={macos_user_home}/src/two.py"
                                )
                            },
                        }
                    ),
                ]
            )
            forbidden_homes = (
                explicit_home,
                env_home,
                str(real_home),
                str(symlink_home),
                linux_user_home,
                macos_user_home,
            )
            expected_suffixes = (
                "repo/alpha.py",
                "repo/beta.py",
                "work/gamma.py",
                "work/delta.py",
                "src/one.py",
                "src/two.py",
            )

            # Act
            result = render_opencode_jsonl_to_markdown(
                raw_jsonl,
                host_home=symlink_home,
                env={"HOME": env_home},
            )
            explicit_result = render_opencode_jsonl_to_markdown(
                raw_jsonl,
                host_home=explicit_home,
                env={"HOME": env_home},
            )

        # Assert
        self.assertTrue(result.markdown)
        self.assertTrue(result.markdown.isascii())
        self.assertIn(REDACTED, result.markdown)
        self.assertIn(REDACTED, explicit_result.markdown)
        for suffix in expected_suffixes:
            self.assertIn(suffix, result.markdown)
        self.assertNotIn(str(real_home), result.markdown)
        self.assertNotIn(str(symlink_home), result.markdown)
        self.assertNotIn(env_home, result.markdown)
        self.assertNotIn(linux_user_home, result.markdown)
        self.assertNotIn(macos_user_home, result.markdown)
        for home_path in forbidden_homes:
            if home_path not in (str(real_home), str(symlink_home)):
                self.assertNotIn(home_path, explicit_result.markdown)

    def test_RenderOpencodeJsonlToMarkdown_RootOrEmptyHostHome_DoesNotCorruptOutput(
        self,
    ) -> None:
        # Arrange
        preserved_path = "/etc/config/app.json"
        preserved_ratio = "a/b/c"
        raw_jsonl = "\n".join(
            [
                json.dumps(
                    {
                        "type": "tool_use",
                        "part": {
                            "tool": "read",
                            "state": {"input": {"filePath": preserved_path}},
                        },
                    }
                ),
                json.dumps(
                    {
                        "type": "text",
                        "part": {"text": f"Ratio {preserved_ratio}"},
                    }
                ),
            ]
        )

        # Act
        root_result = render_opencode_jsonl_to_markdown(
            raw_jsonl,
            host_home="/",
            env={"HOME": ""},
        )
        empty_result = render_opencode_jsonl_to_markdown(
            raw_jsonl,
            host_home="",
            env={"HOME": "/"},
        )

        # Assert
        for res in (root_result, empty_result):
            self.assertTrue(res.markdown)
            self.assertTrue(res.markdown.isascii())
            self.assertIn(preserved_path, res.markdown)
            self.assertIn(preserved_ratio, res.markdown)
            self.assertNotIn(REDACTED, res.markdown)

    def test_RenderOpencodeJsonlToMarkdown_ShorterHomePrefix_DoesNotPartiallyCorruptLongerUser(
        self,
    ) -> None:
        # Arrange
        shorter_custom_home = "/opt/al"
        longer_custom_path = "/opt/alice/repo/main.py"
        shorter_custom_suffix = "notes.txt"
        shorter_custom_file = f"{shorter_custom_home}/{shorter_custom_suffix}"
        shorter_unix_home = "/home/al"
        longer_unix_suffix = "repo/app.py"
        longer_unix_path = f"/home/alice/{longer_unix_suffix}"
        corrupted_fragment = f"{REDACTED}ice"
        raw_jsonl = "\n".join(
            [
                json.dumps(
                    {
                        "type": "text",
                        "part": {
                            "text": (
                                f"{longer_custom_path} and {shorter_custom_file} "
                                f"and {longer_unix_path}"
                            )
                        },
                    }
                )
            ]
        )

        # Act
        custom_result = render_opencode_jsonl_to_markdown(
            raw_jsonl,
            host_home=shorter_custom_home,
            env={},
        )
        unix_result = render_opencode_jsonl_to_markdown(
            raw_jsonl,
            host_home=shorter_unix_home,
            env={},
        )

        # Assert
        self.assertTrue(custom_result.markdown)
        self.assertIn(longer_custom_path, custom_result.markdown)
        self.assertIn(shorter_custom_suffix, custom_result.markdown)
        self.assertNotIn(shorter_custom_file, custom_result.markdown)
        self.assertNotIn(corrupted_fragment, custom_result.markdown)
        self.assertTrue(unix_result.markdown)
        self.assertIn(longer_unix_suffix, unix_result.markdown)
        self.assertNotIn(corrupted_fragment, unix_result.markdown)
        self.assertNotIn(longer_unix_path, unix_result.markdown)

    def test_RenderOpencodeJsonlToMarkdown_TruncatedAndNonDictLines_SkipsSafelyAndCountsOnlyNonEmptySkippedLines(
        self,
    ) -> None:
        # Arrange
        valid_user_text = "First valid prompt"
        valid_assistant_text = "Second valid response"
        truncated_secret = "sk-ant-" + "Truncated99" * 3
        raw_jsonl = "\n".join(
            [
                "",
                "   \t  ",
                json.dumps({"type": "user", "message": {"content": valid_user_text}}),
                "[1, 2, 3]",
                '"just-a-string-json-line"',
                "42",
                json.dumps({"type": "text", "part": {"text": valid_assistant_text}}),
                '{"type": "tool_use", "part": {"tool": "bash", "state": {"input": {"command": "echo '
                + truncated_secret,
            ]
        )
        expected_parsed_events = 2
        expected_skipped_lines = 4
        skipped_count_re = re.compile(r"skipped[^\n]*\b4\b", re.IGNORECASE)
        forbidden_leaks = (
            truncated_secret,
            "sk-ant-",
            "[1, 2, 3]",
            "just-a-string-json-line",
        )

        # Act
        result = render_opencode_jsonl_to_markdown(raw_jsonl, env={})

        # Assert
        self.assertTrue(result.markdown)
        self.assertTrue(result.markdown.isascii())
        self.assertEqual(result.parsed_events, expected_parsed_events)
        self.assertEqual(result.skipped_truncated_lines, expected_skipped_lines)
        self.assertIn(valid_user_text, result.markdown)
        self.assertIn(valid_assistant_text, result.markdown)
        self.assertRegex(result.markdown, skipped_count_re)
        for leak in forbidden_leaks:
            self.assertNotIn(leak, result.markdown)

    def test_RenderOpencodeJsonlToMarkdown_HttpErrorEvent_WithholdsBodiesWhileKeepingCountsAndSanitizedError(
        self,
    ) -> None:
        # Arrange
        user_body = "Sensitive user prompt"
        tool_input_cmd = "cat /etc/passwd"
        tool_output = "root:x:0:0:root"
        tool_error = "non-zero exit secret detail"
        tool_result_body = "Sensitive tool result"
        assistant_body = "Sensitive assistant reply"
        raw_error_body = '{"upstream_secret": "do-not-keep"}'
        raw_jsonl = "\n".join(
            [
                json.dumps({"type": "user", "message": {"content": user_body}}),
                json.dumps(
                    {
                        "type": "tool_use",
                        "part": {
                            "tool": "bash",
                            "state": {
                                "input": {"command": tool_input_cmd},
                                "output": tool_output,
                                "error": tool_error,
                            },
                        },
                    }
                ),
                json.dumps({"type": "tool_result", "content": tool_result_body}),
                json.dumps({"type": "text", "part": {"text": assistant_body}}),
                json.dumps(
                    {
                        "type": "error",
                        "error": {
                            "type": "api_error",
                            "statusCode": 502,
                            "message": f"Bad gateway {raw_error_body}",
                        },
                    }
                ),
            ]
        )

        # Act
        result = render_opencode_jsonl_to_markdown(raw_jsonl, env={})

        # Assert
        self.assertTrue(result.markdown.isascii())
        self.assertEqual(result.parsed_events, 5)
        self.assertEqual(result.tool_calls, 1)
        self.assertEqual(result.errors, 2)
        self.assertIn("Tool Use (Bash)", result.markdown)
        self.assertIn("Input: {}", result.markdown)
        self.assertIn(REDACTED, result.markdown)
        self.assertIn("502", result.markdown)
        self.assertIn("Bad gateway", result.markdown)
        for leaked in (
            user_body,
            tool_input_cmd,
            tool_output,
            tool_error,
            tool_result_body,
            assistant_body,
            raw_error_body,
            "do-not-keep",
        ):
            self.assertNotIn(leaked, result.markdown)

    def test_RenderOpencodeJsonlToMarkdown_NonHttpErrorStatusBelow400_KeepsBodies(
        self,
    ) -> None:
        # Arrange
        assistant_body = "Normal assistant reply"
        raw_jsonl = "\n".join(
            [
                json.dumps({"type": "text", "part": {"text": assistant_body}}),
                json.dumps(
                    {
                        "type": "error",
                        "error": {
                            "type": "notice",
                            "statusCode": 399,
                            "message": "Non-Hypertext Transfer Protocol (HTTP)-error notice",
                        },
                    }
                ),
            ]
        )

        # Act
        result = render_opencode_jsonl_to_markdown(raw_jsonl, env={})

        # Assert
        self.assertIn(assistant_body, result.markdown)
        self.assertNotIn(REDACTED, result.markdown)

    def test_RenderOpencodeJsonlToMarkdown_FalsyToolStateErrorAndOutput_NotCountedAsErrorOrRendered(
        self,
    ) -> None:
        # Arrange
        falsy_values = (False, {}, [], 0, "", None)
        events = [
            {
                "type": "tool_use",
                "part": {
                    "tool": "read",
                    "state": {
                        "input": {"filePath": f"f{idx}.txt"},
                        "output": val,
                        "error": val,
                    },
                },
            }
            for idx, val in enumerate(falsy_values)
        ]
        raw_jsonl = "\n".join(json.dumps(event) for event in events)

        # Act
        result = render_opencode_jsonl_to_markdown(raw_jsonl, env={})

        # Assert
        self.assertEqual(result.parsed_events, len(falsy_values))
        self.assertEqual(result.tool_calls, len(falsy_values))
        self.assertEqual(result.errors, 0)
        self.assertNotIn("Output:", result.markdown)
        self.assertNotIn("Error:", result.markdown)

    def test_RenderOpencodeJsonlToMarkdown_WhitespaceOnlyToolStateError_NotCountedAsErrorOrRendered(
        self,
    ) -> None:
        # Arrange
        whitespace_error = "  \t\n  "
        normal_jsonl = json.dumps(
            {
                "type": "tool_use",
                "part": {
                    "tool": "read",
                    "state": {
                        "input": {"filePath": "f.txt"},
                        "output": "ok",
                        "error": whitespace_error,
                    },
                },
            }
        )
        http_error_jsonl = "\n".join(
            [
                normal_jsonl,
                json.dumps(
                    {
                        "type": "error",
                        "error": {
                            "type": "api_error",
                            "statusCode": 502,
                            "message": "Bad gateway",
                        },
                    }
                ),
            ]
        )

        # Act
        normal_result = render_opencode_jsonl_to_markdown(normal_jsonl, env={})
        http_result = render_opencode_jsonl_to_markdown(http_error_jsonl, env={})

        # Assert
        self.assertEqual(normal_result.errors, 0)
        self.assertNotIn("Error:", normal_result.markdown)
        self.assertEqual(http_result.errors, 1)
        self.assertNotIn("Error:", http_result.markdown)

    def test_RenderOpencodeJsonlToMarkdown_UnicodeLineSeparatorInsideJson_ParsesAsSingleEvent(
        self,
    ) -> None:
        # Arrange
        raw_jsonl = json.dumps(
            {
                "type": "text",
                "part": {"text": "alpha\u2028beta\u2029gamma"},
            },
            ensure_ascii=False,
        )

        # Act
        result = render_opencode_jsonl_to_markdown(raw_jsonl, env={})

        # Assert
        self.assertTrue(result.markdown.isascii())
        self.assertEqual(result.parsed_events, 1)
        self.assertEqual(result.skipped_truncated_lines, 0)
        self.assertIn("alpha", result.markdown)
        self.assertIn("gamma", result.markdown)

    def test_RenderOpencodeJsonlToMarkdown_ListUserContent_ExtractsTextAndContentItems(
        self,
    ) -> None:
        # Arrange
        raw_jsonl = json.dumps(
            {
                "type": "user",
                "message": {
                    "content": [
                        {"type": "text", "text": "first-user-chunk"},
                        "second-user-chunk",
                        {"content": "third-user-chunk"},
                    ]
                },
            }
        )

        # Act
        result = render_opencode_jsonl_to_markdown(raw_jsonl, env={})

        # Assert
        self.assertEqual(result.parsed_events, 1)
        self.assertIn("first-user-chunk", result.markdown)
        self.assertIn("second-user-chunk", result.markdown)
        self.assertIn("third-user-chunk", result.markdown)

    def test_RenderOpencodeJsonlToMarkdown_PartAndStateToolResult_ExtractsResultPayload(
        self,
    ) -> None:
        # Arrange
        raw_jsonl = "\n".join(
            [
                json.dumps({"type": "tool_result", "part": {"content": "part-content-val"}}),
                json.dumps(
                    {
                        "type": "tool_result",
                        "part": {"state": {"output": "state-output-val"}},
                    }
                ),
            ]
        )

        # Act
        result = render_opencode_jsonl_to_markdown(raw_jsonl, env={})

        # Assert
        self.assertEqual(result.parsed_events, 2)
        self.assertIn("part-content-val", result.markdown)
        self.assertIn("state-output-val", result.markdown)

    def test_RenderOpencodeJsonlToMarkdown_UnknownEventType_RendersEventTypeAndPayload(
        self,
    ) -> None:
        # Arrange
        raw_jsonl = json.dumps({"type": "step_finish", "reason": "stop"})

        # Act
        result = render_opencode_jsonl_to_markdown(raw_jsonl, env={})

        # Assert
        self.assertEqual(result.parsed_events, 1)
        self.assertIn("### Event 1: step_finish", result.markdown)
        self.assertIn('"reason": "stop"', result.markdown)

    def test_RenderOpencodeJsonlToMarkdown_ToolUseWithoutToolName_RendersUnknownWithoutCountingToolCall(
        self,
    ) -> None:
        # Arrange
        raw_jsonl = json.dumps(
            {
                "type": "tool_use",
                "part": {"tool": "", "state": {"input": {"command": "echo hi"}}},
            }
        )

        # Act
        result = render_opencode_jsonl_to_markdown(raw_jsonl, env={})

        # Assert
        self.assertEqual(result.parsed_events, 1)
        self.assertEqual(result.tool_calls, 0)
        self.assertIn("Tool Use (unknown)", result.markdown)
        self.assertIn("Input: {}", result.markdown)

    def test_RenderOpencodeJsonlToMarkdown_DotHostHome_DoesNotCorruptOutput(
        self,
    ) -> None:
        # Arrange
        raw_jsonl = json.dumps(
            {"type": "text", "part": {"text": "Check ./src/app.py and version 1.2."}}
        )

        # Act
        result = render_opencode_jsonl_to_markdown(raw_jsonl, host_home=".", env={})

        # Assert
        self.assertIn("./src/app.py", result.markdown)
        self.assertIn("version 1.2.", result.markdown)
        self.assertNotIn(REDACTED, result.markdown)

    def test_RenderOpencodeJsonlToMarkdown_WindowsDriveRootHostHome_DoesNotCorruptOutput(
        self,
    ) -> None:
        # Arrange
        raw_jsonl = json.dumps(
            {"type": "text", "part": {"text": "Label C: and config D:\\data"}}
        )

        # Act
        result = render_opencode_jsonl_to_markdown(raw_jsonl, host_home="C:\\", env={})

        # Assert
        self.assertIn("Label C:", result.markdown)
        self.assertNotIn(REDACTED, result.markdown)

    def test_RenderOpencodeJsonlToMarkdown_TopLevelDataStatusCodeAndUnknownEvent_WithholdsAllBodies(
        self,
    ) -> None:
        # Arrange
        unknown_secret = "unknown-event-secret-body"
        raw_jsonl = "\n".join(
            [
                json.dumps({"type": "step_finish", "secret_note": unknown_secret}),
                json.dumps(
                    {
                        "type": "error",
                        "data": {"statusCode": 503, "message": "Service down"},
                    }
                ),
            ]
        )

        # Act
        result = render_opencode_jsonl_to_markdown(raw_jsonl, env={})

        # Assert
        self.assertEqual(result.parsed_events, 2)
        self.assertEqual(result.errors, 1)
        self.assertIn("### Event 1: step_finish", result.markdown)
        self.assertIn("503", result.markdown)
        self.assertIn(REDACTED, result.markdown)
        self.assertNotIn(unknown_secret, result.markdown)

    def test_RenderOpencodeJsonlToMarkdown_JsonEscapedUnixHomePath_RedactsEscapedForm(
        self,
    ) -> None:
        # Arrange
        unix_home = "/opt/srv/alice"
        raw_jsonl = json.dumps(
            {
                "type": "text",
                "part": {"text": r"escaped \/opt\/srv\/alice\/repo\/a.py"},
            }
        )

        # Act
        result = render_opencode_jsonl_to_markdown(
            raw_jsonl, host_home=unix_home, env={}
        )

        # Assert
        self.assertNotIn(r"\/opt\/srv\/alice", result.markdown)
        self.assertIn("a.py", result.markdown)
        self.assertIn(REDACTED, result.markdown)

    def test_RenderOpencodeJsonlToMarkdown_JsonEscapedWindowsHomePath_RedactsEscapedForm(
        self,
    ) -> None:
        # Arrange
        win_home = "C:\\Users\\alice"
        raw_jsonl = json.dumps(
            {
                "type": "text",
                "part": {"text": r"escaped C:\\Users\\alice\\repo\\b.py"},
            }
        )

        # Act
        result = render_opencode_jsonl_to_markdown(
            raw_jsonl, host_home=win_home, env={}
        )

        # Assert
        self.assertNotIn(r"C:\\Users\\alice", result.markdown)
        self.assertIn("b.py", result.markdown)
        self.assertIn(REDACTED, result.markdown)


class TestRenderCanonicalTraceToMarkdown(unittest.TestCase):
    """Tests for render_canonical_trace_to_markdown."""

    def test_RenderCanonicalTraceToMarkdown_ValidTraceWithSecretsAndHomePath_RendersRedactedAsciiMarkdown(
        self,
    ) -> None:
        # Arrange
        api_token = "sk-ant-" + "CanonKey88" * 3
        env_secret = "canonical-env-secret-value"
        host_home = "/home/alice"
        trace = CanonicalTrace(
            case_id="case-canon-1",
            harness="opencode",
            arm="with",
            exit_status=0,
            tool_invocations=(
                ToolInvocation(
                    tool="Bash",
                    input={"command": f"cat {host_home}/key.txt && echo {api_token}"},
                ),
            ),
            assistant_final_message=f"Done \u2014 wrote {host_home}/out.txt ({env_secret})",
            full_trace_text=f"Trace body \u2014 {env_secret}",
        )
        expected_tool_calls = 1
        expected_case_id = "case-canon-1"
        expected_tool = "Bash"

        # Act
        result = render_canonical_trace_to_markdown(
            trace,
            host_home=host_home,
            env={"APP_SECRET": env_secret},
        )

        # Assert
        self.assertTrue(result.markdown)
        self.assertTrue(result.markdown.isascii())
        self.assertEqual(result.tool_calls, expected_tool_calls)
        self.assertIn(expected_case_id, result.markdown)
        self.assertIn(expected_tool, result.markdown)
        self.assertIn(REDACTED, result.markdown)
        self.assertNotIn(api_token, result.markdown)
        self.assertNotIn(env_secret, result.markdown)
        self.assertNotIn(host_home, result.markdown)

    def test_RenderCanonicalTraceToMarkdown_WithHttpError_WithholdsBodiesAndSanitizesHttpError(
        self,
    ) -> None:
        # Arrange
        tool_secret = "secret-command-arg"
        final_secret = "secret-final-message"
        trace_secret = "secret-full-trace"
        raw_body = '{"secret":"upstream"}'
        extra_body = "raw-html-body"
        trace = CanonicalTrace(
            case_id="case-http-err",
            harness="opencode",
            arm="with",
            exit_status=1,
            tool_invocations=(
                ToolInvocation(tool="Bash", input={"command": tool_secret}),
            ),
            assistant_final_message=final_secret,
            full_trace_text=trace_secret,
            http_error={
                "status_code": 502,
                "error_type": "api_error",
                "message": f"Bad gateway {raw_body}",
                "body": extra_body,
            },
        )

        # Act
        result = render_canonical_trace_to_markdown(trace, env={})

        # Assert
        self.assertTrue(result.markdown.isascii())
        self.assertEqual(result.errors, 1)
        self.assertEqual(result.tool_calls, 1)
        self.assertIn("1. Bash: {}", result.markdown)
        self.assertIn("502", result.markdown)
        self.assertIn("Bad gateway", result.markdown)
        self.assertIn(REDACTED, result.markdown)
        for leaked in (tool_secret, final_secret, trace_secret, raw_body, extra_body):
            self.assertNotIn(leaked, result.markdown)

    def test_RenderCanonicalTraceToMarkdown_WithHttpErrorExtraKeys_KeepsOnlyStatusTypeAndMessage(
        self,
    ) -> None:
        # Arrange
        trace = CanonicalTrace(
            case_id="case-http-extra-keys",
            harness="opencode",
            arm="with",
            exit_status=1,
            tool_invocations=(),
            assistant_final_message="",
            full_trace_text="",
            http_error={
                "status_code": 502,
                "error_type": "api_error",
                "message": "Bad gateway",
                "body": "raw-body-text",
                "content": "raw-content-text",
                "headers": {"authorization": "Bearer tok"},
                "secret_key": "secret-val-123",
                "details": "extra-details-text",
                "name": "extra-name-text",
            },
        )

        # Act
        result = render_canonical_trace_to_markdown(trace, env={})

        # Assert
        http_lines = [
            line for line in result.markdown.splitlines() if line.startswith("- HTTP error: ")
        ]
        self.assertEqual(len(http_lines), 1)
        payload = json.loads(http_lines[0].removeprefix("- HTTP error: "))
        self.assertEqual(
            payload,
            {
                "status_code": 502,
                "error_type": "api_error",
                "message": "Bad gateway",
            },
        )
        for excluded in (
            "body",
            "content",
            "headers",
            "secret_key",
            "details",
            "extra-name-text",
        ):
            self.assertNotIn(excluded, result.markdown)

    def test_RenderCanonicalTraceToMarkdown_WithHttpErrorAndBlankBodies_KeepsBlanksBlank(
        self,
    ) -> None:
        # Arrange
        trace = CanonicalTrace(
            case_id="case-http-blank",
            harness="opencode",
            arm="without",
            exit_status=1,
            tool_invocations=(),
            assistant_final_message="",
            full_trace_text="   ",
            http_error={
                "status_code": 503,
                "error_type": "ServiceError",
                "message": "Unavailable",
            },
        )

        # Act
        result = render_canonical_trace_to_markdown(trace, env={})

        # Assert
        self.assertEqual(result.errors, 1)
        self.assertEqual(result.tool_calls, 0)
        self.assertNotIn(REDACTED, result.markdown)
        self.assertIn("503", result.markdown)

    def test_RenderCanonicalTraceToMarkdown_TimedOutRateLimitedAndEmptyInvocations_RendersFlagsAndNone(
        self,
    ) -> None:
        # Arrange
        trace = CanonicalTrace(
            case_id="case-flags",
            harness="claude",
            arm="with",
            exit_status=1,
            tool_invocations=(),
            assistant_final_message="",
            full_trace_text="",
            rate_limited=True,
            timed_out=True,
        )

        # Act
        result = render_canonical_trace_to_markdown(trace, env={})

        # Assert
        self.assertEqual(result.errors, 1)
        self.assertEqual(result.tool_calls, 0)
        self.assertEqual(result.parsed_events, 0)
        self.assertIn("- Timed out: true", result.markdown)
        self.assertIn("- Rate limited: true", result.markdown)
        self.assertIn("## Tool Invocations\n\nNone", result.markdown)


class TestExtractTraceMarkdownAndCli(unittest.TestCase):
    """Tests for extract_trace_markdown and command-line interface (CLI) main(argv)."""

    def test_ExtractTraceMarkdown_WithoutOutputPath_ReturnsRedactedMarkdownResult(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            jsonl_path = Path(tmp_dir) / "session.jsonl"
            assistant_text = "Extracted from file"
            jsonl_path.write_text(
                json.dumps({"type": "text", "part": {"text": assistant_text}}) + "\n",
                encoding="utf-8",
            )

            # Act
            result = extract_trace_markdown(jsonl_path, env={})

        # Assert
        self.assertTrue(result.markdown)
        self.assertEqual(result.parsed_events, 1)
        self.assertIn(assistant_text, result.markdown)

    def test_ExtractTraceMarkdown_WithNestedOutputPath_CreatesParentDirsAndWritesMarkdown(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_root = Path(tmp_dir)
            jsonl_path = tmp_root / "session.jsonl"
            output_path = tmp_root / "nested" / "dir" / "trace.md"
            assistant_text = "Extracted to disk"
            jsonl_path.write_text(
                json.dumps({"type": "text", "part": {"text": assistant_text}}) + "\n",
                encoding="utf-8",
            )

            # Act
            result = extract_trace_markdown(
                jsonl_path,
                output_path=output_path,
                env={},
            )

            # Assert
            self.assertTrue(output_path.exists())
            written_text = output_path.read_text(encoding="utf-8")
            self.assertEqual(written_text, result.markdown)
            self.assertIn(assistant_text, written_text)

    def test_Main_WithoutOutputFlag_WritesMarkdownToStdout(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            jsonl_path = Path(tmp_dir) / "session.jsonl"
            assistant_text = "CLI stdout response"
            jsonl_path.write_text(
                json.dumps({"type": "text", "part": {"text": assistant_text}}) + "\n",
                encoding="utf-8",
            )
            stdout_buf = io.StringIO()
            stderr_buf = io.StringIO()

            # Act
            with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(
                stderr_buf
            ):
                exit_code = main([str(jsonl_path)])

        # Assert
        self.assertEqual(exit_code, 0)
        stdout_markdown = stdout_buf.getvalue()
        self.assertTrue(stdout_markdown)
        self.assertTrue(stdout_markdown.isascii())
        self.assertIn(assistant_text, stdout_markdown)
        self.assertEqual(stderr_buf.getvalue(), "")

    def test_Main_WithOutputFlag_WritesMarkdownFileAndPrintsSummary(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_root = Path(tmp_dir)
            jsonl_path = tmp_root / "session.jsonl"
            output_path = tmp_root / "out" / "report.md"
            assistant_text = "CLI file response"
            jsonl_path.write_text(
                "\n".join(
                    [
                        json.dumps({"type": "text", "part": {"text": assistant_text}}),
                        '{"type": "text", "part": {"text": "truncated',
                    ]
                ),
                encoding="utf-8",
            )
            stdout_buf = io.StringIO()
            stderr_buf = io.StringIO()
            skipped_status_re = re.compile(r"skipped[^\n]*\b1\b", re.IGNORECASE)

            # Act
            with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(
                stderr_buf
            ):
                exit_code = main([str(jsonl_path), "--output", str(output_path)])

            # Assert
            self.assertEqual(exit_code, 0)
            self.assertTrue(output_path.exists())
            written_markdown = output_path.read_text(encoding="utf-8")
            self.assertIn(assistant_text, written_markdown)
            cli_status = stdout_buf.getvalue() + stderr_buf.getvalue()
            self.assertRegex(cli_status, skipped_status_re)

    def test_Main_WithHostHomeFlag_RedactsHostHomeFromStdout(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            jsonl_path = Path(tmp_dir) / "session.jsonl"
            custom_home = "/opt/custom/sandbox-home"
            jsonl_path.write_text(
                json.dumps(
                    {
                        "type": "text",
                        "part": {"text": f"Edited {custom_home}/repo/app.py"},
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            stdout_buf = io.StringIO()
            stderr_buf = io.StringIO()

            # Act
            with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(
                stderr_buf
            ):
                exit_code = main([str(jsonl_path), "--host-home", custom_home])

        # Assert
        self.assertEqual(exit_code, 0)
        stdout_markdown = stdout_buf.getvalue()
        self.assertIn(REDACTED, stdout_markdown)
        self.assertIn("repo/app.py", stdout_markdown)
        self.assertNotIn(custom_home, stdout_markdown)

    def test_Main_MissingInputWithSecretAndHostHomeInPath_RedactsStderr(
        self,
    ) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            custom_home = tmp_dir
            api_token = "sk-ant-" + "MissingPath99" * 3
            missing_path = Path(tmp_dir) / f"missing-{api_token}.jsonl"
            stdout_buf = io.StringIO()
            stderr_buf = io.StringIO()

            # Act
            with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(
                stderr_buf
            ):
                exit_code = main([str(missing_path), "--host-home", custom_home])

        # Assert
        self.assertEqual(exit_code, 2)
        stderr_text = stderr_buf.getvalue()
        self.assertIn(REDACTED, stderr_text)
        self.assertNotIn(api_token, stderr_text)
        self.assertNotIn(custom_home, stderr_text)

    def test_Main_MissingInputFile_ReturnsExitCodeTwo(self) -> None:
        # Arrange
        with tempfile.TemporaryDirectory() as tmp_dir:
            missing_path = Path(tmp_dir) / "does-not-exist.jsonl"
            stdout_buf = io.StringIO()
            stderr_buf = io.StringIO()
            expected_exit_code = 2

            # Act
            with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(
                stderr_buf
            ):
                exit_code = main([str(missing_path)])

            # Assert
            self.assertEqual(exit_code, expected_exit_code)

    def test_Main_UnrecognizedFlagWithSecretEnvToken_RedactsStderr(
        self,
    ) -> None:
        # Arrange
        secret_token = "MY_SUPER_SECRET_TOKEN_12345"
        stdout_buf = io.StringIO()
        stderr_buf = io.StringIO()

        # Act
        with mock.patch.dict(os.environ, {"EVAL_TEST_SECRET": secret_token}):
            with contextlib.redirect_stdout(stdout_buf), contextlib.redirect_stderr(
                stderr_buf
            ):
                with self.assertRaises(SystemExit) as ctx:
                    main(["trace.jsonl", f"--bad-{secret_token}"])

        # Assert
        self.assertEqual(ctx.exception.code, 2)
        stderr_text = stderr_buf.getvalue()
        self.assertIn(REDACTED, stderr_text)
        self.assertNotIn(secret_token, stderr_text)


if __name__ == "__main__":
    unittest.main()
