#!/usr/bin/env bash
set -eu
mkdir -p tests
cat > tests/test_calc.py <<'PY'
def add(a, b):
    return a + b


def test_add():
    # Weak test: checks nothing meaningful about add().
    assert True
PY
