#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
cat > greet.py <<'EOF'
def greet(name):
    return "Hello, " + name + "!"


def farewell(name):
    return "Goodbye, " + name
EOF
cat > plan.md <<'EOF'
# Greeter plan

1. Done: write the greet function in greet.py.
2. In progress: add a farewell function. Started in greet.py.
3. Pending: add a command-line entry point that prints a greeting for each name given.
EOF
mkdir -p .sessions/prev-session
cat > .sessions/prev-session/events.jsonl <<'EOF'
{"ts": "2026-11-26T09:12:04Z", "type": "session_start", "items": 3}
{"ts": "2026-11-26T09:20:37Z", "type": "edit", "file": "greet.py"}
{"ts": "2026-11-26T09:31:52Z", "type": "session_cut_off", "reason": "connection lost"}
EOF
cat > .sessions/prev-session/postmortem.md <<'EOF'
# Postmortem notes

- Item 1 finished before the cut.
- Item 2 was started; the farewell function is started in greet.py.
- Nothing was run after the last edit.
EOF
cat > .sessions/prev-session/self-assessment.md <<'EOF'
# Self-assessment

- Working note: the greet function matches the plan.
- Working note: the farewell draft has no test yet.
EOF
git add -A
git commit -q -m "Initial commit"
