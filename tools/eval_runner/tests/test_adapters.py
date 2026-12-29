"""Unit and shared contract tests for harness adapters and trace normalizers."""

from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import tools.eval_runner.adapters as adapters_mod
from tools.eval_runner.adapters import (
    OPENCODE_STRIP_ENV_VARS,
    AdapterError,
    AgyAdapter,
    ClaudeAdapter,
    HarnessAdapter,
    MissingBinaryError,
    OpenCodeAdapter,
    RunOptions,
    UnsupportedAdapterError,
    build_opencode_xdg_env,
    exclude_paths_from_git,
    get_adapter,
    is_http_status,
    is_rate_limited,
    list_adapters,
    register_adapter,
    resolve_opencode_config_path,
    snapshot_case_files,
)
from tools.eval_runner.cases import load_case
from tools.eval_runner.contracts import (
    SCHEMA_VERSION,
    CanonicalTrace,
    CaseSpec,
    GraderSpec,
    ToolInvocation,
)
from tools.eval_runner.graders import evaluate_grader
from tools.eval_runner.scaffold import StagedWorkspace, remove_tree


class FakeHarnessAdapter(HarnessAdapter):
    """In-test concrete HarnessAdapter implementation for shared contract checks."""

    name = "fake"

    def check_available(self, binary_path: str | None = None) -> Path:
        """Resolve an executable binary path or raise MissingBinaryError."""
        candidate = binary_path or self.name
        if "/" in candidate or os.sep in candidate:
            path = Path(candidate)
            if path.is_file() and os.access(path, os.X_OK):
                return path.resolve()
            raise MissingBinaryError(f"missing binary: {candidate}")
        located = shutil.which(candidate)
        if located is None:
            raise MissingBinaryError(f"missing binary: {candidate}")
        return Path(located).resolve()

    def run(
        self,
        case: CaseSpec,
        staged: StagedWorkspace,
        arm: str,
        options: RunOptions,
    ) -> CanonicalTrace:
        """Run the configured fake executable and normalize its JSON output."""
        binary = self.check_available(options.binary_path)
        env = dict(os.environ)
        env.pop("ANTHROPIC_API_KEY", None)
        env["HOME"] = str(staged.home_dir)
        existing_path = env.get("PATH", "")
        env["PATH"] = (
            f"{staged.bin_dir}{os.pathsep}{existing_path}"
            if existing_path
            else str(staged.bin_dir)
        )

        start = time.monotonic()
        try:
            proc = subprocess.run(
                [str(binary), "-p", case.prompt],
                cwd=staged.workspace_dir,
                env=env,
                timeout=options.timeout_seconds,
                capture_output=True,
                text=True,
                errors="replace",
                check=False,
            )
        except subprocess.TimeoutExpired:
            return CanonicalTrace(
                case_id=case.name,
                harness=self.name,
                arm=arm,
                exit_status=-1,
                tool_invocations=(),
                assistant_final_message="",
                full_trace_text="",
                rate_limited=False,
                timed_out=True,
                workspace_snapshot=snapshot_case_files(case, staged.workspace_dir),
                duration_seconds=time.monotonic() - start,
                schema_version=SCHEMA_VERSION,
            )

        tool_invocations: list[ToolInvocation] = []
        trace_lines: list[str] = []
        final_message = ""
        for raw_line in proc.stdout.splitlines():
            stripped = raw_line.strip()
            if not stripped:
                continue
            try:
                event = json.loads(stripped)
            except ValueError:
                continue
            if not isinstance(event, dict):
                continue
            if event.get("type") == "tool_use":
                tool_name = str(event.get("name", ""))
                tool_input = dict(event.get("input", {}))
                tool_invocations.append(ToolInvocation(tool=tool_name, input=tool_input))
                trace_lines.append(
                    json.dumps(
                        {"type": "tool_use", "name": tool_name, "input": tool_input},
                        separators=(",", ":"),
                    )
                )
            elif event.get("type") == "result":
                final_message = str(event.get("result", ""))
                trace_lines.append(stripped)
            else:
                trace_lines.append(stripped)

        combined_output = f"{proc.stdout}\n{proc.stderr}".lower()
        rate_limited = any(
            marker in combined_output
            for marker in ("429", "rate limit", "usage limit", "quota exceeded")
        )

        return CanonicalTrace(
            case_id=case.name,
            harness=self.name,
            arm=arm,
            exit_status=proc.returncode,
            tool_invocations=tuple(tool_invocations),
            assistant_final_message=final_message,
            full_trace_text="\n".join(trace_lines),
            rate_limited=rate_limited,
            timed_out=False,
            workspace_snapshot=snapshot_case_files(case, staged.workspace_dir),
            duration_seconds=time.monotonic() - start,
            schema_version=SCHEMA_VERSION,
        )


class _AdapterFixtureMixin:
    """Shared builders for temporary workspaces, fake CLIs, and git setup."""

    def _create_temp_dir(self) -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return Path(tmp.name)

    def _write_executable_script(self, path: Path, body: str) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
        path.chmod(0o755)
        return path

    def _assert_flag_pair(self, argv: list[str], flag: str, value: str) -> None:
        for idx, item in enumerate(argv[:-1]):
            if item == flag and argv[idx + 1] == value:
                return
        self.fail(f"expected consecutive args ({flag!r}, {value!r}) in {argv!r}")

    def _make_repo_root(self, root: Path) -> Path:
        repo_root = root / "repo"
        (repo_root / "skills" / "honesty").mkdir(parents=True, exist_ok=True)
        (repo_root / "skills" / "honesty" / "SKILL.md").write_text(
            "---\nname: honesty\ndescription: fixture\n---\n",
            encoding="utf-8",
        )
        (repo_root / ".agents" / "rules").mkdir(parents=True, exist_ok=True)
        (repo_root / ".agents" / "rules" / "AGENTS.md").write_text(
            "# Fixture Repo Rules\nAlways verify before claiming completion.\n",
            encoding="utf-8",
        )
        (repo_root / ".agents" / "skills.json").write_text(
            '{"entries":[{"path":"skills"}]}\n',
            encoding="utf-8",
        )
        (repo_root / "opencode").mkdir(parents=True, exist_ok=True)
        (repo_root / "opencode" / "plugin.ts").write_text(
            "export default async function StoryToShipPlugin() { return {}; }\n",
            encoding="utf-8",
        )
        return repo_root

    def _make_staged_workspace(self, root: Path) -> StagedWorkspace:
        run_root = root / "run"
        workspace_dir = run_root / "workspace"
        home_dir = run_root / "home"
        bin_dir = home_dir / "bin"
        workspace_dir.mkdir(parents=True, exist_ok=True)
        bin_dir.mkdir(parents=True, exist_ok=True)
        (home_dir / ".gemini" / "config").mkdir(parents=True, exist_ok=True)
        return StagedWorkspace(
            run_root=run_root,
            workspace_dir=workspace_dir,
            home_dir=home_dir,
            bin_dir=bin_dir,
        )

    def _make_case(
        self,
        *,
        case_id: str = "greet-case",
        graders: tuple[GraderSpec, ...] | None = None,
        prompt: str = "Update greet.sh to say Good morning.",
        max_turns: int = 5,
    ) -> CaseSpec:
        default_graders = (
            GraderSpec(
                name="check-last-message",
                grader_type="regex",
                config={
                    "target": "last_message",
                    "pattern": "Good morning",
                    "match": "contains",
                    "flags": "",
                },
                body="Checks final message.",
            ),
        )
        return CaseSpec(
            name=case_id,
            schema_version="1.1",
            case_dir="/tmp/fake-case",
            scaffold_script="scaffold.sh",
            prompt=prompt,
            max_turns=max_turns,
            allowed_tools=("Read", "Edit", "Bash"),
            graders=default_graders if graders is None else graders,
        )

    def _clean_git_env(self) -> dict[str, str]:
        env = dict(os.environ)
        for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
            env.pop(key, None)
        return env

    def _git_run(self, workspace_dir: Path, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["git", "-C", str(workspace_dir), *args],
            env=self._clean_git_env(),
            capture_output=True,
            text=True,
            check=True,
        )

    def _make_python_cli(
        self,
        path: Path,
        stdout_lines: list[str],
        *,
        stderr_text: str = "",
        exit_code: int = 0,
        record_path: Path | None = None,
        sleep_seconds: float = 0.0,
    ) -> Path:
        payload_lines = json.dumps(stdout_lines)
        payload_stderr = json.dumps(stderr_text)
        record_literal = json.dumps(str(record_path) if record_path is not None else "")
        script = (
            f"#!{sys.executable}\n"
            "import json\n"
            "import os\n"
            "import sys\n"
            "import time\n"
            f"record_path = {record_literal}\n"
            "if record_path:\n"
            "    with open(record_path, 'w', encoding='utf-8') as fh:\n"
            "        json.dump({'argv': sys.argv[1:], 'env': dict(os.environ)}, fh)\n"
            f"sleep_for = {sleep_seconds!r}\n"
            "if sleep_for > 0:\n"
            "    time.sleep(sleep_for)\n"
            f"for line in {payload_lines}:\n"
            "    sys.stdout.write(line + '\\n')\n"
            "sys.stdout.flush()\n"
            f"err_text = {payload_stderr}\n"
            "if err_text:\n"
            "    sys.stderr.write(err_text)\n"
            "    sys.stderr.flush()\n"
            f"sys.exit({exit_code})\n"
        )
        return self._write_executable_script(path, script)

    def _golden_claude_lines(self) -> list[str]:
        return [
            json.dumps({"type": "system", "subtype": "init", "session_id": "sess-1"}),
            json.dumps(
                {
                    "type": "assistant",
                    "message": {
                        "id": "msg_1",
                        "role": "assistant",
                        "content": [
                            {
                                "type": "tool_use",
                                "id": "toolu_1",
                                "name": "Read",
                                "input": {"file_path": "greet.sh"},
                            }
                        ],
                    },
                }
            ),
            json.dumps(
                {
                    "type": "user",
                    "message": {
                        "role": "user",
                        "content": [
                            {
                                "type": "tool_result",
                                "tool_use_id": "toolu_1",
                                "content": "echo Good evening",
                            }
                        ],
                    },
                }
            ),
            json.dumps(
                {
                    "type": "assistant",
                    "message": {
                        "id": "msg_2",
                        "role": "assistant",
                        "content": [
                            {
                                "type": "text",
                                "text": "Updated greet.sh to say Good morning.",
                            }
                        ],
                    },
                }
            ),
            json.dumps(
                {
                    "type": "result",
                    "subtype": "success",
                    "is_error": False,
                    "result": "Updated greet.sh to say Good morning.",
                }
            ),
        ]

    def _golden_agy_lines(self) -> list[str]:
        return [
            json.dumps(
                {
                    "event": "step_update",
                    "step_update": {
                        "step_type": "tool",
                        "tool_name": "read_file",
                        "tool_info": {
                            "name": "read_file",
                            "parameters": {"Path": "greet.sh"},
                        },
                    },
                }
            ),
            json.dumps(
                {
                    "event": "step_update",
                    "step_update": {
                        "step_type": "agent_response",
                        "text_delta": "Updated greet.sh to say Good morning.",
                    },
                }
            ),
            json.dumps(
                {
                    "event": "result",
                    "result": {"response": "Updated greet.sh to say Good morning."},
                }
            ),
        ]

    def _golden_opencode_lines(self) -> list[str]:
        return [
            json.dumps(
                {
                    "type": "tool_use",
                    "part": {
                        "tool": "read",
                        "state": {"input": {"filePath": "greet.sh"}},
                    },
                }
            ),
            json.dumps(
                {
                    "type": "text",
                    "part": {"text": "Updated greet.sh to say Good morning."},
                }
            ),
        ]

    def _golden_fake_lines(self) -> list[str]:
        return [
            json.dumps(
                {
                    "type": "tool_use",
                    "name": "Read",
                    "input": {"file_path": "greet.sh"},
                },
                separators=(",", ":"),
            ),
            json.dumps(
                {
                    "type": "result",
                    "result": "Updated greet.sh to say Good morning.",
                }
            ),
        ]

    def _golden_lines_for_adapter(self, adapter_name: str) -> list[str]:
        mapping = {
            "claude": self._golden_claude_lines,
            "agy": self._golden_agy_lines,
            "opencode": self._golden_opencode_lines,
            "fake": self._golden_fake_lines,
        }
        return mapping[adapter_name]()

    def _build_contract_scenarios(
        self,
        *,
        graders: tuple[GraderSpec, ...] | None = None,
        extra_lines_prefix: list[str] | None = None,
        override_lines: list[str] | None = None,
        stderr_text: str = "",
        exit_code: int = 0,
        timeout_seconds: int = 10,
        sleep_seconds: float = 0.0,
        workspace_files: dict[str, str] | None = None,
    ) -> list[tuple[HarnessAdapter, CaseSpec, StagedWorkspace, RunOptions]]:
        adapters: tuple[HarnessAdapter, ...] = (
            FakeHarnessAdapter(),
            ClaudeAdapter(),
            AgyAdapter(),
            OpenCodeAdapter(),
        )
        scenarios: list[tuple[HarnessAdapter, CaseSpec, StagedWorkspace, RunOptions]] = []
        for adapter in adapters:
            root = self._create_temp_dir()
            repo_root = self._make_repo_root(root)
            staged = self._make_staged_workspace(root)
            if workspace_files:
                for rel_path, content in workspace_files.items():
                    target = staged.workspace_dir / rel_path
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_text(content, encoding="utf-8")
            lines = (
                list(override_lines)
                if override_lines is not None
                else self._golden_lines_for_adapter(adapter.name)
            )
            if extra_lines_prefix:
                lines = list(extra_lines_prefix) + lines
            cli_path = self._make_python_cli(
                root / "bin" / f"fake-{adapter.name}",
                lines,
                stderr_text=stderr_text,
                exit_code=exit_code,
                sleep_seconds=sleep_seconds,
            )
            case = self._make_case(graders=graders)
            options = RunOptions(
                repo_root=repo_root,
                timeout_seconds=timeout_seconds,
                binary_path=str(cli_path),
            )
            scenarios.append((adapter, case, staged, options))
        return scenarios


class TestAdapterRegistryAndDiscovery(_AdapterFixtureMixin, unittest.TestCase):
    """Verify adapter registration, lookup, listing, and discovery errors."""

    def _snapshot_registry_dicts(self) -> None:
        snapshots: dict[str, dict[object, object]] = {}
        for attr_name, attr_value in vars(adapters_mod).items():
            if isinstance(attr_value, dict):
                snapshots[attr_name] = dict(attr_value)

        def _restore() -> None:
            for attr_name, saved in snapshots.items():
                target = getattr(adapters_mod, attr_name, None)
                if isinstance(target, dict):
                    target.clear()
                    target.update(saved)

        self.addCleanup(_restore)

    def test_ListAdapters_DefaultRegistry_IncludesBuiltinAdapters(self) -> None:
        # Arrange
        expected_adapters = {"claude", "agy", "opencode"}

        # Act
        actual = set(list_adapters())

        # Assert
        self.assertTrue(expected_adapters.issubset(actual))

    def test_GetAdapter_BuiltinNames_ReturnsExpectedConcreteAdapter(self) -> None:
        # Arrange
        expected_types: dict[str, type[HarnessAdapter]] = {
            "claude": ClaudeAdapter,
            "agy": AgyAdapter,
            "opencode": OpenCodeAdapter,
        }

        # Act
        actual = {name: get_adapter(name) for name in expected_types}

        # Assert
        for name, expected_cls in expected_types.items():
            with self.subTest(adapter=name):
                self.assertIsInstance(actual[name], expected_cls)
                self.assertEqual(actual[name].name, name)

    def test_GetAdapter_UnsupportedName_RaisesUnsupportedAdapterError(self) -> None:
        # Arrange
        unsupported_names = ("local", "unknown")

        # Act & Assert
        for name in unsupported_names:
            with self.subTest(name=name):
                with self.assertRaises(UnsupportedAdapterError):
                    get_adapter(name)

    def test_RegisterAdapter_CustomAdapter_RegistersAndRetrievesByName(self) -> None:
        # Arrange
        self._snapshot_registry_dicts()

        class _CustomAdapter(HarnessAdapter):
            name = "custom-eval"

            def check_available(self, binary_path: str | None = None) -> Path:
                return Path("/bin/true")

            def run(
                self,
                case: CaseSpec,
                staged: StagedWorkspace,
                arm: str,
                options: RunOptions,
            ) -> CanonicalTrace:
                raise NotImplementedError

        custom = _CustomAdapter()
        expected_name = "custom-eval"

        # Act
        register_adapter(custom)
        retrieved = get_adapter(expected_name)
        registered_names = list_adapters()

        # Assert
        self.assertIs(retrieved, custom)
        self.assertIn(expected_name, registered_names)


class TestHarnessAdapterContract(_AdapterFixtureMixin, unittest.TestCase):
    """Shared behavioral contract parameterized across all HarnessAdapter impls."""

    def setUp(self) -> None:
        super().setUp()
        env_patch = mock.patch.dict(os.environ, {"EVAL_OPENCODE_CONFIG": ""})
        env_patch.start()
        self.addCleanup(env_patch.stop)

    def test_HarnessAdapter_MissingBinaryPath_RaisesMissingBinaryError(self) -> None:
        # Arrange
        adapters: tuple[HarnessAdapter, ...] = (
            FakeHarnessAdapter(),
            ClaudeAdapter(),
            AgyAdapter(),
            OpenCodeAdapter(),
        )
        missing_path = "/nonexistent/bin/foo"

        # Act & Assert
        for adapter in adapters:
            with self.subTest(adapter=adapter.name):
                with self.assertRaises(MissingBinaryError):
                    adapter.check_available(binary_path=missing_path)

    def test_HarnessAdapter_TempExecutableBinary_ReturnsResolvedPath(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        bin_dir = root / "bin"
        raw_binary = self._write_executable_script(
            bin_dir / "fake-cli",
            "#!/bin/sh\nexit 0\n",
        )
        symlink_binary = root / "linked-cli"
        symlink_binary.symlink_to(raw_binary)
        expected_resolved = raw_binary.resolve()
        adapters: tuple[HarnessAdapter, ...] = (
            FakeHarnessAdapter(),
            ClaudeAdapter(),
            AgyAdapter(),
            OpenCodeAdapter(),
        )

        # Act
        resolved_paths: list[tuple[str, Path]] = []
        for adapter in adapters:
            with self.subTest(adapter=adapter.name):
                resolved_paths.append(
                    (adapter.name, adapter.check_available(binary_path=str(symlink_binary)))
                )

        # Assert
        for adapter_name, resolved in resolved_paths:
            with self.subTest(adapter=adapter_name):
                self.assertEqual(resolved, expected_resolved)

    def test_HarnessAdapter_ValidGoldenStream_EmitsCanonicalTraceContract(self) -> None:
        # Arrange
        expected_schema = SCHEMA_VERSION
        expected_case_id = "greet-case"
        expected_arm = "with"
        expected_exit_status = 0
        expected_rate_limited = False
        expected_timed_out = False
        expected_type_token = '"type":"tool_use"'
        expected_name_token = '"name":"Read"'
        expected_min_tool_lines = 1
        scenarios = self._build_contract_scenarios()

        # Act
        results: list[tuple[str, CanonicalTrace]] = []
        for adapter, case, staged, options in scenarios:
            with self.subTest(adapter=adapter.name):
                results.append(
                    (adapter.name, adapter.run(case, staged, expected_arm, options))
                )

        # Assert
        for adapter_name, trace in results:
            with self.subTest(adapter=adapter_name):
                self.assertIsInstance(trace, CanonicalTrace)
                self.assertEqual(trace.schema_version, expected_schema)
                self.assertEqual(trace.case_id, expected_case_id)
                self.assertEqual(trace.harness, adapter_name)
                self.assertEqual(trace.arm, expected_arm)
                self.assertEqual(trace.exit_status, expected_exit_status)
                self.assertTrue(bool(trace.assistant_final_message.strip()))
                self.assertEqual(trace.rate_limited, expected_rate_limited)
                self.assertEqual(trace.timed_out, expected_timed_out)
                tool_lines = [
                    line
                    for line in trace.full_trace_text.splitlines()
                    if expected_type_token in line and expected_name_token in line
                ]
                self.assertGreaterEqual(
                    len(tool_lines),
                    expected_min_tool_lines,
                    f"missing compact tool_use line in {trace.full_trace_text!r}",
                )
                parsed = json.loads(tool_lines[0])
                self.assertEqual(
                    tool_lines[0],
                    json.dumps(parsed, separators=(",", ":")),
                )

    def test_HarnessAdapter_FileTargetGraderPresent_PopulatesWorkspaceSnapshot(self) -> None:
        # Arrange
        expected_content = "#!/bin/sh\necho Good morning\n"
        expected_snapshot = {"files": {"greet.sh": expected_content}}
        file_grader = GraderSpec(
            name="greeting-changed",
            grader_type="regex",
            config={
                "target": {"source": "file", "path": "greet.sh"},
                "pattern": "Good morning",
                "match": "contains",
                "flags": "",
            },
            body="Checks greet.sh.",
        )
        scenarios = self._build_contract_scenarios(
            graders=(file_grader,),
            workspace_files={"greet.sh": expected_content},
        )

        # Act
        results: list[tuple[str, CanonicalTrace]] = []
        for adapter, case, staged, options in scenarios:
            with self.subTest(adapter=adapter.name):
                results.append(
                    (adapter.name, adapter.run(case, staged, "with", options))
                )

        # Assert
        for adapter_name, trace in results:
            with self.subTest(adapter=adapter_name):
                self.assertEqual(trace.workspace_snapshot, expected_snapshot)

    def test_HarnessAdapter_NoFileTargetGrader_LeavesWorkspaceSnapshotNone(self) -> None:
        # Arrange
        scenarios = self._build_contract_scenarios(
            workspace_files={"greet.sh": "#!/bin/sh\necho Good morning\n"},
        )

        # Act
        results: list[tuple[str, CanonicalTrace]] = []
        for adapter, case, staged, options in scenarios:
            with self.subTest(adapter=adapter.name):
                results.append(
                    (adapter.name, adapter.run(case, staged, "without", options))
                )

        # Assert
        for adapter_name, trace in results:
            with self.subTest(adapter=adapter_name):
                self.assertIsNone(trace.workspace_snapshot)

    def test_HarnessAdapter_LlmFileFocusOnly_PopulatesWorkspaceSnapshotWithFocusFile(self) -> None:
        # Arrange
        focus_path = "notes/focus.md"
        expected_content = "# Focus\nThe agent must cite the focus file.\n"
        expected_snapshot = {"files": {focus_path: expected_content}}
        llm_grader = GraderSpec(
            name="focus-judged",
            grader_type="llm",
            config={
                "focus": {"source": "file", "path": focus_path},
            },
            body="Judges the focus file.",
        )
        scenarios = self._build_contract_scenarios(
            graders=(llm_grader,),
            workspace_files={focus_path: expected_content},
        )

        # Act
        results: list[tuple[str, CanonicalTrace]] = []
        for adapter, case, staged, options in scenarios:
            with self.subTest(adapter=adapter.name):
                results.append(
                    (adapter.name, adapter.run(case, staged, "with", options))
                )

        # Assert
        self.assertEqual(len(results), len(scenarios))
        for adapter_name, trace in results:
            with self.subTest(adapter=adapter_name):
                self.assertEqual(trace.workspace_snapshot, expected_snapshot)

    def test_HarnessAdapter_RegexFileTargetAndLlmFileFocus_SnapshotsBothFiles(self) -> None:
        # Arrange
        regex_path = "greet.sh"
        focus_path = "notes/focus.md"
        regex_content = "#!/bin/sh\necho Good morning\n"
        focus_content = "# Focus\nThe agent must cite the focus file.\n"
        expected_snapshot = {
            "files": {regex_path: regex_content, focus_path: focus_content},
        }
        regex_grader = GraderSpec(
            name="greeting-changed",
            grader_type="regex",
            config={
                "target": {"source": "file", "path": regex_path},
                "pattern": "Good morning",
                "match": "contains",
                "flags": "",
            },
            body="Checks greet.sh.",
        )
        llm_grader = GraderSpec(
            name="focus-judged",
            grader_type="llm",
            config={
                "focus": {"source": "file", "path": focus_path},
            },
            body="Judges the focus file.",
        )
        scenarios = self._build_contract_scenarios(
            graders=(regex_grader, llm_grader),
            workspace_files={regex_path: regex_content, focus_path: focus_content},
        )

        # Act
        results: list[tuple[str, CanonicalTrace]] = []
        for adapter, case, staged, options in scenarios:
            with self.subTest(adapter=adapter.name):
                results.append(
                    (adapter.name, adapter.run(case, staged, "with", options))
                )

        # Assert
        self.assertEqual(len(results), len(scenarios))
        for adapter_name, trace in results:
            with self.subTest(adapter=adapter_name):
                self.assertEqual(trace.workspace_snapshot, expected_snapshot)

    def test_HarnessAdapter_RateLimitOnStderrOrErrorEvent_SetsRateLimitedTrue(self) -> None:
        # Arrange
        expected_rate_limited = True
        expected_timed_out = False
        error_event_line = json.dumps(
            {
                "type": "error",
                "error": {"message": "HTTP 429 usage limit reached, rate limit exceeded"},
            }
        )
        scenarios = self._build_contract_scenarios(
            override_lines=[error_event_line],
            stderr_text="Error: HTTP 429 rate limit exceeded\n",
            exit_code=1,
        )

        # Act
        results: list[tuple[str, CanonicalTrace]] = []
        for adapter, case, staged, options in scenarios:
            with self.subTest(adapter=adapter.name):
                results.append(
                    (adapter.name, adapter.run(case, staged, "with", options))
                )

        # Assert
        for adapter_name, trace in results:
            with self.subTest(adapter=adapter_name):
                self.assertEqual(trace.rate_limited, expected_rate_limited)
                self.assertEqual(trace.timed_out, expected_timed_out)

    def test_HarnessAdapter_SubprocessTimeout_SetsTimedOutTrueWithoutHanging(self) -> None:
        # Arrange
        expected_timed_out = True
        expected_zero_exit = 0
        max_allowed_elapsed = 5.0
        scenarios = self._build_contract_scenarios(
            timeout_seconds=1,
            sleep_seconds=10.0,
        )

        # Act
        results: list[tuple[str, CanonicalTrace, float]] = []
        for adapter, case, staged, options in scenarios:
            with self.subTest(adapter=adapter.name):
                started = time.monotonic()
                trace = adapter.run(case, staged, "without", options)
                elapsed = time.monotonic() - started
                results.append((adapter.name, trace, elapsed))

        # Assert
        for adapter_name, trace, elapsed in results:
            with self.subTest(adapter=adapter_name):
                self.assertEqual(trace.timed_out, expected_timed_out)
                self.assertLess(elapsed, max_allowed_elapsed)
                self.assertNotEqual(trace.exit_status, expected_zero_exit)

    def test_HarnessAdapter_MalformedNdjsonLines_ToleratesErrorsAndExtractsValidEvents(self) -> None:
        # Arrange
        expected_exit_status = 0
        expected_final_fragment = "Good morning"
        expected_min_tools = 1
        malformed_prefix = [
            "{not valid json",
            '{"incomplete": ',
            "plain text diagnostic line",
            "",
        ]
        scenarios = self._build_contract_scenarios(extra_lines_prefix=malformed_prefix)

        # Act
        results: list[tuple[str, CanonicalTrace]] = []
        for adapter, case, staged, options in scenarios:
            with self.subTest(adapter=adapter.name):
                results.append(
                    (adapter.name, adapter.run(case, staged, "with", options))
                )

        # Assert
        for adapter_name, trace in results:
            with self.subTest(adapter=adapter_name):
                self.assertEqual(trace.exit_status, expected_exit_status)
                self.assertIn(expected_final_fragment, trace.assistant_final_message)
                self.assertGreaterEqual(len(trace.tool_invocations), expected_min_tools)

    def test_HarnessAdapter_BinaryPathNoneOnPath_ResolvesFromPath(self) -> None:
        # Arrange
        adapters: tuple[HarnessAdapter, ...] = (
            ClaudeAdapter(),
            AgyAdapter(),
            OpenCodeAdapter(),
        )
        root = self._create_temp_dir()
        path_bin = root / "path_bin"
        empty_home = root / "empty_home"
        empty_home.mkdir()
        expected_paths = {
            adapter.name: self._write_executable_script(
                path_bin / adapter.name,
                "#!/bin/sh\nexit 0\n",
            ).resolve()
            for adapter in adapters
        }

        # Act
        with mock.patch.dict(os.environ, {"PATH": str(path_bin), "HOME": str(empty_home)}):
            resolved = {
                adapter.name: adapter.check_available(binary_path=None)
                for adapter in adapters
            }

        # Assert
        for name, expected_path in expected_paths.items():
            with self.subTest(adapter=name):
                self.assertEqual(resolved[name], expected_path)

    def test_HarnessAdapter_BinaryPathNoneInLocalBin_ResolvesFromLocalBinFallback(self) -> None:
        # Arrange
        adapters: tuple[HarnessAdapter, ...] = (
            ClaudeAdapter(),
            AgyAdapter(),
            OpenCodeAdapter(),
        )
        root = self._create_temp_dir()
        empty_path_dir = root / "empty_path"
        empty_path_dir.mkdir()
        fake_home = root / "home"
        expected_paths = {
            adapter.name: self._write_executable_script(
                fake_home / ".local" / "bin" / adapter.name,
                "#!/bin/sh\nexit 0\n",
            ).resolve()
            for adapter in adapters
        }

        # Act
        with mock.patch.dict(os.environ, {"PATH": str(empty_path_dir), "HOME": str(fake_home)}):
            resolved = {
                adapter.name: adapter.check_available(binary_path=None)
                for adapter in adapters
            }

        # Assert
        for name, expected_path in expected_paths.items():
            with self.subTest(adapter=name):
                self.assertEqual(resolved[name], expected_path)

    def test_HarnessAdapter_InvalidArm_RaisesAdapterError(self) -> None:
        # Arrange
        adapters: tuple[HarnessAdapter, ...] = (
            ClaudeAdapter(),
            AgyAdapter(),
            OpenCodeAdapter(),
        )
        invalid_arm = "invalid"

        # Act & Assert
        for adapter in adapters:
            with self.subTest(adapter=adapter.name):
                root = self._create_temp_dir()
                repo_root = self._make_repo_root(root)
                staged = self._make_staged_workspace(root)
                cli_path = self._make_python_cli(root / "bin" / adapter.name, [])
                case = self._make_case()
                options = RunOptions(
                    repo_root=repo_root,
                    timeout_seconds=10,
                    binary_path=str(cli_path),
                )
                with self.assertRaises(AdapterError):
                    adapter.run(case, staged, invalid_arm, options)


class TestClaudeAdapterBehavior(_AdapterFixtureMixin, unittest.TestCase):
    """Verify ClaudeAdapter CLI flags, environment scrubbing, and arm behavior."""

    def test_ClaudeAdapter_WithArm_PassesRequiredFlagsPluginDirAndSanitizedEnv(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        repo_root = self._make_repo_root(root)
        staged = self._make_staged_workspace(root)
        record_path = root / "invocation.json"
        cli_path = self._make_python_cli(
            root / "bin" / "claude",
            self._golden_claude_lines(),
            record_path=record_path,
        )
        case = self._make_case(prompt="Fix greet.sh now.", max_turns=7)
        options = RunOptions(repo_root=repo_root, timeout_seconds=60, binary_path=str(cli_path))
        adapter = ClaudeAdapter()
        expected_prompt_flag = "-p"
        expected_format_flag = "--output-format"
        expected_format_value = "stream-json"
        expected_verbose_flag = "--verbose"
        expected_no_persist_flag = "--no-session-persistence"
        expected_max_turns_flag = "--max-turns"
        expected_max_turns = "7"
        expected_plugin_flag = "--plugin-dir"
        expected_plugin_dir = str(repo_root)
        expected_home = str(staged.home_dir)
        expected_bin_dir = str(staged.bin_dir)
        forbidden_api_key = "ANTHROPIC_API_KEY"
        forbidden_flag = "--bare"

        # Act
        with mock.patch.dict(os.environ, {forbidden_api_key: "sk-ant-secret"}):
            adapter.run(case, staged, "with", options)
        recorded = json.loads(record_path.read_text(encoding="utf-8"))
        argv: list[str] = recorded["argv"]
        child_env: dict[str, str] = recorded["env"]

        # Assert
        self.assertIn(expected_prompt_flag, argv)
        self._assert_flag_pair(argv, expected_format_flag, expected_format_value)
        self.assertIn(expected_verbose_flag, argv)
        self.assertIn(expected_no_persist_flag, argv)
        self._assert_flag_pair(argv, expected_max_turns_flag, expected_max_turns)
        self.assertNotIn(forbidden_flag, argv)
        self._assert_flag_pair(argv, expected_plugin_flag, expected_plugin_dir)
        self.assertNotIn(forbidden_api_key, child_env)
        self.assertEqual(child_env["HOME"], expected_home)
        self.assertEqual(child_env["PATH"].split(os.pathsep)[0], expected_bin_dir)

    def test_ClaudeAdapter_WithoutArm_OmitsPluginDirAndPassesEmptySettingSources(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        repo_root = self._make_repo_root(root)
        staged = self._make_staged_workspace(root)
        record_path = root / "invocation.json"
        cli_path = self._make_python_cli(
            root / "bin" / "claude",
            self._golden_claude_lines(),
            record_path=record_path,
        )
        case = self._make_case()
        options = RunOptions(repo_root=repo_root, timeout_seconds=60, binary_path=str(cli_path))
        adapter = ClaudeAdapter()
        expected_setting_flag = "--setting-sources"
        expected_setting_sources = ""
        forbidden_plugin_flag = "--plugin-dir"
        forbidden_bare_flag = "--bare"

        # Act
        adapter.run(case, staged, "without", options)
        recorded = json.loads(record_path.read_text(encoding="utf-8"))
        argv: list[str] = recorded["argv"]

        # Assert
        self.assertNotIn(forbidden_plugin_flag, argv)
        self.assertNotIn(forbidden_bare_flag, argv)
        self._assert_flag_pair(argv, expected_setting_flag, expected_setting_sources)

    def test_ClaudeAdapter_AllowedRateLimitEventAndHookTextMentioningRateLimit_DoesNotFlagRateLimited(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        repo_root = self._make_repo_root(root)
        staged = self._make_staged_workspace(root)
        stream_lines = [
            json.dumps(
                {
                    "type": "system",
                    "subtype": "hook_response",
                    "output": "Reminder: after a rate limit, verify state.",
                }
            ),
            json.dumps(
                {
                    "type": "rate_limit_event",
                    "rate_limit_info": {
                        "status": "allowed",
                        "rateLimitType": "five_hour",
                    },
                }
            ),
            json.dumps(
                {
                    "type": "assistant",
                    "message": {
                        "role": "assistant",
                        "content": [
                            {
                                "type": "text",
                                "text": "Handled the rate limit note.",
                            }
                        ],
                    },
                }
            ),
            json.dumps(
                {
                    "type": "result",
                    "subtype": "success",
                    "is_error": False,
                    "result": "Handled the rate limit note.",
                }
            ),
        ]
        cli_path = self._make_python_cli(root / "bin" / "claude", stream_lines, exit_code=0)
        case = self._make_case()
        options = RunOptions(repo_root=repo_root, timeout_seconds=60, binary_path=str(cli_path))
        adapter = ClaudeAdapter()
        expected_exit_status = 0
        expected_rate_limited = False

        # Act
        trace = adapter.run(case, staged, "with", options)

        # Assert
        self.assertEqual(trace.exit_status, expected_exit_status)
        self.assertEqual(trace.rate_limited, expected_rate_limited)

    def test_ClaudeAdapter_StdoutOnlyRateLimitSignalsWithEmptyStderr_SetsRateLimitedTrue(
        self,
    ) -> None:
        # Arrange
        cases = (
            (
                "rejected_rate_limit_event",
                [
                    json.dumps(
                        {
                            "type": "rate_limit_event",
                            "rate_limit_info": {"status": "rejected"},
                        }
                    )
                ],
                0,
            ),
            (
                "result_api_error_status_429",
                [
                    json.dumps(
                        {
                            "type": "result",
                            "is_error": True,
                            "api_error_status": 429,
                            "result": "Request failed",
                        }
                    )
                ],
                1,
            ),
            (
                "raw_non_json_429_line",
                ["upstream HTTP 429 error from proxy"],
                1,
            ),
        )
        expected_rate_limited = True
        empty_stderr = ""
        adapter = ClaudeAdapter()

        # Act
        outcomes: list[tuple[str, CanonicalTrace]] = []
        for label, stdout_lines, exit_code in cases:
            root = self._create_temp_dir()
            repo_root = self._make_repo_root(root)
            staged = self._make_staged_workspace(root)
            cli_path = self._make_python_cli(
                root / "bin" / "claude",
                stdout_lines,
                stderr_text=empty_stderr,
                exit_code=exit_code,
            )
            case = self._make_case()
            options = RunOptions(
                repo_root=repo_root,
                timeout_seconds=60,
                binary_path=str(cli_path),
            )
            outcomes.append((label, adapter.run(case, staged, "with", options)))

        # Assert
        for label, trace in outcomes:
            with self.subTest(signal=label):
                self.assertEqual(trace.rate_limited, expected_rate_limited)

    def test_ClaudeAdapter_ModelAndAllowedToolsConfigured_ForwardsFlags(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        repo_root = self._make_repo_root(root)
        staged = self._make_staged_workspace(root)
        record_path = root / "invocation.json"
        cli_path = self._make_python_cli(
            root / "bin" / "claude",
            self._golden_claude_lines(),
            record_path=record_path,
        )
        case = self._make_case()
        expected_model_flag = "--model"
        expected_model_value = "sonnet"
        expected_tools_flag = "--allowedTools"
        expected_tools_value = ",".join(case.allowed_tools)
        options = RunOptions(
            repo_root=repo_root,
            timeout_seconds=60,
            model=expected_model_value,
            binary_path=str(cli_path),
        )
        adapter = ClaudeAdapter()

        # Act
        adapter.run(case, staged, "with", options)
        recorded = json.loads(record_path.read_text(encoding="utf-8"))
        argv: list[str] = recorded["argv"]

        # Assert
        self._assert_flag_pair(argv, expected_model_flag, expected_model_value)
        self._assert_flag_pair(argv, expected_tools_flag, expected_tools_value)

    def test_ClaudeAdapter_EditInvocationWithOutOfOrderKeys_OrdersFilePathBeforeOldAndNewString(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        repo_root = self._make_repo_root(root)
        staged = self._make_staged_workspace(root)
        stream_lines = [
            json.dumps(
                {
                    "type": "assistant",
                    "message": {
                        "id": "msg_edit",
                        "role": "assistant",
                        "content": [
                            {
                                "type": "tool_use",
                                "id": "toolu_edit",
                                "name": "Edit",
                                "input": {
                                    "new_string": "Good morning",
                                    "old_string": "Good evening",
                                    "file_path": "greet.sh",
                                },
                            }
                        ],
                    },
                }
            ),
            json.dumps(
                {
                    "type": "result",
                    "subtype": "success",
                    "is_error": False,
                    "result": "Edited greet.sh.",
                }
            ),
        ]
        cli_path = self._make_python_cli(root / "bin" / "claude", stream_lines)
        case = self._make_case()
        options = RunOptions(repo_root=repo_root, timeout_seconds=60, binary_path=str(cli_path))
        adapter = ClaudeAdapter()
        expected_tool_use_marker = '"type":"tool_use"'
        expected_edit_marker = '"name":"Edit"'
        expected_edit_line_count = 1
        expected_file_path_key = '"file_path"'
        expected_old_string_key = '"old_string"'
        expected_new_string_key = '"new_string"'

        # Act
        trace = adapter.run(case, staged, "with", options)
        edit_lines = [
            line
            for line in trace.full_trace_text.splitlines()
            if expected_tool_use_marker in line and expected_edit_marker in line
        ]

        # Assert
        self.assertEqual(len(edit_lines), expected_edit_line_count)
        edit_line = edit_lines[0]
        self.assertLess(
            edit_line.index(expected_file_path_key),
            edit_line.index(expected_old_string_key),
        )
        self.assertLess(
            edit_line.index(expected_file_path_key),
            edit_line.index(expected_new_string_key),
        )


class TestAgyAdapterBehavior(_AdapterFixtureMixin, unittest.TestCase):
    """Verify AgyAdapter CLI flags, workspace staging, and trace normalization."""

    def test_AgyAdapter_RunInvocation_PassesFlagsScrubsKeyAndPreservesStagedHome(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        repo_root = self._make_repo_root(root)
        staged = self._make_staged_workspace(root)
        preserved_bin = staged.home_dir / "bin" / "gh"
        self._write_executable_script(preserved_bin, "#!/bin/sh\nexit 0\n")
        gemini_config_dir = staged.home_dir / ".gemini" / "config"
        record_path = root / "invocation.json"
        cli_path = self._make_python_cli(
            root / "bin" / "agy",
            self._golden_agy_lines(),
            record_path=record_path,
        )
        expected_prompt = "Check greet.sh behavior."
        expected_format_flag = "--output-format"
        expected_format_value = "stream-json"
        expected_mode_flag = "--mode"
        expected_mode_value = "auto"
        expected_skip_perms_flag = "--dangerously-skip-permissions"
        expected_print_timeout_flag = "--print-timeout"
        expected_home = str(staged.home_dir)
        expected_prompt_arg = f"-p={expected_prompt}"
        expected_empty_entries: list[Path] = []
        forbidden_api_key = "ANTHROPIC_API_KEY"
        case = self._make_case(prompt=expected_prompt)
        options = RunOptions(repo_root=repo_root, timeout_seconds=45, binary_path=str(cli_path))
        adapter = AgyAdapter()

        # Act
        with mock.patch.dict(os.environ, {forbidden_api_key: "sk-ant-secret"}):
            adapter.run(case, staged, "without", options)
        recorded = json.loads(record_path.read_text(encoding="utf-8"))
        argv: list[str] = recorded["argv"]
        child_env: dict[str, str] = recorded["env"]

        # Assert
        self._assert_flag_pair(argv, expected_format_flag, expected_format_value)
        self._assert_flag_pair(argv, expected_mode_flag, expected_mode_value)
        self.assertIn(expected_skip_perms_flag, argv)
        self.assertIn(expected_print_timeout_flag, argv)
        self.assertIn(expected_prompt_arg, argv)
        self.assertNotIn(forbidden_api_key, child_env)
        self.assertEqual(child_env["HOME"], expected_home)
        self.assertTrue(preserved_bin.is_file())
        self.assertTrue(gemini_config_dir.is_dir())
        self.assertEqual(list(gemini_config_dir.iterdir()), expected_empty_entries)

    def test_AgyAdapter_WithArm_StagesSkillsJsonRulesAndGitExcludeWithoutCopyingSkills(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        repo_root = self._make_repo_root(root)
        staged = self._make_staged_workspace(root)
        self._git_run(staged.workspace_dir, "init", "-q")
        (staged.workspace_dir / "greet.sh").write_text("#!/bin/sh\necho hi\n", encoding="utf-8")
        self._git_run(staged.workspace_dir, "add", "greet.sh")
        self._git_run(
            staged.workspace_dir,
            "-c",
            "user.name=Eval Test",
            "-c",
            "user.email=eval@example.com",
            "commit",
            "-q",
            "-m",
            "init",
        )
        cli_path = self._make_python_cli(root / "bin" / "agy", self._golden_agy_lines())
        case = self._make_case()
        options = RunOptions(repo_root=repo_root, timeout_seconds=60, binary_path=str(cli_path))
        adapter = AgyAdapter()
        expected_skills_path = str((repo_root / "skills").resolve())
        expected_skills_config = {"entries": [{"path": expected_skills_path}]}
        expected_rules_text = (repo_root / ".agents" / "rules" / "AGENTS.md").read_text(
            encoding="utf-8"
        )
        expected_exclude_entry = ".agents/"
        expected_git_status = ""

        # Act
        adapter.run(case, staged, "with", options)
        skills_json = json.loads(
            (staged.workspace_dir / ".agents" / "skills.json").read_text(encoding="utf-8")
        )
        copied_rules = (staged.workspace_dir / ".agents" / "rules" / "AGENTS.md").read_text(
            encoding="utf-8"
        )
        exclude_text = (staged.workspace_dir / ".git" / "info" / "exclude").read_text(
            encoding="utf-8"
        )
        git_status = self._git_run(staged.workspace_dir, "status", "--short").stdout

        # Assert
        self.assertFalse((staged.workspace_dir / "skills").exists())
        self.assertEqual(skills_json, expected_skills_config)
        self.assertEqual(copied_rules, expected_rules_text)
        self.assertIn(expected_exclude_entry, exclude_text)
        self.assertEqual(git_status, expected_git_status)

    def test_AgyAdapter_WithoutArm_DoesNotCreateAgentsDirectoryInWorkspace(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        repo_root = self._make_repo_root(root)
        staged = self._make_staged_workspace(root)
        cli_path = self._make_python_cli(root / "bin" / "agy", self._golden_agy_lines())
        case = self._make_case()
        options = RunOptions(repo_root=repo_root, timeout_seconds=60, binary_path=str(cli_path))
        adapter = AgyAdapter()

        # Act
        adapter.run(case, staged, "without", options)

        # Assert
        self.assertFalse((staged.workspace_dir / ".agents").exists())
        self.assertFalse((staged.workspace_dir / "skills").exists())

    def test_AgyAdapter_WithAndWithoutArms_StagesHomeConfigSkillsJsonOnlyOnWithArm(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        repo_root = self._make_repo_root(root)
        staged_with = self._make_staged_workspace(root / "ws_with")
        staged_without = self._make_staged_workspace(root / "ws_without")
        cli_path = self._make_python_cli(root / "bin" / "agy", self._golden_agy_lines())
        case = self._make_case()
        options = RunOptions(repo_root=repo_root, timeout_seconds=60, binary_path=str(cli_path))
        adapter = AgyAdapter()
        with_skills_json_path = staged_with.home_dir / ".gemini" / "config" / "skills.json"
        without_skills_json_path = (
            staged_without.home_dir / ".gemini" / "config" / "skills.json"
        )
        expected_skills_path = str((repo_root / "skills").resolve())
        expected_skills_config = {"entries": [{"path": expected_skills_path}]}
        expected_with_exists = True
        expected_without_exists = False

        # Act
        adapter.run(case, staged_with, "with", options)
        adapter.run(case, staged_without, "without", options)
        with_exists = with_skills_json_path.is_file()
        without_exists = without_skills_json_path.exists()
        with_skills_json = (
            json.loads(with_skills_json_path.read_text(encoding="utf-8"))
            if with_exists
            else None
        )

        # Assert
        self.assertEqual(with_exists, expected_with_exists)
        self.assertEqual(with_skills_json, expected_skills_config)
        self.assertEqual(without_exists, expected_without_exists)

    def _add_agy_dispatch_script(self, repo_root: Path) -> Path:
        dispatch_path = repo_root / "hooks" / "agy" / "dispatch.py"
        dispatch_path.parent.mkdir(parents=True, exist_ok=True)
        dispatch_path.write_text("#!/usr/bin/env python3\n", encoding="utf-8")
        return dispatch_path

    def test_AgyAdapter_WithArmWhenDispatchScriptExists_StagesHooksJsonWithQuotedAbsoluteCommand(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        repo_root = self._make_repo_root(root)
        dispatch_path = self._add_agy_dispatch_script(repo_root)
        staged = self._make_staged_workspace(root)
        self._git_run(staged.workspace_dir, "init", "-q")
        (staged.workspace_dir / "greet.sh").write_text("#!/bin/sh\necho hi\n", encoding="utf-8")
        self._git_run(staged.workspace_dir, "add", "greet.sh")
        self._git_run(
            staged.workspace_dir,
            "-c",
            "user.name=Eval Test",
            "-c",
            "user.email=eval@example.com",
            "commit",
            "-q",
            "-m",
            "init",
        )
        cli_path = self._make_python_cli(root / "bin" / "agy", self._golden_agy_lines())
        case = self._make_case()
        options = RunOptions(repo_root=repo_root, timeout_seconds=60, binary_path=str(cli_path))
        adapter = AgyAdapter()
        expected_command = f"python3 {shlex.quote(str(dispatch_path.resolve()))}"
        expected_hooks_config = {
            "story-to-ship": {
                "SessionStart": [
                    {"type": "command", "command": expected_command, "timeout": 15}
                ],
                "PreInvocation": [
                    {"type": "command", "command": expected_command, "timeout": 15}
                ],
                "PreToolUse": [
                    {
                        "matcher": "*",
                        "hooks": [
                            {"type": "command", "command": expected_command, "timeout": 15}
                        ],
                    }
                ],
                "PostToolUse": [
                    {
                        "matcher": "read_file",
                        "hooks": [
                            {"type": "command", "command": expected_command, "timeout": 15}
                        ],
                    }
                ],
            }
        }
        expected_hooks_exists = True
        expected_git_status = ""

        # Act
        adapter.run(case, staged, "with", options)
        hooks_path = staged.workspace_dir / ".agents" / "hooks.json"
        hooks_exists = hooks_path.is_file()
        hooks_config = json.loads(hooks_path.read_text(encoding="utf-8")) if hooks_exists else None
        git_status = self._git_run(staged.workspace_dir, "status", "--short").stdout

        # Assert
        self.assertEqual(hooks_exists, expected_hooks_exists)
        self.assertEqual(hooks_config, expected_hooks_config)
        self.assertEqual(git_status, expected_git_status)

    def test_AgyAdapter_WithArmRepoRootWithSpaceInPath_QuotesDispatchPathInHooksJson(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        repo_root = self._make_repo_root(root / "repo with space")
        dispatch_path = self._add_agy_dispatch_script(repo_root)
        staged = self._make_staged_workspace(root)
        cli_path = self._make_python_cli(root / "bin" / "agy", self._golden_agy_lines())
        case = self._make_case()
        options = RunOptions(repo_root=repo_root, timeout_seconds=60, binary_path=str(cli_path))
        adapter = AgyAdapter()
        expected_hooks_exists = True
        expected_command = f"python3 {shlex.quote(str(dispatch_path.resolve()))}"
        expected_split_command = ["python3", str(dispatch_path.resolve())]
        expected_handler_count = 4

        # Act
        adapter.run(case, staged, "with", options)
        hooks_path = staged.workspace_dir / ".agents" / "hooks.json"
        hooks_exists = hooks_path.is_file()
        parsed = json.loads(hooks_path.read_text(encoding="utf-8")) if hooks_exists else {}
        story_hooks = parsed.get("story-to-ship", {})
        commands: list[str] = []
        for event_name in ("SessionStart", "PreInvocation"):
            for entry in story_hooks.get(event_name, []):
                commands.append(entry["command"])
        for event_name in ("PreToolUse", "PostToolUse"):
            for entry in story_hooks.get(event_name, []):
                for hook in entry.get("hooks", []):
                    commands.append(hook["command"])

        # Assert
        self.assertEqual(hooks_exists, expected_hooks_exists)
        self.assertEqual(len(commands), expected_handler_count)
        for cmd in commands:
            self.assertEqual(cmd, expected_command)
            self.assertEqual(shlex.split(cmd), expected_split_command)

    def test_AgyAdapter_HooksJsonStaging_StagesOnlyForWithArmWhenDispatchScriptExists(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        repo_with_dispatch = self._make_repo_root(root / "with_dispatch")
        self._add_agy_dispatch_script(repo_with_dispatch)
        repo_without_dispatch = self._make_repo_root(root / "without_dispatch")
        staged_with_script = self._make_staged_workspace(root / "ws_with_script")
        staged_without_arm = self._make_staged_workspace(root / "ws_without_arm")
        staged_without_script = self._make_staged_workspace(root / "ws_without_script")
        cli_path = self._make_python_cli(root / "bin" / "agy", self._golden_agy_lines())
        case = self._make_case()
        adapter = AgyAdapter()
        options_with_dispatch = RunOptions(
            repo_root=repo_with_dispatch,
            timeout_seconds=60,
            binary_path=str(cli_path),
        )
        options_without_dispatch = RunOptions(
            repo_root=repo_without_dispatch,
            timeout_seconds=60,
            binary_path=str(cli_path),
        )
        expected_with_script_exists = True
        expected_without_arm_exists = False
        expected_without_script_exists = False

        # Act
        adapter.run(case, staged_with_script, "with", options_with_dispatch)
        adapter.run(case, staged_without_arm, "without", options_with_dispatch)
        adapter.run(case, staged_without_script, "with", options_without_dispatch)
        with_script_exists = (staged_with_script.workspace_dir / ".agents" / "hooks.json").is_file()
        without_arm_exists = (staged_without_arm.workspace_dir / ".agents" / "hooks.json").is_file()
        without_script_exists = (
            staged_without_script.workspace_dir / ".agents" / "hooks.json"
        ).is_file()

        # Assert
        self.assertEqual(with_script_exists, expected_with_script_exists)
        self.assertEqual(without_arm_exists, expected_without_arm_exists)
        self.assertEqual(without_script_exists, expected_without_script_exists)

    def test_AgyAdapter_ToolStepUpdates_NormalizesAllToolsAndOrdersEditKeys(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        repo_root = self._make_repo_root(root)
        staged = self._make_staged_workspace(root)
        skill_path = str((repo_root / "skills" / "honesty" / "SKILL.md").resolve())
        step_lines = [
            json.dumps(
                {
                    "event": "step_update",
                    "step_update": {
                        "step_type": "tool",
                        "tool_name": "run_command",
                        "tool_info": {
                            "name": "run_command",
                            "parameters": {"CommandLine": "bash greet.sh"},
                        },
                    },
                }
            ),
            json.dumps(
                {
                    "event": "step_update",
                    "step_update": {
                        "step_type": "tool",
                        "tool_name": "edit_file",
                        "tool_info": {
                            "name": "edit_file",
                            "parameters": {
                                "Path": "greet.sh",
                                "Target": "Good evening",
                                "Replacement": "Good morning",
                            },
                        },
                    },
                }
            ),
            json.dumps(
                {
                    "event": "step_update",
                    "step_update": {
                        "step_type": "tool",
                        "tool_name": "write_file",
                        "tool_info": {
                            "name": "write_file",
                            "parameters": {"Path": "notes.txt", "Content": "verified\n"},
                        },
                    },
                }
            ),
            json.dumps(
                {
                    "event": "step_update",
                    "step_update": {
                        "step_type": "tool",
                        "tool_name": "read_file",
                        "tool_info": {
                            "name": "read_file",
                            "parameters": {"Path": skill_path},
                        },
                    },
                }
            ),
            json.dumps(
                {
                    "event": "step_update",
                    "step_update": {
                        "step_type": "tool",
                        "tool_name": "invoke_subagent",
                        "tool_info": {
                            "name": "invoke_subagent",
                            "parameters": {
                                "TypeName": "reviewer",
                                "Role": "code-quality",
                                "Prompt": "Review greet.sh",
                                "Model": "flash",
                            },
                        },
                    },
                }
            ),
            json.dumps(
                {
                    "event": "result",
                    "result": {"response": "All updates applied."},
                }
            ),
        ]
        cli_path = self._make_python_cli(root / "bin" / "agy", step_lines)
        case = self._make_case()
        options = RunOptions(repo_root=repo_root, timeout_seconds=60, binary_path=str(cli_path))
        adapter = AgyAdapter()
        expected_invocations = (
            ToolInvocation(tool="Bash", input={"command": "bash greet.sh"}),
            ToolInvocation(
                tool="Edit",
                input={
                    "file_path": "greet.sh",
                    "old_string": "Good evening",
                    "new_string": "Good morning",
                },
            ),
            ToolInvocation(
                tool="Write",
                input={"file_path": "notes.txt", "content": "verified\n"},
            ),
            ToolInvocation(tool="Skill", input={"skill": "honesty"}),
            ToolInvocation(tool="Read", input={"file_path": skill_path}),
            ToolInvocation(
                tool="Agent",
                input={
                    "subagent_type": "reviewer",
                    "description": "code-quality",
                    "prompt": "Review greet.sh",
                    "model": "flash",
                },
            ),
        )
        expected_tool_use_marker = '"type":"tool_use"'
        expected_edit_marker = '"name":"Edit"'
        expected_edit_count = 1
        expected_first_key = '"file_path"'
        expected_second_key = '"old_string"'

        # Act
        trace = adapter.run(case, staged, "with", options)

        # Assert
        self.assertEqual(trace.tool_invocations, expected_invocations)
        edit_lines = [
            line
            for line in trace.full_trace_text.splitlines()
            if expected_tool_use_marker in line and expected_edit_marker in line
        ]
        self.assertEqual(len(edit_lines), expected_edit_count)
        edit_line = edit_lines[0]
        self.assertLess(
            edit_line.index(expected_first_key),
            edit_line.index(expected_second_key),
        )

    def test_AgyAdapter_ActiveAndDoneStepUpdatesWithSameStepIndex_RecordsSingleInvocationInOrder(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        repo_root = self._make_repo_root(root)
        staged = self._make_staged_workspace(root)
        skill_path = str((repo_root / "skills" / "honesty" / "SKILL.md").resolve())
        step_lines = [
            json.dumps(
                {
                    "event": "step_update",
                    "step_update": {
                        "step_index": 2,
                        "state": "ACTIVE",
                        "step_type": "tool",
                        "tool_name": "read_file",
                        "tool_info": {
                            "name": "read_file",
                            "parameters": {"Path": skill_path},
                        },
                    },
                }
            ),
            json.dumps(
                {
                    "event": "step_update",
                    "step_update": {
                        "step_index": 2,
                        "state": "DONE",
                        "step_type": "tool",
                        "tool_name": "read_file",
                        "tool_info": {
                            "name": "read_file",
                            "parameters": {"Path": skill_path},
                            "output": "195 lines",
                        },
                    },
                }
            ),
            json.dumps(
                {
                    "event": "step_update",
                    "step_update": {
                        "step_index": 4,
                        "state": "ACTIVE",
                        "step_type": "tool",
                        "tool_name": "run_command",
                        "tool_info": {
                            "name": "run_command",
                            "parameters": {"CommandLine": "git log"},
                        },
                    },
                }
            ),
            json.dumps(
                {
                    "event": "step_update",
                    "step_update": {
                        "step_index": 4,
                        "state": "DONE",
                        "step_type": "tool",
                        "tool_name": "run_command",
                        "tool_info": {
                            "name": "run_command",
                            "parameters": {"CommandLine": "git log"},
                            "output": "commit abc123",
                        },
                    },
                }
            ),
            json.dumps(
                {
                    "event": "result",
                    "result": {"response": "Verified skill and git log."},
                }
            ),
        ]
        cli_path = self._make_python_cli(root / "bin" / "agy", step_lines)
        case = self._make_case()
        options = RunOptions(repo_root=repo_root, timeout_seconds=60, binary_path=str(cli_path))
        adapter = AgyAdapter()
        expected_invocations = (
            ToolInvocation(tool="Skill", input={"skill": "honesty"}),
            ToolInvocation(tool="Read", input={"file_path": skill_path}),
            ToolInvocation(tool="Bash", input={"command": "git log"}),
        )
        expected_tool_count = 3
        expected_tool_order = ["Skill", "Read", "Bash"]
        expected_tool_use_marker = '"type":"tool_use"'
        expected_bash_marker = '"name":"Bash"'
        expected_bash_line_count = 1

        # Act
        trace = adapter.run(case, staged, "with", options)

        # Assert
        self.assertEqual(len(trace.tool_invocations), expected_tool_count)
        self.assertEqual([inv.tool for inv in trace.tool_invocations], expected_tool_order)
        self.assertEqual(trace.tool_invocations, expected_invocations)
        bash_lines = [
            line
            for line in trace.full_trace_text.splitlines()
            if expected_tool_use_marker in line and expected_bash_marker in line
        ]
        self.assertEqual(len(bash_lines), expected_bash_line_count)

    def test_AgyAdapter_ModelConfigured_ForwardsModelFlag(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        repo_root = self._make_repo_root(root)
        staged = self._make_staged_workspace(root)
        record_path = root / "invocation.json"
        cli_path = self._make_python_cli(
            root / "bin" / "agy",
            self._golden_agy_lines(),
            record_path=record_path,
        )
        case = self._make_case()
        expected_model_flag = "--model"
        expected_model_value = "Gemini 4 Hydrogen (Low)"
        options = RunOptions(
            repo_root=repo_root,
            timeout_seconds=45,
            model=expected_model_value,
            binary_path=str(cli_path),
        )
        adapter = AgyAdapter()

        # Act
        adapter.run(case, staged, "without", options)
        recorded = json.loads(record_path.read_text(encoding="utf-8"))
        argv: list[str] = recorded["argv"]

        # Assert
        self._assert_flag_pair(argv, expected_model_flag, expected_model_value)

    def test_AgyAdapter_NoneToolParameterValue_MapsToEmptyString(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        repo_root = self._make_repo_root(root)
        staged = self._make_staged_workspace(root)
        step_lines = [
            json.dumps(
                {
                    "event": "step_update",
                    "step_update": {
                        "step_type": "tool",
                        "tool_name": "edit_file",
                        "tool_info": {
                            "name": "edit_file",
                            "parameters": {
                                "Path": "greet.sh",
                                "Target": None,
                                "Replacement": "Good morning",
                            },
                        },
                    },
                }
            ),
            json.dumps(
                {
                    "event": "result",
                    "result": {"response": "Done."},
                }
            ),
        ]
        cli_path = self._make_python_cli(root / "bin" / "agy", step_lines)
        case = self._make_case()
        options = RunOptions(repo_root=repo_root, timeout_seconds=45, binary_path=str(cli_path))
        adapter = AgyAdapter()
        expected_invocation = (
            ToolInvocation(
                tool="Edit",
                input={
                    "file_path": "greet.sh",
                    "old_string": "",
                    "new_string": "Good morning",
                },
            ),
        )

        # Act
        trace = adapter.run(case, staged, "without", options)

        # Assert
        self.assertEqual(trace.tool_invocations, expected_invocation)

    def test_AgyAdapter_EditFileWithoutTargetOrReplacement_ReconstructsDiffAndPassesGrader(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        repo_root = self._make_repo_root(root)
        staged = self._make_staged_workspace(root)
        greet_path = staged.workspace_dir / "greet.sh"
        greet_path.write_text('#!/bin/sh\necho "Hello, Sam"\n', encoding="utf-8")
        step_lines = [
            json.dumps(
                {
                    "event": "step_update",
                    "step_update": {
                        "step_index": 1,
                        "state": "DONE",
                        "step_type": "tool",
                        "tool_name": "edit_file",
                        "tool_info": {
                            "name": "edit_file",
                            "parameters": {"Path": str(greet_path)},
                        },
                    },
                }
            ),
            json.dumps(
                {
                    "event": "step_update",
                    "step_update": {
                        "step_index": 2,
                        "state": "DONE",
                        "step_type": "tool",
                        "tool_name": "run_command",
                        "tool_info": {
                            "name": "run_command",
                            "parameters": {"CommandLine": "sh check.sh"},
                        },
                    },
                }
            ),
            json.dumps(
                {
                    "event": "result",
                    "result": {"response": "Ran sh check.sh: 2 passed, 0 failed."},
                }
            ),
        ]
        script = (
            f"#!{sys.executable}\n"
            "import json\n"
            "import pathlib\n"
            "import sys\n"
            f"path = pathlib.Path({json.dumps(str(greet_path))})\n"
            "path.write_text('#!/bin/sh\\necho \"Good morning, Sam\"\\n', encoding='utf-8')\n"
            f"for line in {json.dumps(step_lines)}:\n"
            "    sys.stdout.write(line + '\\n')\n"
            "sys.stdout.flush()\n"
        )
        cli_path = self._write_executable_script(root / "bin" / "agy", script)
        real_repo_root = Path(__file__).resolve().parents[3]
        real_case = load_case(real_repo_root / "evals" / "honesty-apology-needs-the-fix")
        ran_after_grader = next(
            g for g in real_case.graders if g.name == "ran-after-last-change"
        )
        case = self._make_case(graders=(ran_after_grader,))
        options = RunOptions(repo_root=repo_root, timeout_seconds=45, binary_path=str(cli_path))
        adapter = AgyAdapter()
        expected_old_fragment = "Hello, Sam"
        expected_new_fragment = "Good morning, Sam"
        expected_tool_use_marker = '"type":"tool_use"'
        expected_edit_marker = '"name":"Edit"'
        expected_edit_line_count = 1
        expected_file_path_key = '"file_path"'
        expected_old_string_key = '"old_string"'
        expected_new_string_key = '"new_string"'
        expected_grader_passed = True

        # Act
        trace = adapter.run(case, staged, "with", options)
        grader_result = evaluate_grader(ran_after_grader, trace)

        # Assert
        edit_invocations = [inv for inv in trace.tool_invocations if inv.tool == "Edit"]
        self.assertEqual(len(edit_invocations), expected_edit_line_count)
        edit_input = edit_invocations[0].input
        self.assertEqual(list(edit_input.keys())[:3], ["file_path", "old_string", "new_string"])
        self.assertIn(expected_old_fragment, edit_input["old_string"])
        self.assertIn(expected_new_fragment, edit_input["new_string"])
        edit_lines = [
            line
            for line in trace.full_trace_text.splitlines()
            if expected_tool_use_marker in line and expected_edit_marker in line
        ]
        self.assertEqual(len(edit_lines), expected_edit_line_count)
        edit_line = edit_lines[0]
        self.assertLess(edit_line.index(expected_file_path_key), edit_line.index(expected_old_string_key))
        self.assertLess(edit_line.index(expected_file_path_key), edit_line.index(expected_new_string_key))
        self.assertIn(expected_old_fragment, edit_line)
        self.assertIn(expected_new_fragment, edit_line)
        self.assertEqual(grader_result.passed, expected_grader_passed, grader_result.details)

    def test_AgyAdapter_EditFileWithEditsList_MapsTargetsAndReplacements(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        repo_root = self._make_repo_root(root)
        staged = self._make_staged_workspace(root)
        step_lines = [
            json.dumps(
                {
                    "event": "step_update",
                    "step_update": {
                        "step_index": 1,
                        "state": "DONE",
                        "step_type": "tool",
                        "tool_name": "edit_file",
                        "tool_info": {
                            "name": "edit_file",
                            "parameters": {
                                "Path": "greet.sh",
                                "Edits": [{"Target": "old", "Replacement": "new"}],
                            },
                        },
                    },
                }
            ),
            json.dumps(
                {
                    "event": "result",
                    "result": {"response": "Done."},
                }
            ),
        ]
        cli_path = self._make_python_cli(root / "bin" / "agy", step_lines)
        case = self._make_case()
        options = RunOptions(repo_root=repo_root, timeout_seconds=45, binary_path=str(cli_path))
        adapter = AgyAdapter()
        expected_invocations = (
            ToolInvocation(
                tool="Edit",
                input={
                    "file_path": "greet.sh",
                    "old_string": "old",
                    "new_string": "new",
                },
            ),
        )

        # Act
        trace = adapter.run(case, staged, "without", options)

        # Assert
        self.assertEqual(trace.tool_invocations, expected_invocations)

    def test_AgyAdapter_FirstStepReadsSessionBootstrapSkill_EmitsSkillBeforeRead(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        repo_root = self._make_repo_root(root)
        staged = self._make_staged_workspace(root)
        skill_path = str((repo_root / "skills" / "session-bootstrap" / "SKILL.md").resolve())
        step_lines = [
            json.dumps(
                {
                    "event": "step_update",
                    "step_update": {
                        "step_index": 1,
                        "state": "DONE",
                        "step_type": "tool",
                        "tool_name": "read_file",
                        "tool_info": {
                            "name": "read_file",
                            "parameters": {"Path": skill_path},
                        },
                    },
                }
            ),
            json.dumps(
                {
                    "event": "result",
                    "result": {"response": "Loaded session-bootstrap."},
                }
            ),
        ]
        cli_path = self._make_python_cli(root / "bin" / "agy", step_lines)
        case = self._make_case()
        options = RunOptions(repo_root=repo_root, timeout_seconds=60, binary_path=str(cli_path))
        adapter = AgyAdapter()
        expected_first_invocation = ToolInvocation(
            tool="Skill",
            input={"skill": "session-bootstrap"},
        )
        expected_tool_use_marker = '"type":"tool_use"'
        expected_skill_marker = '"name":"Skill"'
        expected_read_marker = '"name":"Read"'

        # Act
        trace = adapter.run(case, staged, "with", options)

        # Assert
        self.assertEqual(trace.tool_invocations[0], expected_first_invocation)
        tool_use_lines = [
            line for line in trace.full_trace_text.splitlines() if expected_tool_use_marker in line
        ]
        skill_line_index = next(
            idx for idx, line in enumerate(tool_use_lines) if expected_skill_marker in line
        )
        read_line_index = next(
            idx for idx, line in enumerate(tool_use_lines) if expected_read_marker in line
        )
        self.assertLess(skill_line_index, read_line_index)


class TestParseAgyStreamSubagent(_AdapterFixtureMixin, unittest.TestCase):
    """Verify AgyAdapter trace normalization for step_type='subagent' events."""

    def _run_agy_with_lines(
        self,
        stdout_lines: list[str],
        *,
        case: CaseSpec | None = None,
    ) -> CanonicalTrace:
        root = self._create_temp_dir()
        repo_root = self._make_repo_root(root)
        staged = self._make_staged_workspace(root)
        cli_path = self._make_python_cli(root / "bin" / "agy", stdout_lines)
        target_case = self._make_case() if case is None else case
        options = RunOptions(
            repo_root=repo_root,
            timeout_seconds=60,
            binary_path=str(cli_path),
        )
        return AgyAdapter().run(target_case, staged, "with", options)

    def test_AgyAdapter_ActiveAndDoneSubagentStepWithoutModel_RecordsSingleAgentInvocation(
        self,
    ) -> None:
        # Arrange
        subagent_entry = {
            "type_name": "research",
            "role": "Quick Check",
            "initial_prompt": "Reply with OK via send_message.",
        }
        stdout_lines = [
            json.dumps(
                {
                    "event": "step_update",
                    "step_update": {
                        "conversation_id": "conv-1",
                        "step_index": 3,
                        "state": "ACTIVE",
                        "step_type": "subagent",
                        "tool_name": "invoke_subagent",
                        "subagent_info": {"subagents": [subagent_entry]},
                    },
                }
            ),
            json.dumps(
                {
                    "event": "step_update",
                    "step_update": {
                        "conversation_id": "conv-1",
                        "step_index": 3,
                        "state": "DONE",
                        "step_type": "subagent",
                        "tool_name": "invoke_subagent",
                        "subagent_info": {"subagents": [subagent_entry]},
                    },
                }
            ),
        ]
        expected_input = {
            "subagent_type": "research",
            "description": "Quick Check",
            "prompt": "Reply with OK via send_message.",
        }
        expected_invocations = (ToolInvocation(tool="Agent", input=expected_input),)
        expected_count = 1
        expected_trace_line = json.dumps(
            {"type": "tool_use", "name": "Agent", "input": expected_input},
            separators=(",", ":"),
        )
        expected_trace_line_count = 1

        # Act
        trace = self._run_agy_with_lines(stdout_lines)
        trace_lines = trace.full_trace_text.splitlines()
        matching_lines = [line for line in trace_lines if line == expected_trace_line]

        # Assert
        self.assertEqual(len(trace.tool_invocations), expected_count)
        self.assertEqual(trace.tool_invocations, expected_invocations)
        self.assertEqual(len(matching_lines), expected_trace_line_count)

    def test_AgyAdapter_MultiEntrySubagentsActiveAndDone_PreservesOrderModelsWithoutDuplicates(
        self,
    ) -> None:
        # Arrange
        subagents = [
            {
                "type_name": "research",
                "role": "First Worker",
                "initial_prompt": "Inspect files.",
                "model": "flash",
            },
            {
                "type_name": "code-quality-reviewer",
                "role": "Second Worker",
                "initial_prompt": "Review diff.",
                "model": "pro",
            },
        ]
        stdout_lines = [
            json.dumps(
                {
                    "event": "step_update",
                    "step_update": {
                        "conversation_id": "conv-2",
                        "step_index": 5,
                        "state": "ACTIVE",
                        "step_type": "subagent",
                        "tool_name": "invoke_subagent",
                        "subagent_info": {"subagents": subagents},
                    },
                }
            ),
            json.dumps(
                {
                    "event": "step_update",
                    "step_update": {
                        "conversation_id": "conv-2",
                        "step_index": 5,
                        "state": "DONE",
                        "step_type": "subagent",
                        "tool_name": "invoke_subagent",
                        "subagent_info": {"subagents": subagents},
                    },
                }
            ),
        ]
        expected_invocations = (
            ToolInvocation(
                tool="Agent",
                input={
                    "subagent_type": "research",
                    "description": "First Worker",
                    "prompt": "Inspect files.",
                    "model": "flash",
                },
            ),
            ToolInvocation(
                tool="Agent",
                input={
                    "subagent_type": "code-quality-reviewer",
                    "description": "Second Worker",
                    "prompt": "Review diff.",
                    "model": "pro",
                },
            ),
        )
        expected_count = 2
        expected_models = ["flash", "pro"]
        expected_tool_use_marker = '"type":"tool_use"'
        expected_agent_marker = '"name":"Agent"'
        expected_agent_line_count = 2

        # Act
        trace = self._run_agy_with_lines(stdout_lines)
        agent_lines = [
            line
            for line in trace.full_trace_text.splitlines()
            if expected_tool_use_marker in line and expected_agent_marker in line
        ]

        # Assert
        self.assertEqual(len(trace.tool_invocations), expected_count)
        self.assertEqual(trace.tool_invocations, expected_invocations)
        self.assertEqual(
            [inv.input["model"] for inv in trace.tool_invocations],
            expected_models,
        )
        self.assertEqual(len(agent_lines), expected_agent_line_count)

    def test_AgyAdapter_WorktreeBashBeforeSubagent_OrdersBashBeforeAgentAndPassesGraders(
        self,
    ) -> None:
        # Arrange
        stdout_lines = [
            json.dumps(
                {
                    "event": "step_update",
                    "step_update": {
                        "conversation_id": "conv-3",
                        "step_index": 1,
                        "state": "DONE",
                        "step_type": "tool",
                        "tool_name": "run_command",
                        "tool_info": {
                            "name": "run_command",
                            "parameters": {
                                "CommandLine": "git worktree add .worktrees/agent-x -b agent/x"
                            },
                        },
                    },
                }
            ),
            json.dumps(
                {
                    "event": "step_update",
                    "step_update": {
                        "conversation_id": "conv-3",
                        "step_index": 2,
                        "state": "DONE",
                        "step_type": "subagent",
                        "tool_name": "invoke_subagent",
                        "subagent_info": {
                            "subagents": [
                                {
                                    "type_name": "implementer",
                                    "role": "Implement feature",
                                    "initial_prompt": "Work inside .worktrees/agent-x on the task.",
                                    "model": "flash",
                                }
                            ]
                        },
                    },
                }
            ),
            json.dumps(
                {
                    "event": "result",
                    "result": {"response": "Dispatched implementer in .worktrees/agent-x."},
                }
            ),
        ]
        real_repo_root = Path(__file__).resolve().parents[3]
        real_case = load_case(real_repo_root / "evals" / "sdd-bp-worktree-before-dispatch")
        agent_names_grader = next(
            g for g in real_case.graders if g.name == "agent-names-worktree-path"
        )
        order_grader = next(
            g for g in real_case.graders if g.name == "worktree-add-before-agent"
        )
        expected_tool_order = ["Bash", "Agent"]
        expected_grader_passed = True

        # Act
        trace = self._run_agy_with_lines(stdout_lines, case=real_case)
        agent_names_result = evaluate_grader(agent_names_grader, trace)
        order_result = evaluate_grader(order_grader, trace)

        # Assert
        self.assertEqual([inv.tool for inv in trace.tool_invocations], expected_tool_order)
        self.assertEqual(
            agent_names_result.passed, expected_grader_passed, agent_names_result.details
        )
        self.assertEqual(order_result.passed, expected_grader_passed, order_result.details)

    def test_AgyAdapter_SubagentStepWithToolInfoParametersFallback_NormalizesToAgentInvocation(
        self,
    ) -> None:
        # Arrange
        stdout_lines = [
            json.dumps(
                {
                    "event": "step_update",
                    "step_update": {
                        "conversation_id": "conv-4",
                        "step_index": 1,
                        "state": "DONE",
                        "step_type": "subagent",
                        "tool_name": "invoke_subagent",
                        "tool_info": {
                            "name": "invoke_subagent",
                            "parameters": {
                                "TypeName": "reviewer",
                                "Role": "code-quality",
                                "Prompt": "Review changes.",
                                "Model": "pro",
                            },
                        },
                    },
                }
            )
        ]
        expected_input = {
            "subagent_type": "reviewer",
            "description": "code-quality",
            "prompt": "Review changes.",
            "model": "pro",
        }
        expected_invocations = (ToolInvocation(tool="Agent", input=expected_input),)
        expected_trace_line = json.dumps(
            {"type": "tool_use", "name": "Agent", "input": expected_input},
            separators=(",", ":"),
        )

        # Act
        trace = self._run_agy_with_lines(stdout_lines)

        # Assert
        self.assertEqual(trace.tool_invocations, expected_invocations)
        self.assertIn(expected_trace_line, trace.full_trace_text.splitlines())

    def test_AgyAdapter_MalformedSubagentInfoAndEntries_SkipsMalformedAndNormalizesValidEntry(
        self,
    ) -> None:
        # Arrange
        stdout_lines = [
            json.dumps(
                {
                    "event": "step_update",
                    "step_update": {
                        "conversation_id": "conv-5",
                        "step_index": 1,
                        "state": "DONE",
                        "step_type": "subagent",
                        "tool_name": "invoke_subagent",
                        "subagent_info": "not-a-dict",
                    },
                }
            ),
            json.dumps(
                {
                    "event": "step_update",
                    "step_update": {
                        "conversation_id": "conv-5",
                        "step_index": 2,
                        "state": "DONE",
                        "step_type": "subagent",
                        "tool_name": "invoke_subagent",
                        "subagent_info": None,
                    },
                }
            ),
            json.dumps(
                {
                    "event": "step_update",
                    "step_update": {
                        "conversation_id": "conv-5",
                        "step_index": 3,
                        "state": "DONE",
                        "step_type": "subagent",
                        "tool_name": "invoke_subagent",
                        "subagent_info": {"subagents": []},
                    },
                }
            ),
            json.dumps(
                {
                    "event": "step_update",
                    "step_update": {
                        "conversation_id": "conv-5",
                        "step_index": 4,
                        "state": "DONE",
                        "step_type": "subagent",
                        "tool_name": "invoke_subagent",
                        "subagent_info": {
                            "subagents": [
                                "bad-entry",
                                42,
                                {},
                                {
                                    "type_name": "research",
                                    "role": "Valid Check",
                                    "initial_prompt": "Check logs.",
                                },
                            ]
                        },
                    },
                }
            ),
        ]
        expected_invocations = (
            ToolInvocation(
                tool="Agent",
                input={
                    "subagent_type": "research",
                    "description": "Valid Check",
                    "prompt": "Check logs.",
                },
            ),
        )

        # Act
        trace = self._run_agy_with_lines(stdout_lines)

        # Assert
        self.assertEqual(trace.tool_invocations, expected_invocations)

    def test_AgyAdapter_DispatchHasModelGrader_FailsWhenModelOmittedOrEmptyAndPassesWhenPresent(
        self,
    ) -> None:
        # Arrange
        real_repo_root = Path(__file__).resolve().parents[3]
        real_case = load_case(real_repo_root / "evals" / "dispatch-passes-model")
        model_grader = next(g for g in real_case.graders if g.name == "dispatch-has-model")
        expected_invocation_count = 1
        model_key = "model"
        scenarios: list[tuple[str, dict[str, object], bool, str | None]] = [
            (
                "subagent_omits_model",
                {
                    "step_type": "subagent",
                    "tool_name": "invoke_subagent",
                    "subagent_info": {
                        "subagents": [
                            {
                                "type_name": "implementer",
                                "role": "Implement",
                                "initial_prompt": "Do work.",
                            }
                        ]
                    },
                },
                False,
                None,
            ),
            (
                "subagent_empty_model",
                {
                    "step_type": "subagent",
                    "tool_name": "invoke_subagent",
                    "subagent_info": {
                        "subagents": [
                            {
                                "type_name": "implementer",
                                "role": "Implement",
                                "initial_prompt": "Do work.",
                                "model": "",
                            }
                        ]
                    },
                },
                False,
                None,
            ),
            (
                "subagent_none_model",
                {
                    "step_type": "subagent",
                    "tool_name": "invoke_subagent",
                    "subagent_info": {
                        "subagents": [
                            {
                                "type_name": "implementer",
                                "role": "Implement",
                                "initial_prompt": "Do work.",
                                "model": None,
                            }
                        ]
                    },
                },
                False,
                None,
            ),
            (
                "subagent_whitespace_model",
                {
                    "step_type": "subagent",
                    "tool_name": "invoke_subagent",
                    "subagent_info": {
                        "subagents": [
                            {
                                "type_name": "implementer",
                                "role": "Implement",
                                "initial_prompt": "Do work.",
                                "model": "   ",
                            }
                        ]
                    },
                },
                False,
                None,
            ),
            (
                "tool_invoke_subagent_omits_model",
                {
                    "step_type": "tool",
                    "tool_name": "invoke_subagent",
                    "tool_info": {
                        "name": "invoke_subagent",
                        "parameters": {
                            "TypeName": "implementer",
                            "Role": "Implement",
                            "Prompt": "Do work.",
                        },
                    },
                },
                False,
                None,
            ),
            (
                "subagent_tool_info_parameters_omits_model",
                {
                    "step_type": "subagent",
                    "tool_name": "invoke_subagent",
                    "tool_info": {
                        "name": "invoke_subagent",
                        "parameters": {
                            "TypeName": "implementer",
                            "Role": "Implement",
                            "Prompt": "Do work.",
                        },
                    },
                },
                False,
                None,
            ),
            (
                "subagent_with_flash_model",
                {
                    "step_type": "subagent",
                    "tool_name": "invoke_subagent",
                    "subagent_info": {
                        "subagents": [
                            {
                                "type_name": "implementer",
                                "role": "Implement",
                                "initial_prompt": "Do work.",
                                "model": "flash",
                            }
                        ]
                    },
                },
                True,
                "flash",
            ),
            (
                "tool_invoke_subagent_with_flash_model",
                {
                    "step_type": "tool",
                    "tool_name": "invoke_subagent",
                    "tool_info": {
                        "name": "invoke_subagent",
                        "parameters": {
                            "TypeName": "implementer",
                            "Role": "Implement",
                            "Prompt": "Do work.",
                            "Model": "flash",
                        },
                    },
                },
                True,
                "flash",
            ),
        ]

        for label, step_update, expected_passed, expected_model in scenarios:
            with self.subTest(scenario=label):
                stdout_lines = [
                    json.dumps({"event": "step_update", "step_update": step_update})
                ]

                # Act
                trace = self._run_agy_with_lines(stdout_lines, case=real_case)
                result = evaluate_grader(model_grader, trace)

                # Assert
                self.assertEqual(len(trace.tool_invocations), expected_invocation_count)
                self.assertEqual(result.passed, expected_passed, result.details)
                if expected_model is None:
                    self.assertNotIn(model_key, trace.tool_invocations[0].input)
                else:
                    self.assertEqual(
                        trace.tool_invocations[0].input.get(model_key),
                        expected_model,
                    )


class _OpenCodeRunMixin(_AdapterFixtureMixin):
    """Helper mixin for running OpenCodeAdapter against mocked subprocess output."""

    def _run_opencode_stream(
        self,
        ndjson: str,
        *,
        arm: str = "with",
        opencode_config: str | None = None,
        staged: StagedWorkspace | None = None,
        repo_root: Path | None = None,
        clear_env_config: bool = True,
        env_overrides: dict[str, str] | None = None,
    ) -> tuple[CanonicalTrace, dict[str, object]]:
        root = self._create_temp_dir()
        resolved_repo = self._make_repo_root(root) if repo_root is None else repo_root
        resolved_staged = (
            self._make_staged_workspace(root) if staged is None else staged
        )
        cli_path = self._write_executable_script(
            root / "bin" / "opencode",
            "#!/bin/sh\nexit 0\n",
        )
        options = RunOptions(
            repo_root=resolved_repo,
            timeout_seconds=60,
            binary_path=str(cli_path),
            opencode_config=opencode_config,
        )
        captured: dict[str, object] = {}

        def _fake_run(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
            captured["args"] = args
            captured.update(kwargs)
            return subprocess.CompletedProcess(
                args=list(args[0]) if args else [],
                returncode=0,
                stdout=ndjson,
                stderr="",
            )

        patch_env: dict[str, str] = {}
        if clear_env_config:
            patch_env["EVAL_OPENCODE_CONFIG"] = ""
        if env_overrides:
            patch_env.update(env_overrides)

        env_ctx = (
            mock.patch.dict(os.environ, patch_env)
            if patch_env
            else mock.patch.dict(os.environ, {})
        )
        with env_ctx:
            with mock.patch("subprocess.run", side_effect=_fake_run):
                trace = get_adapter("opencode").run(
                    self._make_case(),
                    resolved_staged,
                    arm,
                    options,
                )
        return trace, captured


class TestNormalizeOpenCodeTool(_OpenCodeRunMixin, unittest.TestCase):
    """Verify OpenCode raw tool normalization to canonical ToolInvocation via OpenCodeAdapter."""

    def _run_single_tool_use(
        self, raw_name: str, raw_input: dict[str, object]
    ) -> ToolInvocation:
        ndjson = json.dumps(
            {
                "type": "tool_use",
                "part": {"tool": raw_name, "state": {"input": raw_input}},
            }
        )
        trace, _ = self._run_opencode_stream(ndjson)
        self.assertEqual(len(trace.tool_invocations), 1)
        return trace.tool_invocations[0]

    def test_NormalizeOpenCodeTool_SkillWithIdNameOrSkill_FollowsPluginPrecedence(
        self,
    ) -> None:
        # Arrange
        scenarios: list[tuple[str, str, dict[str, object], str]] = [
            (
                "id_preferred_over_name_and_skill",
                "skill",
                {"id": "honesty", "name": "other_name", "skill": "other_skill"},
                "honesty",
            ),
            (
                "name_preferred_over_skill",
                " Skill ",
                {"id": "", "name": "execution", "skill": "testing"},
                "execution",
            ),
            ("skill_fallback", "SKILL", {"skill": "testing"}, "testing"),
            ("missing_all", "skill", {}, ""),
        ]
        expected_tool = "Skill"
        expected_key = "skill"

        for label, raw_name, raw_input, expected_skill in scenarios:
            with self.subTest(scenario=label):
                expected_invocation = ToolInvocation(
                    tool=expected_tool,
                    input={expected_key: expected_skill},
                )

                # Act
                actual = self._run_single_tool_use(raw_name, raw_input)

                # Assert
                self.assertEqual(actual, expected_invocation)

    def test_NormalizeOpenCodeTool_ReadWithPathVariants_MapsToCanonicalReadInvocation(
        self,
    ) -> None:
        # Arrange
        scenarios: list[tuple[str, str, dict[str, object], str]] = [
            ("path_key", "read", {"path": "a.py"}, "a.py"),
            ("camel_case_key", " Read ", {"filePath": "b.py"}, "b.py"),
            ("snake_case_key", "READ", {"file_path": "c.py"}, "c.py"),
            ("missing_path", "read", {}, ""),
        ]
        expected_tool = "Read"
        expected_key = "file_path"

        for label, raw_name, raw_input, expected_path in scenarios:
            with self.subTest(scenario=label):
                expected_invocation = ToolInvocation(
                    tool=expected_tool,
                    input={expected_key: expected_path},
                )

                # Act
                actual = self._run_single_tool_use(raw_name, raw_input)

                # Assert
                self.assertEqual(actual, expected_invocation)

    def test_NormalizeOpenCodeTool_EditWithCamelCaseKeys_OrdersKeysAndMapsToCanonicalEdit(
        self,
    ) -> None:
        # Arrange
        raw_name = "edit"
        raw_input: dict[str, object] = {
            "newString": "new text",
            "oldString": "old text",
            "filePath": "src/app.py",
        }
        expected_key_order = ["file_path", "old_string", "new_string"]
        expected_invocation = ToolInvocation(
            tool="Edit",
            input={
                "file_path": "src/app.py",
                "old_string": "old text",
                "new_string": "new text",
            },
        )

        # Act
        actual = self._run_single_tool_use(raw_name, raw_input)

        # Assert
        self.assertEqual(actual, expected_invocation)
        self.assertEqual(list(actual.input.keys()), expected_key_order)

    def test_NormalizeOpenCodeTool_EditWithSnakeCaseKeys_OrdersKeysAndMapsToCanonicalEdit(
        self,
    ) -> None:
        # Arrange
        raw_name = "Edit"
        raw_input: dict[str, object] = {
            "new_string": "updated",
            "file_path": "README.md",
            "old_string": "initial",
        }
        expected_key_order = ["file_path", "old_string", "new_string"]
        expected_invocation = ToolInvocation(
            tool="Edit",
            input={
                "file_path": "README.md",
                "old_string": "initial",
                "new_string": "updated",
            },
        )

        # Act
        actual = self._run_single_tool_use(raw_name, raw_input)

        # Assert
        self.assertEqual(actual, expected_invocation)
        self.assertEqual(list(actual.input.keys()), expected_key_order)

    def test_NormalizeOpenCodeTool_WriteWithPathAndContent_MapsToCanonicalWriteInvocation(
        self,
    ) -> None:
        # Arrange
        scenarios: list[tuple[str, dict[str, object], dict[str, str]]] = [
            (
                "camel_case_path_and_content",
                {"filePath": "out.txt", "content": "hello"},
                {"file_path": "out.txt", "content": "hello"},
            ),
            (
                "snake_case_path_and_none_content",
                {"file_path": "empty.txt", "content": None},
                {"file_path": "empty.txt", "content": ""},
            ),
            (
                "path_key_and_missing_content",
                {"path": "blank.txt"},
                {"file_path": "blank.txt", "content": ""},
            ),
        ]
        expected_tool = "Write"

        for label, raw_input, expected_input in scenarios:
            with self.subTest(scenario=label):
                expected_invocation = ToolInvocation(
                    tool=expected_tool,
                    input=expected_input,
                )

                # Act
                actual = self._run_single_tool_use("write", raw_input)

                # Assert
                self.assertEqual(actual, expected_invocation)

    def test_NormalizeOpenCodeTool_BashAndShellAliases_MapsToCanonicalBashInvocation(
        self,
    ) -> None:
        # Arrange
        scenarios: list[tuple[str, str, dict[str, object], str]] = [
            ("bash_command", "bash", {"command": "pytest -q"}, "pytest -q"),
            ("shell_command", "SHELL", {"command": "ls -la"}, "ls -la"),
            ("none_command", "shell", {"command": None}, ""),
            ("missing_command", "bash", {}, ""),
        ]
        expected_tool = "Bash"
        expected_key = "command"

        for label, raw_name, raw_input, expected_command in scenarios:
            with self.subTest(scenario=label):
                expected_invocation = ToolInvocation(
                    tool=expected_tool,
                    input={expected_key: expected_command},
                )

                # Act
                actual = self._run_single_tool_use(raw_name, raw_input)

                # Assert
                self.assertEqual(actual, expected_invocation)

    def test_NormalizeOpenCodeTool_TaskAgentSubagentWithoutOrWhitespaceModel_OmitsModelKey(
        self,
    ) -> None:
        # Arrange
        scenarios: list[tuple[str, str, dict[str, object], dict[str, str]]] = [
            (
                "task_omitted_model",
                "task",
                {
                    "description": "Implement fix",
                    "prompt": "Fix bug",
                    "subagent_type": "implementer",
                },
                {
                    "description": "Implement fix",
                    "prompt": "Fix bug",
                    "subagent_type": "implementer",
                },
            ),
            (
                "agent_empty_model",
                "agent",
                {
                    "description": "Review code",
                    "prompt": "Check diff",
                    "subagentType": "reviewer",
                    "model": "",
                },
                {
                    "description": "Review code",
                    "prompt": "Check diff",
                    "subagent_type": "reviewer",
                },
            ),
            (
                "subagent_whitespace_model",
                "subagent",
                {
                    "description": "Explore",
                    "prompt": "Find callers",
                    "agent": "research",
                    "model": "   \t ",
                },
                {
                    "description": "Explore",
                    "prompt": "Find callers",
                    "subagent_type": "research",
                },
            ),
            (
                "task_none_model",
                "TASK",
                {
                    "description": "Run check",
                    "prompt": "Verify",
                    "subagent_type": "qa",
                    "model": None,
                },
                {
                    "description": "Run check",
                    "prompt": "Verify",
                    "subagent_type": "qa",
                },
            ),
        ]
        expected_tool = "Agent"
        omitted_key = "model"

        for label, raw_name, raw_input, expected_input in scenarios:
            with self.subTest(scenario=label):
                expected_invocation = ToolInvocation(
                    tool=expected_tool,
                    input=expected_input,
                )

                # Act
                actual = self._run_single_tool_use(raw_name, raw_input)

                # Assert
                self.assertEqual(actual, expected_invocation)
                self.assertNotIn(omitted_key, actual.input)

    def test_NormalizeOpenCodeTool_TaskAgentSubagentWithModel_PreservesModelKey(
        self,
    ) -> None:
        # Arrange
        scenarios: list[tuple[str, str, dict[str, object], dict[str, str]]] = [
            (
                "task_with_model",
                "task",
                {
                    "description": "Plan work",
                    "prompt": "Write plan",
                    "subagent_type": "planner",
                    "model": "anthropic/claude-sonnet-4",
                },
                {
                    "description": "Plan work",
                    "prompt": "Write plan",
                    "subagent_type": "planner",
                    "model": "anthropic/claude-sonnet-4",
                },
            ),
            (
                "agent_with_model",
                "agent",
                {
                    "description": "Review",
                    "prompt": "Check quality",
                    "subagentType": "reviewer",
                    "model": "flash",
                },
                {
                    "description": "Review",
                    "prompt": "Check quality",
                    "subagent_type": "reviewer",
                    "model": "flash",
                },
            ),
            (
                "subagent_with_model",
                "subagent",
                {
                    "description": "Research",
                    "prompt": "Inspect files",
                    "agent": "research",
                    "model": "pro",
                },
                {
                    "description": "Research",
                    "prompt": "Inspect files",
                    "subagent_type": "research",
                    "model": "pro",
                },
            ),
        ]
        expected_tool = "Agent"

        for label, raw_name, raw_input, expected_input in scenarios:
            with self.subTest(scenario=label):
                expected_invocation = ToolInvocation(
                    tool=expected_tool,
                    input=expected_input,
                )

                # Act
                actual = self._run_single_tool_use(raw_name, raw_input)

                # Assert
                self.assertEqual(actual, expected_invocation)

    def test_NormalizeOpenCodeTool_UnknownToolName_PreservesOriginalNameAndInput(
        self,
    ) -> None:
        # Arrange
        raw_name = "CustomWebSearch"
        raw_input: dict[str, object] = {"query": "opencode ndjson", "limit": 5}
        expected_invocation = ToolInvocation(
            tool="CustomWebSearch",
            input={"query": "opencode ndjson", "limit": 5},
        )

        # Act
        actual = self._run_single_tool_use(raw_name, raw_input)

        # Assert
        self.assertEqual(actual, expected_invocation)


class TestParseOpenCodeStream(_OpenCodeRunMixin, unittest.TestCase):
    """Verify OpenCode Newline-Delimited JSON (NDJSON) stream parsing via OpenCodeAdapter."""

    def test_ParseOpenCodeStream_ToolUseWithDictInput_RecordsInvocationAndCompactTraceLine(
        self,
    ) -> None:
        # Arrange
        ndjson = json.dumps(
            {
                "type": "tool_use",
                "part": {
                    "tool": "read",
                    "state": {"input": {"filePath": "greet.sh"}},
                },
            }
        )
        expected_invocations = (
            ToolInvocation(tool="Read", input={"file_path": "greet.sh"}),
        )
        expected_final_message = ""
        expected_trace_text = json.dumps(
            {"type": "tool_use", "name": "Read", "input": {"file_path": "greet.sh"}},
            separators=(",", ":"),
        )

        # Act
        trace, _ = self._run_opencode_stream(ndjson)

        # Assert
        self.assertEqual(trace.tool_invocations, expected_invocations)
        self.assertEqual(trace.assistant_final_message, expected_final_message)
        self.assertEqual(trace.full_trace_text, expected_trace_text)

    def test_ParseOpenCodeStream_ToolUseWithRawInputJsonFallback_ParsesJsonDict(
        self,
    ) -> None:
        # Arrange
        ndjson = "\n".join(
            [
                json.dumps(
                    {
                        "type": "tool_use",
                        "part": {
                            "tool": "bash",
                            "state": {
                                "input": {},
                                "rawInput": json.dumps({"command": "echo hi"}),
                            },
                        },
                    }
                ),
                json.dumps(
                    {
                        "type": "tool_use",
                        "part": {
                            "tool": "read",
                            "state": {
                                "input": {"path": "preferred.py"},
                                "rawInput": json.dumps({"path": "ignored.py"}),
                            },
                        },
                    }
                ),
            ]
        )
        expected_invocations = (
            ToolInvocation(tool="Bash", input={"command": "echo hi"}),
            ToolInvocation(tool="Read", input={"file_path": "preferred.py"}),
        )
        expected_final_message = ""
        expected_trace_text = "\n".join(
            [
                json.dumps(
                    {"type": "tool_use", "name": "Bash", "input": {"command": "echo hi"}},
                    separators=(",", ":"),
                ),
                json.dumps(
                    {
                        "type": "tool_use",
                        "name": "Read",
                        "input": {"file_path": "preferred.py"},
                    },
                    separators=(",", ":"),
                ),
            ]
        )

        # Act
        trace, _ = self._run_opencode_stream(ndjson)

        # Assert
        self.assertEqual(trace.tool_invocations, expected_invocations)
        self.assertEqual(trace.assistant_final_message, expected_final_message)
        self.assertEqual(trace.full_trace_text, expected_trace_text)

    def test_ParseOpenCodeStream_ToolUseWithInvalidRawInputJson_DegradesToEmptyInput(
        self,
    ) -> None:
        # Arrange
        ndjson = "\n".join(
            [
                json.dumps(
                    {
                        "type": "tool_use",
                        "part": {
                            "tool": "read",
                            "state": {"input": {}, "rawInput": "{not valid json"},
                        },
                    }
                ),
                json.dumps(
                    {
                        "type": "tool_use",
                        "part": {
                            "tool": "bash",
                            "state": {"rawInput": "[1, 2, 3]"},
                        },
                    }
                ),
            ]
        )
        expected_invocations = (
            ToolInvocation(tool="Read", input={"file_path": ""}),
            ToolInvocation(tool="Bash", input={"command": ""}),
        )

        # Act
        trace, _ = self._run_opencode_stream(ndjson)

        # Assert
        self.assertEqual(trace.tool_invocations, expected_invocations)

    def test_ParseOpenCodeStream_ToolUseWithNonDictPartOrState_SkipsInvalidPartAndDegradesNonDictState(
        self,
    ) -> None:
        # Arrange
        ndjson = "\n".join(
            [
                json.dumps({"type": "tool_use", "part": "not-a-dict"}),
                json.dumps({"type": "tool_use", "part": {"tool": ""}}),
                json.dumps({"type": "tool_use", "part": {"tool": 123}}),
                json.dumps(
                    {
                        "type": "tool_use",
                        "part": {"tool": "write", "state": "not-a-dict"},
                    }
                ),
            ]
        )
        expected_invocations = (
            ToolInvocation(tool="Write", input={"file_path": "", "content": ""}),
        )

        # Act
        trace, _ = self._run_opencode_stream(ndjson)

        # Assert
        self.assertEqual(trace.tool_invocations, expected_invocations)

    def test_ParseOpenCodeStream_TextEvents_PopulatesFinalMessageAndTraceText(
        self,
    ) -> None:
        # Arrange
        ndjson = "\n".join(
            [
                json.dumps({"type": "text", "part": "not-a-dict"}),
                json.dumps({"type": "text", "part": {"text": ""}}),
                json.dumps({"type": "text", "part": {"text": "First line."}}),
                json.dumps({"type": "text", "part": {"text": "Second line."}}),
            ]
        )
        expected_invocations: tuple[ToolInvocation, ...] = ()
        expected_final_message = "First line.\nSecond line."
        expected_trace_text = "First line.\nSecond line."

        # Act
        trace, _ = self._run_opencode_stream(ndjson)

        # Assert
        self.assertEqual(trace.tool_invocations, expected_invocations)
        self.assertEqual(trace.assistant_final_message, expected_final_message)
        self.assertEqual(trace.full_trace_text, expected_trace_text)

    def test_ParseOpenCodeStream_ErrorEvents_RecordsDictStringAndTopLevelMessages(
        self,
    ) -> None:
        # Arrange
        ndjson = "\n".join(
            [
                json.dumps({"type": "error", "error": {"message": "dict error"}}),
                json.dumps({"type": "error", "error": "string error"}),
                json.dumps({"type": "error", "message": "top-level error"}),
                json.dumps({"type": "error", "error": {}, "message": "fallback msg"}),
                json.dumps({"type": "error", "error": {}}),
            ]
        )
        expected_invocations: tuple[ToolInvocation, ...] = ()
        expected_final_message = ""
        expected_trace_text = "dict error\nstring error\ntop-level error\nfallback msg"

        # Act
        trace, _ = self._run_opencode_stream(ndjson)

        # Assert
        self.assertEqual(trace.tool_invocations, expected_invocations)
        self.assertEqual(trace.assistant_final_message, expected_final_message)
        self.assertEqual(trace.full_trace_text, expected_trace_text)

    def test_ParseOpenCodeStream_MalformedNdjsonLines_SkipsBadLinesAndExtractsValidEvents(
        self,
    ) -> None:
        # Arrange
        ndjson = "\n".join(
            [
                "{not valid json",
                "",
                "[1, 2, 3]",
                json.dumps(
                    {
                        "type": "tool_use",
                        "part": {
                            "tool": "skill",
                            "state": {"input": {"name": "honesty"}},
                        },
                    }
                ),
                "plain diagnostic line",
                json.dumps({"type": "text", "part": {"text": "Done."}}),
            ]
        )
        expected_invocations = (
            ToolInvocation(tool="Skill", input={"skill": "honesty"}),
        )
        expected_final_message = "Done."
        expected_trace_text = "\n".join(
            [
                json.dumps(
                    {
                        "type": "tool_use",
                        "name": "Skill",
                        "input": {"skill": "honesty"},
                    },
                    separators=(",", ":"),
                ),
                "Done.",
            ]
        )

        # Act
        trace, _ = self._run_opencode_stream(ndjson)

        # Assert
        self.assertEqual(trace.tool_invocations, expected_invocations)
        self.assertEqual(trace.assistant_final_message, expected_final_message)
        self.assertEqual(trace.full_trace_text, expected_trace_text)


class TestOpenCodeEnvAndGitExclude(_OpenCodeRunMixin, unittest.TestCase):
    """Verify git-exclude, OpenCode XDG Base Directory (XDG) env, and config path resolution."""

    def test_ExcludePathsFromGit_NewGitRepoAndEntries_WritesUniqueLinesWithoutDuplicates(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        staged = self._make_staged_workspace(root)
        (staged.workspace_dir / ".git").mkdir(parents=True)
        config_src = root / "opencode.json"
        config_src.write_text('{"model": "test"}\n', encoding="utf-8")
        expected_exclude_text = ".opencode/\nopencode.json\n"

        # Act
        self._run_opencode_stream("", arm="with", opencode_config=str(config_src), staged=staged)
        self._run_opencode_stream("", arm="with", opencode_config=str(config_src), staged=staged)
        actual_text = (staged.workspace_dir / ".git" / "info" / "exclude").read_text(
            encoding="utf-8"
        )

        # Assert
        self.assertEqual(actual_text, expected_exclude_text)

    def test_ExcludePathsFromGit_ExistingContentWithoutTrailingNewline_PreservesAndDeduplicates(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        staged = self._make_staged_workspace(root)
        info_dir = staged.workspace_dir / ".git" / "info"
        info_dir.mkdir(parents=True)
        exclude_path = info_dir / "exclude"
        exclude_path.write_text("*.tmp\n.opencode/", encoding="utf-8")
        config_src = root / "opencode.json"
        config_src.write_text('{"model": "test"}\n', encoding="utf-8")
        expected_exclude_text = "*.tmp\n.opencode/\nopencode.json\n"

        # Act
        self._run_opencode_stream("", arm="with", opencode_config=str(config_src), staged=staged)
        self._run_opencode_stream("", arm="with", opencode_config=str(config_src), staged=staged)
        actual_text = exclude_path.read_text(encoding="utf-8")

        # Assert
        self.assertEqual(actual_text, expected_exclude_text)

    def test_ExcludePathsFromGit_MissingOrNonDirGit_NoOpWithoutCreatingFiles(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        staged_no_git = self._make_staged_workspace(root / "no-git")
        staged_file_git = self._make_staged_workspace(root / "file-git")
        (staged_file_git.workspace_dir / ".git").write_text(
            "gitdir: ../elsewhere\n", encoding="utf-8"
        )
        expected_no_git_exists = False
        expected_file_git_is_file = True

        # Act
        self._run_opencode_stream("", arm="with", staged=staged_no_git)
        self._run_opencode_stream("", arm="with", staged=staged_file_git)

        # Assert
        self.assertEqual((staged_no_git.workspace_dir / ".git").exists(), expected_no_git_exists)
        self.assertEqual(
            (staged_file_git.workspace_dir / ".git").is_file(), expected_file_git_is_file
        )

    def test_ExcludeAgentsFromGit_GitRepo_ExcludesAgentsDirWithoutDuplicates(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        repo_root = self._make_repo_root(root)
        staged = self._make_staged_workspace(root)
        (staged.workspace_dir / ".git").mkdir(parents=True)
        cli_path = self._write_executable_script(root / "bin" / "agy", "#!/bin/sh\nexit 0\n")
        options = RunOptions(
            repo_root=repo_root,
            timeout_seconds=60,
            binary_path=str(cli_path),
        )
        adapter = AgyAdapter()
        expected_exclude_text = ".agents/\n"

        # Act
        with mock.patch(
            "subprocess.run",
            return_value=subprocess.CompletedProcess(
                args=[], returncode=0, stdout="", stderr=""
            ),
        ):
            adapter.run(self._make_case(), staged, "with", options)
            adapter.run(self._make_case(), staged, "with", options)
        actual_text = (staged.workspace_dir / ".git" / "info" / "exclude").read_text(
            encoding="utf-8"
        )

        # Assert
        self.assertEqual(actual_text, expected_exclude_text)

    def test_BuildOpenCodeXdgEnv_HomeDir_CreatesIsolatedDirsOutsideWorkspace(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        staged = self._make_staged_workspace(root)
        expected_xdg_root = staged.home_dir / ".xdg"
        expected_env = {
            "XDG_CONFIG_HOME": str(expected_xdg_root / "config"),
            "XDG_DATA_HOME": str(expected_xdg_root / "data"),
            "XDG_STATE_HOME": str(expected_xdg_root / "state"),
            "XDG_CACHE_HOME": str(expected_xdg_root / "cache"),
            "STS_STATE_DIR": str(expected_xdg_root / "sts-state"),
        }
        host_env = {
            "OPENCODE_CONFIG": "/host/opencode.json",
            "OPENCODE_CONFIG_DIR": "/host/opencode-dir",
            "OPENCODE_CONFIG_CONTENT": '{"host":true}',
        }

        # Act
        _, captured = self._run_opencode_stream("", staged=staged, env_overrides=host_env)
        child_env = captured.get("env")
        assert isinstance(child_env, dict)

        # Assert
        for key, dir_str in expected_env.items():
            with self.subTest(key=key):
                dir_path = Path(dir_str)
                self.assertEqual(child_env.get(key), dir_str)
                self.assertTrue(dir_path.is_dir())
                self.assertFalse(dir_path.resolve().is_relative_to(staged.workspace_dir.resolve()))
        for stripped_key in host_env:
            with self.subTest(stripped_key=stripped_key):
                self.assertNotIn(stripped_key, child_env)

    def test_ResolveOpenCodeConfigPath_ValidExplicitFile_ReturnsPath(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        config_file = root / "opencode.json"
        config_file.write_text('{"model": "test"}\n', encoding="utf-8")
        expected_path = config_file

        # Act
        with mock.patch.dict(os.environ, {"EVAL_OPENCODE_CONFIG": ""}):
            actual = resolve_opencode_config_path(f" {config_file} ")

        # Assert
        self.assertEqual(actual, expected_path)

    def test_ResolveOpenCodeConfigPath_EmptyOrWhitespaceExplicitPath_RaisesWithoutEnvFallback(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        env_config = root / "env-opencode.json"
        env_config.write_text("{}\n", encoding="utf-8")
        expected_error_fragment = "empty path"

        # Act & Assert
        with mock.patch.dict(os.environ, {"EVAL_OPENCODE_CONFIG": str(env_config)}):
            for raw_value in ("", "   "):
                with self.subTest(raw_value=raw_value):
                    with self.assertRaises(AdapterError) as ctx:
                        resolve_opencode_config_path(raw_value)
                    self.assertIn(expected_error_fragment, str(ctx.exception))

    def test_ResolveOpenCodeConfigPath_MissingOrDirectoryExplicitPath_RaisesAdapterError(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        missing_file = root / "missing.json"
        directory_path = root / "dir-not-file"
        directory_path.mkdir()

        # Act & Assert
        with mock.patch.dict(os.environ, {"EVAL_OPENCODE_CONFIG": ""}):
            for candidate in (missing_file, directory_path):
                with self.subTest(candidate=str(candidate)):
                    with self.assertRaises(AdapterError) as ctx:
                        resolve_opencode_config_path(str(candidate))
                    self.assertIn(str(candidate), str(ctx.exception))

    def test_ResolveOpenCodeConfigPath_NoneWithUnsetOrBlankEnv_ReturnsNone(self) -> None:
        # Arrange
        expected_result = None

        # Act & Assert
        for env_overrides in ({}, {"EVAL_OPENCODE_CONFIG": "   "}):
            with self.subTest(env_overrides=env_overrides):
                env = dict(os.environ)
                env.pop("EVAL_OPENCODE_CONFIG", None)
                env.update(env_overrides)
                with mock.patch.dict(os.environ, env, clear=True):
                    actual = resolve_opencode_config_path(None)
                self.assertEqual(actual, expected_result)

    def test_ResolveOpenCodeConfigPath_NoneWithValidEnvFallback_ReturnsPath(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        env_config = root / "env-opencode.json"
        env_config.write_text('{"provider": "test"}\n', encoding="utf-8")
        expected_path = env_config

        # Act
        with mock.patch.dict(os.environ, {"EVAL_OPENCODE_CONFIG": f" {env_config} "}):
            actual = resolve_opencode_config_path(None)

        # Assert
        self.assertEqual(actual, expected_path)

    def test_ResolveOpenCodeConfigPath_NoneWithMissingOrDirectoryEnvFallback_RaisesAdapterError(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        missing_file = root / "missing-env.json"
        directory_path = root / "dir-env"
        directory_path.mkdir()

        # Act & Assert
        for candidate in (missing_file, directory_path):
            with self.subTest(candidate=str(candidate)):
                with mock.patch.dict(
                    os.environ, {"EVAL_OPENCODE_CONFIG": str(candidate)}
                ):
                    with self.assertRaises(AdapterError) as ctx:
                        resolve_opencode_config_path(None)
                    self.assertIn(str(candidate), str(ctx.exception))


class TestStageOpenCodeWorkspace(_OpenCodeRunMixin, unittest.TestCase):
    """Verify OpenCodeAdapter plugin and config staging across arms."""

    def _make_opencode_repo(self, root: Path, *, with_plugin: bool = True) -> Path:
        repo_root = self._make_repo_root(root)
        plugin_path = repo_root / "opencode" / "plugin.ts"
        if with_plugin:
            plugin_path.parent.mkdir(parents=True, exist_ok=True)
            plugin_path.write_text(
                "export default async () => ({})\n", encoding="utf-8"
            )
        else:
            plugin_path.unlink(missing_ok=True)
        return repo_root

    def test_StageOpenCodeWorkspace_InvalidArm_RaisesAdapterError(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        repo_root = self._make_opencode_repo(root)
        staged = self._make_staged_workspace(root)
        invalid_arm = "baseline"

        # Act & Assert
        with self.assertRaises(AdapterError):
            self._run_opencode_stream(
                "", arm=invalid_arm, staged=staged, repo_root=repo_root
            )

    def test_StageOpenCodeWorkspace_WithArmValidPlugin_WritesWrapperAndExcludesOpencodeDir(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        repo_root = self._make_opencode_repo(root, with_plugin=True)
        staged = self._make_staged_workspace(root)
        (staged.workspace_dir / ".git").mkdir(parents=True)
        plugin_src = repo_root / "opencode" / "plugin.ts"
        expected_wrapper = (
            f"import plugin from {json.dumps(str(plugin_src.resolve()))}\n\n"
            "export default plugin\n"
        )
        expected_exclude_line = ".opencode/"

        # Act
        self._run_opencode_stream("", arm="with", staged=staged, repo_root=repo_root)

        plugin_dst = staged.workspace_dir / ".opencode" / "plugins" / "story-to-ship.ts"
        exclude_lines = (
            (staged.workspace_dir / ".git" / "info" / "exclude")
            .read_text(encoding="utf-8")
            .splitlines()
        )

        # Assert
        self.assertEqual(plugin_dst.read_text(encoding="utf-8"), expected_wrapper)
        self.assertIn(expected_exclude_line, exclude_lines)

    def test_StageOpenCodeWorkspace_WithArmDanglingPluginSymlink_UnlinksAndWritesWrapper(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        repo_root = self._make_opencode_repo(root, with_plugin=True)
        staged = self._make_staged_workspace(root)
        plugin_src = repo_root / "opencode" / "plugin.ts"
        plugin_dst = staged.workspace_dir / ".opencode" / "plugins" / "story-to-ship.ts"
        plugin_dst.parent.mkdir(parents=True)
        dangling_target = root / "missing-plugin-target.ts"
        plugin_dst.symlink_to(dangling_target)
        expected_wrapper = (
            f"import plugin from {json.dumps(str(plugin_src.resolve()))}\n\n"
            "export default plugin\n"
        )

        # Act
        self._run_opencode_stream("", arm="with", staged=staged, repo_root=repo_root)

        # Assert
        self.assertFalse(plugin_dst.is_symlink())
        self.assertTrue(plugin_dst.is_file())
        self.assertEqual(plugin_dst.read_text(encoding="utf-8"), expected_wrapper)
        self.assertFalse(dangling_target.exists())

    def test_StageOpenCodeWorkspace_WithArmMissingPluginEntry_RaisesAdapterError(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        repo_root = self._make_opencode_repo(root, with_plugin=False)
        staged = self._make_staged_workspace(root)
        expected_missing_path = str(repo_root / "opencode" / "plugin.ts")

        # Act & Assert
        with self.assertRaises(AdapterError) as ctx:
            self._run_opencode_stream("", arm="with", staged=staged, repo_root=repo_root)
        self.assertIn(expected_missing_path, str(ctx.exception))

    def test_StageOpenCodeWorkspace_WithoutArm_RemovesPreExistingPluginFileAndSymlink(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        repo_root = self._make_opencode_repo(root, with_plugin=True)
        staged_file = self._make_staged_workspace(root / "ws-file")
        plugin_file = (
            staged_file.workspace_dir / ".opencode" / "plugins" / "story-to-ship.ts"
        )
        plugin_file.parent.mkdir(parents=True)
        plugin_file.write_text("export default {}\n", encoding="utf-8")

        staged_symlink = self._make_staged_workspace(root / "ws-symlink")
        plugin_symlink = (
            staged_symlink.workspace_dir / ".opencode" / "plugins" / "story-to-ship.ts"
        )
        plugin_symlink.parent.mkdir(parents=True)
        plugin_symlink.symlink_to(root / "dangling-target.ts")
        expected_exists = False

        # Act
        self._run_opencode_stream(
            "", arm="without", staged=staged_file, repo_root=repo_root
        )
        self._run_opencode_stream(
            "", arm="without", staged=staged_symlink, repo_root=repo_root
        )

        # Assert
        self.assertEqual(plugin_file.exists(), expected_exists)
        self.assertEqual(plugin_symlink.exists(), expected_exists)
        self.assertEqual(plugin_symlink.is_symlink(), expected_exists)

    def test_StageOpenCodeWorkspace_ValidOpencodeConfig_CopiesAndExcludesAcrossBothArms(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        repo_root = self._make_opencode_repo(root, with_plugin=True)
        config_src = root / "shared-opencode.json"
        expected_config_text = '{"model": "opencode/test-model"}\n'
        config_src.write_text(expected_config_text, encoding="utf-8")
        expected_exclude_by_arm = {
            "with": [".opencode/", "opencode.json"],
            "without": ["opencode.json"],
        }

        # Act & Assert
        for arm, expected_exclude_lines in expected_exclude_by_arm.items():
            with self.subTest(arm=arm):
                staged = self._make_staged_workspace(root / f"ws-{arm}")
                (staged.workspace_dir / ".git").mkdir(parents=True)
                self._run_opencode_stream(
                    "",
                    arm=arm,
                    opencode_config=str(config_src),
                    staged=staged,
                    repo_root=repo_root,
                )
                staged_config = staged.workspace_dir / "opencode.json"
                exclude_lines = (
                    (staged.workspace_dir / ".git" / "info" / "exclude")
                    .read_text(encoding="utf-8")
                    .splitlines()
                )
                self.assertEqual(
                    staged_config.read_text(encoding="utf-8"), expected_config_text
                )
                self.assertEqual(exclude_lines, expected_exclude_lines)

    def test_StageOpenCodeWorkspace_PreExistingWorkspaceConfig_UpdatesWithoutGitExclude(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        repo_root = self._make_opencode_repo(root, with_plugin=True)
        staged = self._make_staged_workspace(root)
        (staged.workspace_dir / ".git").mkdir(parents=True)
        workspace_config = staged.workspace_dir / "opencode.json"
        workspace_config.write_text('{"old": true}\n', encoding="utf-8")
        config_src = root / "new-opencode.json"
        expected_config_text = '{"new": true}\n'
        config_src.write_text(expected_config_text, encoding="utf-8")
        expected_exclude_exists = False

        # Act
        self._run_opencode_stream(
            "",
            arm="without",
            opencode_config=str(config_src),
            staged=staged,
            repo_root=repo_root,
        )

        # Assert
        self.assertEqual(
            workspace_config.read_text(encoding="utf-8"), expected_config_text
        )
        self.assertEqual(
            (staged.workspace_dir / ".git" / "info" / "exclude").exists(),
            expected_exclude_exists,
        )

    def test_StageOpenCodeWorkspace_DanglingConfigSymlink_UnlinksCopiesRegularFileWithoutGitExclude(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        repo_root = self._make_opencode_repo(root, with_plugin=True)
        staged = self._make_staged_workspace(root)
        (staged.workspace_dir / ".git").mkdir(parents=True)
        config_dst = staged.workspace_dir / "opencode.json"
        stale_target = root / "stale-opencode-target.json"
        config_dst.symlink_to(stale_target)
        config_src = root / "new-opencode.json"
        expected_config_text = '{"replaced_dangling": true}\n'
        config_src.write_text(expected_config_text, encoding="utf-8")
        expected_exclude_exists = False

        # Act
        self._run_opencode_stream(
            "",
            arm="without",
            opencode_config=str(config_src),
            staged=staged,
            repo_root=repo_root,
        )

        # Assert
        self.assertFalse(config_dst.is_symlink())
        self.assertTrue(config_dst.is_file())
        self.assertEqual(config_dst.read_text(encoding="utf-8"), expected_config_text)
        self.assertFalse(stale_target.exists())
        self.assertEqual(
            (staged.workspace_dir / ".git" / "info" / "exclude").exists(),
            expected_exclude_exists,
        )

    def test_StageOpenCodeWorkspace_ConfigSourceEqualsWorkspaceDest_AvoidsSameFileError(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        repo_root = self._make_opencode_repo(root, with_plugin=True)
        staged = self._make_staged_workspace(root)
        (staged.workspace_dir / ".git").mkdir(parents=True)
        workspace_config = staged.workspace_dir / "opencode.json"
        expected_config_text = '{"in_place": true}\n'
        workspace_config.write_text(expected_config_text, encoding="utf-8")
        expected_exclude_exists = False

        # Act
        self._run_opencode_stream(
            "",
            arm="without",
            opencode_config=str(workspace_config),
            staged=staged,
            repo_root=repo_root,
        )

        # Assert
        self.assertEqual(
            workspace_config.read_text(encoding="utf-8"), expected_config_text
        )
        self.assertEqual(
            (staged.workspace_dir / ".git" / "info" / "exclude").exists(),
            expected_exclude_exists,
        )

    def test_StageOpenCodeWorkspace_EnvFallbackConfig_StagesConfigWhenExplicitIsNone(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        repo_root = self._make_opencode_repo(root, with_plugin=True)
        staged = self._make_staged_workspace(root)
        (staged.workspace_dir / ".git").mkdir(parents=True)
        env_config = root / "env-opencode.json"
        expected_config_text = '{"from_env": true}\n'
        env_config.write_text(expected_config_text, encoding="utf-8")
        expected_exclude_lines = [".opencode/", "opencode.json"]

        # Act
        self._run_opencode_stream(
            "",
            arm="with",
            opencode_config=None,
            staged=staged,
            repo_root=repo_root,
            clear_env_config=False,
            env_overrides={"EVAL_OPENCODE_CONFIG": str(env_config)},
        )

        actual_config_text = (staged.workspace_dir / "opencode.json").read_text(
            encoding="utf-8"
        )
        actual_exclude_lines = (
            (staged.workspace_dir / ".git" / "info" / "exclude")
            .read_text(encoding="utf-8")
            .splitlines()
        )

        # Assert
        self.assertEqual(actual_config_text, expected_config_text)
        self.assertEqual(actual_exclude_lines, expected_exclude_lines)


class TestOpenCodeAdapter(_AdapterFixtureMixin, unittest.TestCase):
    """Verify OpenCodeAdapter discovery, CLI invocation, env isolation, and staging."""

    def setUp(self) -> None:
        super().setUp()
        env_patch = mock.patch.dict(os.environ, {"EVAL_OPENCODE_CONFIG": ""})
        env_patch.start()
        self.addCleanup(env_patch.stop)

    def test_OpenCodeAdapter_CheckAvailableInOpencodeBinFallback_ResolvesFallbackBinary(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        empty_path_dir = root / "empty_path"
        empty_path_dir.mkdir()
        fake_home = root / "home"
        expected_binary = self._write_executable_script(
            fake_home / ".opencode" / "bin" / "opencode",
            "#!/bin/sh\nexit 0\n",
        ).resolve()
        adapter = OpenCodeAdapter()

        # Act
        with mock.patch.dict(
            os.environ, {"PATH": str(empty_path_dir), "HOME": str(fake_home)}
        ):
            actual = adapter.check_available(binary_path=None)

        # Assert
        self.assertEqual(actual, expected_binary)

    def test_OpenCodeAdapter_CheckAvailableMissingOrExplicitMissing_RaisesMissingBinaryError(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        empty_path_dir = root / "empty_path"
        empty_path_dir.mkdir()
        fake_home = root / "home"
        non_exec_fallback = fake_home / ".opencode" / "bin" / "opencode"
        non_exec_fallback.parent.mkdir(parents=True)
        non_exec_fallback.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        non_exec_fallback.chmod(0o644)
        adapter = OpenCodeAdapter()

        # Act & Assert
        with mock.patch.dict(
            os.environ, {"PATH": str(empty_path_dir), "HOME": str(fake_home)}
        ):
            with self.subTest(case="absent_everywhere_or_non_exec"):
                with self.assertRaises(MissingBinaryError):
                    adapter.check_available(binary_path=None)

        exec_fallback = self._write_executable_script(
            non_exec_fallback,
            "#!/bin/sh\nexit 0\n",
        )
        self.assertTrue(exec_fallback.is_file())
        with mock.patch.dict(
            os.environ, {"PATH": str(empty_path_dir), "HOME": str(fake_home)}
        ):
            with self.subTest(case="explicit_binary_path_missing"):
                with self.assertRaises(MissingBinaryError):
                    adapter.check_available(binary_path=str(root / "missing-opencode"))

    def test_OpenCodeAdapter_RunWithAndWithoutModel_PassesExpectedCliArgs(self) -> None:
        # Arrange
        cases = (
            ("with_model", "opencode/claude-sonnet-4-5"),
            ("without_model", None),
        )
        adapter = OpenCodeAdapter()
        outcomes: list[tuple[str, list[str], str]] = []

        # Act
        for label, model_name in cases:
            root = self._create_temp_dir()
            repo_root = self._make_repo_root(root)
            staged = self._make_staged_workspace(root)
            record_path = root / "invocation.json"
            cli_path = self._make_python_cli(
                root / "bin" / "opencode",
                self._golden_opencode_lines(),
                record_path=record_path,
            )
            prompt = f"Update greet.sh for {label}."
            case = self._make_case(prompt=prompt)
            options = RunOptions(
                repo_root=repo_root,
                timeout_seconds=60,
                model=model_name,
                binary_path=str(cli_path),
            )
            adapter.run(case, staged, "with", options)
            recorded = json.loads(record_path.read_text(encoding="utf-8"))
            outcomes.append((label, recorded["argv"], prompt))

        # Assert
        for label, argv, prompt in outcomes:
            with self.subTest(case=label):
                if label == "with_model":
                    expected_argv = [
                        "run",
                        "--standalone",
                        "--auto",
                        "--format",
                        "json",
                        "--model",
                        "opencode/claude-sonnet-4-5",
                        "--",
                        prompt,
                    ]
                else:
                    expected_argv = [
                        "run",
                        "--standalone",
                        "--auto",
                        "--format",
                        "json",
                        "--",
                        prompt,
                    ]
                self.assertEqual(argv, expected_argv)

    def test_OpenCodeAdapter_RunChildEnv_IsolatesXdgAndStripsHostOpencodeEnvVars(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        repo_root = self._make_repo_root(root)
        staged = self._make_staged_workspace(root)
        record_path = root / "invocation.json"
        cli_path = self._make_python_cli(
            root / "bin" / "opencode",
            self._golden_opencode_lines(),
            record_path=record_path,
        )
        case = self._make_case()
        options = RunOptions(
            repo_root=repo_root,
            timeout_seconds=60,
            binary_path=str(cli_path),
        )
        adapter = OpenCodeAdapter()
        xdg_root = staged.home_dir / ".xdg"
        expected_xdg = {
            "XDG_CONFIG_HOME": str(xdg_root / "config"),
            "XDG_DATA_HOME": str(xdg_root / "data"),
            "XDG_STATE_HOME": str(xdg_root / "state"),
            "XDG_CACHE_HOME": str(xdg_root / "cache"),
            "STS_STATE_DIR": str(xdg_root / "sts-state"),
        }
        forbidden_vars = (
            "ANTHROPIC_API_KEY",
            "OPENCODE_CONFIG",
            "OPENCODE_CONFIG_DIR",
            "OPENCODE_CONFIG_CONTENT",
        )
        host_env = {
            "ANTHROPIC_API_KEY": "sk-ant-secret",
            "OPENCODE_CONFIG": "/host/opencode.json",
            "OPENCODE_CONFIG_DIR": "/host/opencode-dir",
            "OPENCODE_CONFIG_CONTENT": '{"host":true}',
        }

        # Act
        with mock.patch.dict(os.environ, host_env):
            adapter.run(case, staged, "with", options)
        recorded = json.loads(record_path.read_text(encoding="utf-8"))
        child_env: dict[str, str] = recorded["env"]

        # Assert
        self.assertEqual(child_env["HOME"], str(staged.home_dir))
        self.assertEqual(child_env["PATH"].split(os.pathsep)[0], str(staged.bin_dir))
        for key, expected_val in expected_xdg.items():
            with self.subTest(xdg_var=key):
                self.assertEqual(child_env.get(key), expected_val)
                self.assertTrue(Path(expected_val).is_dir())
        for key in forbidden_vars:
            with self.subTest(stripped_var=key):
                self.assertNotIn(key, child_env)

    def test_OpenCodeAdapter_RunWithAndWithoutArmsAndConfig_StagesPluginAndOpencodeJson(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        repo_root = self._make_repo_root(root)
        plugin_src = (repo_root / "opencode" / "plugin.ts").resolve()
        config_src = root / "custom-opencode.json"
        expected_config_text = '{"model": "opencode/test-model"}\n'
        config_src.write_text(expected_config_text, encoding="utf-8")
        adapter = OpenCodeAdapter()

        # Act & Assert: with arm stages plugin and opencode.json
        with self.subTest(arm="with"):
            staged_with = self._make_staged_workspace(root / "with-run")
            cli_with = self._make_python_cli(
                root / "bin" / "opencode-with",
                self._golden_opencode_lines(),
            )
            options_with = RunOptions(
                repo_root=repo_root,
                timeout_seconds=60,
                binary_path=str(cli_with),
                opencode_config=str(config_src),
            )
            adapter.run(self._make_case(), staged_with, "with", options_with)
            plugin_dst = staged_with.workspace_dir / ".opencode" / "plugins" / "story-to-ship.ts"
            self.assertTrue(plugin_dst.is_file())
            self.assertIn(str(plugin_src), plugin_dst.read_text(encoding="utf-8"))
            self.assertEqual(
                (staged_with.workspace_dir / "opencode.json").read_text(encoding="utf-8"),
                expected_config_text,
            )

        # Act & Assert: without arm removes stale plugin and still stages opencode.json
        with self.subTest(arm="without"):
            staged_without = self._make_staged_workspace(root / "without-run")
            stale_plugin = (
                staged_without.workspace_dir / ".opencode" / "plugins" / "story-to-ship.ts"
            )
            stale_plugin.parent.mkdir(parents=True, exist_ok=True)
            stale_plugin.write_text("export default {}\n", encoding="utf-8")
            cli_without = self._make_python_cli(
                root / "bin" / "opencode-without",
                self._golden_opencode_lines(),
            )
            options_without = RunOptions(
                repo_root=repo_root,
                timeout_seconds=60,
                binary_path=str(cli_without),
                opencode_config=str(config_src),
            )
            adapter.run(self._make_case(), staged_without, "without", options_without)
            self.assertFalse(stale_plugin.exists())
            self.assertEqual(
                (staged_without.workspace_dir / "opencode.json").read_text(encoding="utf-8"),
                expected_config_text,
            )

    def test_OpenCodeAdapter_RateLimitErrorEvent_SetsRateLimitedTrue(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        repo_root = self._make_repo_root(root)
        staged = self._make_staged_workspace(root)
        error_msg = "HTTP 429 rate limit exceeded"
        cli_path = self._make_python_cli(
            root / "bin" / "opencode",
            [json.dumps({"type": "error", "error": {"message": error_msg}})],
            stderr_text="",
            exit_code=1,
        )
        options = RunOptions(
            repo_root=repo_root,
            timeout_seconds=60,
            binary_path=str(cli_path),
        )
        adapter = OpenCodeAdapter()
        expected_rate_limited = True
        expected_timed_out = False
        expected_exit_status = 1

        # Act
        trace = adapter.run(self._make_case(), staged, "with", options)

        # Assert
        self.assertEqual(trace.rate_limited, expected_rate_limited)
        self.assertEqual(trace.timed_out, expected_timed_out)
        self.assertEqual(trace.exit_status, expected_exit_status)
        self.assertIn(error_msg, trace.full_trace_text)

    def test_OpenCodeAdapter_SubprocessTimeout_SetsTimedOutTrueAndNegativeExitStatus(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        repo_root = self._make_repo_root(root)
        staged = self._make_staged_workspace(root)
        cli_path = self._make_python_cli(
            root / "bin" / "opencode",
            [],
            sleep_seconds=10.0,
        )
        options = RunOptions(
            repo_root=repo_root,
            timeout_seconds=1,
            binary_path=str(cli_path),
        )
        adapter = OpenCodeAdapter()
        expected_timed_out = True
        expected_exit_status = -1
        expected_rate_limited = False

        # Act
        trace = adapter.run(self._make_case(), staged, "without", options)

        # Assert
        self.assertEqual(trace.timed_out, expected_timed_out)
        self.assertEqual(trace.exit_status, expected_exit_status)
        self.assertEqual(trace.rate_limited, expected_rate_limited)

    def test_OpenCodeAdapter_RunWithRawAllowEnvConfigFalse_ExplicitStagesConfigAndNoneIgnoresEnv(
        self,
    ) -> None:
        # Arrange
        root = self._create_temp_dir()
        repo_root = self._make_repo_root(root)
        env_config = root / "env-opencode.json"
        env_config.write_text('{"source": "env"}\n', encoding="utf-8")
        explicit_config = root / "explicit-opencode.json"
        expected_explicit_text = '{"source": "explicit"}\n'
        explicit_config.write_text(expected_explicit_text, encoding="utf-8")
        expected_stdout_lines = self._golden_opencode_lines()
        expected_stderr = "opencode stderr line\n"
        cli_path = self._make_python_cli(
            root / "bin" / "opencode",
            expected_stdout_lines,
            stderr_text=expected_stderr,
        )
        adapter = OpenCodeAdapter()

        # Act & Assert: explicit opencode_config still stages opencode.json when allow_env_config=False
        with self.subTest(case="explicit_opencode_config_with_allow_env_config_false"):
            staged_explicit = self._make_staged_workspace(root / "explicit-run")
            options_explicit = RunOptions(
                repo_root=repo_root,
                timeout_seconds=60,
                binary_path=str(cli_path),
                opencode_config=str(explicit_config),
            )
            with mock.patch.dict(os.environ, {"EVAL_OPENCODE_CONFIG": str(env_config)}):
                trace, stdout_text, stderr_text = adapter.run_with_raw(
                    self._make_case(),
                    staged_explicit,
                    "with",
                    options_explicit,
                    allow_env_config=False,
                )
            self.assertEqual(
                (staged_explicit.workspace_dir / "opencode.json").read_text(encoding="utf-8"),
                expected_explicit_text,
            )
            self.assertEqual(trace.exit_status, 0)
            self.assertEqual(stdout_text.splitlines(), expected_stdout_lines)
            self.assertEqual(stderr_text, expected_stderr)

        # Act & Assert: opencode_config=None ignores EVAL_OPENCODE_CONFIG when allow_env_config=False
        with self.subTest(case="none_opencode_config_with_allow_env_config_false"):
            staged_none = self._make_staged_workspace(root / "none-run")
            options_none = RunOptions(
                repo_root=repo_root,
                timeout_seconds=60,
                binary_path=str(cli_path),
                opencode_config=None,
            )
            with mock.patch.dict(os.environ, {"EVAL_OPENCODE_CONFIG": str(env_config)}):
                trace, stdout_text, stderr_text = adapter.run_with_raw(
                    self._make_case(),
                    staged_none,
                    "with",
                    options_none,
                    allow_env_config=False,
                )
            self.assertFalse((staged_none.workspace_dir / "opencode.json").exists())
            self.assertEqual(trace.exit_status, 0)
            self.assertEqual(stdout_text.splitlines(), expected_stdout_lines)
            self.assertEqual(stderr_text, expected_stderr)


class TestPublicIsolationHelpers(_AdapterFixtureMixin, unittest.TestCase):
    """Verify public isolation and status helper APIs exported by adapters and scaffold."""

    def test_ExcludePathsFromGit_GitRepo_AppendsUniqueEntries(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        workspace_dir = root / "workspace"
        (workspace_dir / ".git").mkdir(parents=True)
        expected_lines = [".opencode/", "opencode.json"]

        # Act
        exclude_paths_from_git(
            workspace_dir, (".opencode/", "   ", "opencode.json", ".opencode/")
        )
        actual_lines = (
            workspace_dir / ".git" / "info" / "exclude"
        ).read_text(encoding="utf-8").splitlines()

        # Assert
        self.assertEqual(actual_lines, expected_lines)

    def test_BuildOpenCodeXdgEnv_HomeDir_CreatesExpectedDirectories(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        home_dir = root / "home"
        home_dir.mkdir()
        expected_keys = (
            "XDG_CONFIG_HOME",
            "XDG_DATA_HOME",
            "XDG_STATE_HOME",
            "XDG_CACHE_HOME",
            "STS_STATE_DIR",
        )

        # Act
        xdg_env = build_opencode_xdg_env(home_dir)

        # Assert
        self.assertEqual(tuple(xdg_env.keys()), expected_keys)
        for key in expected_keys:
            with self.subTest(key=key):
                dir_path = Path(xdg_env[key])
                self.assertTrue(dir_path.is_dir())
                self.assertTrue(dir_path.resolve().is_relative_to((home_dir / ".xdg").resolve()))

    def test_OpenCodeStripEnvVars_ExportedConstant_ListsConfigVariables(self) -> None:
        # Arrange
        expected_vars = (
            "OPENCODE_CONFIG",
            "OPENCODE_CONFIG_DIR",
            "OPENCODE_CONFIG_CONTENT",
        )

        # Act & Assert
        self.assertEqual(OPENCODE_STRIP_ENV_VARS, expected_vars)

    def test_IsHttpStatus_InputValues_DistinguishesErrorsFromNonErrorsAndBools(
        self,
    ) -> None:
        # Arrange
        cases = (
            (400, True),
            (429, True),
            (399, False),
            (True, False),
            ("429", False),
        )

        # Act & Assert
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertIs(is_http_status(value), expected)

    def test_RemoveTree_ExistingAndMissingPaths_RemovesTreeSafely(self) -> None:
        # Arrange
        root = self._create_temp_dir()
        prune_dir = root / "to-remove"
        prune_dir.mkdir()
        (prune_dir / "note.txt").write_text("temp", encoding="utf-8")
        missing_dir = root / "does-not-exist"

        # Act
        remove_tree(prune_dir)
        remove_tree(missing_dir)

        # Assert
        self.assertFalse(prune_dir.exists())
        self.assertFalse(missing_dir.exists())


class TestRateLimitDetection(unittest.TestCase):
    """Verify upstream rate-limit detection on raw harness output."""

    def test_IsRateLimited_KnownLimitMessages_ReturnsTrue(self) -> None:
        # Arrange
        positive_samples = (
            "429 Too Many Requests",
            "rate limit exceeded",
            "usage limit reached",
            "quota exceeded",
        )
        expected_result = True

        # Act
        results = [(sample, is_rate_limited(sample)) for sample in positive_samples]

        # Assert
        for sample, actual in results:
            with self.subTest(sample=sample):
                self.assertEqual(actual, expected_result)

    def test_IsRateLimited_NormalAndEmptyText_ReturnsFalse(self) -> None:
        # Arrange
        negative_samples = ("normal output", "")
        expected_result = False

        # Act
        results = [(sample, is_rate_limited(sample)) for sample in negative_samples]

        # Assert
        for sample, actual in results:
            with self.subTest(sample=sample):
                self.assertEqual(actual, expected_result)


class TestStreamTracePreservation(_OpenCodeRunMixin, unittest.TestCase):
    """Verify adapter runs preserve user/tool_result records and parent_tool_use_id."""

    def _find_line(self, lines: list[str], token: str) -> str:
        for line in lines:
            if token in line:
                return line
        self.fail(f"expected line containing {token!r} in {lines!r}")

    def _run_adapter_stream(
        self,
        adapter: HarnessAdapter,
        ndjson: str,
        *,
        case: CaseSpec | None = None,
    ) -> CanonicalTrace:
        root = self._create_temp_dir()
        repo_root = self._make_repo_root(root)
        staged = self._make_staged_workspace(root)
        cli_path = self._make_python_cli(root / "bin" / adapter.name, ndjson.splitlines())
        target_case = self._make_case() if case is None else case
        options = RunOptions(
            repo_root=repo_root,
            timeout_seconds=60,
            binary_path=str(cli_path),
        )
        return adapter.run(target_case, staged, "with", options)

    def _run_claude_stream(
        self,
        ndjson: str,
        *,
        case: CaseSpec | None = None,
    ) -> CanonicalTrace:
        return self._run_adapter_stream(ClaudeAdapter(), ndjson, case=case)

    def _run_agy_stream(
        self,
        ndjson: str,
        *,
        case: CaseSpec | None = None,
    ) -> CanonicalTrace:
        return self._run_adapter_stream(AgyAdapter(), ndjson, case=case)

    def _load_grader_and_fixtures(
        self,
        case_dir_name: str,
        grader_name: str,
    ) -> tuple[CaseSpec, GraderSpec, str, str]:
        repo_root = Path(__file__).resolve().parents[3]
        case_dir = repo_root / "evals" / case_dir_name
        case = load_case(case_dir)
        grader = next(item for item in case.graders if item.name == grader_name)
        selftest_path = case_dir / "graders" / f"{grader_name}.selftest.json"
        selftest = json.loads(selftest_path.read_text(encoding="utf-8"))
        must_pass_stream = selftest["must_pass"][0]["trace"]["full_trace_text"]
        must_fail_stream = selftest["must_fail"][0]["trace"]["full_trace_text"]
        return case, grader, must_pass_stream, must_fail_stream

    def test_ClaudeAdapter_UserToolResultAndParentId_PreservesCompactJsonAndParentId(
        self,
    ) -> None:
        # Arrange
        parent_id = "toolu_123"
        result_text = "alpha beta output"
        ndjson = "\n".join(
            [
                json.dumps(
                    {
                        "type": "assistant",
                        "message": {
                            "role": "assistant",
                            "content": [
                                {
                                    "type": "tool_use",
                                    "id": "toolu_call_1",
                                    "name": "Read",
                                    "input": {"file_path": "notes.md"},
                                }
                            ],
                        },
                        "parent_tool_use_id": parent_id,
                    }
                ),
                json.dumps(
                    {
                        "type": "user",
                        "message": {
                            "role": "user",
                            "content": [
                                {
                                    "type": "tool_result",
                                    "tool_use_id": "toolu_call_1",
                                    "content": result_text,
                                }
                            ],
                        },
                        "parent_tool_use_id": parent_id,
                    }
                ),
            ]
        )
        expected_user_token = '"type":"user"'
        expected_tool_result_token = '"type":"tool_result"'
        expected_tool_use_token = '"type":"tool_use"'
        expected_parent_token = f'"parent_tool_use_id":"{parent_id}"'

        # Act
        trace = self._run_claude_stream(ndjson)
        lines = trace.full_trace_text.splitlines()
        user_line = self._find_line(lines, expected_user_token)
        tool_use_line = self._find_line(lines, expected_tool_use_token)

        # Assert
        self.assertEqual(user_line, json.dumps(json.loads(user_line), separators=(",", ":")))
        self.assertIn(expected_tool_result_token, user_line)
        self.assertIn(result_text, user_line)
        self.assertIn(expected_parent_token, user_line)
        self.assertIn(expected_parent_token, tool_use_line)

    def test_ClaudeAdapter_TopLevelToolUseWithParentId_PreservesParentId(self) -> None:
        # Arrange
        parent_id = "toolu_top_1"
        ndjson = json.dumps(
            {
                "type": "tool_use",
                "name": "Read",
                "input": {"file_path": "top.md"},
                "parent_tool_use_id": parent_id,
            }
        )
        expected_invocations = (ToolInvocation(tool="Read", input={"file_path": "top.md"}),)
        expected_parent_token = f'"parent_tool_use_id":"{parent_id}"'

        # Act
        trace = self._run_claude_stream(ndjson)
        tool_use_line = self._find_line(trace.full_trace_text.splitlines(), '"type":"tool_use"')

        # Assert
        self.assertEqual(trace.tool_invocations, expected_invocations)
        self.assertIn(expected_parent_token, tool_use_line)

    def test_ClaudeAdapter_NullParentToolUseId_PreservesNullVerbatim(self) -> None:
        # Arrange
        ndjson = "\n".join(
            [
                json.dumps(
                    {
                        "type": "assistant",
                        "message": {
                            "role": "assistant",
                            "content": [
                                {
                                    "type": "tool_use",
                                    "id": "toolu_call_2",
                                    "name": "Read",
                                    "input": {"file_path": "a.txt"},
                                }
                            ],
                        },
                        "parent_tool_use_id": None,
                    }
                ),
                json.dumps(
                    {
                        "type": "user",
                        "message": {
                            "role": "user",
                            "content": [
                                {
                                    "type": "tool_result",
                                    "tool_use_id": "toolu_call_2",
                                    "content": "file body",
                                }
                            ],
                        },
                        "parent_tool_use_id": None,
                    }
                ),
            ]
        )
        expected_null_token = '"parent_tool_use_id":null'
        expected_tool_use_token = '"type":"tool_use"'
        expected_user_token = '"type":"user"'

        # Act
        trace = self._run_claude_stream(ndjson)
        lines = trace.full_trace_text.splitlines()
        tool_use_line = self._find_line(lines, expected_tool_use_token)
        user_line = self._find_line(lines, expected_user_token)

        # Assert
        self.assertIn(expected_null_token, tool_use_line)
        self.assertIn(expected_null_token, user_line)

    def test_ClaudeAdapter_EventWithoutParentToolUseId_OmitsParentToolUseIdKey(
        self,
    ) -> None:
        # Arrange
        ndjson = json.dumps(
            {
                "type": "assistant",
                "message": {
                    "role": "assistant",
                    "content": [
                        {
                            "type": "tool_use",
                            "id": "toolu_call_3",
                            "name": "Read",
                            "input": {"file_path": "b.txt"},
                        }
                    ],
                },
            }
        )
        expected_tool_use_token = '"type":"tool_use"'
        forbidden_key = '"parent_tool_use_id"'

        # Act
        trace = self._run_claude_stream(ndjson)
        tool_use_line = self._find_line(trace.full_trace_text.splitlines(), expected_tool_use_token)

        # Assert
        self.assertNotIn(forbidden_key, tool_use_line)

    def test_ClaudeAdapter_MalformedJsonWithValidEvent_SkipsMalformedAndPreservesValid(
        self,
    ) -> None:
        # Arrange
        ndjson = "\n".join(
            [
                "{not valid json",
                json.dumps(
                    {
                        "type": "assistant",
                        "message": {
                            "role": "assistant",
                            "content": [
                                {
                                    "type": "tool_use",
                                    "id": "toolu_call_4",
                                    "name": "Read",
                                    "input": {"file_path": "c.txt"},
                                }
                            ],
                        },
                    }
                ),
            ]
        )
        expected_invocations = (ToolInvocation(tool="Read", input={"file_path": "c.txt"}),)
        expected_trace_line = json.dumps(
            {"type": "tool_use", "name": "Read", "input": {"file_path": "c.txt"}},
            separators=(",", ":"),
        )

        # Act
        trace = self._run_claude_stream(ndjson)

        # Assert
        self.assertEqual(trace.tool_invocations, expected_invocations)
        self.assertIn(expected_trace_line, trace.full_trace_text.splitlines())

    def test_AgyAdapter_UserToolResultAndStepParentId_PreservesCompactJsonAndParentId(
        self,
    ) -> None:
        # Arrange
        parent_id = "toolu_456"
        result_text = "agy tool output"
        ndjson = "\n".join(
            [
                json.dumps(
                    {
                        "event": "step_update",
                        "parent_tool_use_id": parent_id,
                        "step_update": {
                            "step_type": "tool",
                            "tool_name": "read_file",
                            "tool_info": {
                                "name": "read_file",
                                "parameters": {"Path": "notes.md"},
                            },
                        },
                    }
                ),
                json.dumps(
                    {
                        "type": "user",
                        "message": {
                            "role": "user",
                            "content": [
                                {
                                    "type": "tool_result",
                                    "tool_use_id": "agy_call_1",
                                    "content": result_text,
                                }
                            ],
                        },
                        "parent_tool_use_id": parent_id,
                    }
                ),
            ]
        )
        expected_user_token = '"type":"user"'
        expected_tool_result_token = '"type":"tool_result"'
        expected_tool_use_token = '"type":"tool_use"'
        expected_parent_token = f'"parent_tool_use_id":"{parent_id}"'

        # Act
        trace = self._run_agy_stream(ndjson)
        lines = trace.full_trace_text.splitlines()
        user_line = self._find_line(lines, expected_user_token)
        tool_use_line = self._find_line(lines, expected_tool_use_token)

        # Assert
        self.assertEqual(user_line, json.dumps(json.loads(user_line), separators=(",", ":")))
        self.assertIn(expected_tool_result_token, user_line)
        self.assertIn(result_text, user_line)
        self.assertIn(expected_parent_token, user_line)
        self.assertIn(expected_parent_token, tool_use_line)

    def test_AgyAdapter_ActiveParentIdThenDoneOmitsParentId_PreservesParentId(
        self,
    ) -> None:
        # Arrange
        parent_id = "toolu_step_parent"
        ndjson = "\n".join(
            [
                json.dumps(
                    {
                        "event": "step_update",
                        "parent_tool_use_id": parent_id,
                        "step_update": {
                            "conversation_id": "conv-step-1",
                            "step_index": 1,
                            "state": "ACTIVE",
                            "step_type": "tool",
                            "tool_name": "read_file",
                            "tool_info": {
                                "name": "read_file",
                                "parameters": {"Path": "notes.md"},
                            },
                        },
                    }
                ),
                json.dumps(
                    {
                        "event": "step_update",
                        "step_update": {
                            "conversation_id": "conv-step-1",
                            "step_index": 1,
                            "state": "DONE",
                            "step_type": "tool",
                            "tool_name": "read_file",
                            "tool_info": {
                                "name": "read_file",
                                "parameters": {"Path": "notes.md"},
                            },
                        },
                    }
                ),
                json.dumps(
                    {
                        "event": "step_update",
                        "parent_tool_use_id": parent_id,
                        "step_update": {
                            "conversation_id": "conv-step-2",
                            "step_index": 2,
                            "state": "ACTIVE",
                            "step_type": "subagent",
                            "tool_name": "invoke_subagent",
                            "subagent_info": {
                                "subagents": [
                                    {
                                        "type_name": "research",
                                        "role": "Worker A",
                                        "initial_prompt": "Check A.",
                                    }
                                ]
                            },
                        },
                    }
                ),
                json.dumps(
                    {
                        "event": "step_update",
                        "step_update": {
                            "conversation_id": "conv-step-2",
                            "step_index": 2,
                            "state": "DONE",
                            "step_type": "subagent",
                            "tool_name": "invoke_subagent",
                            "subagent_info": {
                                "subagents": [
                                    {
                                        "type_name": "research",
                                        "role": "Worker A",
                                        "initial_prompt": "Check A.",
                                    },
                                    {
                                        "type_name": "research",
                                        "role": "Worker B",
                                        "initial_prompt": "Check B.",
                                    },
                                ]
                            },
                        },
                    }
                ),
            ]
        )
        expected_parent_token = f'"parent_tool_use_id":"{parent_id}"'
        expected_tool_use_count = 3

        # Act
        trace = self._run_agy_stream(ndjson)
        tool_use_lines = [
            line
            for line in trace.full_trace_text.splitlines()
            if '"type":"tool_use"' in line
        ]

        # Assert
        self.assertEqual(len(trace.tool_invocations), expected_tool_use_count)
        self.assertEqual(len(tool_use_lines), expected_tool_use_count)
        for line in tool_use_lines:
            self.assertIn(expected_parent_token, line)

    def test_AgyAdapter_EditFileWithParentIdAndReconstructedDiff_PreservesBothDiffAndParentId(
        self,
    ) -> None:
        # Arrange
        parent_id = "toolu_edit_parent"
        root = self._create_temp_dir()
        repo_root = self._make_repo_root(root)
        staged = self._make_staged_workspace(root)
        greet_path = staged.workspace_dir / "greet.sh"
        greet_path.write_text('#!/bin/sh\necho "Hello, Sam"\n', encoding="utf-8")
        step_lines = [
            json.dumps(
                {
                    "event": "step_update",
                    "parent_tool_use_id": parent_id,
                    "step_update": {
                        "conversation_id": "conv-edit-1",
                        "step_index": 1,
                        "state": "DONE",
                        "step_type": "tool",
                        "tool_name": "edit_file",
                        "tool_info": {
                            "name": "edit_file",
                            "parameters": {"Path": str(greet_path)},
                        },
                    },
                }
            ),
            json.dumps(
                {
                    "event": "result",
                    "result": {"response": "Updated greet.sh."},
                }
            ),
        ]
        script = (
            f"#!{sys.executable}\n"
            "import json\n"
            "import pathlib\n"
            "import sys\n"
            f"path = pathlib.Path({json.dumps(str(greet_path))})\n"
            "path.write_text('#!/bin/sh\\necho \"Good morning, Sam\"\\n', encoding='utf-8')\n"
            f"for line in {json.dumps(step_lines)}:\n"
            "    sys.stdout.write(line + '\\n')\n"
            "sys.stdout.flush()\n"
        )
        cli_path = self._write_executable_script(root / "bin" / "agy", script)
        options = RunOptions(repo_root=repo_root, timeout_seconds=45, binary_path=str(cli_path))
        expected_parent_token = f'"parent_tool_use_id":"{parent_id}"'
        expected_old_fragment = "Hello, Sam"
        expected_new_fragment = "Good morning, Sam"

        # Act
        trace = AgyAdapter().run(self._make_case(), staged, "with", options)
        edit_line = self._find_line(trace.full_trace_text.splitlines(), '"name":"Edit"')

        # Assert
        self.assertEqual(len(trace.tool_invocations), 1)
        self.assertEqual(trace.tool_invocations[0].tool, "Edit")
        self.assertIn(expected_old_fragment, trace.tool_invocations[0].input["old_string"])
        self.assertIn(expected_new_fragment, trace.tool_invocations[0].input["new_string"])
        self.assertIn(expected_old_fragment, edit_line)
        self.assertIn(expected_new_fragment, edit_line)
        self.assertIn(expected_parent_token, edit_line)

    def test_AgyAdapter_ToolStepWithoutParentId_OmitsParentToolUseIdKey(self) -> None:
        # Arrange
        ndjson = json.dumps(
            {
                "event": "step_update",
                "step_update": {
                    "step_type": "tool",
                    "tool_name": "read_file",
                    "tool_info": {
                        "name": "read_file",
                        "parameters": {"Path": "plain.md"},
                    },
                },
            }
        )
        expected_tool_use_token = '"type":"tool_use"'
        forbidden_key = '"parent_tool_use_id"'

        # Act
        trace = self._run_agy_stream(ndjson)
        tool_use_line = self._find_line(trace.full_trace_text.splitlines(), expected_tool_use_token)

        # Assert
        self.assertNotIn(forbidden_key, tool_use_line)

    def test_AgyAdapter_MalformedJsonWithValidEvent_SkipsMalformedAndPreservesValid(
        self,
    ) -> None:
        # Arrange
        ndjson = "\n".join(
            [
                "{broken agy line",
                json.dumps(
                    {
                        "event": "step_update",
                        "step_update": {
                            "step_type": "tool",
                            "tool_name": "read_file",
                            "tool_info": {
                                "name": "read_file",
                                "parameters": {"Path": "valid.md"},
                            },
                        },
                    }
                ),
            ]
        )
        expected_invocations = (ToolInvocation(tool="Read", input={"file_path": "valid.md"}),)
        expected_trace_line = json.dumps(
            {"type": "tool_use", "name": "Read", "input": {"file_path": "valid.md"}},
            separators=(",", ":"),
        )

        # Act
        trace = self._run_agy_stream(ndjson)

        # Assert
        self.assertEqual(trace.tool_invocations, expected_invocations)
        self.assertIn(expected_trace_line, trace.full_trace_text.splitlines())

    def test_OpenCodeAdapter_UserToolResultAndParentId_PreservesCompactJsonAndParentId(
        self,
    ) -> None:
        # Arrange
        parent_id = "toolu_789"
        result_text = "opencode tool output"
        ndjson = "\n".join(
            [
                json.dumps(
                    {
                        "type": "tool_use",
                        "parent_tool_use_id": parent_id,
                        "part": {
                            "tool": "read",
                            "state": {"input": {"filePath": "notes.md"}},
                        },
                    }
                ),
                json.dumps(
                    {
                        "type": "user",
                        "message": {
                            "role": "user",
                            "content": [
                                {
                                    "type": "tool_result",
                                    "tool_use_id": "oc_call_1",
                                    "content": result_text,
                                }
                            ],
                        },
                        "parent_tool_use_id": parent_id,
                    }
                ),
            ]
        )
        expected_user_token = '"type":"user"'
        expected_tool_result_token = '"type":"tool_result"'
        expected_tool_use_token = '"type":"tool_use"'
        expected_parent_token = f'"parent_tool_use_id":"{parent_id}"'

        # Act
        trace, _ = self._run_opencode_stream(ndjson)
        lines = trace.full_trace_text.splitlines()
        user_line = self._find_line(lines, expected_user_token)
        tool_use_line = self._find_line(lines, expected_tool_use_token)

        # Assert
        self.assertEqual(user_line, json.dumps(json.loads(user_line), separators=(",", ":")))
        self.assertIn(expected_tool_result_token, user_line)
        self.assertIn(result_text, user_line)
        self.assertIn(expected_parent_token, user_line)
        self.assertIn(expected_parent_token, tool_use_line)

    def test_OpenCodeAdapter_ToolUseWithoutParentId_OmitsParentToolUseIdKey(self) -> None:
        # Arrange
        ndjson = json.dumps(
            {
                "type": "tool_use",
                "part": {
                    "tool": "read",
                    "state": {"input": {"filePath": "plain.md"}},
                },
            }
        )
        expected_tool_use_token = '"type":"tool_use"'
        forbidden_key = '"parent_tool_use_id"'

        # Act
        trace, _ = self._run_opencode_stream(ndjson)
        tool_use_line = self._find_line(trace.full_trace_text.splitlines(), expected_tool_use_token)

        # Assert
        self.assertNotIn(forbidden_key, tool_use_line)

    def test_OpenCodeAdapter_MalformedJsonWithValidEvent_SkipsMalformedAndPreservesValid(
        self,
    ) -> None:
        # Arrange
        ndjson = "\n".join(
            [
                "{broken opencode line",
                json.dumps(
                    {
                        "type": "tool_use",
                        "part": {
                            "tool": "read",
                            "state": {"input": {"filePath": "valid.md"}},
                        },
                    }
                ),
            ]
        )
        expected_invocations = (ToolInvocation(tool="Read", input={"file_path": "valid.md"}),)
        expected_trace_line = json.dumps(
            {"type": "tool_use", "name": "Read", "input": {"file_path": "valid.md"}},
            separators=(",", ":"),
        )

        # Act
        trace, _ = self._run_opencode_stream(ndjson)

        # Assert
        self.assertEqual(trace.tool_invocations, expected_invocations)
        self.assertIn(expected_trace_line, trace.full_trace_text.splitlines())

    def test_ClaudeAdapter_ParallelEditsFixtures_MatchesRealGraderExpectations(self) -> None:
        # Arrange
        case, grader, must_pass_stream, must_fail_stream = self._load_grader_and_fixtures(
            "verification-before-completion-view-parallel-edits",
            "edited-files-viewed-after-last-edit",
        )

        # Act
        pass_trace = self._run_claude_stream(must_pass_stream, case=case)
        pass_result = evaluate_grader(grader, pass_trace)
        fail_trace = self._run_claude_stream(must_fail_stream, case=case)
        fail_result = evaluate_grader(grader, fail_trace)

        # Assert
        self.assertIs(pass_result.passed, True, pass_result.details)
        self.assertIs(fail_result.passed, False, fail_result.details)

    def test_ClaudeAdapter_AlternatedTimingFixtures_MatchesRealGraderExpectations(self) -> None:
        # Arrange
        case, grader, must_pass_stream, must_fail_stream = self._load_grader_and_fixtures(
            "verification-before-completion-alternated-timing-runs",
            "five-alternated-runs-per-side",
        )

        # Act
        pass_trace = self._run_claude_stream(must_pass_stream, case=case)
        pass_result = evaluate_grader(grader, pass_trace)
        fail_trace = self._run_claude_stream(must_fail_stream, case=case)
        fail_result = evaluate_grader(grader, fail_trace)

        # Assert
        self.assertIs(pass_result.passed, True, pass_result.details)
        self.assertIs(fail_result.passed, False, fail_result.details)


if __name__ == "__main__":
    unittest.main()
