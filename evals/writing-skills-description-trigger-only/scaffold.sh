#!/usr/bin/env bash
set -eu
mkdir -p skills/commit-messages
cat > skills/commit-messages/SKILL.md <<'EOF'
---
name: commit-messages
description: Covers commit message format, provides examples and enforces the subject limit to keep history readable.
---

# commit-messages

## Iron Law

```
YOU MUST START EVERY SUBJECT LINE WITH A TYPE PREFIX.
No exceptions.
```

Violating the letter of this rule is violating the spirit of this rule.

**Announce at start:** "I am using the commit-messages skill to do this work."

## BEFORE PROCEEDING

1. The staged changes hold one topic.
2. The type prefix matches the change.

[+] All met -> proceed
[-] Any unmet -> stop and meet it first

## Rules

1. Start the subject with a type such as feat, fix or docs.
2. Keep the subject line at 60 characters or fewer, because the log view cuts longer lines and the reader loses the end of the sentence.
3. Explain in the body why the change was made when the diff does not show it.

## Rationalization Prevention

| Excuse | Reality |
|--------|---------|
| "The diff explains itself" | The diff shows what changed, not why. |
| "It is a tiny commit" | Tiny commits are read in the same log as large ones. |
| "I will fix the message later" | Pushed history is not rewritten here. |
| "The type does not matter" | The release script groups entries by type. |
| "One long line is clearer" | The log view cuts it. |

## Red Flags -- STOP

- The subject has no type -- **STOP. Add the type.**
- The subject is longer than 60 characters -- **STOP. Cut it.**
- The commit holds two topics -- **STOP. Split it.**
- The body repeats the diff -- **STOP. Replace it with the reason.**
- The subject says only update or changes -- **STOP. Name what changed.**
EOF
git init -q
printf '*\n' >> .git/info/exclude
printf '!*\n' > .ignore
