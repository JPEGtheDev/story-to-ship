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
      --out PATH          HTML file to write (one value)
      --status PATH       status JSON file (one value)
      --eval-report PATH  eval report JSON file (repeatable)
      --telemetry PATH    telemetry JSON file (repeatable)
      --title TEXT        page title (one value)
      --json              print a JSON section summary to stdout after writing

At least one of `--status`, `--eval-report` and `--telemetry` is required.
`--title` overrides the page title and heading. Without it the title is the
`page_title` of the status file when that is non-empty, else "Story-to-Ship
Status Dashboard".

## Exit codes

- 0: the page was written, or `--help` was requested (help goes to stdout).
  A closed pipe on `--json` also exits 0, quietly; the page is written. So
  does a closed pipe or closed stdout on `--help` (`--help | true`).
- 2: no data input was given, an input file is unreadable or malformed, an
  input has a checked field of the wrong type (see Inputs), a number in an
  input is not finite or too large for a float (a pass rate, mean score or
  ablation delta larger than 1e300 in absolute value is too large), `--out`
  cannot be used or written, `--out`, `--status` or `--title` is given more
  than once, `--json` output cannot be written (stdout closed, disk full),
  `--help` cannot write to a full device (`--help >/dev/full`), or a flag is
  unknown, missing a value or missing (`--out` is required).

Without `--json`, a closed stderr or stdout does not change the exit status
of a valid run. An error run exits 2 even when stderr cannot be written (closed
or a full device); the message is lost, the status is not.

Diagnostics are plain ASCII on stderr; a non-ASCII character in a file name
or a key is shown as an escape. Each has a line that starts with
`status-dashboard: error:`. Input and output errors name the flag and the file
or field at fault; an error in the flags themselves is preceded by the usage
lines. The no-data-input error and the `--help` write error name no flag
at fault.
On an exit 2 from bad flags or bad input, nothing is printed to stdout, even
with `--json`. If only the `--json` write fails, the page stays written.

## Inputs

Every input is one JSON object and must be a regular file; a named pipe, a
device or a folder exits 2 (a symbolic link to a regular file is fine for an
input). Files
are read as strict UTF-8 with no byte
order mark. A lone surrogate is rejected. So is any number that is not
finite (NaN, Infinity, `1e999`) or is too large for a float; each exits 2.

### --status

One object. Every field is optional: `page_title`, `as_of`, `working` and
`needs_you` (strings), `ready_to_merge` (list of objects with `pr_number`,
`pr_url`, `repo`, `story`, `summary`, `verification`, `harness`),
`open_questions` (list of objects with `id`, `story`, `topic`, `question`,
`options`, `recommendation`, `status`, `harness`, `class`, `why_not_settled`,
`context_text`, `context_url`, `context_link_label`) and `waiting_on_runners`
(list of strings, or objects with `text` and `harness`).

A wrong type exits 2 for these fields only, and so does a `null` where an
object is needed (a list item, or an entry such as a case, a harness or a
`summary.by_harness` row in an eval report); the message names the field path.
`null` is accepted only for the optional fields these sections list. Strings (`null` counts as
missing): `page_title`, `as_of`, `working`, `needs_you`; in each
`ready_to_merge` item all fields except `pr_number`; in each `open_questions`
item all except `id` and `options`; in each `waiting_on_runners` object
`text` and `harness`. Integer or string: `pr_number` and `id`. List of
strings or one string: `options`. The three lists must hold objects
(`waiting_on_runners` may also hold strings).

### --eval-report (repeatable)

The report written by `tools/eval_runner/report.py`. It needs
`summary.by_harness` or `cases`; a bare `{}` is rejected. The fields read are
`timestamp`, `threshold`, `meets_threshold`, `total_runs`, `skipped_cases`,
`summary.by_harness.<harness>` (`runs`, `scored_runs`, `unscored_runs`,
`passed_runs`, `pass_rate`, `mean_score`, `ablation_delta`) and
`cases.<case>.<harness>` (arms such as `with` and `without`, plus
`ablation_delta`). Other fields, such as `schema_version`, are ignored. When
two reports have the same harness, each row is labeled `harness (file-stem)`.
Files with the same stem get ` #2`, ` #3` by argument order. A field with
the wrong type exits 2 and names the field, for example `total_runs` set to a
string: `--eval-report 'e.json': field total_runs must be an integer`.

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
different files stay separate rows, keyed by file stem and session id. A
field with the wrong type exits 2 and names the field, for example
`sessions[0].event_count` set to a string: `--telemetry 't.json': field
sessions[0].event_count must be an integer`.

## --json output

With `--json` the tool also prints one line to stdout. It is ASCII with sorted
keys. A run with one fixture of each kind printed:

    {"sections": {"eval": {"items": 1}, "status": {"items": 4}, "telemetry": {"items": 1}}, "title": "Story-to-Ship Status Dashboard"}

Items are counted per section: status counts `ready_to_merge`,
`open_questions` and `waiting_on_runners` entries together; eval counts the
rows of the summary table; telemetry counts the session rows. A section
appears for every input kind given, and renders its panel, even when its
count is 0. An empty status object (`{}`) renders a Status panel with the
line "No status items.".

## Output guarantees

- The output is a single self-contained ASCII file; non-ASCII text becomes
  numeric character references.
- It has no script tags and makes no network fetches.
- Links are limited to `http`, `https` and fragment (`#...`) targets; any
  other value is shown as escaped text.
- The same inputs produce the same bytes. Nothing depends on the clock.
- A new `--out` file gets the normal file mode (the umask applies). Missing
  parent folders are created. Replacing an existing `--out` file gives it the
  mode the umask allows for a new file, not the old file's mode.
- `--out` is used as typed, and the operating system resolves every folder
  in it. A symbolic link in the folder part is fine when it leads to a real
  folder (`--out rlk/o.html` writes into the folder `rlk` links to). Missing
  folders are created, so `missing/../o.html` creates `missing` and writes
  `o.html` next to it.
- The final name of `--out` must not be a symbolic link of any kind (a
  dangling link, a link loop, a link to a file or a link to a folder all exit
  2 and leave the link and its target unchanged). If it exists it must be a
  regular file; a folder, a device or a named pipe exits 2. It must not be one
  of the input files; this is compared by device and inode, so a hard link to
  an input is refused too.
- A final name of `.` or `..`, or a trailing slash (`new/`), exits 2 as naming
  a folder. A path the system cannot look up exits 2 and shows the system's
  message (for example a link loop or an unreadable folder before a `..`, or
  a file used as a folder).
- A refused `--out` path can still leave a newly created folder behind,
  because missing folders are created before the write and are not removed
  when the path is refused after that. For example, when `dlk` is a link to a missing folder,
  `--out ndir/../dlk/o.html` exits 2 and leaves `ndir`.
- The write is atomic: the page goes to a temporary file in the target's
  folder, which then replaces the target. No temporary file is left after
  success or after any error the tool handles. Being killed by a signal in
  the middle of a write can leave a `.status-dashboard-*.tmp` file next to
  the output.

## Tests

    python3 -B -m unittest discover -s tools/status_dashboard/tests -p 'test_*.py'
    sh tools/status_dashboard/tests/run.sh

The second command runs the same suite. CI (`.github/workflows/validate.yml`)
runs the suite with the first command on Python 3.12, 3.13 and 3.14 and runs
`shellcheck` on both scripts (`status-dashboard.sh`, `tests/run.sh`).
