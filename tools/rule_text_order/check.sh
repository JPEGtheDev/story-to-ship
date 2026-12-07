#!/bin/sh
# Rule-text order check: a commit that adds or modifies rule text (a skill
# SKILL.md, a skill references file, or an agent file) must come after an
# eval-case commit in the branch's range. POSIX sh, git only, read-only.
#
# Run: sh tools/rule_text_order/check.sh [base-ref]   (default base-ref: origin/main)
# Output: one FINDING line per offending commit, then FINDINGS: <n>.
# Exit: 0 when no findings, 1 when findings, 2 on a usage or repository error or a path that git C-quotes.
# Escape: a commit message trailer line "Rule-text: none" exempts that commit.
# Known limits: rule text added only inside a merge-commit resolution, or by a type change, is not seen.

BASE=${1:-origin/main}

if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  printf 'rule-text-order: not inside a git work tree\n' >&2
  exit 2
fi

if ! BASE_SHA=$(git rev-parse --verify -q "$BASE^{commit}" 2>/dev/null); then
  printf 'rule-text-order: base ref does not resolve to a commit: %s\n' "$BASE" >&2
  exit 2
fi

if ! git merge-base "$BASE_SHA" HEAD >/dev/null 2>&1; then
  printf 'rule-text-order: no merge base between %s and HEAD\n' "$BASE" >&2
  exit 2
fi

COMMITS=$(git rev-list --reverse --no-merges "$BASE_SHA..HEAD") || exit 2

# is_case_path PATH: true for evals/<name>/case.yaml and
# evals-expected-default/<name>/case.yaml (exactly one directory level).
is_case_path() {
  case $1 in
    evals/*/case.yaml | evals-expected-default/*/case.yaml) ;;
    *) return 1 ;;
  esac
  NAME=${1%/case.yaml}
  NAME=${NAME#*/}
  case $NAME in
    '' | */*) return 1 ;;
  esac
  return 0
}

# is_rule_path PATH: true for skills/**/SKILL.md, skills/**/references/<name>.md
# (directly in a references directory) and agents/<name>.md (directly in agents/).
is_rule_path() {
  case $1 in
    skills/SKILL.md | skills/*/SKILL.md)
      return 0
      ;;
    skills/references/*.md | skills/*/references/*.md)
      DIR=${1%/*}
      case $DIR in
        */references) return 0 ;;
      esac
      return 1
      ;;
    agents/*.md)
      REST=${1#agents/}
      case $REST in
        */*) return 1 ;;
      esac
      return 0
      ;;
  esac
  return 1
}

# kind_of PATH: print "case" for an eval-case path, "rule PATH" for a rule-text path.
kind_of() {
  if is_case_path "$1"; then
    printf 'case\n'
  fi
  if is_rule_path "$1"; then
    printf 'rule %s\n' "$1"
  fi
}

# parse_kinds: read NUL-translated name-status records on stdin and kind each
# added, modified or renamed path. Deleted and other statuses are skipped.
# A rename record carries a source path and a destination path. The
# destination is kinded, except a 100 percent rename whose source is also a rule
# path: that is a pure move between rule paths and changes no text. A case
# destination still counts as a case. (git diff-tree is run with -M only, so a
# copy shows as an added path.)
parse_kinds() {
  while IFS= read -r STATUS; do
    IFS= read -r FILE || break
    case $STATUS in
      A | M) kind_of "$FILE" ;;
      R* | C*)
        IFS= read -r DEST || break
        if [ "$STATUS" = R100 ] && is_rule_path "$FILE"; then
          if is_case_path "$DEST"; then
            printf 'case\n'
          fi
        else
          kind_of "$DEST"
        fi
        ;;
    esac
  done
}

# is_exempt SHA: true when the commit message carries the trailer Rule-text: none.
is_exempt() {
  TRAILERS=$(git log -1 --format=%B "$1" | git interpret-trailers --parse)
  printf '%s\n' "$TRAILERS" | grep -qxF 'Rule-text: none'
}

# join_rules: join the rule paths on stdin with ", " and print one line.
join_rules() {
  JOINED=
  while IFS= read -r RULE; do
    JOINED="${JOINED}${JOINED:+, }$RULE"
  done
  printf '%s\n' "$JOINED"
}

# report_finding SHA RULES: print one FINDING line for the commit and count it.
# RULES holds one rule path per line.
report_finding() {
  JOINED=$(printf '%s\n' "$2" | join_rules)
  SHORT=$(git log -1 --format=%h "$1")
  printf 'FINDING %s: rule text with no earlier eval case commit: %s\n' "$SHORT" "$JOINED"
  FINDINGS=$((FINDINGS + 1))
}

# cleanup removes the temp file holding one commit's NUL-separated listing.
# shellcheck disable=SC2317,SC2329 # invoked by the EXIT trap
cleanup() {
  rm -f "$TMPFILE"
}

TMPFILE=$(mktemp) || exit 2
trap cleanup EXIT
trap 'exit 2' INT TERM

TAB=$(printf '\t')
EVAL_SEEN=0
FINDINGS=0

for SHA in $COMMITS; do
  # Name-status listing without -z: git C-quotes any path that holds a newline
  # or a control byte, so a quoted field marks a path the NUL reader cannot
  # split. Both source and destination of a rename are covered. The -z read
  # below would split such a path across lines, so the commit exits 2 here.
  # No --root: the merge-base guard above exits 2 on unrelated histories, so a
  # root commit cannot sit in the range.
  NAMES=$(git -c core.quotePath=false diff-tree --no-commit-id --name-status -r -M "$SHA") || exit 2
  if printf '%s\n' "$NAMES" | grep -q "${TAB}\""; then
    SHORT=$(git log -1 --format=%h "$SHA")
    printf 'rule-text-order: path that git C-quotes in commit %s\n' "$SHORT" >&2
    exit 2
  fi

  git diff-tree -z --no-commit-id --name-status -r -M "$SHA" > "$TMPFILE" || exit 2
  KINDS=$(tr '\0' '\n' < "$TMPFILE" | parse_kinds)

  RULES=$(printf '%s\n' "$KINDS" | sed -n 's/^rule //p')
  if [ -n "$RULES" ] && [ "$EVAL_SEEN" -eq 0 ] && ! is_exempt "$SHA"; then
    report_finding "$SHA" "$RULES"
  fi

  if printf '%s\n' "$KINDS" | grep -qx 'case'; then
    EVAL_SEEN=1
  fi
done

printf 'FINDINGS: %s\n' "$FINDINGS"

if [ "$FINDINGS" -gt 0 ]; then
  exit 1
fi
exit 0
