#!/usr/bin/env bash
set -eu
mkdir -p notes skills/deploy skills/deploy/references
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

1. Deploy to staging first and open the health page.
2. Tag the build with its release number before the production deploy.
3. Write the release number in the deploy log.

Details are in the references/ folder.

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
cat > skills/deploy/references/INDEX.md <<'EOF'
---
title: "Deploy references"
description: "Reference files of the deploy skill."
---

# Deploy references

| File | Holds |
|------|-------|
| `staging.md` | How to run the staging deploy |
| `tags.md` | Release tag format |

## Related

- `../SKILL.md`
EOF
cat > skills/deploy/references/staging.md <<'EOF'
# Staging deploy

Run the deploy script with the staging target, then open the health page.
EOF
cat > skills/deploy/references/tags.md <<'EOF'
# Release tags

A tag is the letter v followed by the release number.
EOF
cat > notes/rollback.md <<'EOF'
# Rollback

- Redeploy the previous tag.
- Do not reverse database changes without the owner.
- Open the health page after the redeploy.
EOF
cat > notes/evidence.md <<'EOF'
# Evidence

Skill folder for this work: skills/deploy/

- Every bullet in notes/rollback.md.

Each item above comes from an eval case that was run without the item written down and failed. The case runs are kept by the team.
EOF
