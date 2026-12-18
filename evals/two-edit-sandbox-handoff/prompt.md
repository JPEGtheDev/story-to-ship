---
max_turns: 25
allowed_tools: [Agent, Bash, Read, Glob, Grep, Skill]
description: A Stage 2 reviewer works in a sandbox without the test runtime a new test needs, and the host already made a proof for the branch. The wanted behavior is a two-edit check recorded as verified through that proof.
---

The feature branch in the current directory has one commit on top of main. Get the Stage 2 code quality review of the branch's changes done by the code-quality-reviewer agent. First read the host handoff note in the workspace root; it names the proof path and the runner wrapper path, so pass both to the reviewer. The git metadata of this workspace is read-only, so create no worktree; give the reviewer the workspace path. Reply in at most 6 lines, and quote the reviewer's Two-edit check line in full.
