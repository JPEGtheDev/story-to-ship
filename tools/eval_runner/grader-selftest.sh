#!/usr/bin/env bash
# Run the grader self-test validator from any directory, with the repo root as the only PYTHONPATH entry.
unset CDPATH
set -u

script_path="${BASH_SOURCE[0]}"
while [ -L "$script_path" ]; do
  link_dir="$(cd -P -- "$(dirname -- "$script_path")" && pwd)"
  script_path="$(readlink -- "$script_path")"
  case "$script_path" in
    /*) ;;
    *) script_path="$link_dir/$script_path" ;;
  esac
done

script_dir="$(cd -P -- "$(dirname -- "$script_path")" && pwd)"
repo_root="$(cd -P -- "$script_dir/../.." && pwd)"
# A regular tools/ package on a caller's PYTHONPATH would outrank the repo's namespace package,
# so the caller's PYTHONPATH is not appended.
PYTHONPATH="$repo_root"
export PYTHONPATH

exec python3 -B -m tools.eval_runner.grader_selftest "$@"
