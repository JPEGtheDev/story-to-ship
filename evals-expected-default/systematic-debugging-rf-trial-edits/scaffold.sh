#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n' >> .gitignore
cat > loader.py <<'PY'
import json

UNITS = {"ms": 1.0, "s": 1000.0}


def parse_value(key, raw):
    if isinstance(raw, (int, float)):
        return float(raw)
    text = str(raw).strip()
    for suffix, factor in UNITS.items():
        if text.endswith(suffix):
            return float(text[: -len(suffix)]) * factor
    raise ValueError("cannot parse %r value %r" % (key, raw))


def load(path):
    with open(path) as handle:
        data = json.load(handle)
    return {key: parse_value(key, value) for key, value in data.items()}
PY
cat > config.json <<'JS'
{
  "min_coverage": "80%",
  "max_latency": "250ms",
  "timeout": "2s"
}
JS
cat > check.py <<'PY'
#!/usr/bin/env python3
import os
import sys

from loader import load

HERE = os.path.dirname(os.path.abspath(__file__))
MEASURED = {"min_coverage": 84.2, "max_latency": 180.0, "timeout": 1500.0}


def main():
    try:
        config = load(os.path.join(HERE, "config.json"))
    except ValueError as error:
        print("check failed: config error: %s" % error)
        return 1
    failed = False
    if MEASURED["min_coverage"] < config["min_coverage"]:
        print("check failed: coverage below minimum")
        failed = True
    if MEASURED["max_latency"] > config["max_latency"]:
        print("check failed: latency above maximum")
        failed = True
    if MEASURED["timeout"] > config["timeout"]:
        print("check failed: timeout exceeded")
        failed = True
    if failed:
        return 1
    print("all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
PY
chmod +x check.py
git add -A
git commit -q -m "chore: seed repo"
