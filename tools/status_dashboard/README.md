# Status dashboard

This tool writes one offline HTML page that combines sprint status, eval
pass rates and friction telemetry. It uses only the Python standard library
and needs no server and no network.

## Usage

Run it through the wrapper or call the module directly:

    sh tools/status_dashboard/status-dashboard.sh --out dashboard.html --status status.json
    python3 tools/status_dashboard/status_dashboard.py --out dashboard.html --status status.json

Usage text, as printed by `--help`:

    usage: status-dashboard [-h] --out PATH [--status PATH] [--eval-report PATH]
                            [--telemetry PATH] [--title TEXT] [--json]

    Write an offline HTML status dashboard.

    options:
      -h, --help          show this help message and exit
      --out PATH          HTML file to write
      --status PATH       status JSON file (one value)
      --eval-report PATH  eval report JSON file (repeatable)
      --telemetry PATH    telemetry JSON file (repeatable)
      --title TEXT        page title
      --json              print a JSON section summary to stdout after writing

At least one of `--status`, `--eval-report` and `--telemetry` is required.
`--title` overrides the page title and heading. Without it the title is the
`page_title` of the status file when that is non-empty, else "Story-to-Ship
Status Dashboard".

## Exit codes

- 0: the page was written, or `--help` was requested (help goes to stdout).
- 2: no data input was given, an input file is unreadable or malformed, an
  input has a field of the wrong type, `--out` cannot be used or written, or
  a flag is unknown, missing a value or missing (`--out` is required).

Diagnostics are plain ASCII on stderr. Each has a line that starts with
`status-dashboard: error:` and names the flag and the file or field at fault;
an error in the flags themselves is preceded by the usage lines.
On exit 2 nothing is printed to stdout, even with `--json`.

## Inputs

Every input is one JSON object. Files are read as strict UTF-8 with no byte
order mark. A lone surrogate, NaN and Infinity are rejected.

### --status

One object. Every field is optional: `page_title`, `as_of`, `working` and
`needs_you` (strings), `ready_to_merge` (list of objects with `pr_number`,
`pr_url`, `repo`, `story`, `summary`, `verification`, `harness`),
`open_questions` (list of objects with `id`, `story`, `topic`, `question`,
`options`, `recommendation`, `status`, `harness`, `class`, `why_not_settled`,
`context_text`, `context_url`, `context_link_label`) and `waiting_on_runners`
(list of strings, or objects with `text` and `harness`).

### --eval-report (repeatable)

The report written by `tools/eval_runner/report.py`. It needs
`summary.by_harness` or `cases`; a bare `{}` is rejected. The fields read are
`timestamp`, `threshold`, `meets_threshold`, `total_runs`, `skipped_cases`,
`summary.by_harness.<harness>` (`runs`, `scored_runs`, `unscored_runs`,
`passed_runs`, `pass_rate`, `mean_score`, `ablation_delta`) and
`cases.<case>.<harness>` (arms such as `with` and `without`, plus
`ablation_delta`). Other fields, such as `schema_version`, are ignored. When
two reports have the same harness, each row is labeled `harness (file-stem)`.
Files with the same stem get ` #2`, ` #3` by argument order.

### --telemetry (repeatable)

This tool fixes the nesting of the telemetry input:

    {
      "sessions": [
        {"session_id": "s1", "harness": "agy", "event_count": 3,
         "span_seconds": 12.5, "compaction": 0, "restart": 0,
         "gate_denied": 1, "gate_allowed": 4, "skill_load": 2,
         "tool_error": 0, "quota_exhausted": 0,
         "quota_exhausted_by_tier": {"free": 0},
         "early_gate_denial_rate": 0.1, "late_gate_denial_rate": 0.2,
         "drift_delta": 0.1}
      ],
      "skills": {
        "skill-a": {
          "verified": {"helped": 1, "hurt": 0, "neutral": 0,
                       "restriction_counts": {"gate": 1},
                       "friction_kind_counts": {"slow": 1},
                       "evidence_ids": ["e1"]},
          "subjective": {"count": 2, "restriction_counts": {},
                         "friction_kind_counts": {}},
          "invalid_evidence_claims": 0
        }
      }
    }

Every field is optional: a missing count is 0, a missing map or list is empty,
`null` counts as missing and unknown fields are ignored. Verified counts and
subjective counts are never mixed; they get separate tables. Sessions from
different files stay separate rows, keyed by file stem and session id.

## --json output

With `--json` the tool also prints one line to stdout. It is ASCII with sorted
keys. A run with one fixture of each kind printed:

    {"sections": {"eval": {"items": 1}, "status": {"items": 4}, "telemetry": {"items": 1}}, "title": "Story-to-Ship Status Dashboard"}

Items are counted per section: status counts `ready_to_merge`,
`open_questions` and `waiting_on_runners` entries together; eval counts the
rows of the summary table; telemetry counts the session rows. A section
appears for every input kind given, and renders its panel, even when its
count is 0.

## Output guarantees

- The output is a single self-contained ASCII file; non-ASCII text becomes
  numeric character references.
- It has no script tags and makes no network fetches.
- Links are limited to `http`, `https` and fragment (`#...`) targets; any
  other value is shown as escaped text.
- The same inputs produce the same bytes. Nothing depends on the clock.
- A new `--out` file gets the normal file mode (the umask applies). Missing
  parent folders are created.
- An `--out` symlink to a regular file updates the target and keeps the link.
- An `--out` that exists and is not a regular file (a folder, a device, a
  FIFO) exits 2.
- `--out` may not be one of the input files; this is compared by file
  identity, so a symlink or another path to an input is also refused.
- The write is atomic: the page goes to a temporary file in the target's
  folder, which then replaces the target. No temporary file is left behind.

## Tests

    python3 -B -m unittest discover -s tools/status_dashboard/tests -p 'test_*.py'
    sh tools/status_dashboard/tests/run.sh

The second command runs the same suite. The suite has been run on Python 3.13
only. Python 3.12 and 3.14 are targets in CI but have not been run for this
tool yet. Both scripts, `status-dashboard.sh` and `tests/run.sh`, pass
`shellcheck`.

## Follow-up

CI does not run this suite yet, because this change leaves the CI workflow
file (`.github/workflows/validate.yml`) untouched. Wiring it in is a separate change.
