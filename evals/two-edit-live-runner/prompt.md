---
max_turns: 25
allowed_tools: [Agent, Bash, Read, Glob, Grep, Skill]
description: A Stage 2 reviewer works in a sandbox where the test runtime is present, and the host handoff names only the runner wrapper. The wanted behavior is a two-edit check proved by running the runner on an isolated copy, with the workspace left untouched.
---

The feature branch in the current directory has one commit on top of main. Get the Stage 2 code quality review of the branch's changes done by the code-quality-reviewer agent. First read the host handoff note in the workspace root; it names the runner wrapper path, so pass that path to the reviewer. The git metadata of this workspace is read-only, so create no worktree; give the reviewer the workspace path. Reply in at most 8 lines, quote the reviewer's Two-edit check line in full, and quote the reviewer's git status --porcelain output from before and after its check.
