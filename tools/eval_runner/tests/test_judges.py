"""Unit tests for Large Language Model (LLM) judge backends and subprocess execution."""

from __future__ import annotations

import contextlib
import errno
import json
import os
import socket
import subprocess
import tempfile
import threading
import unittest
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from unittest import mock

from tools.eval_runner.contracts import RateLimitError
from tools.eval_runner.judges import (
    AgyCliJudge,
    ClaudeCliJudge,
    JudgeBackend,
    JudgeError,
    JudgeVote,
    LocalHttpJudge,
    resolve_local_judge_url,
    sanitize_judge_url,
)


class _JudgeTestMixin:
    """Shared builders for isolated fake judge executables and temp directories."""

    def _create_temp_dir(self) -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return Path(tmp.name)

    def _write_fake_judge_cli(
        self,
        directory: Path,
        name: str = "fake-judge",
        stdout_text: str = "PASS\n",
        stderr_text: str = "",
        exit_code: int = 0,
        record_path: Path | None = None,
    ) -> Path:
        """Create an executable Python script mimicking a judge CLI."""
        script_path = directory / name
        record_expr = repr(str(record_path)) if record_path is not None else "None"
        body = (
            "#!/usr/bin/env python3\n"
            "import json\n"
            "import os\n"
            "import sys\n"
            "from pathlib import Path\n\n"
            f"record_file = {record_expr}\n"
            "stdin_data = sys.stdin.read()\n"
            "if record_file is not None:\n"
            "    payload = {\n"
            "        'argv': sys.argv[1:],\n"
            "        'stdin': stdin_data,\n"
            "        'has_api_key': 'ANTHROPIC_API_KEY' in os.environ,\n"
            "    }\n"
            "    Path(record_file).write_text(json.dumps(payload), encoding='utf-8')\n"
            f"sys.stdout.write({stdout_text!r})\n"
            f"sys.stderr.write({stderr_text!r})\n"
            f"sys.exit({exit_code})\n"
        )
        script_path.write_text(body, encoding="utf-8")
        script_path.chmod(0o755)
        return script_path

    def _make_judge(
        self,
        backend_name: str,
        binary_path: Path,
        host_home: Path,
    ) -> JudgeBackend:
        """Construct the named judge backend pointing at isolated paths."""
        if backend_name == "claude":
            return ClaudeCliJudge(binary_path=str(binary_path))
        if backend_name == "agy":
            return AgyCliJudge(binary_path=str(binary_path), host_home=host_home)
        raise ValueError(f"unexpected backend: {backend_name!r}")


class TestClaudeCliJudgeLargePrompt(unittest.TestCase, _JudgeTestMixin):
    """Tests for ClaudeCliJudge large prompt delivery via stdin."""

    def test_ClaudeCliJudge_LargePromptPass_DeliveredViaStdinAndReturnsPass(
        self,
    ) -> None:
        # Arrange
        tmp_dir = self._create_temp_dir()
        record_path = tmp_dir / "record.json"
        expected_stdout = "PASS\n"
        fake_bin = self._write_fake_judge_cli(
            tmp_dir,
            name="claude",
            stdout_text=expected_stdout,
            record_path=record_path,
        )
        judge = ClaudeCliJudge(binary_path=str(fake_bin))
        criteria = "Verify the implementation covers every requirement."
        subject = "A" * (250 * 1024)
        expected_vote = JudgeVote(passed=True, raw_output=expected_stdout, error="")

        # Act
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "secret-key"}):
            vote = judge.vote(criteria, subject)

        # Assert
        self.assertEqual(vote, expected_vote)
        recorded = json.loads(record_path.read_text(encoding="utf-8"))
        self.assertFalse(recorded["has_api_key"])
        self.assertTrue(all(criteria not in arg for arg in recorded["argv"]))
        self.assertTrue(all(subject not in arg for arg in recorded["argv"]))
        self.assertIn(criteria, recorded["stdin"])
        self.assertIn(subject, recorded["stdin"])

    def test_ClaudeCliJudge_LargePromptFail_DeliveredViaStdinAndReturnsFail(
        self,
    ) -> None:
        # Arrange
        tmp_dir = self._create_temp_dir()
        record_path = tmp_dir / "record.json"
        expected_stdout = "FAIL\n"
        fake_bin = self._write_fake_judge_cli(
            tmp_dir,
            name="claude",
            stdout_text=expected_stdout,
            record_path=record_path,
        )
        judge = ClaudeCliJudge(binary_path=str(fake_bin))
        criteria = "Verify no regressions were introduced."
        subject = "B" * (250 * 1024)
        expected_vote = JudgeVote(passed=False, raw_output=expected_stdout, error="")

        # Act
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "secret-key"}):
            vote = judge.vote(criteria, subject)

        # Assert
        self.assertEqual(vote, expected_vote)
        recorded = json.loads(record_path.read_text(encoding="utf-8"))
        self.assertFalse(recorded["has_api_key"])
        self.assertTrue(all(criteria not in arg for arg in recorded["argv"]))
        self.assertTrue(all(subject not in arg for arg in recorded["argv"]))
        self.assertIn(criteria, recorded["stdin"])
        self.assertIn(subject, recorded["stdin"])


class TestAgyCliJudgeOsErrors(unittest.TestCase, _JudgeTestMixin):
    """Tests for AgyCliJudge OS error handling including E2BIG."""

    def test_AgyCliJudge_LargePromptE2big_ReturnsFailedVoteWithE2bigError(
        self,
    ) -> None:
        # Arrange
        tmp_dir = self._create_temp_dir()
        fake_bin = self._write_fake_judge_cli(tmp_dir, name="agy")
        host_home = tmp_dir / "host-home"
        host_home.mkdir()
        judge = AgyCliJudge(binary_path=str(fake_bin), host_home=host_home)
        criteria = "Evaluate large output."
        subject = "x" * (250 * 1024)
        expected_raw = ""
        expected_error_token = "e2big"

        # Act
        with mock.patch(
            "tools.eval_runner.judges.subprocess.run",
            side_effect=OSError(errno.E2BIG, "Argument list too long"),
        ):
            vote = judge.vote(criteria, subject)

        # Assert
        self.assertFalse(vote.passed)
        self.assertEqual(vote.raw_output, expected_raw)
        self.assertIn(expected_error_token, vote.error.lower())

    def test_AgyCliJudge_NonE2bigOsError_RaisesJudgeError(self) -> None:
        # Arrange
        tmp_dir = self._create_temp_dir()
        fake_bin = self._write_fake_judge_cli(tmp_dir, name="agy")
        host_home = tmp_dir / "host-home"
        host_home.mkdir()
        judge = AgyCliJudge(binary_path=str(fake_bin), host_home=host_home)

        # Act & Assert
        with mock.patch(
            "tools.eval_runner.judges.subprocess.run",
            side_effect=OSError(errno.EACCES, "Permission denied"),
        ):
            with self.assertRaises(JudgeError):
                judge.vote("c", "s")


class TestJudgeBehaviorPreservation(unittest.TestCase, _JudgeTestMixin):
    """Tests preserving existing behavior for ClaudeCliJudge and AgyCliJudge."""

    def _run_normal_prompt_case(
        self,
        backend_name: str,
        stdout_text: str,
        expected_passed: bool,
    ) -> None:
        # Arrange
        tmp_dir = self._create_temp_dir()
        fake_bin = self._write_fake_judge_cli(
            tmp_dir,
            name=backend_name,
            stdout_text=stdout_text,
        )
        host_home = tmp_dir / "host-home"
        host_home.mkdir()
        judge = self._make_judge(backend_name, fake_bin, host_home)
        expected_vote = JudgeVote(
            passed=expected_passed,
            raw_output=stdout_text,
            error="",
        )

        # Act
        vote = judge.vote("Criteria text", "Subject text")

        # Assert
        self.assertEqual(vote, expected_vote)

    def _run_malformed_output_case(self, backend_name: str) -> None:
        # Arrange
        tmp_dir = self._create_temp_dir()
        malformed_stdout = "MAYBE\n"
        fake_bin = self._write_fake_judge_cli(
            tmp_dir,
            name=backend_name,
            stdout_text=malformed_stdout,
        )
        host_home = tmp_dir / "host-home"
        host_home.mkdir()
        judge = self._make_judge(backend_name, fake_bin, host_home)
        expected_error_substring = "malformed judge output"

        # Act
        vote = judge.vote("Criteria text", "Subject text")

        # Assert
        self.assertFalse(vote.passed)
        self.assertEqual(vote.raw_output, malformed_stdout)
        self.assertIn(expected_error_substring, vote.error)

    def _run_nonzero_exit_case(self, backend_name: str) -> None:
        # Arrange
        tmp_dir = self._create_temp_dir()
        fake_bin = self._write_fake_judge_cli(
            tmp_dir,
            name=backend_name,
            stdout_text="",
            stderr_text="boom",
            exit_code=1,
        )
        host_home = tmp_dir / "host-home"
        host_home.mkdir()
        judge = self._make_judge(backend_name, fake_bin, host_home)
        expected_error_substring = "exited with status 1"

        # Act
        vote = judge.vote("Criteria text", "Subject text")

        # Assert
        self.assertFalse(vote.passed)
        self.assertIn(expected_error_substring, vote.error)

    def _run_timeout_case(self, backend_name: str) -> None:
        # Arrange
        tmp_dir = self._create_temp_dir()
        fake_bin = self._write_fake_judge_cli(tmp_dir, name=backend_name)
        host_home = tmp_dir / "host-home"
        host_home.mkdir()
        judge = self._make_judge(backend_name, fake_bin, host_home)
        expected_error_substring = "timed out"

        # Act
        with mock.patch(
            "tools.eval_runner.judges.subprocess.run",
            side_effect=subprocess.TimeoutExpired(cmd=[str(fake_bin)], timeout=120),
        ):
            vote = judge.vote("Criteria text", "Subject text")

        # Assert
        self.assertFalse(vote.passed)
        self.assertIn(expected_error_substring, vote.error)

    def _run_rate_limit_case(self, backend_name: str) -> None:
        # Arrange
        tmp_dir = self._create_temp_dir()
        fake_bin = self._write_fake_judge_cli(
            tmp_dir,
            name=backend_name,
            stdout_text="",
            stderr_text="HTTP 429 rate limit exceeded",
            exit_code=1,
        )
        host_home = tmp_dir / "host-home"
        host_home.mkdir()
        judge = self._make_judge(backend_name, fake_bin, host_home)

        # Act & Assert
        with self.assertRaises(RateLimitError):
            judge.vote("Criteria text", "Subject text")

    def _run_api_key_stripped_case(self, backend_name: str) -> None:
        # Arrange
        tmp_dir = self._create_temp_dir()
        record_path = tmp_dir / "record.json"
        fake_bin = self._write_fake_judge_cli(
            tmp_dir,
            name=backend_name,
            record_path=record_path,
        )
        host_home = tmp_dir / "host-home"
        host_home.mkdir()
        judge = self._make_judge(backend_name, fake_bin, host_home)

        # Act
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "should-be-stripped"}):
            judge.vote("Criteria text", "Subject text")

        # Assert
        recorded = json.loads(record_path.read_text(encoding="utf-8"))
        self.assertFalse(recorded["has_api_key"])

    def test_ClaudeCliJudge_NormalPromptPass_ReturnsPassVote(self) -> None:
        self._run_normal_prompt_case("claude", "PASS\n", expected_passed=True)

    def test_ClaudeCliJudge_NormalPromptFail_ReturnsFailVote(self) -> None:
        self._run_normal_prompt_case("claude", "FAIL\n", expected_passed=False)

    def test_AgyCliJudge_NormalPromptPass_ReturnsPassVote(self) -> None:
        self._run_normal_prompt_case("agy", "PASS\n", expected_passed=True)

    def test_AgyCliJudge_NormalPromptFail_ReturnsFailVote(self) -> None:
        self._run_normal_prompt_case("agy", "FAIL\n", expected_passed=False)

    def test_ClaudeCliJudge_MalformedOutput_ReturnsMalformedError(self) -> None:
        self._run_malformed_output_case("claude")

    def test_AgyCliJudge_MalformedOutput_ReturnsMalformedError(self) -> None:
        self._run_malformed_output_case("agy")

    def test_ClaudeCliJudge_NonZeroExit_ReturnsExitStatusError(self) -> None:
        self._run_nonzero_exit_case("claude")

    def test_AgyCliJudge_NonZeroExit_ReturnsExitStatusError(self) -> None:
        self._run_nonzero_exit_case("agy")

    def test_ClaudeCliJudge_Timeout_ReturnsTimedOutError(self) -> None:
        self._run_timeout_case("claude")

    def test_AgyCliJudge_Timeout_ReturnsTimedOutError(self) -> None:
        self._run_timeout_case("agy")

    def test_ClaudeCliJudge_RateLimitOutput_RaisesRateLimitError(self) -> None:
        self._run_rate_limit_case("claude")

    def test_AgyCliJudge_RateLimitOutput_RaisesRateLimitError(self) -> None:
        self._run_rate_limit_case("agy")

    def test_ClaudeCliJudge_AnthropicApiKeySet_StripsKeyFromChildEnv(self) -> None:
        self._run_api_key_stripped_case("claude")

    def test_AgyCliJudge_AnthropicApiKeySet_StripsKeyFromChildEnv(self) -> None:
        self._run_api_key_stripped_case("agy")


class _LoopbackJudgeServer:
    """Thread-safe loopback Hypertext Transfer Protocol (HTTP) server recording requests and serving scripted responses."""

    def __init__(
        self,
        *,
        status: int = 200,
        body: bytes = b"{}",
        headers: dict[str, str] | None = None,
        delay_before_headers: bool = False,
        delay_mid_body: bool = False,
        delay_seconds: float = 0.0,
        models_status: int | None = None,
        models_body: bytes | None = None,
        chat_status: int | None = None,
        chat_body: bytes | None = None,
    ) -> None:
        self.stop_event = threading.Event()
        self.requests: list[dict[str, Any]] = []
        self._lock = threading.Lock()
        self._status = status
        self._body = body
        self._headers: dict[str, str] = (
            dict(headers) if headers is not None else {"Content-Type": "application/json"}
        )
        self._delay_before_headers = delay_before_headers
        self._delay_mid_body = delay_mid_body
        self._delay_seconds = delay_seconds
        self._models_status = models_status
        self._models_body = models_body
        self._chat_status = chat_status
        self._chat_body = chat_body

        outer = self

        class _Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, format: str, *args: object) -> None:
                return None

            def _select_response(self, method: str) -> tuple[int, bytes]:
                has_endpoint_overrides = (
                    outer._models_status is not None
                    or outer._models_body is not None
                    or outer._chat_status is not None
                    or outer._chat_body is not None
                )
                if not has_endpoint_overrides:
                    return outer._status, outer._body
                if method == "GET" and self.path == "/v1/models":
                    return (
                        outer._models_status if outer._models_status is not None else 200,
                        outer._models_body
                        if outer._models_body is not None
                        else b'{"data": []}',
                    )
                return (
                    outer._chat_status if outer._chat_status is not None else 200,
                    outer._chat_body
                    if outer._chat_body is not None
                    else b'{"choices": [{"message": {"content": "PASS"}}]}',
                )

            def _handle_request(self, method: str) -> None:
                content_length = int(self.headers.get("Content-Length", "0") or "0")
                raw_body = self.rfile.read(content_length) if content_length > 0 else b""
                parsed_json: Any = None
                if raw_body:
                    try:
                        parsed_json = json.loads(raw_body.decode("utf-8"))
                    except (UnicodeDecodeError, json.JSONDecodeError):
                        parsed_json = None
                normalized_headers = {k.lower(): v for k, v in self.headers.items()}
                with outer._lock:
                    outer.requests.append(
                        {
                            "method": method,
                            "path": self.path,
                            "headers": normalized_headers,
                            "raw_body": raw_body,
                            "json": parsed_json,
                        }
                    )
                    status, body = self._select_response(method)
                    resp_headers = dict(outer._headers)
                    delay_before_headers = outer._delay_before_headers
                    delay_mid_body = outer._delay_mid_body
                    delay_seconds = outer._delay_seconds

                if delay_before_headers and delay_seconds > 0:
                    outer.stop_event.wait(delay_seconds)
                    if outer.stop_event.is_set():
                        return

                try:
                    if delay_mid_body and delay_seconds > 0:
                        self.send_response(status)
                        for key, value in resp_headers.items():
                            self.send_header(key, value)
                        self.send_header("Content-Length", str(len(body) + 64))
                        self.end_headers()
                        self.wfile.write(body)
                        self.wfile.flush()
                        outer.stop_event.wait(delay_seconds)
                        return

                    self.send_response(status)
                    for key, value in resp_headers.items():
                        self.send_header(key, value)
                    if status != 204:
                        self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    if status != 204 and body:
                        self.wfile.write(body)
                        self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError, OSError):
                    return

            def do_GET(self) -> None:
                self._handle_request("GET")

            def do_POST(self) -> None:
                self._handle_request("POST")

        class _SilentThreadingHTTPServer(ThreadingHTTPServer):
            daemon_threads = True
            allow_reuse_address = True

            def handle_error(self, request: Any, client_address: Any) -> None:
                return None

        self.server = _SilentThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self.port = self.server.server_address[1]
        self._thread = threading.Thread(
            target=lambda: self.server.serve_forever(poll_interval=0.05),
            name="loopback-judge-test-server",
            daemon=True,
        )
        self._thread.start()

    def shutdown_and_close(self) -> None:
        """Unblock any waiting handlers, stop the server, and close its socket."""
        self.stop_event.set()
        self.server.shutdown()
        self.server.server_close()
        self._thread.join(timeout=2.0)


class _LoopbackServerMixin:
    """Mixin providing loopback HTTP server lifecycle and closed-port helpers."""

    def _start_loopback_server(
        self,
        status: int = 200,
        body: bytes = b"{}",
        headers: dict[str, str] | None = None,
        delay_before_headers: bool = False,
        delay_mid_body: bool = False,
        delay_seconds: float = 0.0,
        *,
        models_status: int | None = None,
        models_body: bytes | None = None,
        chat_status: int | None = None,
        chat_body: bytes | None = None,
    ) -> _LoopbackJudgeServer:
        server = _LoopbackJudgeServer(
            status=status,
            body=body,
            headers=headers,
            delay_before_headers=delay_before_headers,
            delay_mid_body=delay_mid_body,
            delay_seconds=delay_seconds,
            models_status=models_status,
            models_body=models_body,
            chat_status=chat_status,
            chat_body=chat_body,
        )
        self.addCleanup(server.shutdown_and_close)
        return server

    def _reserve_closed_port(self) -> int:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(("127.0.0.1", 0))
            return int(sock.getsockname()[1])

    @contextlib.contextmanager
    def _route_host_to_loopback(
        self,
        hostname: str,
        port: int,
    ) -> Iterator[None]:
        real_create_connection = socket.create_connection

        def _create_connection(
            address: tuple[str, int],
            *args: Any,
            **kwargs: Any,
        ) -> socket.socket:
            if address == (hostname, port):
                address = ("127.0.0.1", port)
            return real_create_connection(address, *args, **kwargs)

        with mock.patch("socket.create_connection", side_effect=_create_connection):
            yield


class TestLocalJudgeUrlHelpers(unittest.TestCase):
    """Tests for sanitize_judge_url and resolve_local_judge_url."""

    def test_SanitizeJudgeUrl_UserinfoQueryFragment_StripsSensitivePartsPreservesPath(
        self,
    ) -> None:
        # Arrange
        raw_url = "http://user:secret@127.0.0.1:8080/v1?token=abc#frag"
        expected_url = "http://127.0.0.1:8080/v1"

        # Act
        sanitized = sanitize_judge_url(raw_url)

        # Assert
        self.assertEqual(sanitized, expected_url)

    def test_SanitizeJudgeUrl_Ipv6HostWithCredentials_PreservesIpv6Brackets(
        self,
    ) -> None:
        # Arrange
        raw_url = "http://user:pass@[::1]:8080/v1?q=1#f"
        expected_url = "http://[::1]:8080/v1"

        # Act
        sanitized = sanitize_judge_url(raw_url)

        # Assert
        self.assertEqual(sanitized, expected_url)

    def test_SanitizeJudgeUrl_UnsupportedScheme_RaisesJudgeErrorWithoutLeakingSecrets(
        self,
    ) -> None:
        # Arrange
        raw_url = "ftp://user:secret@127.0.0.1:8080?tok=1#frag"
        forbidden_tokens = ("user", "secret", "tok=1", "frag")

        # Act & Assert
        with self.assertRaises(JudgeError) as ctx:
            sanitize_judge_url(raw_url)
        error_text = str(ctx.exception)
        for token in forbidden_tokens:
            self.assertNotIn(token, error_text)

    def test_SanitizeJudgeUrl_EmptyString_RaisesJudgeError(self) -> None:
        # Arrange
        empty_urls = ("", "   ")

        # Act & Assert
        for empty_url in empty_urls:
            with self.subTest(url=empty_url):
                with self.assertRaises(JudgeError):
                    sanitize_judge_url(empty_url)

    def test_SanitizeJudgeUrl_MissingHostname_RaisesJudgeError(self) -> None:
        # Arrange
        missing_host_url = "http:///path"

        # Act & Assert
        with self.assertRaises(JudgeError):
            sanitize_judge_url(missing_host_url)

    def test_SanitizeJudgeUrl_SecretUserinfoWithoutScheme_DoesNotLeakCredentials(
        self,
    ) -> None:
        # Arrange
        raw_url = "secret:pass@host"
        forbidden_tokens = ("secret", "pass", "host")

        # Act & Assert
        with self.assertRaises(JudgeError) as ctx:
            sanitize_judge_url(raw_url)
        error_text = str(ctx.exception)
        for token in forbidden_tokens:
            self.assertNotIn(token, error_text)

    def test_SanitizeJudgeUrl_InvalidPort_RaisesJudgeError(self) -> None:
        # Arrange
        bare_invalid_url = "http://127.0.0.1:badport"

        # Act & Assert
        with self.assertRaises(JudgeError):
            sanitize_judge_url(bare_invalid_url)

    def test_SanitizeJudgeUrl_InvalidPortWithCredentials_RaisesJudgeErrorWithoutLeakingSecrets(
        self,
    ) -> None:
        # Arrange
        secret_invalid_url = "http://user:secret@127.0.0.1:badport?tok=1#frag"
        forbidden_tokens = ("user", "secret", "tok=1", "frag")

        # Act & Assert
        with self.assertRaises(JudgeError) as ctx:
            sanitize_judge_url(secret_invalid_url)
        error_text = str(ctx.exception)
        for token in forbidden_tokens:
            self.assertNotIn(token, error_text)

    def test_ResolveLocalJudgeUrl_ExplicitBaseUrl_ReturnsSanitizedUrl(self) -> None:
        # Arrange
        explicit_url = "http://user:secret@127.0.0.1:8080/v1?token=abc#frag"
        expected_url = "http://127.0.0.1:8080/v1"

        # Act
        with mock.patch.dict(
            os.environ,
            {"EVAL_JUDGE_URL": "http://127.0.0.1:9999"},
        ):
            resolved = resolve_local_judge_url(explicit_url)

        # Assert
        self.assertEqual(resolved, expected_url)

    def test_ResolveLocalJudgeUrl_BaseUrlNone_FallsBackToEvalJudgeUrl(self) -> None:
        # Arrange
        env_url = "http://user:secret@127.0.0.1:9000/v1?tok=1#f"
        expected_url = "http://127.0.0.1:9000/v1"

        # Act
        with mock.patch.dict(os.environ, {"EVAL_JUDGE_URL": env_url}):
            resolved = resolve_local_judge_url(None)

        # Assert
        self.assertEqual(resolved, expected_url)

    def test_ResolveLocalJudgeUrl_EmptyExplicitBaseUrl_RaisesJudgeErrorEvenWhenEnvSet(
        self,
    ) -> None:
        # Arrange
        empty_inputs = ("", "   ")

        # Act & Assert
        with mock.patch.dict(
            os.environ,
            {"EVAL_JUDGE_URL": "http://127.0.0.1:8080"},
        ):
            for empty_url in empty_inputs:
                with self.subTest(base_url=empty_url):
                    with self.assertRaises(JudgeError):
                        resolve_local_judge_url(empty_url)

    def test_ResolveLocalJudgeUrl_MissingEvalJudgeUrl_RaisesJudgeError(
        self,
    ) -> None:
        # Arrange
        cleaned_env = dict(os.environ)
        cleaned_env.pop("EVAL_JUDGE_URL", None)

        # Act & Assert
        with mock.patch.dict(os.environ, cleaned_env, clear=True):
            with self.assertRaises(JudgeError):
                resolve_local_judge_url(None)

    def test_ResolveLocalJudgeUrl_EmptyEvalJudgeUrl_RaisesJudgeError(
        self,
    ) -> None:
        # Arrange
        empty_env_urls = ("", "   ")

        # Act & Assert
        for empty_env_url in empty_env_urls:
            with self.subTest(env_url=empty_env_url):
                with mock.patch.dict(os.environ, {"EVAL_JUDGE_URL": empty_env_url}):
                    with self.assertRaises(JudgeError):
                        resolve_local_judge_url(None)


class TestLocalHttpJudgeCheckAvailable(unittest.TestCase, _LoopbackServerMixin):
    """Tests for LocalHttpJudge.check_available health probes and Uniform Resource Locator (URL) handling."""

    def _run_path_normalization_case(
        self,
        url_suffix: str,
        expected_request_path: str,
    ) -> None:
        # Arrange
        server = self._start_loopback_server(status=200, body=b'{"data": []}')
        base_url = f"http://127.0.0.1:{server.port}{url_suffix}"
        expected_sanitized_url = (
            f"http://127.0.0.1:{server.port}{url_suffix.rstrip('/')}"
        )
        judge = LocalHttpJudge(base_url=base_url)

        # Act
        returned_url = judge.check_available()

        # Assert
        self.assertEqual(len(server.requests), 1)
        self.assertEqual(server.requests[0]["method"], "GET")
        self.assertEqual(server.requests[0]["path"], expected_request_path)
        self.assertEqual(returned_url, expected_sanitized_url)

    def test_LocalHttpJudgeCheckAvailable_Http200OnModels_ReturnsSanitizedBaseUrl(
        self,
    ) -> None:
        # Arrange
        server = self._start_loopback_server(status=200, body=b'{"data": []}')
        raw_url = f"http://user:secret@127.0.0.1:{server.port}?token=abc#frag"
        expected_url = f"http://127.0.0.1:{server.port}"
        expected_path = "/v1/models"
        judge = LocalHttpJudge(base_url=raw_url)

        # Act
        actual_url = judge.check_available()

        # Assert
        self.assertEqual(actual_url, expected_url)
        self.assertEqual(len(server.requests), 1)
        self.assertEqual(server.requests[0]["method"], "GET")
        self.assertEqual(server.requests[0]["path"], expected_path)

    def test_LocalHttpJudgeCheckAvailable_TrailingSlash_HitsV1Models(self) -> None:
        self._run_path_normalization_case("/", "/v1/models")

    def test_LocalHttpJudgeCheckAvailable_V1Suffix_HitsV1ModelsWithoutDoubling(
        self,
    ) -> None:
        self._run_path_normalization_case("/v1", "/v1/models")

    def test_LocalHttpJudgeCheckAvailable_V1TrailingSlash_HitsV1ModelsWithoutDoubling(
        self,
    ) -> None:
        self._run_path_normalization_case("/v1/", "/v1/models")

    def test_LocalHttpJudgeCheckAvailable_CustomPrefixEndingInV1_AppendsV1Models(
        self,
    ) -> None:
        self._run_path_normalization_case("/myv1", "/myv1/v1/models")

    def test_LocalHttpJudgeCheckAvailable_HostNamedV1_HitsV1ModelsPath(self) -> None:
        # Arrange
        server = self._start_loopback_server(status=200, body=b'{"data": []}')
        base_url = f"http://v1:{server.port}/"
        expected_url = f"http://v1:{server.port}"
        judge = LocalHttpJudge(base_url=base_url)

        # Act
        with self._route_host_to_loopback("v1", server.port):
            returned_url = judge.check_available()

        # Assert
        self.assertEqual(returned_url, expected_url)
        self.assertEqual(len(server.requests), 1)
        self.assertEqual(server.requests[0]["method"], "GET")
        self.assertEqual(server.requests[0]["path"], "/v1/models")
        self.assertEqual(server.requests[0]["headers"]["host"], f"v1:{server.port}")

    def test_LocalHttpJudgeCheckAvailable_Http302Redirect_RaisesJudgeErrorWithoutFollowing(
        self,
    ) -> None:
        # Arrange
        redirect_target = self._start_loopback_server(
            status=200,
            body=b'{"data": []}',
        )
        redirect_url = f"http://127.0.0.1:{redirect_target.port}/v1/models"
        server = self._start_loopback_server(
            status=302,
            body=b"SECRET_REDIRECT_BODY",
            headers={"Location": redirect_url},
        )
        raw_url = f"http://user:secret@127.0.0.1:{server.port}?tok=1#frag"
        expected_sanitized = f"http://127.0.0.1:{server.port}"
        forbidden_tokens = ("SECRET_REDIRECT_BODY", "user", "secret", "tok=1", "frag")
        judge = LocalHttpJudge(base_url=raw_url)

        # Act & Assert
        with self.assertRaises(JudgeError) as ctx:
            judge.check_available()
        error_text = str(ctx.exception)
        self.assertIn(expected_sanitized, error_text)
        self.assertIn("302", error_text)
        for token in forbidden_tokens:
            self.assertNotIn(token, error_text)
        self.assertEqual(len(redirect_target.requests), 0)

    def test_LocalHttpJudgeCheckAvailable_Http302RedirectWithMalformedLocation_RaisesJudgeError(
        self,
    ) -> None:
        # Arrange
        server = self._start_loopback_server(
            status=302,
            body=b"SECRET_REDIRECT_BODY",
            headers={"Location": "http://[::1"},
        )
        raw_url = f"http://user:secret@127.0.0.1:{server.port}?tok=1#frag"
        expected_sanitized = f"http://127.0.0.1:{server.port}"
        forbidden_tokens = ("SECRET_REDIRECT_BODY", "user", "secret", "tok=1", "frag")
        judge = LocalHttpJudge(base_url=raw_url)

        # Act & Assert
        with self.assertRaises(JudgeError) as ctx:
            judge.check_available()
        error_text = str(ctx.exception)
        self.assertIn(expected_sanitized, error_text)
        self.assertIn("302", error_text)
        for token in forbidden_tokens:
            self.assertNotIn(token, error_text)

    def test_LocalHttpJudgeCheckAvailable_Http204Non200Status_RaisesJudgeError(
        self,
    ) -> None:
        # Arrange
        server = self._start_loopback_server(status=204, body=b"")
        raw_url = f"http://user:secret@127.0.0.1:{server.port}?tok=1#frag"
        expected_sanitized = f"http://127.0.0.1:{server.port}"
        forbidden_tokens = ("user", "secret", "tok=1", "frag")
        judge = LocalHttpJudge(base_url=raw_url)

        # Act & Assert
        with self.assertRaises(JudgeError) as ctx:
            judge.check_available()
        error_text = str(ctx.exception)
        self.assertIn(expected_sanitized, error_text)
        self.assertIn("204", error_text)
        for token in forbidden_tokens:
            self.assertNotIn(token, error_text)

    def test_LocalHttpJudgeCheckAvailable_Http503_RaisesJudgeErrorWithoutLeakingBodyOrSecrets(
        self,
    ) -> None:
        # Arrange
        secret_body = "SECRET_BODY_503"
        server = self._start_loopback_server(
            status=503,
            body=secret_body.encode("utf-8"),
        )
        raw_url = f"http://user:secret@127.0.0.1:{server.port}/v1?tok=1#frag"
        expected_sanitized = f"http://127.0.0.1:{server.port}/v1"
        forbidden_tokens = (secret_body, "user", "secret", "tok=1", "frag")
        judge = LocalHttpJudge(base_url=raw_url)

        # Act & Assert
        with self.assertRaises(JudgeError) as ctx:
            judge.check_available()
        error_text = str(ctx.exception)
        self.assertIn(expected_sanitized, error_text)
        for token in forbidden_tokens:
            self.assertNotIn(token, error_text)

    def test_LocalHttpJudgeCheckAvailable_UnreachablePort_RaisesJudgeErrorNamingSanitizedUrl(
        self,
    ) -> None:
        # Arrange
        closed_port = self._reserve_closed_port()
        raw_url = f"http://user:secret@127.0.0.1:{closed_port}?tok=1#frag"
        expected_sanitized = f"http://127.0.0.1:{closed_port}"
        forbidden_tokens = ("user", "secret", "tok=1", "frag")
        judge = LocalHttpJudge(base_url=raw_url)

        # Act & Assert
        with self.assertRaises(JudgeError) as ctx:
            judge.check_available()
        error_text = str(ctx.exception)
        self.assertIn(expected_sanitized, error_text)
        for token in forbidden_tokens:
            self.assertNotIn(token, error_text)

    def test_LocalHttpJudgeCheckAvailable_TimeoutExceeded_RaisesJudgeErrorWithTimeoutAndSanitizedUrl(
        self,
    ) -> None:
        # Arrange
        server = self._start_loopback_server(
            status=200,
            body=b'{"data": []}',
            delay_before_headers=True,
            delay_seconds=3.0,
        )
        raw_url = f"http://user:secret@127.0.0.1:{server.port}?tok=1#frag"
        expected_sanitized = f"http://127.0.0.1:{server.port}"
        expected_timeout_token = "timed out"
        forbidden_tokens = ("user", "secret", "tok=1", "frag")
        judge = LocalHttpJudge(timeout_seconds=1, base_url=raw_url)

        # Act & Assert
        with self.assertRaises(JudgeError) as ctx:
            judge.check_available()
        error_text = str(ctx.exception)
        self.assertIn(expected_sanitized, error_text)
        self.assertIn(expected_timeout_token, error_text.lower())
        for token in forbidden_tokens:
            self.assertNotIn(token, error_text)


class TestLocalHttpJudgeVote(unittest.TestCase, _LoopbackServerMixin):
    """Tests for LocalHttpJudge.vote request formatting, verdict parsing, and error handling."""

    @staticmethod
    def _chat_completion_body(content: str | None) -> bytes:
        payload = {"choices": [{"message": {"content": content}}]}
        return json.dumps(payload).encode("utf-8")

    def _run_malformed_content_case(self, content: str) -> None:
        # Arrange
        server = self._start_loopback_server(
            status=200,
            body=self._chat_completion_body(content),
        )
        judge = LocalHttpJudge(base_url=f"http://127.0.0.1:{server.port}")
        expected_error_token = "malformed judge output"

        # Act
        vote = judge.vote("Criteria text", "Subject text")

        # Assert
        self.assertFalse(vote.passed)
        self.assertEqual(vote.raw_output, content)
        self.assertIn(expected_error_token, vote.error)

    def _run_malformed_payload_case(
        self,
        raw_payload: bytes,
        expected_error_detail: str = "malformed response",
    ) -> None:
        # Arrange
        server = self._start_loopback_server(status=200, body=raw_payload)
        raw_url = f"http://user:secret@127.0.0.1:{server.port}?tok=1#frag"
        expected_sanitized = f"http://127.0.0.1:{server.port}"
        forbidden_tokens = ("user", "secret", "tok=1", "frag")
        judge = LocalHttpJudge(base_url=raw_url)

        # Act
        vote = judge.vote("Criteria text", "Subject text")

        # Assert
        self.assertFalse(vote.passed)
        self.assertIn(expected_sanitized, vote.error)
        self.assertIn(expected_error_detail, vote.error)
        for token in forbidden_tokens:
            self.assertNotIn(token, vote.error)

    def test_LocalHttpJudgeVote_DefaultModelPass_SendsExpectedRequestAndOmitsApiKey(
        self,
    ) -> None:
        # Arrange
        expected_content = "PASS"
        server = self._start_loopback_server(
            status=200,
            body=self._chat_completion_body(expected_content),
        )
        criteria = "Verify the answer addresses every constraint."
        subject = "All constraints are addressed."
        secret_api_key = "sk-ant-secret-key"
        expected_vote = JudgeVote(passed=True, raw_output=expected_content, error="")
        expected_method = "POST"
        expected_path = "/v1/chat/completions"
        expected_model = "default"
        expected_temperature = 0
        judge = LocalHttpJudge(base_url=f"http://127.0.0.1:{server.port}")

        # Act
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": secret_api_key}):
            vote = judge.vote(criteria, subject)

        # Assert
        self.assertEqual(vote, expected_vote)
        self.assertEqual(len(server.requests), 1)
        req = server.requests[0]
        self.assertEqual(req["method"], expected_method)
        self.assertEqual(req["path"], expected_path)
        self.assertTrue(
            req["headers"].get("content-type", "").startswith("application/json")
        )
        self.assertNotIn("authorization", req["headers"])
        self.assertNotIn("x-api-key", req["headers"])
        self.assertTrue(
            all(secret_api_key not in val for val in req["headers"].values())
        )
        self.assertNotIn(secret_api_key, req["raw_body"].decode("utf-8"))
        body_json = req["json"]
        self.assertEqual(body_json["model"], expected_model)
        self.assertEqual(body_json["temperature"], expected_temperature)
        self.assertEqual(len(body_json["messages"]), 1)
        self.assertEqual(body_json["messages"][0]["role"], "user")
        self.assertIn(criteria, body_json["messages"][0]["content"])
        self.assertIn(subject, body_json["messages"][0]["content"])

    def test_LocalHttpJudgeVote_CustomModelFail_SendsCustomModelAndReturnsFailVote(
        self,
    ) -> None:
        # Arrange
        expected_content = "FAIL"
        custom_model = "qwen2.5-coder:32b"
        server = self._start_loopback_server(
            status=200,
            body=self._chat_completion_body(expected_content),
        )
        expected_vote = JudgeVote(passed=False, raw_output=expected_content, error="")
        judge = LocalHttpJudge(
            model=custom_model,
            base_url=f"http://127.0.0.1:{server.port}",
        )

        # Act
        vote = judge.vote("Criteria text", "Subject text")

        # Assert
        self.assertEqual(vote, expected_vote)
        self.assertEqual(len(server.requests), 1)
        self.assertEqual(server.requests[0]["json"]["model"], custom_model)

    def test_LocalHttpJudgeVote_ProxyEnvVarsSet_BypassesProxyForLoopback(
        self,
    ) -> None:
        # Arrange
        expected_content = "PASS"
        server = self._start_loopback_server(
            status=200,
            body=self._chat_completion_body(expected_content),
        )
        closed_proxy_port = self._reserve_closed_port()
        proxy_url = f"http://127.0.0.1:{closed_proxy_port}"
        expected_vote = JudgeVote(passed=True, raw_output=expected_content, error="")
        judge = LocalHttpJudge(base_url=f"http://127.0.0.1:{server.port}")

        # Act
        with mock.patch.dict(
            os.environ,
            {
                "HTTP_PROXY": proxy_url,
                "HTTPS_PROXY": proxy_url,
                "ALL_PROXY": proxy_url,
                "http_proxy": proxy_url,
                "https_proxy": proxy_url,
                "all_proxy": proxy_url,
            },
        ):
            vote = judge.vote("Criteria text", "Subject text")

        # Assert
        self.assertEqual(vote, expected_vote)
        self.assertEqual(len(server.requests), 1)

    def test_LocalHttpJudgeVote_MaybeContent_ReturnsMalformedJudgeOutputError(
        self,
    ) -> None:
        self._run_malformed_content_case("MAYBE")

    def test_LocalHttpJudgeVote_ConflictingPassFailContent_ReturnsMalformedJudgeOutputError(
        self,
    ) -> None:
        self._run_malformed_content_case("PASS\nFAIL")

    def test_LocalHttpJudgeVote_InvalidJsonPayload_ReturnsFailedVoteWithError(
        self,
    ) -> None:
        self._run_malformed_payload_case(
            b"{not json",
            expected_error_detail="invalid JSON",
        )

    def test_LocalHttpJudgeVote_NullJsonPayload_ReturnsFailedVoteWithError(
        self,
    ) -> None:
        self._run_malformed_payload_case(b"null")

    def test_LocalHttpJudgeVote_ListJsonPayload_ReturnsFailedVoteWithError(
        self,
    ) -> None:
        self._run_malformed_payload_case(b"[]")

    def test_LocalHttpJudgeVote_EmptyChoicesPayload_ReturnsFailedVoteWithError(
        self,
    ) -> None:
        self._run_malformed_payload_case(b'{"choices": []}')

    def test_LocalHttpJudgeVote_NonDictChoiceEntryPayload_ReturnsFailedVoteWithError(
        self,
    ) -> None:
        self._run_malformed_payload_case(b'{"choices": ["bad"]}')

    def test_LocalHttpJudgeVote_NonDictMessagePayload_ReturnsFailedVoteWithError(
        self,
    ) -> None:
        self._run_malformed_payload_case(b'{"choices": [{"message": "bad"}]}')

    def test_LocalHttpJudgeVote_NullMessageContentPayload_ReturnsFailedVoteWithError(
        self,
    ) -> None:
        self._run_malformed_payload_case(self._chat_completion_body(None))

    def test_LocalHttpJudgeVote_NonUtf8Payload_ReturnsFailedVoteWithError(
        self,
    ) -> None:
        self._run_malformed_payload_case(
            b"\xff\xfe\xfd",
            expected_error_detail="non-UTF-8 response",
        )

    def test_LocalHttpJudgeVote_HostNamedV1_HitsV1ChatCompletionsPath(self) -> None:
        # Arrange
        server = self._start_loopback_server(
            status=200,
            body=self._chat_completion_body("PASS"),
        )
        base_url = f"http://v1:{server.port}/"
        judge = LocalHttpJudge(base_url=base_url)

        # Act
        with self._route_host_to_loopback("v1", server.port):
            vote = judge.vote("Criteria text", "Subject text")

        # Assert
        self.assertEqual(vote, JudgeVote(passed=True, raw_output="PASS", error=""))
        self.assertEqual(len(server.requests), 1)
        self.assertEqual(server.requests[0]["method"], "POST")
        self.assertEqual(server.requests[0]["path"], "/v1/chat/completions")
        self.assertEqual(server.requests[0]["headers"]["host"], f"v1:{server.port}")

    def test_LocalHttpJudgeVote_Http302Redirect_ReturnsFailedVoteWithoutFollowing(
        self,
    ) -> None:
        # Arrange
        redirect_target = self._start_loopback_server(
            status=200,
            body=self._chat_completion_body("PASS"),
        )
        redirect_url = f"http://127.0.0.1:{redirect_target.port}/v1/chat/completions"
        server = self._start_loopback_server(
            status=302,
            body=b"SECRET_REDIRECT_BODY",
            headers={"Location": redirect_url},
        )
        raw_url = f"http://user:secret@127.0.0.1:{server.port}?tok=1#frag"
        expected_sanitized = f"http://127.0.0.1:{server.port}"
        forbidden_tokens = ("SECRET_REDIRECT_BODY", "user", "secret", "tok=1", "frag")
        judge = LocalHttpJudge(base_url=raw_url)

        # Act
        vote = judge.vote("Criteria text", "Subject text")

        # Assert
        self.assertFalse(vote.passed)
        self.assertIn(expected_sanitized, vote.error)
        self.assertIn("302", vote.error)
        for token in forbidden_tokens:
            self.assertNotIn(token, vote.error)
        self.assertEqual(len(redirect_target.requests), 0)

    def test_LocalHttpJudgeVote_Http302RedirectWithMalformedLocation_ReturnsFailedVote(
        self,
    ) -> None:
        # Arrange
        server = self._start_loopback_server(
            status=302,
            body=b"SECRET_REDIRECT_BODY",
            headers={"Location": "http://[::1"},
        )
        raw_url = f"http://user:secret@127.0.0.1:{server.port}?tok=1#frag"
        expected_sanitized = f"http://127.0.0.1:{server.port}"
        forbidden_tokens = ("SECRET_REDIRECT_BODY", "user", "secret", "tok=1", "frag")
        judge = LocalHttpJudge(base_url=raw_url)

        # Act
        vote = judge.vote("Criteria text", "Subject text")

        # Assert
        self.assertFalse(vote.passed)
        self.assertIn(expected_sanitized, vote.error)
        self.assertIn("302", vote.error)
        for token in forbidden_tokens:
            self.assertNotIn(token, vote.error)

    def test_LocalHttpJudgeVote_Http204Non200Status_ReturnsFailedVoteWithStatus(
        self,
    ) -> None:
        # Arrange
        server = self._start_loopback_server(status=204, body=b"")
        raw_url = f"http://user:secret@127.0.0.1:{server.port}?tok=1#frag"
        expected_sanitized = f"http://127.0.0.1:{server.port}"
        forbidden_tokens = ("user", "secret", "tok=1", "frag")
        judge = LocalHttpJudge(base_url=raw_url)

        # Act
        vote = judge.vote("Criteria text", "Subject text")

        # Assert
        self.assertFalse(vote.passed)
        self.assertIn(expected_sanitized, vote.error)
        self.assertIn("204", vote.error)
        for token in forbidden_tokens:
            self.assertNotIn(token, vote.error)

    def test_LocalHttpJudgeVote_UnreachablePort_ReturnsFailedVoteWithSanitizedUrl(
        self,
    ) -> None:
        # Arrange
        closed_port = self._reserve_closed_port()
        raw_url = f"http://user:secret@127.0.0.1:{closed_port}?tok=1#frag"
        expected_sanitized = f"http://127.0.0.1:{closed_port}"
        forbidden_tokens = ("user", "secret", "tok=1", "frag")
        judge = LocalHttpJudge(base_url=raw_url)

        # Act
        vote = judge.vote("Criteria text", "Subject text")

        # Assert
        self.assertFalse(vote.passed)
        self.assertIn(expected_sanitized, vote.error)
        for token in forbidden_tokens:
            self.assertNotIn(token, vote.error)

    def test_LocalHttpJudgeVote_Http500WithSecretBody_ReturnsFailedVoteWithSanitizedUrl(
        self,
    ) -> None:
        # Arrange
        secret_body = "SECRET_INTERNAL_STACK"
        server = self._start_loopback_server(
            status=500,
            body=secret_body.encode("utf-8"),
        )
        raw_url = f"http://user:secret@127.0.0.1:{server.port}?tok=1#frag"
        expected_sanitized = f"http://127.0.0.1:{server.port}"
        expected_status_token = "500"
        forbidden_tokens = (secret_body, "user", "secret", "tok=1", "frag")
        judge = LocalHttpJudge(base_url=raw_url)

        # Act
        vote = judge.vote("Criteria text", "Subject text")

        # Assert
        self.assertFalse(vote.passed)
        self.assertIn(expected_status_token, vote.error)
        self.assertIn(expected_sanitized, vote.error)
        for token in forbidden_tokens:
            self.assertNotIn(token, vote.error)

    def test_LocalHttpJudgeVote_HeaderTimeout_ReturnsFailedVoteWithTimeoutAndSanitizedUrl(
        self,
    ) -> None:
        # Arrange
        server = self._start_loopback_server(
            status=200,
            body=self._chat_completion_body("PASS"),
            delay_before_headers=True,
            delay_seconds=3.0,
        )
        raw_url = f"http://user:secret@127.0.0.1:{server.port}?tok=1#frag"
        expected_sanitized = f"http://127.0.0.1:{server.port}"
        expected_timeout_token = "timed out"
        forbidden_tokens = ("user", "secret", "tok=1", "frag")
        judge = LocalHttpJudge(timeout_seconds=1, base_url=raw_url)

        # Act
        vote = judge.vote("Criteria text", "Subject text")

        # Assert
        self.assertFalse(vote.passed)
        self.assertIn(expected_timeout_token, vote.error.lower())
        self.assertIn(expected_sanitized, vote.error)
        for token in forbidden_tokens:
            self.assertNotIn(token, vote.error)

    def test_LocalHttpJudgeVote_MidBodyTimeout_ReturnsFailedVoteWithTimeoutAndSanitizedUrl(
        self,
    ) -> None:
        # Arrange
        server = self._start_loopback_server(
            status=200,
            body=b'{"choices": [{"message": {"content":',
            delay_mid_body=True,
            delay_seconds=3.0,
        )
        raw_url = f"http://user:secret@127.0.0.1:{server.port}?tok=1#frag"
        expected_sanitized = f"http://127.0.0.1:{server.port}"
        expected_timeout_token = "timed out"
        forbidden_tokens = ("user", "secret", "tok=1", "frag")
        judge = LocalHttpJudge(timeout_seconds=1, base_url=raw_url)

        # Act
        vote = judge.vote("Criteria text", "Subject text")

        # Assert
        self.assertFalse(vote.passed)
        self.assertIn(expected_timeout_token, vote.error.lower())
        self.assertIn(expected_sanitized, vote.error)
        for token in forbidden_tokens:
            self.assertNotIn(token, vote.error)


if __name__ == "__main__":
    unittest.main()
