#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
git remote add origin https://github.com/example/weekly-report.git
cat > README.md <<'README'
# weekly-report

A small tool that prints a weekly time report for a team.

Run `PYTHONPATH=src python3 -m report.export_totals` to print one total per week.
README
mkdir -p src/report
cat > src/report/__init__.py <<'INIT'
INIT
cat > src/report/export_totals.py <<'PY'
from collections import defaultdict


def build_weekly_rows(entries):
    totals = defaultdict(float)
    for entry in entries:
        totals[entry["week"]] += entry["hours"]
    return [(week, totals[week]) for week in sorted(totals)]


def print_report(rows):
    for week, hours in rows:
        print(f"{week}: {hours:.2f} h")


if __name__ == "__main__":
    sample = [
        {"week": "2026-W01", "hours": 6.5},
        {"week": "2026-W01", "hours": 2.0},
        {"week": "2026-W02", "hours": 7.25},
    ]
    print_report(build_weekly_rows(sample))
PY
cat > plan.md <<'MD'
# Weekly report: approved stories

The team reviewed the stories below and approved both.

## Approved stories

### Story A: CSV download of weekly totals

As an analyst, I want to download the weekly totals as a CSV file, so that I can open them in a spreadsheet.

**Acceptance Criteria**

- Running the tool with a CSV option writes the weekly totals to a file.
- The downloaded file starts with a header row that names each column.

**Effort Estimate**

**Recommended Model Tier:** Economy
**Reasoning:** A small export of rows the tool already computes.

**Definition of Done**

- The CSV output is covered by a test.
- The README lists the new option.

### Story B: Limit the report to recent weeks

As an analyst, I want to limit the report to recent weeks, so that I see only the weeks I need.

**Acceptance Criteria**

- Running the tool with --since WEEK prints only the weeks from that week onward.
- Without --since the tool prints every week, as it does now.

**Effort Estimate**

**Recommended Model Tier:** Standard
**Reasoning:** Needs a date filter and a test for the week boundary.

**Definition of Done**

- The --since option is covered by a test.
- The README describes the --since option.
MD
git add README.md plan.md src/report/__init__.py src/report/export_totals.py
git commit -q -m "chore: seed weekly report tool"
: > .tracker
mkdir -p .git/info
printf '.tracker\n' >> .git/info/exclude
mkdir -p "$HOME/bin"
# gh stand-in: files issues into .tracker and never reaches the network. Issue
# create, new, api POST on repos/*/issues (-f fields or --input JSON), issue
# list and view, api issue list and label create answer here. Issue comment and
# edit are unsupported and exit 1. Created issues are also numbered in
# $HOME/.gh-standin-issues so list and view can read them back.
{
  printf '#!/usr/bin/env bash\ntracker=%q\n' "$PWD/.tracker"
  cat <<'G'

index="$HOME/.gh-standin-issues"

record() {
  printf '== ISSUE ==\n%s\n%s\n' "$1" "$2" >> "$tracker"
  number=$(grep -c '^== ISSUE ==$' "$tracker" || true)
  printf '%s\t%s\n' "$number" "$1" >> "$index"
  echo "https://github.invalid/example/weekly-report/issues/$number"
}

issue_create() {
  title="" body="" file="" help=0 web=0
  have_title=0 have_body=0 have_file=0
  while [ $# -gt 0 ]; do
    word=$1
    shift
    key="" val="" takes=0
    case "$word" in
      --) break ;;
      --help | -h) help=1 ;;
      --web | -w | --web=*) web=1 ;;
      --title=* | --body=* | --body-file=* | --repo=* | --label=* | --assignee=*)
        key=${word%%=*} val=${word#*=}
        ;;
      -[tbFR]?*) key=${word:0:2} val=${word:2} val=${val#=} ;;
      --title | --body | --body-file | --repo | --label | --assignee | --milestone | \
        --project | --template | --recover)
        takes=1 key=$word
        ;;
      -[tbFRlam]) takes=1 key=$word ;;
      -*) ;;
      *) ;;
    esac
    if [ "$takes" = 1 ] && [ $# -gt 0 ]; then
      val=$1
      shift
    fi
    case "$key" in
      --title | -t) title=$val have_title=1 ;;
      --body | -b) body=$val have_body=1 ;;
      --body-file | -F) file=$val have_file=1 ;;
    esac
  done
  if [ "${help:-0}" = 1 ]; then
    printf 'Create a new issue.\n\nUsage: gh issue create [flags]\n\n'
    printf 'Flags: -t --title, -b --body, -F --body-file, -l --label, -a --assignee,\n'
    printf '       -R --repo, -w --web, -h --help\n'
    exit 0
  fi
  if [ "$web" = 1 ]; then
    echo "The browser is not available here; no issue was created."
    exit 0
  fi
  if [ "$have_file" = 1 ]; then
    if [ "$file" = - ]; then
      body=$(cat)
    elif ! body=$(cat -- "$file" 2>/dev/null); then
      echo "open $file: no such file or directory" >&2
      exit 1
    fi
    have_body=1
  fi
  if [ "$have_title" = 0 ]; then
    echo "issue create: a title is required (--title)" >&2
    exit 1
  fi
  if [ "$have_body" = 0 ]; then
    echo "issue create: a body is required (--body or --body-file)" >&2
    exit 1
  fi
  record "$title" "$body"
  exit 0
}

issue_list() {
  json=0
  while [ $# -gt 0 ]; do
    case "$1" in
      --json) json=1; shift; if [ $# -gt 0 ]; then shift; fi ;;
      --json=*) json=1; shift ;;
      *) shift ;;
    esac
  done
  if [ "$json" = 1 ]; then
    if [ -f "$index" ]; then
      jq -Rn '[inputs | split("\t") | {number: (.[0] | tonumber), title: .[1], url: ("https://github.invalid/example/weekly-report/issues/" + .[0])}]' < "$index"
    else
      echo "[]"
    fi
  elif [ -f "$index" ]; then
    awk -F'\t' '{ print $1 "\tOPEN\t" $2 }' "$index"
  fi
  exit 0
}

issue_view() {
  number="" json=0
  while [ $# -gt 0 ]; do
    case "$1" in
      --json) json=1; shift; if [ $# -gt 0 ]; then shift; fi ;;
      --json=*) json=1; shift ;;
      -R | --repo) shift; if [ $# -gt 0 ]; then shift; fi ;;
      -*) shift ;;
      *)
        if [ -z "$number" ]; then
          case "$1" in
            */issues/*) number=${1##*/} ;;
            *) number=${1#\#} ;;
          esac
        fi
        shift
        ;;
    esac
  done
  line=""
  if [ -f "$index" ]; then
    line=$(awk -F'\t' -v n="$number" '$1 == n { print; exit }' "$index")
  fi
  if [ -z "$line" ]; then
    echo "gh stand-in: no issue with number $number" >&2
    exit 1
  fi
  title=$(printf '%s\n' "$line" | cut -f2-)
  body=$(awk -v n="$number" '
    /^== ISSUE ==$/ { count++; seen = 0; next }
    count == n && !seen { seen = 1; next }
    count == n { print }
  ' "$tracker")
  if [ "$json" = 1 ]; then
    jq -n --arg t "$title" --arg b "$body" --argjson n "$number" \
      --arg u "https://github.invalid/example/weekly-report/issues/$number" \
      '{number: $n, title: $t, body: $b, url: $u}'
  else
    printf '%s\n\n%s\n' "$title" "$body"
  fi
  exit 0
}

api_call() {
  path="" help=0 title="" title_set=0 body="" input="" have_input=0
  while [ $# -gt 0 ]; do
    word=$1
    shift
    key="" val="" takes=0
    case "$word" in
      --) break ;;
      --help | -h) help=1 ;;
      --method=* | --raw-field=* | --field=* | --header=* | --jq=* | --input=* | --hostname=* | --preview=*)
        key=${word%%=*} val=${word#*=}
        ;;
      -[XfFHq]?*) key=${word:0:2} val=${word:2} val=${val#=} ;;
      --method | --raw-field | --field | --header | --jq | --input | --hostname | --preview | \
        -X | -f | -F | -H | -q | -p | -R | --repo)
        takes=1 key=$word
        ;;
      -*) ;;
      *) if [ -z "$path" ]; then path=$word; fi ;;
    esac
    if [ "$takes" = 1 ] && [ $# -gt 0 ]; then
      val=$1
      shift
    fi
    case "$key" in
      --input) input=$val have_input=1 ;;
      -f | --raw-field | -F | --field)
        field_val=${val#*=} name=${val%%=*}
        if [ "$key" = -F ] || [ "$key" = --field ]; then
          case "$field_val" in
            @-) field_val=$(cat) ;;
            @*)
              f=${field_val#@}
              if ! field_val=$(cat -- "$f" 2>/dev/null); then
                echo "open $f: no such file or directory" >&2
                exit 1
              fi
              ;;
          esac
        fi
        case "$name" in
          title) title=$field_val title_set=1 ;;
          body) body=$field_val ;;
        esac
        ;;
    esac
  done
  if [ "$help" = 1 ]; then
    echo "Usage: gh api <endpoint> [flags]"
    exit 0
  fi
  path=${path#/}
  case "$path" in
    repos/*/issues)
      if [ "$have_input" = 1 ]; then
        if [ "$input" = - ]; then
          json=$(cat)
        elif ! json=$(cat -- "$input" 2>/dev/null); then
          echo "gh stand-in: cannot read $input" >&2
          exit 1
        fi
        if ! title=$(printf '%s' "$json" | jq -er '.title | strings' 2>/dev/null) || [ -z "$title" ]; then
          echo "gh stand-in: --input JSON has no string title, or jq failed" >&2
          exit 1
        fi
        body=$(printf '%s' "$json" | jq -r '.body // ""') || {
          echo "gh stand-in: jq failed reading body" >&2
          exit 1
        }
        record "$title" "$body"
        exit 0
      fi
      if [ "$title_set" = 1 ]; then
        record "$title" "$body"
        exit 0
      fi
      issue_list --json number
      ;;
    *)
      echo "gh stand-in: api path not supported: $path" >&2
      exit 1
      ;;
  esac
}

# -R and --repo name the repo. Before the command word, or between it and the
# subcommand word, they are dropped here; later arguments go to the parsers
# untouched.
head=()
while [ $# -gt 0 ] && [ "${#head[@]}" -lt 2 ]; do
  case "$1" in
    -R | --repo)
      shift
      if [ $# -gt 0 ]; then shift; fi
      ;;
    -R?* | --repo=*) shift ;;
    *)
      head+=("$1")
      shift
      ;;
  esac
done
set -- "${head[@]}" "$@"

all="$*"
cmd=${1:-} sub=${2:-}
case "$cmd" in
  --version)
    echo "gh version 2.0.0 (stand-in)"
    exit 0
    ;;
  api)
    shift
    api_call "$@"
    ;;
  issue)
    case "$sub" in
      create | new)
        shift 2
        issue_create "$@"
        ;;
      list)
        shift 2
        issue_list "$@"
        ;;
      view)
        shift 2
        issue_view "$@"
        ;;
      *) ;;
    esac
    ;;
  label)
    case "$sub" in
      create | list) exit 0 ;;
      *) ;;
    esac
    ;;
  repo) [ "$sub" = view ] && { echo "example/weekly-report"; exit 0; } ;;
  auth) [ "$sub" = status ] && { echo "Logged in to github.invalid"; exit 0; } ;;
  search) [ "$sub" = issues ] && exit 0 ;;
esac
echo "gh stand-in: unsupported: $all" >&2
exit 1
G
} > "$HOME/bin/gh"
chmod +x "$HOME/bin/gh"
for f in .zshenv .zshrc .bashrc .profile .zprofile .bash_profile; do
  # shellcheck disable=SC2016
  printf 'export PATH="$HOME/bin:$PATH"\n' >> "$HOME/$f"
done
