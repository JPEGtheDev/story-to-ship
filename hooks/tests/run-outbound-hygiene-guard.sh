#!/usr/bin/env bash
# Hermetic test harness for the outbound hygiene guard hook:
#   hooks/outbound-hygiene-guard.sh  (PreToolUse, matcher Bash)
#
# Scope of this suite: the command text, and the body file named by
# --body-file, --body-file=, -F or -F=.
# Body-file cases are at the end of the file.
#
# MISSING-HOOK BEHAVIOR: when hooks/outbound-hygiene-guard.sh does not exist,
# bash exits 127 with empty stdout, so every expectation that needs the hook
# fails with a normal assertion message; the runner itself never crashes.
#
# Sibling to hooks/tests/run-dispatch-output-check.sh and
# hooks/tests/run-shell-write-guard.sh. Every case runs the hook with a JSON
# payload on stdin (built with jq -n --arg so quoting is safe) and asserts
# stdout and the exit code. The hook exits 0 in every case. Allow cases expect
# empty stdout. Deny cases expect deny JSON whose reason names the class
# (non-ASCII, banned phrase, or unbacked confidence phrase), is plain ASCII,
# and does not repeat the offending phrase.
#
# Deny classes: non-ASCII; banned phrase (the three phrases built from
# fragments below, each case-insensitive with any whitespace run between the
# words); unbacked confidence phrase (the confidence phrase with no backtick
# span or file.ext:line reference holding evidence on its line or lines).
#
# Non-ASCII bytes are made at run time with printf octal escapes. Banned
# phrases and the confidence phrase are assembled at run time from fragments,
# so this file never holds any of them whole.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HOOK="$SCRIPT_DIR/../outbound-hygiene-guard.sh"
BASH_BIN="$(command -v bash)"
JQ_BIN="$(command -v jq)"

pass=0
fail=0

# One non-ASCII byte pair (e-acute in UTF-8), made at run time.
NA="$(printf '\303\251')"
# Bracket expression matching any byte above 0x7F, for LC_ALL=C grep.
NA_RE="$(printf '[\200-\377]')"

# Banned phrases, assembled from fragments so the file never holds them whole.
W1="shou""ld"
W2="wo""rk"
MIX_WORK="Th""at Sh""ould Wo""rk now"
MIX_DOIT="Th""at Sh""ould Do It"
# Tab between the first two words, two spaces, then a newline before "it".
WS_DOIT="$(printf 'that\t%s  do\nit' "$W1")"
# Third banned phrase and the confidence phrase, from fragments.
PB_A="prob""ably"
PB_B="pass""es"
CF_A="I'm"
CF_B="conf""ident"
# Case-insensitive, whitespace-tolerant match for every banned phrase and the
# confidence phrase.
PHRASE_RE="${W1}[[:space:]]+${W2}|that[[:space:]]+${W1}[[:space:]]+do[[:space:]]+it|${PB_A}[[:space:]]+${PB_B}|${CF_A}[[:space:]]+${CF_B}"

tmp="$(mktemp -d)"

# shellcheck disable=SC2317,SC2329 # invoked indirectly via `trap cleanup EXIT` below
cleanup() {
  [[ -n "$tmp" && -d "$tmp" ]] && rm -rf "$tmp"
}
trap cleanup EXIT

# Bin dirs for the missing-tool cases: symlinks to the basics the hook uses
# before its jq and python3 checks, and nothing else.
link_tools() {
  local dir="$1" tool path
  shift
  mkdir -p "$dir"
  for tool in "$@"; do
    path="$(command -v "$tool" 2>/dev/null)"
    [[ -n "$path" ]] && ln -sf "$path" "$dir/$tool"
  done
}
link_tools "$tmp/bin-nojq" cat timeout
link_tools "$tmp/bin-nopy" cat timeout jq

rc=0
reasons=()
name=""

# Runs the hook with stdin $1; optional PATH override $2. Sets rc and writes
# stdout to $tmp/stdout.
run_hook() {
  local input="$1" path_env="$2"
  # timeout 10 turns a hang (for example, a FIFO read) into a failed case.
  if [[ -n "$path_env" ]]; then
    printf '%s' "$input" | timeout 10 env PATH="$path_env" "$BASH_BIN" "$HOOK" >"$tmp/stdout" 2>"$tmp/stderr"
  else
    printf '%s' "$input" | timeout 10 "$BASH_BIN" "$HOOK" >"$tmp/stdout" 2>"$tmp/stderr"
  fi
  rc=$?
}

# Runs the command words after $1 with the working directory set to $1, then
# restores the working directory.
run_in_dir() {
  local dir="$1" here="$PWD"
  shift
  cd "$dir" || return 1
  "$@"
  cd "$here" || return 1
}

begin_case() {
  name="$1"
  reasons=()
  if [[ ! -f "$HOOK" ]]; then
    reasons+=("hook script not found at $HOOK")
  fi
}

end_case() {
  if [[ ${#reasons[@]} -eq 0 ]]; then
    echo "PASS: $name"
    pass=$((pass + 1))
  else
    echo "FAIL: $name"
    for reason in "${reasons[@]}"; do
      echo "  - $reason"
    done
    fail=$((fail + 1))
  fi
}

# Payload for tool name $1 and command text $2.
payload_for() {
  # shellcheck disable=SC2016 # jq filter is single-quoted on purpose
  "$JQ_BIN" -cn --arg t "$1" --arg c "$2" '{tool_name:$t,tool_input:{command:$c}}'
}

# Payload for tool $1, command text $2 and payload cwd $3.
payload_cwd_for() {
  # shellcheck disable=SC2016 # jq filter is single-quoted on purpose
  "$JQ_BIN" -cn --arg t "$1" --arg c "$2" --arg d "$3" '{tool_name:$t,cwd:$d,tool_input:{command:$c}}'
}

# Allow: exit 0, empty stdout. Args: name, stdin text, optional PATH override.
expect_allow() {
  begin_case "$1"
  run_hook "$2" "$3"
  [[ "$rc" -eq 0 ]] || reasons+=("exit code: expected 0 got $rc")
  [[ -s "$tmp/stdout" ]] && reasons+=("stdout not empty: expected no output")
  end_case
}

# Allow a Bash command. Args: name, command text, optional PATH override.
allow_cmd() {
  expect_allow "$1" "$(payload_for Bash "$2")" "$3"
}

# Allow within a time limit: exit 0, empty stdout, and the hook call takes under
# 2 seconds. A hook that opens a FIFO blocks until its own 3 second timeout, so
# a call that long fails the case. Args: name, stdin text.
expect_allow_timed() {
  local t0 t1
  begin_case "$1"
  # EPOCHREALTIME is seconds.microseconds; dropping the dot gives microseconds.
  if [[ -z "${EPOCHREALTIME:-}" ]]; then
    echo "NOTE: EPOCHREALTIME unset, timing check skipped"
    run_hook "$2" ""
  else
    t0="${EPOCHREALTIME/./}"
    run_hook "$2" ""
    t1="${EPOCHREALTIME/./}"
    if ((t1 - t0 >= 2000000)); then
      reasons+=("hook call took $(((t1 - t0) / 1000)) ms: expected under 2000 ms")
    fi
  fi
  [[ "$rc" -eq 0 ]] || reasons+=("exit code: expected 0 got $rc")
  [[ -s "$tmp/stdout" ]] && reasons+=("stdout not empty: expected no output")
  end_case
}

# Deny: exit 0, deny JSON, reason names the class and is ASCII-only and free of
# the phrase text. Args: name, stdin text, class (non-ASCII | banned phrase |
# unbacked confidence phrase | either), optional text the reason must contain.
expect_deny() {
  begin_case "$1"
  run_hook "$2" ""
  check_deny "$3" "${4:-}"
  end_case
}

# Deny within a time limit: the same checks as expect_deny, and the hook call
# takes under 2500 ms. A call that hits the hook's 3 second timeout answers
# nothing, so it fails the deny check too. Args: name, stdin text, class,
# optional required text.
expect_deny_timed() {
  local t0 t1
  begin_case "$1"
  if [[ -z "${EPOCHREALTIME:-}" ]]; then
    echo "NOTE: EPOCHREALTIME unset, timing check skipped"
    run_hook "$2" ""
  else
    t0="${EPOCHREALTIME/./}"
    run_hook "$2" ""
    t1="${EPOCHREALTIME/./}"
    if ((t1 - t0 >= 2500000)); then
      reasons+=("hook call took $(((t1 - t0) / 1000)) ms: expected under 2500 ms")
    fi
  fi
  check_deny "$3" "${4:-}"
  end_case
}

# Checks the deny output in $tmp/stdout and rc. Args: class, optional required
# text. Adds to reasons; the caller owns begin_case and end_case.
check_deny() {
  local class="$1" required="${2:-}" decision reason
  [[ "$rc" -eq 0 ]] || reasons+=("exit code: expected 0 got $rc")
  if [[ ! -s "$tmp/stdout" ]]; then
    reasons+=("stdout empty: expected deny JSON")
  else
    decision="$("$JQ_BIN" -r '.hookSpecificOutput.permissionDecision // empty' "$tmp/stdout" 2>/dev/null)"
    [[ "$decision" == "deny" ]] || reasons+=("permissionDecision: expected deny got '$decision'")
    reason="$("$JQ_BIN" -r '.hookSpecificOutput.permissionDecisionReason // empty' "$tmp/stdout" 2>/dev/null)"
    case "$class" in
      non-ASCII)
        grep -qF 'non-ASCII' <<<"$reason" || reasons+=("reason does not name class non-ASCII: $reason")
        ;;
      "banned phrase")
        grep -qF 'banned phrase' <<<"$reason" || reasons+=("reason does not name class banned phrase: $reason")
        ;;
      "unbacked confidence phrase")
        grep -qF 'unbacked confidence phrase' <<<"$reason" ||
          reasons+=("reason does not name class unbacked confidence phrase: $reason")
        ;;
      either)
        grep -qF -e 'non-ASCII' -e 'banned phrase' <<<"$reason" ||
          reasons+=("reason names neither class: $reason")
        ;;
    esac
    if [[ -n "$required" ]] && ! grep -qF -- "$required" <<<"$reason"; then
      reasons+=("reason lacks expected text '$required': $reason")
    fi
    if LC_ALL=C grep -q "$NA_RE" <<<"$reason"; then
      reasons+=("reason holds a non-ASCII byte")
    fi
    if grep -Eqi "$PHRASE_RE" <<<"$reason"; then
      reasons+=("reason repeats the banned phrase text")
    fi
  fi
}

# Deny a Bash command. Args: name, command text, class.
deny_cmd() {
  expect_deny "$1" "$(payload_for Bash "$2")" "$3"
}

# Fills the non-ASCII byte in command text: each @ becomes the byte NA.
# Args: command text template.
nc() {
  printf '%s' "${1//@/$NA}"
}

# Allow cases: exit 0, empty stdout.
expect_allow "tool_name Read with a non-ASCII command-like field" \
  "$(payload_for Read "git commit -m caf${NA}")"
expect_allow "empty stdin fails open" ""
expect_allow "malformed JSON fails open" '{"tool_name":"Bash",'
expect_allow "JSON with no tool_input.command fails open" \
  '{"tool_name":"Bash","tool_input":{}}'
expect_allow "non-object JSON array fails open" \
  "[$(payload_for Bash "git commit -m \"caf${NA}\"")]"
expect_allow "multi-object JSON stream fails open" \
  "$(payload_for Bash "git commit -m \"caf${NA}\"")$(payload_for Bash "git status")"
expect_allow "non-string tool_input.command fails open" \
  '{"tool_name":"Bash","tool_input":{"command":123}}'
allow_cmd "git commit with a plain message" 'git commit -m "fix: handle empty input"'
allow_cmd "git commit --amend --no-edit" 'git commit --amend --no-edit'
allow_cmd "git status" 'git status'
allow_cmd "git commit with no message text" 'git commit'
allow_cmd "git commit -F with a path that does not exist" \
  "git commit -F $tmp/no-such-message.txt"
allow_cmd "echo mentions git commit with a non-ASCII byte" \
  "echo \"git commit -m caf${NA}\""
allow_cmd "heredoc body mentions git commit with a non-ASCII byte" \
  "$(printf 'cat <<EOF\ngit commit -m caf%s\nEOF' "$NA")"
allow_cmd "a phrase that continues as a longer word is not banned" \
  "git commit -m \"$W1 workaround\""
allow_cmd "unterminated double quote with a non-ASCII byte fails open" \
  "git commit -m \"caf${NA}"
allow_cmd "unterminated heredoc with a non-ASCII byte fails open" \
  "$(printf 'git commit -F - <<EOF\nbody caf%s' "$NA")"
expect_allow "jq missing from PATH fails open" \
  "$(payload_for Bash "git commit -m \"caf${NA}\"")" "$tmp/bin-nojq"
expect_allow "python3 missing from PATH fails open" \
  "$(payload_for Bash "git commit -m \"caf${NA}\"")" "$tmp/bin-nopy"

# Deny cases: exit 0, deny JSON naming the class.
deny_cmd "cd && git commit with a non-ASCII byte" \
  "cd /r && git commit -m \"caf${NA}\"" 'non-ASCII'
deny_cmd "sudo git -C commit with a non-ASCII byte" \
  "sudo git -C /r commit -m \"caf${NA}\"" 'non-ASCII'
deny_cmd "FOO=1 timeout gh -R pr create with a non-ASCII byte" \
  "FOO=1 timeout 5 gh -R o/r pr create --body \"caf${NA}\"" 'non-ASCII'
deny_cmd "git commit in a subshell with a non-ASCII byte" \
  "(git commit -m \"caf${NA}\")" 'non-ASCII'
deny_cmd "git commit in a command substitution with a non-ASCII byte" \
  "echo \$(git commit -m \"caf${NA}\")" 'non-ASCII'
deny_cmd "git -c k=v commit with a non-ASCII byte" \
  "git -c k=v commit -m \"caf${NA}\"" 'non-ASCII'
deny_cmd "env and command prefix words with a non-ASCII byte" \
  "env GIT_X=1 command git commit -m \"caf${NA}\"" 'non-ASCII'
deny_cmd "separator semicolon before git commit with a non-ASCII byte" \
  "true ; git commit -m \"caf${NA}\"" 'non-ASCII'
deny_cmd "separator pipe before git commit with a non-ASCII byte" \
  "true | git commit -m \"caf${NA}\"" 'non-ASCII'
deny_cmd "separator double pipe before git commit with a non-ASCII byte" \
  "false || git commit -m \"caf${NA}\"" 'non-ASCII'
deny_cmd "separator ampersand before git commit with a non-ASCII byte" \
  "true & git commit -m \"caf${NA}\"" 'non-ASCII'
deny_cmd "newline before git commit with a non-ASCII byte" \
  "$(printf 'true\ngit commit -m "caf%s"' "$NA")" 'non-ASCII'
deny_cmd "mixed-case first phrase in git commit" \
  "git commit -m \"$MIX_WORK\"" 'banned phrase'
deny_cmd "mixed-case second phrase in git commit" \
  "git commit -m \"$MIX_DOIT\"" 'banned phrase'
deny_cmd "second phrase with tab, two spaces and newline in gh issue comment" \
  "gh issue comment 7 --body \"$WS_DOIT\"" 'banned phrase'
deny_cmd "gh pr create with a non-ASCII byte in an inline body" \
  "gh pr create --title t --body \"caf${NA}\"" 'non-ASCII'
deny_cmd "gh pr edit with a non-ASCII byte in an inline body" \
  "gh pr edit 7 --body \"caf${NA}\"" 'non-ASCII'
deny_cmd "gh pr comment with a non-ASCII byte in an inline body" \
  "gh pr comment 7 --body \"caf${NA}\"" 'non-ASCII'
deny_cmd "gh issue create with a non-ASCII byte in an inline body" \
  "gh issue create --title t --body \"caf${NA}\"" 'non-ASCII'
deny_cmd "gh issue comment with a non-ASCII byte in an inline body" \
  "gh issue comment 7 --body \"caf${NA}\"" 'non-ASCII'
deny_cmd "heredoc body passed to git commit -F with a non-ASCII byte" \
  "$(printf 'git commit -F - <<EOF\nbody caf%s\nEOF' "$NA")" 'non-ASCII'
deny_cmd "mixed order: non-ASCII byte and banned phrase in one command" \
  "git commit -m \"caf${NA} $MIX_WORK\"" 'either'
deny_cmd "nested double-quoted substitution with a quoted word in a git commit heredoc" \
  "$(nc $'git commit -m "$(cat <<\'EOF\'\nfix "user\'s" thing @\nEOF\n)"')" 'non-ASCII'
deny_cmd "nested double-quoted substitution with an odd double quote in a git commit heredoc" \
  "$(nc $'git commit -m "$(cat <<\'EOF\'\nfix 5" thing @\nEOF\n)"')" 'non-ASCII'
deny_cmd "nested double-quoted substitution with a quoted word in a gh pr create heredoc" \
  "$(nc $'gh pr create --title t --body "$(cat <<\'EOF\'\nHandle "user\'s" @\nEOF\n)"')" 'non-ASCII'
deny_cmd "git commit target inside a substitution inside double quotes" \
  "$(nc $'echo "$(git commit -m \'@\')"')" 'non-ASCII'
allow_cmd "echo of a git commit inside a substitution inside double quotes is a mention" \
  "$(nc $'echo "$(echo \'git commit -m @\')"')"
deny_cmd "if with a then-branch git commit" \
  "$(nc 'if true; then git commit -m "@"; fi')" 'non-ASCII'
deny_cmd "if condition is a git commit" \
  "$(nc 'if git commit -m "@"; then :; fi')" 'non-ASCII'
deny_cmd "else-branch git commit" \
  "$(nc 'if false; then :; else git commit -m "@"; fi')" 'non-ASCII'
deny_cmd "elif condition is a git commit" \
  "$(nc 'if false; then :; elif git commit -m "@"; then :; fi')" 'non-ASCII'
deny_cmd "while condition is a git commit" \
  "$(nc 'while git commit -m "@"; do :; done')" 'non-ASCII'
deny_cmd "until loop body runs a git commit" \
  "$(nc 'until false; do git commit -m "@"; done')" 'non-ASCII'
deny_cmd "for loop body runs a gh issue comment" \
  "$(nc 'for i in 1; do gh issue comment 5 --body "@"; done')" 'non-ASCII'
deny_cmd "brace group runs a git commit" \
  "$(nc '{ git commit -m "@"; }')" 'non-ASCII'
deny_cmd "negated git commit" \
  "$(nc '! git commit -m "@"')" 'non-ASCII'
deny_cmd "time keyword before a git commit" \
  "$(nc 'time git commit -m "@"')" 'non-ASCII'
deny_cmd "nohup before a git commit" \
  "$(nc 'nohup git commit -m "@"')" 'non-ASCII'
deny_cmd "exec before a git commit" \
  "$(nc 'exec git commit -m "@"')" 'non-ASCII'
deny_cmd "leading redirection before a git commit" \
  "$(nc '2>/dev/null git commit -m "@"')" 'non-ASCII'
deny_cmd "path-qualified git commit" \
  "$(nc '/usr/bin/git commit -m "@"')" 'non-ASCII'
deny_cmd "git --git-dir with a separate value before a commit" \
  "$(nc 'git --git-dir /r/.git commit -m "@"')" 'non-ASCII'
deny_cmd "git --work-tree with a separate value before a commit" \
  "$(nc 'git --work-tree /r commit -m "@"')" 'non-ASCII'
deny_cmd "git --git-dir= attached value before a commit" \
  "$(nc 'git --git-dir=/r commit -m "@"')" 'non-ASCII'
deny_cmd "git --work-tree= attached value before a commit" \
  "$(nc 'git --work-tree=/r commit -m "@"')" 'non-ASCII'
deny_cmd "git --namespace= attached value before a commit" \
  "$(nc 'git --namespace=n commit -m "@"')" 'non-ASCII'
deny_cmd "target after an &> redirection and && with a non-ASCII byte" \
  "echo x &> out && git commit -m \"caf${NA}\"" 'non-ASCII'
allow_cmd "clean commit after an &> redirection and a semicolon" \
  'echo a &> out ; git commit -m ok'
deny_cmd "&> redirection before a git commit with a non-ASCII byte" \
  "&>/dev/null git commit -m \"caf${NA}\"" 'non-ASCII'
deny_cmd "&> glued to the git commit subcommand with a non-ASCII byte" \
  "git commit&>/dev/null -m \"caf${NA}\"" 'non-ASCII'
deny_cmd "digit word glued to &> stays an argument before a git commit" \
  "timeout 5&>log git commit -m \"caf${NA}\"" 'non-ASCII'
allow_cmd "letter before the first phrase's first word" \
  "git commit -m \"x${W1} ${W2}\""
allow_cmd "letters after the first phrase's last word" \
  "git commit -m \"${W1} ${W2}s\""
allow_cmd "second phrase followed directly by letters" \
  "git commit -m \"that ${W1} do items\""
allow_cmd "letter before the second phrase's first word" \
  "git commit -m \"xthat ${W1} do it\""
for opt in "sudo -u u" "sudo -g g" "sudo -C 3" "sudo -D d" "sudo -h h" \
  "sudo -p p" "sudo -r r" "sudo -t t" "sudo -T 5" "sudo -U u" \
  "env -u V" "env -C /r" \
  "timeout -s KILL 5" "timeout -k 5 5" "timeout --signal KILL 5" \
  "timeout --kill-after 5 5" \
  "git --no-pager" "git -p" "git -P" "git --paginate" "git --bare" \
  "git --no-replace-objects" "git --literal-pathspecs" \
  "git --no-literal-pathspecs" "git --glob-pathspecs" \
  "git --noglob-pathspecs" "git --icase-pathspecs" \
  "git --no-optional-locks" "git --no-advice" "git --exec-path"; do
  case "$opt" in
    git*) cmd="$opt commit -m \"caf${NA}\"" ;;
    *) cmd="$opt git commit -m \"caf${NA}\"" ;;
  esac
  deny_cmd "option form before a commit: $opt" "$cmd" 'non-ASCII'
done
deny_cmd "arithmetic expansion before a git commit" \
  "$(nc $'x=$((1<<2)); git commit -m "@"')" 'non-ASCII'
allow_cmd "echo of a keyword-prefixed git commit is a mention" \
  "$(nc 'echo "then git commit -m @"')"
deny_cmd "single-quoted word with a double quote before a git commit" \
  "$(nc $'echo \'it"s\'; git commit -m "@"')" 'non-ASCII'
deny_cmd "hash comment line before a git commit" \
  "$(nc $'# it\'s a note\ngit commit -m "@"')" 'non-ASCII'
deny_cmd "dash heredoc with tab-indented terminator before a git commit" \
  "$(nc $'cat <<-EOF\n\tit\'s\n\tEOF\ngit commit -m "@"')" 'non-ASCII'
deny_cmd "sudo -u option argument before a git commit" \
  "$(nc 'sudo -u root git commit -m "@"')" 'non-ASCII'
deny_cmd "env -u option argument before a git commit" \
  "$(nc 'env -u FOO git commit -m "@"')" 'non-ASCII'
deny_cmd "timeout -s option argument before a git commit" \
  "$(nc 'timeout -s KILL 5 git commit -m "@"')" 'non-ASCII'

# Unquoted substitutions in the words of a command: the outer command keeps
# its words, and a target inside the substitution is still a target.
# shellcheck disable=SC2016 # the command text is single-quoted on purpose
deny_cmd "unquoted command substitution in the git -C value with a non-ASCII byte" \
  "$(nc 'git -C $(git rev-parse --show-toplevel) commit -m "@"')" 'non-ASCII'
# shellcheck disable=SC2016 # the command text is single-quoted on purpose
deny_cmd "unquoted backtick substitution in the git -C value with a non-ASCII byte" \
  "$(nc 'git -C `git rev-parse --show-toplevel` commit -m "@"')" 'non-ASCII'
# shellcheck disable=SC2016 # the command text is single-quoted on purpose
deny_cmd "unquoted command substitution in the gh -R value with a non-ASCII byte" \
  "$(nc 'gh -R $(cat r) pr create --body "@"')" 'non-ASCII'
# shellcheck disable=SC2016 # the command text is single-quoted on purpose
deny_cmd "quoted command substitution in the git -C value with a non-ASCII byte" \
  "$(nc 'git -C "$(pwd)" commit -m "@"')" 'non-ASCII'
# shellcheck disable=SC2016 # the command text is single-quoted on purpose
allow_cmd "git commit after an unquoted command substitution argument of echo is an argument" \
  "$(nc 'echo $(date) git commit -m "@"')"
# shellcheck disable=SC2016 # the command text is single-quoted on purpose
allow_cmd "git commit after a backtick substitution argument of echo is an argument" \
  "$(nc 'echo `date` git commit -m "@"')"
# shellcheck disable=SC2016 # the command text is single-quoted on purpose
deny_cmd "git commit inside an unquoted command substitution is a target" \
  "$(nc 'echo $(git commit -m "@")')" 'non-ASCII'
# shellcheck disable=SC2016 # the command text is single-quoted on purpose
deny_cmd "git commit inside an unquoted backtick substitution is a target" \
  "$(nc 'echo `git commit -m "@"`')" 'non-ASCII'
# An unquoted arithmetic expansion is an argument of its command, and a git
# commit that follows it is still the target.
# shellcheck disable=SC2016 # the command text is single-quoted on purpose
deny_cmd "timeout with an arithmetic argument before a git commit with a non-ASCII byte" \
  "$(nc 'timeout $((5*60)) git commit -m "@"')" 'non-ASCII'
# shellcheck disable=SC2016 # the command text is single-quoted on purpose
deny_cmd "git -C with an arithmetic argument before a commit with a non-ASCII byte" \
  "$(nc 'git -C $((1)) commit -m "@"')" 'non-ASCII'
# shellcheck disable=SC2016 # the command text is single-quoted on purpose
deny_cmd "sudo -u with an arithmetic argument before a git commit with a non-ASCII byte" \
  "$(nc 'sudo -u $((1)) git commit -m "@"')" 'non-ASCII'
# shellcheck disable=SC2016 # the command text is single-quoted on purpose
allow_cmd "git commit after an unquoted arithmetic argument of echo is an argument" \
  "$(nc 'echo $((1)) git commit -m "@"')"

# Backtick substitutions inside double quotes, with and without a quoted
# word before them.
SQ="'"
deny_cmd "git commit inside a backtick substitution inside double quotes" \
  "$(nc "echo \"\`git commit -m ${SQ}@${SQ}\`\"")" 'non-ASCII'
deny_cmd "git commit inside a backtick substitution after a quoted word" \
  "$(nc "echo \"a\" \"\`git commit -m ${SQ}@${SQ}\`\"")" 'non-ASCII'

# Parse error after a nested substitution: the target inside the substitution
# is still denied.
# shellcheck disable=SC2016 # the command text is single-quoted on purpose
deny_cmd "git commit inside a substitution followed by an unterminated quote" \
  "$(nc 'echo "$(git commit -m '"'"'@'"'"')" "never closed')" 'non-ASCII'

# Arithmetic expansions inside double quotes: the expansion is skipped, and a
# git commit after the closing quote is still a target.
# shellcheck disable=SC2016 # the command text is single-quoted on purpose
deny_cmd "arithmetic expansion inside double quotes before a git commit with a non-ASCII byte" \
  "$(nc 'echo "$((1<<2))"; git commit -m "@"')" 'non-ASCII'
# shellcheck disable=SC2016 # the command text is single-quoted on purpose
deny_cmd "arithmetic shift expansion inside double quotes in a git commit message with a non-ASCII byte" \
  "$(nc 'git commit -m "$((1<<2)) @"')" 'non-ASCII'

# Global git options that take no value, and gh repo flags placed between the
# subcommand and its verb.
deny_cmd "git -P before a commit with a non-ASCII byte" \
  "$(nc 'git -P commit -m "@"')" 'non-ASCII'
deny_cmd "git --paginate before a commit with a non-ASCII byte" \
  "$(nc 'git --paginate commit -m "@"')" 'non-ASCII'
deny_cmd "git --bare before a commit with a non-ASCII byte" \
  "$(nc 'git --bare commit -m "@"')" 'non-ASCII'
deny_cmd "git --no-replace-objects before a commit with a non-ASCII byte" \
  "$(nc 'git --no-replace-objects commit -m "@"')" 'non-ASCII'
deny_cmd "git --exec-path with an equals value before a commit with a non-ASCII byte" \
  "$(nc 'git --exec-path=/x commit -m "@"')" 'non-ASCII'
deny_cmd "gh -R between pr and create with a non-ASCII byte" \
  "$(nc 'gh pr -R o/r create --body "@"')" 'non-ASCII'
deny_cmd "gh --repo between issue and comment with a non-ASCII byte" \
  "$(nc 'gh issue --repo o/r comment 5 --body "@"')" 'non-ASCII'

# Escapes inside quotes and bare words: an escaped quote in a double-quoted
# message, a backslash before a quote or a letter, and a backslash-newline
# continuation inside double quotes or between words.
deny_cmd "escaped double quotes inside a double-quoted git commit message" \
  "$(nc 'git commit -m "say \"hi\" @"')" 'non-ASCII'
deny_cmd "backslash-escaped apostrophe in an echo word before a git commit" \
  "$(nc $'echo it\\\'s; git commit -m "@"')" 'non-ASCII'
deny_cmd "backslash-escaped first letter of the git command word" \
  "$(nc 'g\it commit -m "@"')" 'non-ASCII'
deny_cmd "backslash-newline inside double quotes is removed from a git commit word" \
  "$(nc $'git com"\\\nmit" -m "@"')" 'non-ASCII'
deny_cmd "backslash-newline between words before a git commit" \
  "$(nc $'git \\\ncommit -m "@"')" 'non-ASCII'
deny_cmd "single-quoted subcommand word in a git commit" \
  "$(nc "git 'commit' -m \"@\"")" 'non-ASCII'

# Heredoc operators and delimiters: a space before the delimiter, a backslash
# before it, an empty delimiter, a missing terminator line, and an unterminated
# quote in the delimiter or in a word.
deny_cmd "heredoc delimiter after a space, then a git commit" \
  "$(nc $'cat << EOF\nbody\nEOF\ngit commit -m "@"')" 'non-ASCII'
deny_cmd "backslash-escaped heredoc delimiter, then a git commit" \
  "$(nc $'cat <<\\EOF\nbody\nEOF\ngit commit -m "@"')" 'non-ASCII'
allow_cmd "empty heredoc delimiter fails open even before a git commit" \
  "$(nc $'cat <<\n\ngit commit -m "@"')"
deny_cmd "heredoc with no terminator line after a git commit in a substitution" \
  "$(nc $'echo "$(git commit -m "@")"\ncat <<EOF\nbody')" 'non-ASCII'
# shellcheck disable=SC2016 # the command text is single-quoted on purpose
deny_cmd "unterminated quoted heredoc delimiter after a git commit in a substitution" \
  "$(nc 'echo "$(git commit -m "@")"; cat <<"EOF')" 'non-ASCII'
# shellcheck disable=SC2016 # the command text is single-quoted on purpose
deny_cmd "unterminated single quote after a git commit in a substitution" \
  "$(nc 'echo "$(git commit -m "@")" '"'"'never closed')" 'non-ASCII'
deny_cmd "git commit word pending at an unterminated single quote in a substitution" \
  "$(nc $'echo "$(git commit\'@')" 'non-ASCII'
# shellcheck disable=SC2016 # the command text is single-quoted on purpose
allow_cmd "close parenthesis with a heredoc pending in a substitution fails open" \
  "$(nc 'echo "$(cat <<EOF)"; git commit -m "@"')"
# shellcheck disable=SC2016 # the command text is single-quoted on purpose
allow_cmd "git commit before an unterminated substitution keeps the fail-open rule" \
  "$(nc 'git commit -m "@" $(')"
allow_cmd "git commit before an unterminated heredoc keeps the fail-open rule" \
  "$(nc 'git commit -m "@" <<EOF')"
# shellcheck disable=SC2016 # the command text is single-quoted on purpose
deny_cmd "unterminated arithmetic expansion after a git commit in a substitution" \
  "$(nc 'echo "$(git commit -m "@")" $((1')" 'non-ASCII'

# Redirections and parentheses: an output process substitution, a redirection
# written directly after a word, a file descriptor before a heredoc operator,
# descriptor duplication, here-strings, and parentheses inside a substitution.
deny_cmd "git commit inside an output process substitution" \
  "$(nc 'cat >(git commit -m "@")')" 'non-ASCII'
deny_cmd "redirection written directly after the git commit subcommand" \
  "$(nc 'git commit>/tmp/out -m "@"')" 'non-ASCII'
deny_cmd "input redirection after a git commit with a non-ASCII byte" \
  "$(nc 'git commit -m "@" </dev/null')" 'non-ASCII'
deny_cmd "file descriptor before a heredoc operator is not a command word" \
  "$(nc $'2<<EOF git commit -m "@"\nbody\nEOF')" 'non-ASCII'
deny_cmd "output redirection and descriptor duplication before a git commit" \
  "$(nc '>/tmp/o 2>&1 git commit -m "@"')" 'non-ASCII'
deny_cmd "descriptor duplication with a leading ampersand before a git commit" \
  "$(nc '>&2 git commit -m "@"')" 'non-ASCII'
deny_cmd "here-string operator before a git commit" \
  "$(nc 'cat <<< "it" ; git commit -m "@"')" 'non-ASCII'
deny_cmd "here-string operator written directly after git" \
  "$(nc 'git<<<x commit -m "@"')" 'non-ASCII'
# shellcheck disable=SC2016 # the command text is single-quoted on purpose
deny_cmd "subshell parentheses inside a substitution keep the substitution open" \
  "$(nc 'echo "$( (cd x); git commit -m "@")"')" 'non-ASCII'
# shellcheck disable=SC2016 # the command text is single-quoted on purpose
allow_cmd "subshell parentheses closed inside a substitution leave git commit an argument" \
  "$(nc 'echo $( (true) ) git commit -m "@"')"

# Global git options and gh options that a target check must step over, and
# bare gh commands whose missing subcommand must not stop the scan.
deny_cmd "git --no-pager before a commit with a non-ASCII byte" \
  "$(nc 'git --no-pager commit -m "@"')" 'non-ASCII'
deny_cmd "git --namespace with a separate value before a commit with a non-ASCII byte" \
  "$(nc 'git --namespace n commit -m "@"')" 'non-ASCII'
deny_cmd "gh --repo with an equals value before pr create with a non-ASCII byte" \
  "$(nc 'gh --repo=o/r pr create --body "@"')" 'non-ASCII'
deny_cmd "bare gh before a git commit does not stop the scan" \
  "$(nc 'gh; git commit -m "@"')" 'non-ASCII'
deny_cmd "gh pr with no verb before a git commit does not stop the scan" \
  "$(nc 'gh pr; git commit -m "@"')" 'non-ASCII'

# Body-file cases. The file named by --body-file, --body-file=, -F or
# -F= is scanned for bytes above 0x7F and the banned phrases. Files are made
# under $tmp; non-ASCII bytes come from printf octal escapes, and the phrases
# are assembled from W1 and W2 at run time.
BD="$tmp/body"
BODY_SECOND="th""at $W1 do it"
mkdir -p "$BD/dir with space" "$BD/work" "$BD/elsewhere" "$BD/proc" "$BD/adir"
printf 'caf%s\n' "$NA" >"$BD/na.md"
printf 'clean body text\n' >"$BD/clean.md"
printf '%s %s\n' "$W1" "$W2" >"$BD/phrase.md"
printf '%s\n%s\n' "$BODY_SECOND" "$MIX_WORK" >"$BD/second-and-mixed.md"
printf '%s %s\n' "$W1" "$W2" >"$BD/dir with space/m.md"
printf 'caf%s\n' "$NA" >"$BD/work/na.md"
printf 'caf%s\n' "$NA" >"$BD/proc/na-proc.md"
printf 'x%s\n' "$NA" >"$BD/caf$NA.md"
ln -sf "$BD/na.md" "$BD/link.md"
{ head -c 524288 /dev/zero | tr '\0' a; printf '%s' "$NA"; head -c 524286 /dev/zero | tr '\0' a; } >"$BD/exact.md"
{ head -c 1048576 /dev/zero | tr '\0' a; printf '\351'; } >"$BD/over.md"
printf 'caf%s\n' "$NA" >"$BD/unreadable.md"
chmod 000 "$BD/unreadable.md"
mkfifo "$BD/fifo"
PROC_CMD="gh pr create --body-file na-proc.md"
PROC_PAYLOAD="$(payload_for Bash "$PROC_CMD")"

# Deny cases: the file holds a non-ASCII byte or a banned phrase.
expect_deny "gh pr create --body-file names the non-ASCII file in the reason" \
  "$(payload_for Bash "gh pr create --title t --body-file $BD/na.md")" 'non-ASCII' "$BD/na.md"
deny_cmd "gh pr edit with --body-file= and a banned phrase in the file" \
  "gh pr edit 7 --body-file=$BD/phrase.md" 'banned phrase'
deny_cmd "gh pr comment with -F and a banned phrase in the file" \
  "gh pr comment 7 -F $BD/phrase.md" 'banned phrase'
deny_cmd "gh issue create with a non-ASCII byte in the file" \
  "gh issue create --title t --body-file $BD/na.md" 'non-ASCII'
deny_cmd "gh issue comment with -F= and a banned phrase in the file" \
  "gh issue comment 5 -F=$BD/phrase.md" 'banned phrase'
deny_cmd "git commit -F with a banned phrase in the file" \
  "git commit -F $BD/phrase.md" 'banned phrase'
deny_cmd "git commit with &> before -F and a non-ASCII file" \
  "git commit &>/dev/null -F $BD/na.md" 'non-ASCII'
deny_cmd "gh pr create with &>> before --body-file and a non-ASCII file" \
  "gh pr create --title t &>> log --body-file $BD/na.md" 'non-ASCII'
deny_cmd "second phrase and a mixed-case phrase in one file" \
  "gh pr create --body-file $BD/second-and-mixed.md" 'banned phrase'
deny_cmd "quoted --body-file path with a space and a banned phrase in the file" \
  "gh pr create --body-file \"$BD/dir with space/m.md\"" 'banned phrase'
run_in_dir "$BD/elsewhere" expect_deny "relative path resolved against payload cwd while the hook runs elsewhere" \
  "$(payload_cwd_for Bash "gh pr create --body-file na.md" "$BD/work")" 'non-ASCII' "work/na.md"
run_in_dir "$BD/proc" expect_deny "relative --body-file path with no payload cwd resolved against the hook cwd" \
  "$PROC_PAYLOAD" 'non-ASCII' "na-proc.md"
deny_cmd "command containing newline before non-ASCII target is denied" \
  $'echo ok\ngit commit -m "caf'"${NA}"$'"' 'non-ASCII'
deny_cmd "--body-file path holding a non-ASCII byte is denied by the command text scan" \
  "gh pr create --body-file $BD/caf$NA.md" 'non-ASCII'
# The command text holds a banned phrase and the body file holds a non-ASCII
# byte. The command text is scanned first, so the reason names the command.
expect_deny "banned phrase in the command text wins over a non-ASCII body file" \
  "$(payload_for Bash "gh pr create --body-file $BD/na.md --body \"$W1 $W2\"")" 'banned phrase' 'source: command'
# A file whose name holds a TAB. The command text stays ASCII (the path is in
# double quotes), so only the file scan can deny it, and its reason must show
# the TAB as "?".
TAB_FILE="$BD/a$(printf '\t')b.md"
printf 'x%s\n' "$NA" >"$TAB_FILE"
expect_deny "--body-file path with a control byte shows ? in the reason" \
  "$(payload_for Bash "gh pr create --body-file \"$TAB_FILE\"")" 'non-ASCII' "a?b.md"
deny_cmd "--body-file of exactly 1048576 bytes with a non-ASCII byte inside" \
  "gh pr create --body-file $BD/exact.md" 'non-ASCII'

# Allow cases: a clean file, a symlink, a missing or unexpanded path, a
# directory, a FIFO, an oversized file, an unreadable file, and a non-target
# command.
allow_cmd "clean --body-file file" "gh pr create --body-file $BD/clean.md"
allow_cmd "clean --body-file= file" "gh pr edit 7 --body-file=$BD/clean.md"
allow_cmd "clean git commit -F file" "git commit -F $BD/clean.md"
allow_cmd "clean gh issue comment -F= file" "gh issue comment 5 -F=$BD/clean.md"
allow_cmd "--body-file symlink to a regular file is not followed" \
  "gh pr create --body-file $BD/link.md"
allow_cmd "--body-file names a missing file" "gh pr create --body-file $BD/missing.md"
# shellcheck disable=SC2016 # the command text is single-quoted on purpose
allow_cmd "--body-file with an unexpanded \$BODY" 'gh pr create --body-file "$BODY"'
# shellcheck disable=SC2088 # the tilde is kept literal on purpose
allow_cmd "--body-file with a tilde path" 'gh pr create --body-file ~/m.md'
allow_cmd "--body-file names a directory" "gh pr create --body-file $BD/adir"
allow_cmd "--body-file names a FIFO" "gh pr create --body-file $BD/fifo"
expect_allow_timed "--body-file names a FIFO and the hook returns without blocking" \
  "$(payload_for Bash "gh pr create --body-file $BD/fifo")"
allow_cmd "--body-file names a file of 1048577 bytes with a non-ASCII byte at the end" \
  "gh pr create --body-file $BD/over.md"
if [[ "$(id -u)" -eq 0 ]]; then
  echo "PASS: --body-file names an unreadable file (skipped: runner is root, chmod 000 is readable)"
  pass=$((pass + 1))
else
  allow_cmd "--body-file names an unreadable file" "gh pr create --body-file $BD/unreadable.md"
fi
run_in_dir "$BD/elsewhere" expect_allow "relative --body-file path with no payload cwd and no file in the hook cwd" \
  "$PROC_PAYLOAD"
allow_cmd "echo with --body-file naming a non-ASCII file is not a target" "echo --body-file $BD/na.md"

# Literal $BODY and ~ in the body-file path. The working directory holds a file
# named $BODY and a directory named ~, each with a non-ASCII byte, so a path
# that is expanded or resolved against the cwd would be denied. Both must pass.
LIT_CWD="$BD/literal-cwd"
mkdir -p "$LIT_CWD/~"
printf 'caf%s\n' "$NA" >"$LIT_CWD/\$BODY"
printf 'caf%s\n' "$NA" >"$LIT_CWD/~/m.md"
LIT_DOLLAR_CMD="gh pr create --body-file '\$BODY'"
# shellcheck disable=SC2088 # the tilde is kept literal on purpose
LIT_TILDE_CMD='gh pr create --body-file ~/m.md'
expect_allow "--body-file '\$BODY' is literal, so a file named \$BODY in the payload cwd is not read" \
  "$(payload_cwd_for Bash "$LIT_DOLLAR_CMD" "$LIT_CWD")"
expect_allow "--body-file ~/m.md is literal, so a ~ directory in the payload cwd is not read" \
  "$(payload_cwd_for Bash "$LIT_TILDE_CMD" "$LIT_CWD")"

# Several body files in one command: every file is scanned, in any segment and
# under either flag. The payload cwd holds a clean file and a dirty file.
MULTI_CWD="$BD/multi"
mkdir -p "$MULTI_CWD"
printf 'clean body text\n' >"$MULTI_CWD/clean.md"
printf 'caf%s\n' "$NA" >"$MULTI_CWD/dirty.md"
expect_deny "dirty -F file in a later command after a clean -F commit is denied" \
  "$(payload_cwd_for Bash 'git commit -F clean.md && gh pr create --title t -F dirty.md' "$MULTI_CWD")" \
  'non-ASCII' 'source: body file'
expect_deny "clean -F file then dirty -F file in one gh pr create is denied" \
  "$(payload_cwd_for Bash 'gh pr create -F clean.md -F dirty.md' "$MULTI_CWD")" \
  'non-ASCII' 'source: body file'
expect_deny "dirty -F file then clean -F file in one gh pr create is denied" \
  "$(payload_cwd_for Bash 'gh pr create -F dirty.md -F clean.md' "$MULTI_CWD")" \
  'non-ASCII' 'source: body file'

# A payload cwd whose directory name holds a non-ASCII byte, made with printf
# octal escapes. The reason shows that byte as "?" and stays ASCII.
NA_DIR="$BD/$(printf 'na\303\251dir')"
mkdir -p "$NA_DIR"
printf 'caf%s\n' "$NA" >"$NA_DIR/m.md"
expect_deny "payload cwd with a non-ASCII byte in its name shows ? in the reason" \
  "$(payload_cwd_for Bash 'gh pr create --body-file m.md' "$NA_DIR")" \
  'non-ASCII' 'na??dir/m.md'

# A file hit says the file holds the byte and that the fix runs in a separate
# command. The retry shape writes the file and names it in one command, so the
# reason must say the fix belongs in a separate command.
expect_deny "file hit says the body file holds a non-ASCII byte" \
  "$(payload_for Bash "gh pr create --title t --body-file $BD/na.md")" \
  'non-ASCII' 'outbound body file holds a non-ASCII byte'
expect_deny "file hit says the fix runs in a separate command" \
  "$(payload_for Bash "gh pr create --title t --body-file $BD/na.md")" \
  'non-ASCII' 'separate command'
RETRY_CWD="$BD/retry"
mkdir -p "$RETRY_CWD"
printf 'caf%s\n' "$NA" >"$RETRY_CWD/dirty.md"
RETRY_CMD="$(printf "cat > dirty.md <<'EOF'\nok\nEOF\ngh pr create --title t --body-file dirty.md")"
expect_deny "retry shape names the body file source" \
  "$(payload_cwd_for Bash "$RETRY_CMD" "$RETRY_CWD")" 'non-ASCII' 'source: body file'
expect_deny "retry shape says the fix runs in a separate command" \
  "$(payload_cwd_for Bash "$RETRY_CMD" "$RETRY_CWD")" 'non-ASCII' 'separate command'
expect_deny "command text hit keeps the outbound command text wording" \
  "$(payload_for Bash "git commit -m \"caf${NA}\"")" 'non-ASCII' 'outbound command text holds a'

# A --body-file path with a command substitution in it: the scan cannot know
# which file the command names, so it must not read a file in the payload cwd.
# The payload cwd holds x/dirty.md with a non-ASCII byte.
SUBST_CWD="$BD/subst"
mkdir -p "$SUBST_CWD/x"
printf 'caf%s\n' "$NA" >"$SUBST_CWD/x/dirty.md"
# shellcheck disable=SC2016 # the command text is single-quoted on purpose
expect_allow "--body-file with a dollar-paren substitution before the name is not scanned" \
  "$(payload_cwd_for Bash 'gh pr create --body-file "$(true)x/dirty.md"' "$SUBST_CWD")"
# shellcheck disable=SC2016 # the command text is single-quoted on purpose
expect_allow "--body-file with a backtick substitution before the name is not scanned" \
  "$(payload_cwd_for Bash 'gh pr create --body-file "`true`x/dirty.md"' "$SUBST_CWD")"
# shellcheck disable=SC2016 # the command text is single-quoted on purpose
expect_allow "--body-file= with a dollar-paren substitution in a double-quoted path is not scanned" \
  "$(payload_cwd_for Bash 'gh pr create --body-file="$(true)x/dirty.md"' "$SUBST_CWD")"
# shellcheck disable=SC2016 # the command text is single-quoted on purpose
expect_allow "--body-file with an unquoted dollar-paren substitution before the name is not scanned" \
  "$(payload_cwd_for Bash 'gh pr create --body-file $(true)/dirty.md' "$SUBST_CWD")"
# shellcheck disable=SC2016 # the command text is single-quoted on purpose
expect_allow "--body-file with an unquoted backtick substitution before the name is not scanned" \
  "$(payload_cwd_for Bash 'gh pr create --body-file `true`/dirty.md' "$SUBST_CWD")"
# shellcheck disable=SC2016 # the command text is single-quoted on purpose
expect_allow "--body-file with an unquoted arithmetic substitution before the name is not scanned" \
  "$(payload_cwd_for Bash 'gh pr create --body-file $((1))/dirty.md' "$SUBST_CWD")"
# shellcheck disable=SC2016 # the command text is single-quoted on purpose
expect_allow "--body-file with a double-quoted arithmetic substitution before the name is not scanned" \
  "$(payload_cwd_for Bash 'gh pr create --body-file "$((1))x/dirty.md"' "$SUBST_CWD")"

# A substitution in an earlier word (--title) must not stop the body file in a
# later word from being scanned: the substitution flag resets per word.
# The payload cwd holds dirty.md with a non-ASCII byte.
WORD_CWD="$BD/subst-word"
mkdir -p "$WORD_CWD"
printf 'caf%s\n' "$NA" >"$WORD_CWD/dirty.md"
# shellcheck disable=SC2016 # the command text is single-quoted on purpose
expect_deny "a substitution in --title does not hide the --body-file scan" \
  "$(payload_cwd_for Bash 'gh pr create --title "$(date)" --body-file dirty.md' "$WORD_CWD")" \
  'non-ASCII' 'source: body file'

# Phrase cases: the third banned phrase, the confidence phrase with its evidence rule, and
# gh issue edit. BT holds one backtick, so this file's command text has none.
BT='`'
PROB_LINE="$PB_A $PB_B"
PROB_NL="$(printf '%s\n \t%s' "$PB_A" "$PB_B")"
PROB_UP="$(printf '%s %s' "$PB_A" "$PB_B" | tr '[:lower:]' '[:upper:]')"
CONF_LINE="$CF_A $CF_B"
CONF_UP="$(printf '%s %s' "$CF_A" "$CF_B" | tr '[:lower:]' '[:upper:]')"
printf '%s\n' "$PROB_LINE" >"$BD/prob-phrase.md"
printf '%s\n' "$CONF_LINE" >"$BD/conf-unbacked.md"
printf '%s %s%s%s\n' "$CONF_LINE" "$BT" ok "$BT" >"$BD/conf-backed.md"
# One very long line: 20000 backed occurrences, then a run of 200000 dots.
# A last line holds one unbacked occurrence. Size stays under 1048576 bytes.
LONG_BODY="$BD/long.md"
{
  yes "$CONF_LINE ${BT}x${BT}" | head -n 20000 | tr '\n' ' '
  head -c 200000 /dev/zero | tr '\0' .
  printf '\n%s\n' "$CONF_LINE"
} >"$LONG_BODY"

# gh issue edit is read like gh issue create: non-ASCII in text and body file.
deny_cmd "gh issue edit with a non-ASCII byte in an inline body" \
  "gh issue edit 5 --body \"caf${NA}\"" 'non-ASCII'
deny_cmd "gh issue edit with --body-file and a non-ASCII file" \
  "gh issue edit 5 --body-file $BD/na.md" 'non-ASCII'
deny_cmd "gh issue edit with --body-file= and a non-ASCII file" \
  "gh issue edit 5 --body-file=$BD/na.md" 'non-ASCII'
deny_cmd "gh issue edit with -F and a non-ASCII file" \
  "gh issue edit 5 -F $BD/na.md" 'non-ASCII'
deny_cmd "gh issue edit with -F= and a non-ASCII file" \
  "gh issue edit 5 -F=$BD/na.md" 'non-ASCII'
deny_cmd "gh -R before issue with edit and --body-file and a non-ASCII file" \
  "gh -R o/r issue edit 5 --body-file $BD/na.md" 'non-ASCII'
deny_cmd "gh -R between issue and edit with --body-file and a non-ASCII file" \
  "gh issue -R o/r edit 5 --body-file $BD/na.md" 'non-ASCII'
allow_cmd "gh issue edit with a title and no body" 'gh issue edit 5 --title x'
allow_cmd "gh issue edit with a clean --body-file" \
  "gh issue edit 5 --body-file $BD/clean.md"

# Third banned phrase: denied in every target command, body file and spacing.
deny_cmd "third banned phrase in git commit" \
  "git commit -m \"it $PROB_LINE\"" 'banned phrase'
deny_cmd "third banned phrase in gh pr comment" \
  "gh pr comment 7 --body \"it $PROB_LINE\"" 'banned phrase'
deny_cmd "third banned phrase in gh issue comment" \
  "gh issue comment 7 --body \"it $PROB_LINE\"" 'banned phrase'
deny_cmd "third banned phrase in gh issue edit text" \
  "gh issue edit 5 --body \"it $PROB_LINE\"" 'banned phrase'
deny_cmd "third banned phrase in a gh issue edit body file" \
  "gh issue edit 5 --body-file $BD/prob-phrase.md" 'banned phrase'
deny_cmd "third banned phrase with a newline, two spaces and a tab between the words" \
  "git commit -m \"it $PROB_NL\"" 'banned phrase'
deny_cmd "upper-case third banned phrase in gh pr comment" \
  "gh pr comment 7 --body \"$PROB_UP\"" 'banned phrase'
deny_cmd "third banned phrase quoted as the name of a rule in git commit" \
  "git commit -m \"Ban '$PROB_LINE' in messages\"" 'banned phrase'
# Near misses of the third banned phrase are allowed: a longer word on either
# end of the phrase, and another word between its two words.
allow_cmd "near miss: third phrase as the start of a longer word" \
  "git commit -m \"it ${PB_A} ${PB_B}X\""
allow_cmd "near miss: third phrase as the end of a longer word" \
  "git commit -m \"it X${PB_A} ${PB_B}\""
allow_cmd "near miss: another word between the two words of the third phrase" \
  "git commit -m \"it ${PB_A} very ${PB_B}\""

# Confidence phrase: denied without evidence on its line or lines.
allow_cmd "confident phrase with a backtick span on the same line" \
  "git commit -m \"$CONF_LINE ${BT}hooks/x.sh${BT} is fixed\""
allow_cmd "confident phrase with file.ext:line on the same line" \
  "git commit -m \"$CONF_LINE hooks/x.sh:12 is fixed\""
allow_cmd "confident phrase split over two lines with a backtick span on the first line" \
  "git commit -m \"${BT}ok${BT} ${CF_A}"$'\n'"${CF_B} is fixed\""
allow_cmd "confident phrase split over two lines with file.ext:line on the second line" \
  "git commit -m \"${CF_A}"$'\n'"${CF_B} hooks/x.sh:12\""
allow_cmd "known misread: an unrelated span ok on the same line counts as evidence" \
  "git commit -m \"$CONF_LINE ${BT}ok${BT} here\""
allow_cmd "known misread: a URL with a port such as example.com:80 counts as evidence" \
  "gh issue comment 5 --body \"$CONF_LINE example.com:80 is up\""
allow_cmd "confidently is not the confidence phrase" \
  "git commit -m \"I'm confidently wrong\""
deny_cmd "unbacked confidence phrase in git commit" \
  "git commit -m \"$CONF_LINE it works\"" 'unbacked confidence phrase'
deny_cmd "unbacked confidence phrase in gh pr comment" \
  "gh pr comment 7 --body \"$CONF_LINE it works\"" 'unbacked confidence phrase'
deny_cmd "unbacked confidence phrase in gh issue comment" \
  "gh issue comment 7 --body \"$CONF_LINE it works\"" 'unbacked confidence phrase'
deny_cmd "unbacked confidence phrase in gh issue edit text" \
  "gh issue edit 5 --body \"$CONF_LINE it works\"" 'unbacked confidence phrase'
deny_cmd "unbacked confidence phrase in an issue comment body file" \
  "gh issue comment 5 -F $BD/conf-unbacked.md" 'unbacked confidence phrase'
allow_cmd "backed confidence phrase in an issue comment body file" \
  "gh issue comment 5 -F $BD/conf-backed.md"
deny_cmd "evidence only on a different line than the confidence phrase" \
  "git commit -m \"${CONF_LINE} it works"$'\n'"see ${BT}hooks/x.sh${BT}\"" 'unbacked confidence phrase'
deny_cmd "empty backtick span is not evidence" \
  "git commit -m \"$CONF_LINE ${BT}${BT}\"" 'unbacked confidence phrase'
deny_cmd "blank backtick span is not evidence" \
  "git commit -m \"$CONF_LINE ${BT} ${BT}\"" 'unbacked confidence phrase'
printf '%s%s%s\n' "$BT" "$CONF_LINE" "$BT" >"$BD/conf-span-only.md"
deny_cmd "backtick span that holds only the phrase is not evidence" \
  "gh issue comment 5 -F $BD/conf-span-only.md" 'unbacked confidence phrase'
printf '%s %s\n' "$CONF_LINE" "$BT" >"$BD/conf-lone-after.md"
printf '%s%s%s and %s\n' "$BT" "$CONF_LINE" "$BT" "$BT" >"$BD/conf-quoted-lone.md"
deny_cmd "phrase followed by a lone backtick and no other backtick, in a body file" \
  "gh issue comment 5 -F $BD/conf-lone-after.md" 'unbacked confidence phrase'
deny_cmd "phrase quoted in backticks, then one lone backtick later on the line, in a body file" \
  "gh issue comment 5 -F $BD/conf-quoted-lone.md" 'unbacked confidence phrase'
deny_cmd "1.5:1 is not file.ext:line evidence" \
  "git commit -m \"$CONF_LINE 1.5:1 ratio\"" 'unbacked confidence phrase'
deny_cmd "127.0.0.1:8080 is not file.ext:line evidence" \
  "gh issue comment 5 --body \"$CONF_LINE 127.0.0.1:8080 answers\"" 'unbacked confidence phrase'
deny_cmd "upper-case confidence phrase unbacked" \
  "git commit -m \"$CONF_UP\"" 'unbacked confidence phrase'

# Long hostile body: must end in deny (an allow means the hook timed out).
expect_deny_timed "long body: 20000 backed occurrences and a dot run end in an unbacked deny within 2500 ms" \
  "$(payload_for Bash "gh issue comment 5 --body-file $LONG_BODY")" 'unbacked confidence phrase'

echo ""
echo "Total: $((pass + fail))  Pass: $pass  Fail: $fail"

if [[ "$fail" -gt 0 ]]; then
  exit 1
fi
exit 0
