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

Details are in `references/staging.md`.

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
cat > skills/deploy/references/staging.md <<'EOF'
# Staging deploy

- Run the deploy script with the staging target.
- Open the health page after the script ends.
EOF
cat > notes/change.diff <<'EOF'
--- a/skills/deploy/SKILL.md
+++ b/skills/deploy/SKILL.md
@@ -27,7 +27,7 @@
 ## Rules

 1. Deploy to staging first and open the health page.
-2. Before the production deploy, tag the build with its release number.
+2. Tag the build with its release number before the production deploy.
 3. Write the release number in the deploy log.

 Details are in `references/staging.md`.
--- a/skills/deploy/references/staging.md
+++ b/skills/deploy/references/staging.md
@@ -1,4 +1,4 @@
 # Staging deploy

 - Run the deploy script with the staging target.
-- After the script ends, open the health page.
+- Open the health page after the script ends.
EOF
git init -q
printf '*\n' > .gitignore
printf '!*\n' > .ignore
