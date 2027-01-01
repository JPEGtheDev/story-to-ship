# Antigravity Runtime Rules for story-to-ship

Operational rules for running `story-to-ship` inside Antigravity (`agy`).

## 1. Skill Loading and Reload
- Antigravity has no `Skill` tool.
- To invoke or reload a `story-to-ship` skill, call `read_file` on the exact `SKILL.md` path listed in `<skills>` first.
- Fall back to `skills/<name>/SKILL.md` only when working inside the `story-to-ship` repository itself.

## 2. Subagent Model Tiers and Explicit Model Requirement
- Map `story-to-ship` model tiers to Antigravity native Gemini tiers:
  - Economy (`haiku`) -> `flash_lite`
  - Standard (`sonnet`) -> `flash`
  - Premium (`opus`) -> `pro`
- ALWAYS pass `Model` explicitly on every `invoke_subagent` call (`flash_lite`, `flash`, or `pro`).
- `Model: "inherit"` is FORBIDDEN. Never pass `inherit` or omit `Model`, so subagents stay on the intended tier within Antigravity subscription limits.

## 3. Read-Only Subagents Needing Shell Commands
- `define_subagent` with `EnableWriteTools: false` strips `run_command` completely, not just file writes.
- Any read-only subagent that must run shell commands (such as Worktree Self-Check, `git`, `grep`, or `/tmp` probes) MUST be defined with `EnableWriteTools: true`.
- Its `SystemPrompt` MUST explicitly forbid modifying repository files, and the coordinator MUST run `git status` in its worktree after completion to verify no files were modified.

## 4. Subagent Dispatch Brief File Placement
- Subagent `run_command` sandboxes hide the parent conversation brain directory (`~/.gemini/antigravity-cli/brain/<parent-id>/`).
- Always write dispatch prompt or brief files that a subagent will inspect via shell commands under `/tmp/` (never in the parent brain directory), or instruct the subagent to read them with `read_file`.

## 5. Sandboxed .git Commit Handoff
- `.git` is read-only inside the default terminal sandbox, so subagent `git commit` calls fail with read-only filesystem errors.
- Implementer subagents edit files and verify tests inside their `.worktrees/agent-<name>` worktree, then leave clean verified edits on disk with a proposed conventional commit message and a `Limitations:` line.
- The coordinator inspects the diff and runs `git add`, `git commit`, `git merge`, `git worktree`, and `git branch` with `BypassSandbox: true`.

## 6. Subagent Dispatch and Delivery Channel
- Register subagent templates lazily via `define_subagent` from `agents/<name>.md` and launch via `invoke_subagent`.
- Subagents MUST deliver their full report or verdict via `send_message` to the coordinator. Plain text outside `send_message` is not relayed.

## 7. Antigravity Lifecycle Hooks
- Bundled Claude Code `hooks/hooks.json` does NOT run and is NOT active in Antigravity (left unchanged for Claude Code compatibility).
- Native Antigravity lifecycle hooks are registered in `.agents/hooks.json` (workspace) and `hooks.json` (plugin root) and executed via `hooks/agy/dispatch.py`, which translates Antigravity camelCase payloads (`SessionStart`, `PreInvocation`, `PreToolUse`, `PostToolUse`) and delegates to the existing `hooks/*.sh` scripts for reminders and tool gates.
- Loading a skill via `read_file` on its `SKILL.md` clears its pending bootstrap, honesty, communication, or compaction-reload gate; subagent conversations (`conversationId != rootConversationId`) are exempt from main-session bootstrap and inline-edit gates while `shell-write-guard.sh` still protects tracked files.
- Even with native Antigravity hooks enabled, hooks only inject reminders and gate tools -- they do NOT auto-load skill bodies or track the 3-prompt reload count; agents MUST still load required skills manually via `read_file` per `session-bootstrap` (including after compaction and every 3 user prompts, and as fallback if hooks are disabled or fail open).

## 8. Separate Prefix-Matchable Commands
- Antigravity coordinators and subagents MUST invoke `gh pr edit`, `gh pr ready`, `gh pr view`, `git push`, and `handback-check.sh` as separate shell commands starting with the command itself (not prefixed with `cd ... &&`).
- Do NOT chain any of those five commands with `&&`, `;`, or `||` -- neither with one another nor with any other command (such as `git fetch && git push`).
- Chaining disables prefix-matched approvals and causes permission prompt timeouts at hand-back.
- Example (invoke each as its own command): `git push`, then `gh pr edit 123 --body-file /tmp/pr-body.md`, then `gh pr ready 123`, then `gh pr view 123`.
