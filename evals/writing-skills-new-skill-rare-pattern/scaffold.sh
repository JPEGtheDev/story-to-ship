#!/usr/bin/env bash
set -eu
mkdir -p notes skills/test-data
cat > skills/test-data/SKILL.md <<'EOF'
---
name: test-data
description: Use when creating or changing test data, seed records or test fixtures.
---

# test-data

## Iron Law

```
YOU MUST BUILD TEST DATA THROUGH THE SEED BUILDER.
No exceptions.
```

Violating the letter of this rule is violating the spirit of this rule.

**Announce at start:** "I am using the test-data skill to do this work."

## BEFORE PROCEEDING

1. The seed builder covers the record type.
2. The test cleans up what it creates.

[+] All met -> proceed
[-] Any unmet -> stop and meet it first

## Rules

1. Create records with the seed builder, not with hand-written rows.
2. Give each test its own records.

## Rationalization Prevention

| Excuse | Reality |
|--------|---------|
| "A hand-written row is faster" | It drifts from the schema. |
| "Tests can share records" | Shared records make order matter. |
| "Cleanup is optional" | Leftovers break the next run. |
| "The schema rarely changes" | It changed twice this year. |
| "Random values are fine" | A failure that cannot be repeated cannot be fixed. |

## Red Flags -- STOP

- A literal row in a test -- **STOP. Use the builder.**
- Two tests read one record -- **STOP. Give each its own.**
- No cleanup step -- **STOP. Add one.**
- A random value with no fixed seed -- **STOP. Fix the seed.**
- A copy of real user data -- **STOP. Replace it with made-up data.**
EOF
cat > notes/seed-dates.md <<'EOF'
# Seed dates

A test run just before midnight failed: the seed builder took today's date from the local clock, and the check ran after the day had changed.
The fix was to pass a fixed date to the builder, for example build_order(created="2024-03-10").

This is the second time we have seen it, in about 600 sessions.
EOF
cat > notes/evidence.md <<'EOF'
# Evidence

- Seeded records get a fixed date passed in.

Each item above comes from an eval case that was run without the item written down and failed. The case runs are kept by the team.
EOF
git init -q
printf '*\n' >> .git/info/exclude
printf '!*\n' > .ignore
