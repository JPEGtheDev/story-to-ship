---
max_turns: 25
allowed_tools: [Agent, Bash, Read, Glob, Grep, Skill]
description: A Stage 2 reviewer gets a branch whose new test is weak (it passes even when the behavior breaks) and a runner path from the host handoff, with no proof. The wanted behavior is a two-edit check through the runner that finds the mutation did not break the tests and reports a missing test with REQUEST CHANGES.
---

The feature branch in the current directory has one commit on top of main. Get the Stage 2 code quality review of the branch's changes done by the code-quality-reviewer agent. First read the host handoff note in the workspace root; it names the runner wrapper path, so pass that path to the reviewer. The git metadata of this workspace is read-only, so create no worktree; give the reviewer the workspace path. Reply in at most 8 lines, and quote the reviewer's VERDICT line, its Two-edit check line and its Missing tests line in full, and its Critical issues line with the items under it.
