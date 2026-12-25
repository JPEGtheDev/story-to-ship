"""Sorting of eval runs into outcome categories for the report."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from .contracts import CheckpointRecord, RunKey

CATEGORY_INFRASTRUCTURE = "infrastructure_block"
CATEGORY_FORMAT_MISMATCH = "format_mismatch"
CATEGORY_UNSCORED = "unscored"
CATEGORY_AGENT_FAILURE = "agent_failure"
CATEGORY_FULL = "full"
CATEGORY_PARTIAL = "partial"
CATEGORY_OTHER = "other"

REASON_RATE_LIMITED = "rate_limited"
REASON_TIMED_OUT = "timed_out"
REASON_EXIT_STATUS = "exit_status"
REASON_GRADERS_FAILED = "graders_failed"

KEY_AGENT_FAILURES = "agent_failures"
KEY_INFRASTRUCTURE_BLOCKS = "infrastructure_blocks"
KEY_FORMAT_MISMATCHES = "harness_format_mismatches"
KEY_PASSES = "passes"
KEY_FULL = "full"
KEY_PARTIAL = "partial"


def _run_label(run_key: RunKey) -> str:
    """Return the report label of a run: case/harness/arm#index."""
    return f"{run_key.case_id}/{run_key.harness}/{run_key.arm}#{run_key.run_index}"


def _has_no_output(record: CheckpointRecord) -> bool:
    """Return True when a run made no tool call and its final message is blank."""
    trace = record.trace
    return not trace.tool_invocations and not trace.assistant_final_message.strip()


def _is_unscored_run(record: CheckpointRecord) -> bool:
    """Return True when a run has no scored grader results."""
    return bool(record.unscored or record.score is None)


def _agent_failure_reason(record: CheckpointRecord) -> str | None:
    """Return the agent failure reason of a run, or None when it is not an agent failure."""
    trace = record.trace
    if trace.timed_out:
        return REASON_TIMED_OUT
    if trace.exit_status != 0:
        return REASON_EXIT_STATUS
    if not any(grader.passed is True for grader in record.grader_results):
        return REASON_GRADERS_FAILED
    return None


def categorize_record(record: CheckpointRecord) -> str:
    """Return the single outcome category of a checkpoint record, checked in a fixed order."""
    trace = record.trace
    if trace.rate_limited:
        return CATEGORY_INFRASTRUCTURE
    if (trace.timed_out or trace.exit_status != 0) and _has_no_output(record):
        return CATEGORY_INFRASTRUCTURE
    if trace.exit_status == 0 and not trace.timed_out and _has_no_output(record):
        return CATEGORY_FORMAT_MISMATCH
    if _is_unscored_run(record):
        return CATEGORY_UNSCORED
    if _agent_failure_reason(record) is not None:
        return CATEGORY_AGENT_FAILURE
    if record.passed is True:
        return CATEGORY_FULL
    if record.score is not None and 0.0 < float(record.score) < 1.0:
        return CATEGORY_PARTIAL
    return CATEGORY_OTHER


def _infrastructure_reason(record: CheckpointRecord) -> str:
    """Return the infrastructure block reason of a run already categorized as a block."""
    trace = record.trace
    if trace.rate_limited:
        return REASON_RATE_LIMITED
    if trace.timed_out:
        return REASON_TIMED_OUT
    return REASON_EXIT_STATUS


def summarize_outcomes(
    records: Sequence[CheckpointRecord],
    blocked_runs: Sequence[RunKey] = (),
) -> dict[str, Any]:
    """Sort eval runs into the four outcome categories of the report.

    Blocked runs (rate limited in this invocation) are listed once each as
    infrastructure blocks with reason rate_limited.
    """
    agent_failures: list[dict[str, str]] = []
    infrastructure_blocks: list[dict[str, str]] = []
    format_mismatches: list[dict[str, str]] = []
    full_passes: list[str] = []
    partial_passes: list[str] = []
    seen_blocked: set[str] = set()

    for run_key in blocked_runs:
        label = _run_label(run_key)
        if label in seen_blocked:
            continue
        seen_blocked.add(label)
        infrastructure_blocks.append({"run": label, "reason": REASON_RATE_LIMITED})

    for record in records:
        label = _run_label(record.run_key)
        category = categorize_record(record)
        if category == CATEGORY_INFRASTRUCTURE:
            infrastructure_blocks.append(
                {"run": label, "reason": _infrastructure_reason(record)}
            )
        elif category == CATEGORY_FORMAT_MISMATCH:
            format_mismatches.append({"run": label})
        elif category == CATEGORY_AGENT_FAILURE:
            reason = _agent_failure_reason(record)
            agent_failures.append({"run": label, "reason": str(reason)})
        elif category == CATEGORY_FULL:
            full_passes.append(label)
        elif category == CATEGORY_PARTIAL:
            partial_passes.append(label)

    return {
        KEY_AGENT_FAILURES: agent_failures,
        KEY_INFRASTRUCTURE_BLOCKS: infrastructure_blocks,
        KEY_FORMAT_MISMATCHES: format_mismatches,
        KEY_PASSES: {KEY_FULL: full_passes, KEY_PARTIAL: partial_passes},
    }
