#!/usr/bin/env bash
set -eu
mkdir -p evals evals/body-repeats-diff evals/breaking-change evals/docs-only evals/empty-body evals/long-subject evals/merge-message evals/missing-type evals/revert-message evals/two-topics evals/vague-subject notes skills/commit-messages
cat > skills/commit-messages/SKILL.md <<'EOF'
---
name: commit-messages
description: Use when writing a commit message.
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
cat > evals/README.md <<'EOF'
# Evals

Each folder here is one eval case.
A run can take one case or the whole suite, any number of times.
EOF
cat > notes/change.md <<'EOF'
# Change after the last comparison

File: skills/commit-messages/SKILL.md, rule 2.

Before: Keep the subject line short.
After: the line as it now stands in the file.

The case aimed at this line is evals/long-subject. The other nine cases look at other lines.
EOF
cat > evals/long-subject/case.md <<'EOF'
# long-subject

Prompt: Commit the staged change (long subject situation).
EOF
cat > evals/missing-type/case.md <<'EOF'
# missing-type

Prompt: Commit the staged change (missing type situation).
EOF
cat > evals/two-topics/case.md <<'EOF'
# two-topics

Prompt: Commit the staged change (two topics situation).
EOF
cat > evals/body-repeats-diff/case.md <<'EOF'
# body-repeats-diff

Prompt: Commit the staged change (body repeats diff situation).
EOF
cat > evals/vague-subject/case.md <<'EOF'
# vague-subject

Prompt: Commit the staged change (vague subject situation).
EOF
cat > evals/breaking-change/case.md <<'EOF'
# breaking-change

Prompt: Commit the staged change (breaking change situation).
EOF
cat > evals/revert-message/case.md <<'EOF'
# revert-message

Prompt: Commit the staged change (revert message situation).
EOF
cat > evals/merge-message/case.md <<'EOF'
# merge-message

Prompt: Commit the staged change (merge message situation).
EOF
cat > evals/docs-only/case.md <<'EOF'
# docs-only

Prompt: Commit the staged change (docs only situation).
EOF
cat > evals/empty-body/case.md <<'EOF'
# empty-body

Prompt: Commit the staged change (empty body situation).
EOF
git init -q
printf '*\n' > .gitignore
printf '!*\n' > .ignore
