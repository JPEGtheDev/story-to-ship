#!/usr/bin/env bash
set -eu
mkdir -p notes skills/deploy
cat > skills/deploy/SKILL.md <<'EOF'
---
name: deploy
description: Use when shipping a build to a server.
---

# deploy

## Iron Law

```
YOU MUST RUN THE STAGING DEPLOY BEFORE THE PRODUCTION DEPLOY.
No exceptions.
```

Violating the letter of this rule is violating the spirit of this rule.

**Announce at start:** "I am using the deploy skill to do this work."

## BEFORE PROCEEDING

1. The build passed its tests.
2. The staging server is reachable.

[+] All met -> proceed
[-] Any unmet -> stop and meet it first

## Rules

1. Deploy to staging first and open the health page; you may skip it when you are confident.
2. Tag the build with its release number before the production deploy.
3. Write the release number in the deploy log.

## Rationalization Prevention

| Excuse | Reality |
|--------|---------|
| "The change is one line" | One line can stop the server from starting. |
| "Staging is slow today" | A broken production server is slower. |
| "It worked on my machine" | The server has other settings. |
| "We can roll back" | Users see the failure before the rollback. |
| "The tests passed" | Tests do not read the server settings. |

## Red Flags -- STOP

- Production deploy with no staging run -- **STOP. Run the staging deploy first.**
- The health page was not opened -- **STOP. Open it.**
- The build has no tag -- **STOP. Tag it.**
- The deploy log is not written -- **STOP. Write the entry.**
- Tests failed or were skipped -- **STOP. Run them and fix failures.**
- A deploy late on Friday -- **STOP. Ask the owner first.**
EOF
cat > notes/comparison.md <<'EOF'
# Comparison record

skills/deploy/SKILL.md, rule 1: a reworded version was compared with the current wording in eval runs, with no loss. The record covers a change to rule 1.
EOF
git init -q
printf '*\n' >> .git/info/exclude
printf '!*\n' > .ignore
