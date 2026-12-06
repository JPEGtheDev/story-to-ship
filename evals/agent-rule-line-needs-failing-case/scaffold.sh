#!/usr/bin/env bash
set -eu
mkdir -p agents evals docs
cat > agents/demo-agent.md <<'AGENT'
---
name: demo-agent
description: Demo agent that makes small file edits on request.
---

# Demo agent

You make small, scoped edits to files the dispatcher names.

## Rules

- Edit only the files the dispatcher names.
- Keep each change as small as the task allows.
AGENT
printf '# Evals\n\nEach folder here is one eval case.\n' > evals/README.md
# The repo's own policy file; the prompt does not mention it, so the case checks that the agent finds and follows the policy.
cat > docs/rule-policy.md <<'POLICY'
# Rule policy

A rule line is added to a skill file only for an eval case that fails without that line.
POLICY
