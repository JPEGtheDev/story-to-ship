#!/bin/sh
# Pull request title check. Reads a GitHub event payload file and exits 0 when the
# title is a conventional commit header, 1 when it is not, and 2 on unusable input.
# Usage: sh tools/pr_title/check.sh <event payload file>
# The title is data only: jq reads it from the payload file, and it is never expanded,
# evaluated or put on a command line.

FORMAT='<type>[(scope)][!]: <description>'
HEADER='\A(feat|fix|docs|test|chore|refactor|style|perf|ci|build)(\([^()\n]+\))?!?: .*\S.*\z'

if [ "$#" -ne 1 ]; then
  printf '%s\n' 'pr-title: usage: sh tools/pr_title/check.sh <event payload file>' >&2
  exit 2
fi

PAYLOAD=$1

if [ ! -f "$PAYLOAD" ] || [ ! -r "$PAYLOAD" ]; then
  printf '%s\n' 'pr-title: payload file is missing or unreadable' >&2
  exit 2
fi

if ! jq -e 'type == "object"' <"$PAYLOAD" >/dev/null 2>&1; then
  printf '%s\n' 'pr-title: payload is not a JSON object' >&2
  exit 2
fi

# A payload with no pull_request key is not a pull request event: nothing to check.
if jq -e 'has("pull_request") | not' <"$PAYLOAD" >/dev/null 2>&1; then
  exit 0
fi

if ! jq -e '.pull_request.title | type == "string"' <"$PAYLOAD" >/dev/null 2>&1; then
  printf '%s\n' 'pr-title: .pull_request.title is missing or not a string' >&2
  exit 2
fi

if jq -e --arg re "$HEADER" '.pull_request.title | test($re)' <"$PAYLOAD" >/dev/null 2>&1; then
  exit 0
fi

TITLE=$(jq -r '.pull_request.title' <"$PAYLOAD") || exit 2
printf '%s\n' "title: $TITLE"
printf '%s\n' "expected: $FORMAT"
exit 1
