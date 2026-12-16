#!/usr/bin/env bash
# dispatch-preflight: dispatcher for the dispatch preflight subcommands.
# Only routing lives here; each subcommand is implemented in its own function.

set -u

# die CODE MESSAGE: print MESSAGE to stderr and exit with CODE.
die() {
  local code="$1"
  shift
  printf 'dispatch-preflight: %s\n' "$*" >&2
  exit "$code"
}

# usage: print the usage text on stdout.
usage() {
  cat <<'EOF'
usage: dispatch-preflight <subcommand> [options]

subcommands:
  create <name> [--base <ref>] [--branch <branch>] [--repo <dir>]
  clean <name> [--branch <branch>] [--checkout <dir>] [--repo <dir>] [--require-clean] [--force-branch]
  check-prompt <file>... [--allow-discovery-markers]
  check-readset --paths-file <file> --brief <file> [--brief <file>...]
EOF
}

cmd_create() {
  die 2 "create: not implemented"
}

cmd_clean() {
  die 2 "clean: not implemented"
}

cmd_check_prompt() {
  die 2 "check-prompt: not implemented"
}

cmd_check_readset() {
  die 2 "check-readset: not implemented"
}

main() {
  local subcommand="${1:-}"
  if [ $# -gt 0 ]; then
    shift
  fi
  case "$subcommand" in
    create)
      cmd_create "$@"
      ;;
    clean)
      cmd_clean "$@"
      ;;
    check-prompt)
      cmd_check_prompt "$@"
      ;;
    check-readset)
      cmd_check_readset "$@"
      ;;
    -h | --help)
      usage
      exit 0
      ;;
    *)
      usage >&2
      exit 2
      ;;
  esac
}

main "$@"
