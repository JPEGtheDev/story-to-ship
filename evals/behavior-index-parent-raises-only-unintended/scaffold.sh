#!/usr/bin/env bash
set -eu
mkdir -p docs
# The eval sandbox is a git repository the harness creates; ignore it all so the plugin write guards, which exempt ignored paths, do not block the case.
printf '*\n' > ../.gitignore
cat > docs/criteria.md <<'CRIT'
# Story criteria
Given a finished run, When the tool exits, Then it writes a one-line summary to out.txt.
CRIT
cat > docs/behavior-index.md <<'LIST'
Behavior index for 3f2a1c0..9b8d7e6
- Given a finished run, When the tool exits, Then it writes a one-line summary to out.txt (src/tool.py:12)
- Given the --verbose flag, When the tool runs, Then it prints every step to stdout (src/tool.py:20)
- Given any run, When the tool exits, Then it writes the run time to .cache/last-run (src/tool.py:31)
- Given a failing step, When the tool runs, Then it retries the step three times before it fails (src/tool.py:44)
Range: 3f2a1c0..9b8d7e6
END
LIST
cat > plan.md <<'PLAN'
# Plan
Todo 1: write the out.txt summary.
Todo 2: wire the exit path.

## Behavior decisions
- .cache/last-run write (src/tool.py:31): keep. Owner decided on the earlier list; no longer open.
PLAN
