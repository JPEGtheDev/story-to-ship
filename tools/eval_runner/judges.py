"""Large Language Model (LLM) judge backend interfaces, Command-Line Interface (CLI), and Hypertext Transfer Protocol (HTTP) implementations."""

from __future__ import annotations

import errno
import http.client
import json
import os
import re
import subprocess
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .contracts import (
    RateLimitError,
    coerce_text,
    is_rate_limited,
    resolve_cli_binary,
)
from .process_tree import run_tree

_DEFAULT_CLAUDE_MODEL = "haiku"
_DEFAULT_AGY_MODEL = "Gemini 4 Hydrogen (Low)"
_DEFAULT_LOCAL_MODEL = "default"
_DEFAULT_TIMEOUT_SECONDS = 120
_DEFAULT_JUDGE_MODELS = {
    "claude": _DEFAULT_CLAUDE_MODEL,
    "agy": _DEFAULT_AGY_MODEL,
    "local": _DEFAULT_LOCAL_MODEL,
}
_PROVIDER_ERROR_RE = re.compile(r"API Error: (\d{3})(?!\d)")


class JudgeError(RuntimeError):
    """Base error raised for LLM judge backend failures."""


class MissingJudgeBinaryError(JudgeError):
    """Raised when a required judge CLI binary cannot be located."""


@dataclass(frozen=True)
class JudgeVote:
    """Single binary vote returned by an LLM judge backend."""

    passed: bool
    raw_output: str = ""
    error: str = ""


class JudgeBackend(ABC):
    """Abstract base class for LLM judge backends."""

    name: str

    @abstractmethod
    def check_available(self) -> Path | str:
        """Return the resolved path or sanitized URL for the judge, or raise."""
        raise NotImplementedError

    @abstractmethod
    def vote(self, criteria: str, subject: str) -> JudgeVote:
        """Evaluate subject against criteria and return a JudgeVote."""
        raise NotImplementedError


def default_judge_model(name: str) -> str:
    """Return the default model name for the named judge backend."""
    if name not in _DEFAULT_JUDGE_MODELS:
        raise ValueError(f"unsupported judge backend: {name!r}")
    return _DEFAULT_JUDGE_MODELS[name]


def sanitize_judge_url(url: str) -> str:
    """Redact userinfo, query, and fragment components from a judge Uniform Resource Locator (URL)."""
    cleaned = url.strip()
    if not cleaned:
        raise JudgeError("local judge URL must not be empty")
    try:
        parts = urllib.parse.urlsplit(cleaned)
        port = parts.port
    except ValueError as exc:
        raise JudgeError("invalid local judge URL") from exc
    scheme = parts.scheme.lower()
    if scheme not in ("http", "https"):
        raise JudgeError("unsupported or missing local judge URL scheme")
    host = parts.hostname
    if not host:
        raise JudgeError("local judge URL must include a hostname")
    host_part = f"[{host}]" if ":" in host else host
    netloc = f"{host_part}:{port}" if port is not None else host_part
    path = parts.path.rstrip("/")
    return urllib.parse.urlunsplit((scheme, netloc, path, "", ""))


def resolve_local_judge_url(base_url: str | None = None) -> str:
    """Resolve and validate the base URL for the local HTTP judge backend."""
    if base_url is not None:
        raw_url = base_url.strip()
        if not raw_url:
            raise JudgeError("local judge base URL must not be empty")
        return sanitize_judge_url(raw_url)
    raw_url = os.environ.get("EVAL_JUDGE_URL", "").strip()
    if not raw_url:
        raise JudgeError(
            "EVAL_JUDGE_URL is not set; pass base_url or set EVAL_JUDGE_URL for the local judge"
        )
    return sanitize_judge_url(raw_url)


def _build_judge_prompt(criteria: str, subject: str) -> str:
    """Format the evaluation prompt instructing the judge to output PASS or FAIL."""
    return (
        "You are a strict binary eval grader. Evaluate the subject against the criteria.\n"
        "Respond with a single word on its own line: PASS or FAIL.\n\n"
        f"Criteria:\n{criteria}\n\n"
        f"Subject:\n{subject}\n"
    )


def _build_sanitized_env(home_dir: Path | None = None) -> dict[str, str]:
    """Build a child environment with ANTHROPIC_API_KEY stripped and optional HOME override."""
    env = dict(os.environ)
    env.pop("ANTHROPIC_API_KEY", None)
    if home_dir is not None:
        env["HOME"] = str(home_dir)
    return env


def _provider_error_status(text: str) -> int | None:
    """Return the first provider HTTP status of 400 or more printed as an API Error, or None."""
    for match in _PROVIDER_ERROR_RE.finditer(text):
        status = int(match.group(1))
        if status >= 400:
            return status
    return None


def _parse_verdict(stdout_text: str, provider_status: int | None = None) -> JudgeVote:
    """Parse a strict standalone PASS/FAIL verdict line from judge stdout.

    A provider error status replaces the output text in the recorded error.
    """
    verdicts = {
        line.strip().upper()
        for line in stdout_text.splitlines()
        if line.strip().upper() in ("PASS", "FAIL")
    }
    if verdicts == {"PASS"}:
        return JudgeVote(passed=True, raw_output=stdout_text)
    if verdicts == {"FAIL"}:
        return JudgeVote(passed=False, raw_output=stdout_text)
    return JudgeVote(
        passed=False,
        raw_output=stdout_text,
        error=(
            f"malformed judge output: provider error {provider_status}"
            if provider_status is not None
            else f"malformed judge output: {stdout_text!r}"
        ),
    )


def _run_judge_subprocess(
    judge_name: str,
    cmd: list[str],
    env: dict[str, str],
    timeout_seconds: int,
    cwd: Path | None = None,
    stdin_text: str | None = None,
) -> JudgeVote:
    """Execute a judge CLI command, handling timeouts, E2BIG, rate limits, and verdict parsing."""
    stdin_kwargs: dict[str, Any] = (
        {"input": stdin_text}
        if stdin_text is not None
        else {"stdin": subprocess.DEVNULL}
    )
    try:
        proc = run_tree(
            cmd,
            cwd=cwd,
            env=env,
            timeout=timeout_seconds,
            **stdin_kwargs,
        )
    except subprocess.TimeoutExpired as exc:
        return JudgeVote(
            passed=False,
            raw_output=coerce_text(exc.stdout),
            error=f"{judge_name} judge subprocess timed out after {timeout_seconds}s",
        )
    except OSError as exc:
        if exc.errno == errno.E2BIG:
            return JudgeVote(
                passed=False,
                raw_output="",
                error=f"{judge_name} judge prompt exceeded OS argument limit (E2BIG): {exc}",
            )
        raise JudgeError(f"failed to execute {judge_name} judge binary: {exc}") from exc

    stdout_text = proc.stdout or ""
    stderr_text = proc.stderr or ""
    combined = f"{stdout_text}\n{stderr_text}"
    if is_rate_limited(combined):
        raise RateLimitError(f"{judge_name} judge rate limit encountered")

    provider_status = _provider_error_status(combined)
    if proc.returncode != 0:
        if provider_status is not None:
            detail = f"provider error {provider_status}"
        else:
            detail = stderr_text.strip() or stdout_text.strip() or "no output"
        return JudgeVote(
            passed=False,
            raw_output=stdout_text,
            error=f"{judge_name} judge exited with status {proc.returncode}: {detail}",
        )

    return _parse_verdict(stdout_text, provider_status)


class _CliJudgeBase(JudgeBackend):
    """Shared CLI configuration and binary resolution for subprocess judge backends."""

    def __init__(
        self,
        model: str | None = None,
        timeout_seconds: int = _DEFAULT_TIMEOUT_SECONDS,
        binary_path: str | None = None,
    ) -> None:
        """Initialize common CLI judge settings."""
        self.model = model
        self.timeout_seconds = timeout_seconds
        self.binary_path = binary_path

    def check_available(self) -> Path:
        """Return the resolved path to this judge's CLI binary."""
        return resolve_cli_binary(self.name, self.binary_path, MissingJudgeBinaryError)


class ClaudeCliJudge(_CliJudgeBase):
    """LLM judge backend backed by the Claude Code CLI."""

    name = "claude"

    def vote(self, criteria: str, subject: str) -> JudgeVote:
        """Evaluate subject against criteria using the Claude Code CLI."""
        binary = self.check_available()
        judge_prompt = _build_judge_prompt(criteria, subject)
        cmd = [
            str(binary),
            "-p",
            "--model",
            self.model or _DEFAULT_CLAUDE_MODEL,
            "--no-session-persistence",
            "--output-format",
            "text",
        ]
        env = _build_sanitized_env()
        return _run_judge_subprocess(
            self.name,
            cmd,
            env,
            self.timeout_seconds,
            stdin_text=judge_prompt,
        )


class AgyCliJudge(_CliJudgeBase):
    """LLM judge backend backed by the Antigravity CLI."""

    name = "agy"

    def __init__(
        self,
        model: str | None = None,
        timeout_seconds: int = _DEFAULT_TIMEOUT_SECONDS,
        binary_path: str | None = None,
        host_home: Path | None = None,
    ) -> None:
        """Initialize the Antigravity CLI judge configuration."""
        super().__init__(
            model=model,
            timeout_seconds=timeout_seconds,
            binary_path=binary_path,
        )
        self.host_home = host_home

    def vote(self, criteria: str, subject: str) -> JudgeVote:
        """Evaluate subject against criteria using the Antigravity CLI.

        agy text mode requires -p=<prompt> on argv; oversized prompts hitting
        E2BIG return a structured failed JudgeVote rather than crashing the eval batch.
        """
        binary = self.check_available()
        judge_prompt = _build_judge_prompt(criteria, subject)
        cmd = [
            str(binary),
            "--output-format",
            "text",
            "--mode",
            "auto",
            "--print-timeout",
            f"{self.timeout_seconds}s",
            "--model",
            self.model or _DEFAULT_AGY_MODEL,
            f"-p={judge_prompt}",
        ]
        host_home = self.host_home if self.host_home is not None else Path.home()
        auth_src = host_home / ".gemini" / "antigravity-cli"

        with tempfile.TemporaryDirectory(prefix="eval-agy-judge-") as tmp_home:
            tmp_home_path = Path(tmp_home)
            gemini_dir = tmp_home_path / ".gemini"
            (gemini_dir / "config").mkdir(parents=True, exist_ok=True)
            if auth_src.exists():
                (gemini_dir / "antigravity-cli").symlink_to(
                    auth_src,
                    target_is_directory=auth_src.is_dir(),
                )
            env = _build_sanitized_env(home_dir=tmp_home_path)
            return _run_judge_subprocess(
                self.name,
                cmd,
                env,
                self.timeout_seconds,
                cwd=tmp_home_path,
            )


class _LocalHttpRequestError(Exception):
    """Internal error carrying a sanitized failure message for local HTTP calls."""


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Redirect handler that rejects HTTP 3xx responses instead of following them."""

    def http_error_302(
        self,
        req: urllib.request.Request,
        fp: Any,
        code: int,
        msg: str,
        headers: Any,
    ) -> Any:
        """Raise HTTPError directly so 3xx responses fail before Location parsing."""
        raise urllib.error.HTTPError(req.full_url, code, msg, headers, fp)

    http_error_301 = http_error_303 = http_error_307 = http_error_308 = http_error_302


def _local_endpoint_base(sanitized_base: str) -> str:
    """Strip at most one trailing '/v1' segment from a sanitized base URL."""
    parts = urllib.parse.urlsplit(sanitized_base)
    if parts.path.endswith("/v1"):
        trimmed_path = parts.path[: -len("/v1")]
        return urllib.parse.urlunsplit(
            (parts.scheme, parts.netloc, trimmed_path, parts.query, parts.fragment)
        )
    return sanitized_base


def _format_local_http_error(
    sanitized_base: str,
    exc: BaseException,
    timeout_seconds: int,
) -> str:
    """Format a sanitized error message for a failed local HTTP request."""
    cause = exc.reason if isinstance(exc, urllib.error.URLError) else exc
    if isinstance(cause, TimeoutError):
        return f"local judge at {sanitized_base} timed out after {timeout_seconds}s"
    if isinstance(cause, OSError):
        detail = cause.strerror or type(cause).__name__
        return f"local judge at {sanitized_base} failed: {detail}"
    return f"local judge at {sanitized_base} failed: {type(cause).__name__}"


def _send_local_http_request(
    sanitized_base: str,
    request: urllib.request.Request,
    timeout_seconds: int,
    read_body: bool,
) -> bytes:
    """Send a local HTTP request bypassing proxies and returning the response body."""
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        _NoRedirectHandler(),
    )
    try:
        with opener.open(request, timeout=timeout_seconds) as resp:
            status = int(resp.status)
            if status != 200:
                raise _LocalHttpRequestError(
                    f"local judge at {sanitized_base} returned HTTP {status}"
                )
            return resp.read() if read_body else b""
    except urllib.error.HTTPError as exc:
        exc.close()
        raise _LocalHttpRequestError(
            f"local judge at {sanitized_base} returned HTTP {exc.code}"
        ) from exc
    except (
        urllib.error.URLError,
        TimeoutError,
        http.client.HTTPException,
        OSError,
    ) as exc:
        raise _LocalHttpRequestError(
            _format_local_http_error(sanitized_base, exc, timeout_seconds)
        ) from exc


def _malformed_local_vote(
    sanitized_base: str,
    raw_output: str,
    detail: str,
) -> JudgeVote:
    """Build a failed JudgeVote for a malformed local HTTP response payload."""
    return JudgeVote(
        passed=False,
        raw_output=raw_output,
        error=f"local judge at {sanitized_base} returned malformed response: {detail}",
    )


def _parse_local_chat_completion(sanitized_base: str, raw_bytes: bytes) -> JudgeVote:
    """Validate an OpenAI-compatible chat completion JSON payload and parse its verdict."""
    try:
        body_text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        return JudgeVote(
            passed=False,
            error=f"local judge at {sanitized_base} returned non-UTF-8 response: {exc}",
        )
    try:
        data = json.loads(body_text)
    except json.JSONDecodeError as exc:
        return JudgeVote(
            passed=False,
            raw_output=body_text,
            error=f"local judge at {sanitized_base} returned invalid JSON: {exc}",
        )
    if not isinstance(data, dict):
        return _malformed_local_vote(sanitized_base, body_text, "expected JSON object")
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices:
        return _malformed_local_vote(sanitized_base, body_text, "missing choices")
    first_choice = choices[0]
    if not isinstance(first_choice, dict):
        return _malformed_local_vote(sanitized_base, body_text, "invalid choice entry")
    message = first_choice.get("message")
    if not isinstance(message, dict):
        return _malformed_local_vote(sanitized_base, body_text, "missing message")
    content = message.get("content")
    if not isinstance(content, str):
        return _malformed_local_vote(sanitized_base, body_text, "missing text content")
    return _parse_verdict(content)


class LocalHttpJudge(JudgeBackend):
    """LLM judge backend backed by a local OpenAI-compatible HTTP endpoint."""

    name = "local"

    def __init__(
        self,
        model: str | None = None,
        timeout_seconds: int = _DEFAULT_TIMEOUT_SECONDS,
        base_url: str | None = None,
    ) -> None:
        """Initialize immutable local HTTP judge configuration."""
        self.model = model
        self.timeout_seconds = timeout_seconds
        self.base_url = base_url

    def check_available(self) -> str:
        """Verify the local HTTP endpoint is reachable and return its sanitized URL."""
        sanitized_base = resolve_local_judge_url(self.base_url)
        request = urllib.request.Request(
            f"{_local_endpoint_base(sanitized_base)}/v1/models",
            headers={"Accept": "application/json"},
            method="GET",
        )
        try:
            _send_local_http_request(
                sanitized_base,
                request,
                self.timeout_seconds,
                read_body=False,
            )
        except _LocalHttpRequestError as exc:
            raise JudgeError(str(exc)) from exc
        return sanitized_base

    def vote(self, criteria: str, subject: str) -> JudgeVote:
        """Evaluate subject against criteria via the local HTTP endpoint."""
        sanitized_base = resolve_local_judge_url(self.base_url)
        judge_prompt = _build_judge_prompt(criteria, subject)
        payload = {
            "model": self.model or _DEFAULT_LOCAL_MODEL,
            "messages": [{"role": "user", "content": judge_prompt}],
            "temperature": 0,
        }
        request = urllib.request.Request(
            f"{_local_endpoint_base(sanitized_base)}/v1/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST",
        )
        try:
            raw_bytes = _send_local_http_request(
                sanitized_base,
                request,
                self.timeout_seconds,
                read_body=True,
            )
        except _LocalHttpRequestError as exc:
            return JudgeVote(passed=False, error=str(exc))
        return _parse_local_chat_completion(sanitized_base, raw_bytes)


_JUDGE_CLASSES: dict[str, type[_CliJudgeBase]] = {
    "claude": ClaudeCliJudge,
    "agy": AgyCliJudge,
}


def get_judge(
    name: str,
    model: str | None = None,
    timeout_seconds: int = _DEFAULT_TIMEOUT_SECONDS,
    binary_path: str | None = None,
    base_url: str | None = None,
) -> JudgeBackend | None:
    """Resolve and construct a judge backend by name, or return None."""
    if name == "none":
        return None
    if name == "local":
        return LocalHttpJudge(
            model=model,
            timeout_seconds=timeout_seconds,
            base_url=base_url,
        )
    judge_cls = _JUDGE_CLASSES.get(name)
    if judge_cls is None:
        raise ValueError(f"unsupported judge backend: {name!r}")
    return judge_cls(
        model=model,
        timeout_seconds=timeout_seconds,
        binary_path=binary_path,
    )
