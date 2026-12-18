#!/bin/sh
# Runs the unittest suite of tools/two_edit_runner/tests (test_*.py) and passes
# its exit status through. Run: sh tools/two_edit_runner/tests/run.sh
dir=$(dirname "$0")
exec python3 -B -m unittest discover -s "$dir" -p 'test_*.py'
