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

# Replace the cwd entry that python puts first on sys.path with the repo root before importing
# anything but the built-in sys module, so a caller's cwd cannot shadow the repo's tools package
# or the standard library.
exec python3 -B -c 'import sys; sys.path[0] = sys.argv[1]; del sys.argv[1]; import runpy; runpy.run_module("tools.eval_runner.grader_selftest", run_name="__main__", alter_sys=True)' "$repo_root" "$@"
