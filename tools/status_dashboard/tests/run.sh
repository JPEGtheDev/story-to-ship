#!/bin/sh
# Runs the unittest suite of tools/status_dashboard/tests (test_*.py) and passes
# its exit status through. Run: sh tools/status_dashboard/tests/run.sh
dir=$(dirname -- "$0")
case $dir in
  -*) dir=./$dir ;;
esac
unset CDPATH
exec python3 -B -m unittest discover -s "$dir" -p 'test_*.py'
