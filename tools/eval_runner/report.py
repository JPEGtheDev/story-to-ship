"""Aggregate reporting and comparison table rendering for the portable eval runner."""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from .contracts import (
    SCHEMA_VERSION,
    AggregateReport,
    CheckpointRecord,
    RunKey,
    is_trace_error,
    utc_timestamp_now,
)
from .outcomes import (
    CATEGORY_FORMAT_MISMATCH,
    CATEGORY_INFRASTRUCTURE,
    KEY_AGENT_FAILURES,
    KEY_FORMAT_MISMATCHES,
    KEY_FULL,
    KEY_INFRASTRUCTURE_BLOCKS,
    KEY_PARTIAL,
    KEY_PASSES,
    categorize_record,
    summarize_outcomes,
)
from .redact import redact_data, redact_text

REPORT_FILENAME = "aggregate-report.json"
_BLOCKED_CATEGORIES = frozenset((CATEGORY_INFRASTRUCTURE, CATEGORY_FORMAT_MISMATCH))

_ARM_ORDER = ("with", "without")
_HARNESS_SUMMARY_HEADERS = (
    "Harness",
    "Runs",
    "Scored",
    "Unscored",
    "Errored",
    "Timed Out",
    "Pass Rate",
    "Mean Score",
    "Delta",
)


def _is_blocked(record: CheckpointRecord) -> bool:
    """Return True when a record is an infrastructure block or a harness format mismatch."""
    return categorize_record(record) in _BLOCKED_CATEGORIES


def _is_unscored(record: CheckpointRecord) -> bool:
    """Return True when a record is left out of pass rate and mean score.

    Infrastructure blocks and harness format mismatches are always left out.
    Other records are left out only when they have no scored grader results.
    """
    if _is_blocked(record):
        return True
    if is_trace_error(record.trace):
        return False
    return bool(record.unscored or record.score is None)


def _effective_passed(record: CheckpointRecord) -> bool:
    """Return True only when a record passed and its trace did not error."""
    return not is_trace_error(record.trace) and record.passed is True


def _effective_score(record: CheckpointRecord) -> float:
    """Return 0.0 when a trace errored or score is missing, else the numeric score."""
    if is_trace_error(record.trace) or record.score is None:
        return 0.0
    return float(record.score)


def _count_skipped_graders(group_records: Sequence[CheckpointRecord]) -> dict[str, int]:
    """Return sorted per-grader skipped counts across all records in a group."""
    raw_counts: dict[str, int] = defaultdict(int)
    skipped_names = (
        grader.name
        for record in group_records
        for grader in record.grader_results
        if grader.skipped
    )
    for name in skipped_names:
        raw_counts[name] += 1
    return {name: raw_counts[name] for name in sorted(raw_counts)}


def _aggregate_group(group_records: Sequence[CheckpointRecord]) -> dict[str, Any]:
    """Compute run counts, pass rate, mean score, and skipped graders for a group."""
    runs = len(group_records)
    scored = [record for record in group_records if not _is_unscored(record)]
    scored_runs = len(scored)
    errored_runs = sum(1 for record in group_records if is_trace_error(record.trace))
    timed_out_runs = sum(1 for record in group_records if record.trace.timed_out)
    passed_runs = sum(1 for record in scored if _effective_passed(record))
    pass_rate = (passed_runs / scored_runs) if scored_runs > 0 else None
    mean_score = (
        sum(_effective_score(record) for record in scored) / scored_runs
        if scored_runs > 0
        else None
    )
    skipped_grader_counts = _count_skipped_graders(group_records)
    return {
        "runs": runs,
        "scored_runs": scored_runs,
        "unscored_runs": runs - scored_runs,
        "errored_runs": errored_runs,
        "timed_out_runs": timed_out_runs,
        "passed_runs": passed_runs,
        "pass_rate": pass_rate,
        "mean_score": mean_score,
        "skipped_graders": sorted(skipped_grader_counts.keys()),
        "skipped_grader_count": sum(skipped_grader_counts.values()),
        "skipped_grader_counts": skipped_grader_counts,
    }


def _compute_ablation_delta(arm_stats: dict[str, dict[str, Any]]) -> float | None:
    """Return with-minus-without mean score delta when both arms are scored."""
    with_stats = arm_stats.get("with")
    without_stats = arm_stats.get("without")
    if with_stats is None or without_stats is None:
        return None
    with_mean = with_stats.get("mean_score")
    without_mean = without_stats.get("mean_score")
    if with_mean is None or without_mean is None:
        return None
    return float(with_mean) - float(without_mean)


def _aggregate_arms(
    arm_records_map: dict[str, list[CheckpointRecord]],
) -> dict[str, dict[str, Any]]:
    """Aggregate checkpoint records per arm in sorted arm order."""
    return {
        arm: _aggregate_group(arm_records_map[arm])
        for arm in sorted(arm_records_map)
    }


def _build_cases_breakdown(
    by_case: dict[str, dict[str, dict[str, list[CheckpointRecord]]]],
) -> dict[str, Any]:
    """Build nested case -> harness -> arm statistics with ablation deltas."""
    cases: dict[str, Any] = {}
    for case_id in sorted(by_case):
        harness_map: dict[str, Any] = {}
        for harness in sorted(by_case[case_id]):
            arm_stats = _aggregate_arms(by_case[case_id][harness])
            harness_entry: dict[str, Any] = dict(arm_stats)
            harness_entry["ablation_delta"] = _compute_ablation_delta(arm_stats)
            harness_map[harness] = harness_entry
        cases[case_id] = harness_map
    return cases


def _build_harness_summary(
    by_harness_all: dict[str, list[CheckpointRecord]],
    by_harness_arm: dict[str, dict[str, list[CheckpointRecord]]],
) -> dict[str, Any]:
    """Build per-harness aggregate summaries including arm stats and deltas."""
    by_harness: dict[str, Any] = {}
    for harness in sorted(by_harness_all):
        arm_stats = _aggregate_arms(by_harness_arm[harness])
        harness_summary = _aggregate_group(by_harness_all[harness])
        harness_summary["arms"] = arm_stats
        harness_summary["ablation_delta"] = _compute_ablation_delta(arm_stats)
        by_harness[harness] = harness_summary
    return by_harness


def _evaluate_threshold(
    records: Sequence[CheckpointRecord],
    blocked_runs: Sequence[RunKey],
    threshold: float,
) -> bool:
    """Return True when counted target runs meet or exceed the pass-rate threshold.

    Each distinct blocked run key counts as one run that did not pass. When any "with"
    record or "with" blocked key exists, only the "with" arm counts; otherwise all count.
    """
    use_with_arm = any(record.run_key.arm == "with" for record in records) or any(
        run_key.arm == "with" for run_key in blocked_runs
    )
    target_records = [
        record
        for record in records
        if not use_with_arm or record.run_key.arm == "with"
    ]
    target_blocked = {
        run_key
        for run_key in blocked_runs
        if not use_with_arm or run_key.arm == "with"
    }
    # Blocks and format mismatches count as not passed; only plain unscored runs drop out.
    counted_records = [
        record
        for record in target_records
        if not _is_unscored(record) or _is_blocked(record)
    ]
    counted_total = len(counted_records) + len(target_blocked)
    if counted_total == 0:
        return True
    passed_count = sum(
        1
        for record in counted_records
        if _effective_passed(record) and not _is_blocked(record)
    )
    return (passed_count / counted_total) >= threshold


def build_aggregate_report(
    records: Sequence[CheckpointRecord],
    threshold: float = 1.0,
    skipped_cases: Sequence[str] | None = None,
    blocked_runs: Sequence[RunKey] = (),
    runs_not_executed: int = 0,
) -> AggregateReport:
    """Build an AggregateReport from checkpoint records and threshold settings.

    A positive runs_not_executed (planned runs the run cap left unexecuted) makes the suite
    incomplete: meets_threshold is False and the summary names the count.
    """
    by_case: dict[str, dict[str, dict[str, list[CheckpointRecord]]]] = defaultdict(
        lambda: defaultdict(lambda: defaultdict(list))
    )
    by_harness_all: dict[str, list[CheckpointRecord]] = defaultdict(list)
    by_harness_arm: dict[str, dict[str, list[CheckpointRecord]]] = defaultdict(
        lambda: defaultdict(list)
    )

    for record in records:
        key = record.run_key
        by_case[key.case_id][key.harness][key.arm].append(record)
        by_harness_all[key.harness].append(record)
        by_harness_arm[key.harness][key.arm].append(record)

    cases = _build_cases_breakdown(by_case)
    by_harness = _build_harness_summary(by_harness_all, by_harness_arm)

    skipped_tuple = tuple(str(item) for item in (skipped_cases or ()))
    numeric_threshold = float(threshold)
    meets_threshold = runs_not_executed == 0 and _evaluate_threshold(
        records, blocked_runs, numeric_threshold
    )
    overall_stats = _aggregate_group(records)

    summary: dict[str, Any] = {
        "by_harness": by_harness,
        "threshold": numeric_threshold,
        "meets_threshold": meets_threshold,
        "total_runs": len(records),
        "scored_runs": overall_stats["scored_runs"],
        "unscored_runs": overall_stats["unscored_runs"],
        "errored_runs": overall_stats["errored_runs"],
        "timed_out_runs": overall_stats["timed_out_runs"],
        "passed_runs": overall_stats["passed_runs"],
        "pass_rate": overall_stats["pass_rate"],
        "mean_score": overall_stats["mean_score"],
        "skipped_grader_count": overall_stats["skipped_grader_count"],
        "skipped_grader_counts": overall_stats["skipped_grader_counts"],
        "skipped_cases": list(skipped_tuple),
        "outcomes": summarize_outcomes(records, blocked_runs),
    }
    if runs_not_executed > 0:
        summary["runs_not_executed"] = runs_not_executed

    return AggregateReport(
        schema_version=SCHEMA_VERSION,
        timestamp=utc_timestamp_now(),
        threshold=numeric_threshold,
        meets_threshold=meets_threshold,
        total_runs=len(records),
        cases=cases,
        summary=summary,
        skipped_cases=skipped_tuple,
    )


def write_report(report: AggregateReport, path: Path | str) -> Path:
    """Write an AggregateReport as ASCII JSON to a file or directory path.

    The report passes through redact_data before it is serialized; the file holds no
    value outside the allowlisted fields, and no secret text.
    """
    target = Path(path)
    if target.is_dir() or (not target.exists() and str(path).endswith(("/", "\\"))):
        target = target / REPORT_FILENAME
    target.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(
        redact_data(report.to_dict()),
        indent=2,
        sort_keys=True,
        ensure_ascii=True,
    )
    target.write_text(f"{serialized}\n", encoding="ascii")
    return target


def _iter_harness_payloads(cases: dict[str, Any]) -> list[dict[str, Any]]:
    """Collect valid per-harness stats dicts from nested case aggregates."""
    return [
        harness_payload
        for harness_map in cases.values()
        if isinstance(harness_map, dict)
        for harness_payload in harness_map.values()
        if isinstance(harness_payload, dict)
    ]


def _ordered_arms(cases: dict[str, Any]) -> list[str]:
    """Collect distinct arm names ordered with standard ablation arms first."""
    discovered = {
        key
        for harness_payload in _iter_harness_payloads(cases)
        for key, value in harness_payload.items()
        if key != "ablation_delta" and isinstance(value, dict)
    }
    ordered = [arm for arm in _ARM_ORDER if arm in discovered]
    ordered.extend(sorted(discovered - set(ordered)))
    return ordered


def _format_delta(delta: Any) -> str:
    """Format an optional numeric ablation delta as signed ASCII text."""
    if delta is None:
        return "-"
    return f"{float(delta):+.2f}"


def _format_arm_cell(arm_stats: dict[str, Any] | None) -> str:
    """Format a single arm stats dict into a compact plain-ASCII summary cell."""
    if arm_stats is None:
        return "-"
    scored_runs = int(arm_stats.get("scored_runs", 0))
    runs = int(arm_stats.get("runs", 0))
    unscored_runs = int(arm_stats.get("unscored_runs", 0))
    pass_rate = arm_stats.get("pass_rate")
    mean_score = arm_stats.get("mean_score")
    if scored_runs == 0 or pass_rate is None or mean_score is None:
        return f"UNSCORED (0/{runs})"
    passed_runs = int(arm_stats.get("passed_runs", 0))
    pct = f"{float(pass_rate) * 100:.0f}%"
    score_str = f"{float(mean_score):.2f}"
    if unscored_runs > 0:
        return f"{pct} ({passed_runs}/{scored_runs}, {score_str}, +{unscored_runs}u)"
    return f"{pct} ({passed_runs}/{scored_runs}, {score_str})"


def _render_ascii_table(headers: Sequence[str], rows: Sequence[Sequence[str]]) -> list[str]:
    """Render a plain-ASCII pipe-delimited table with column-width padding."""
    widths = [len(header) for header in headers]
    for row in rows:
        for idx, cell in enumerate(row):
            widths[idx] = max(widths[idx], len(cell))

    def _format_row(values: Sequence[str]) -> str:
        return " | ".join(val.ljust(widths[idx]) for idx, val in enumerate(values))

    separator = "-+-".join("-" * width for width in widths)
    lines = [_format_row(headers), separator]
    lines.extend(_format_row(row) for row in rows)
    return lines


def _format_case_arm_row(
    case_id: str,
    harness: str,
    harness_payload: dict[str, Any],
    arms: Sequence[str],
) -> list[str]:
    """Format one case/harness comparison row across ordered arms and delta."""
    row = [case_id, harness]
    for arm in arms:
        arm_entry = harness_payload.get(arm)
        row.append(
            _format_arm_cell(arm_entry if isinstance(arm_entry, dict) else None)
        )
    row.append(_format_delta(harness_payload.get("ablation_delta")))
    return row


def _build_case_table_rows(
    cases: dict[str, Any],
    arms: Sequence[str],
) -> list[list[str]]:
    """Build comparison table rows ordered by case_id then harness."""
    case_rows: list[list[str]] = []
    for case_id in sorted(cases):
        harness_map = cases[case_id]
        if not isinstance(harness_map, dict):
            continue
        for harness in sorted(harness_map):
            harness_payload = harness_map[harness]
            if isinstance(harness_payload, dict):
                case_rows.append(
                    _format_case_arm_row(case_id, harness, harness_payload, arms)
                )
    return case_rows


def _format_harness_summary_row(harness: str, stats: dict[str, Any]) -> list[str]:
    """Format one harness summary row for the Harness Summary table."""
    scored_runs = int(stats.get("scored_runs", 0))
    passed_runs = int(stats.get("passed_runs", 0))
    pass_rate = stats.get("pass_rate")
    mean_score = stats.get("mean_score")
    pass_rate_str = (
        "UNSCORED"
        if (scored_runs == 0 or pass_rate is None)
        else f"{float(pass_rate) * 100:.0f}% ({passed_runs}/{scored_runs})"
    )
    mean_score_str = (
        "UNSCORED"
        if (scored_runs == 0 or mean_score is None)
        else f"{float(mean_score):.2f}"
    )
    return [
        harness,
        str(int(stats.get("runs", 0))),
        str(scored_runs),
        str(int(stats.get("unscored_runs", 0))),
        str(int(stats.get("errored_runs") or 0)),
        str(int(stats.get("timed_out_runs") or 0)),
        pass_rate_str,
        mean_score_str,
        _format_delta(stats.get("ablation_delta")),
    ]


def _build_harness_summary_rows(raw_by_harness: Any) -> list[list[str]]:
    """Build Harness Summary table rows sorted by harness name."""
    if not isinstance(raw_by_harness, dict):
        return []
    summary_rows: list[list[str]] = []
    for harness in sorted(raw_by_harness):
        stats = raw_by_harness[harness]
        if not isinstance(stats, dict):
            continue
        summary_rows.append(_format_harness_summary_row(harness, stats))
    return summary_rows


def _format_outcome_items(items: Sequence[Any]) -> list[str]:
    """Format each listed run of an outcome category as an indented line."""
    lines: list[str] = []
    for item in items:
        if isinstance(item, dict):
            reason = item.get("reason")
            suffix = f" ({reason})" if reason else ""
            lines.append(f"  {item.get('run')}{suffix}")
        else:
            lines.append(f"  {item}")
    return lines


def _render_outcomes_section(outcomes: dict[str, Any]) -> list[str]:
    """Render the Outcomes section: a count per category and the runs of all but full passes."""
    passes = outcomes.get(KEY_PASSES)
    passes = passes if isinstance(passes, dict) else {}
    lines: list[str] = ["", "Outcomes"]
    listed: list[tuple[str, Sequence[Any]]] = [
        ("Agent failures", outcomes.get(KEY_AGENT_FAILURES) or []),
        ("Infrastructure blocks", outcomes.get(KEY_INFRASTRUCTURE_BLOCKS) or []),
        ("Harness format mismatches", outcomes.get(KEY_FORMAT_MISMATCHES) or []),
    ]
    for label, items in listed:
        lines.append(f"{label}: {len(items)}")
        lines.extend(_format_outcome_items(items))
    full_passes = passes.get(KEY_FULL) or []
    lines.append(f"Full passes: {len(full_passes)}")
    partial_passes = passes.get(KEY_PARTIAL) or []
    lines.append(f"Partial passes: {len(partial_passes)}")
    lines.extend(_format_outcome_items(partial_passes))
    return lines


def render_comparison_table(report: AggregateReport) -> str:
    """Render a plain-text comparison table summarizing an AggregateReport."""
    status_label = "PASS" if report.meets_threshold else "FAIL"
    lines: list[str] = [
        f"Eval Report Summary (schema {report.schema_version}, timestamp {report.timestamp})",
        (
            f"Total runs: {report.total_runs} | "
            f"Threshold: {report.threshold:.2f} | "
            f"Meets threshold: {status_label}"
        ),
    ]
    summary = report.summary if isinstance(report.summary, dict) else {}
    not_executed = summary.get("runs_not_executed")
    if not_executed:
        lines.append(f"Runs not executed (run cap): {not_executed}")

    arms = _ordered_arms(report.cases)
    case_rows = _build_case_table_rows(report.cases, arms)
    if case_rows:
        headers = ["Case", "Harness", *arms, "Delta"]
        lines.append("")
        lines.extend(_render_ascii_table(headers, case_rows))
    elif report.total_runs == 0:
        lines.append("")
        lines.append("No runs recorded.")

    raw_by_harness = summary.get("by_harness")
    summary_rows = _build_harness_summary_rows(raw_by_harness)
    if summary_rows:
        lines.append("")
        lines.append("Harness Summary")
        lines.extend(_render_ascii_table(_HARNESS_SUMMARY_HEADERS, summary_rows))

    if report.skipped_cases:
        skipped_list = ", ".join(report.skipped_cases)
        lines.append("")
        lines.append(f"Skipped cases ({len(report.skipped_cases)}): {skipped_list}")

    outcomes = summary.get("outcomes")
    if isinstance(outcomes, dict):
        lines.extend(_render_outcomes_section(outcomes))

    rendered = redact_text("\n".join(lines) + "\n")
    return rendered.encode("ascii", errors="replace").decode("ascii")
