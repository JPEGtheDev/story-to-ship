---
name: session-bootstrap
license: MIT
description: Use when opening a new conversation or resuming one after context compaction or a harness session resume.
---

Startup & reload rules:
1. Invoke `session-bootstrap` alone first, then invoke `honesty` and `communication` before any task skill or tool call. Hook reminders do not load skills.
2. Reload active skills on: new todo, every 3 user prompts, user correction, or compaction/resume (`session-bootstrap` alone, then `honesty`, `communication`, active roles, and action skills).
3. Load before acting:
   - Before planning: any task referencing a GitHub issue number, "acceptance criteria", "AC:", or Given/When/Then blocks MUST load `three-amigos` (Discovery Ceremony 1) BEFORE `writing-plans` or planning begins.
   - New project or design: `greenfield-discovery` (starting a new project from scratch); `greenfield-architecture` (choosing language/framework); `greenfield-bootstrap` (starter files); `brainstorming` (unclear approach or design choices).
   - New plans: ANY new plan with 2+ todos or an architectural decision MUST load `writing-plans` and dispatch Skeptic + plan-reviewer (or `three-amigos` Refinement if `## Feature Specification` is present in `plan.md`) BEFORE the first implementation step.
   - Execution & review: `execution`+`code-quality` (code); `testing` (tests); `subagent-driven-development`+`using-git-worktrees` (dispatch); `two-stage-review` (implementer result); `systematic-debugging` (bug/failure); `versioning`+`verification-before-completion` (commit/PR); `writing-skills` (`skills/` or `agents/`).
4. Before work: check `git status` in main tree (skip if not a git repo), read `docs/INDEX.md` if present, and dispatch an explorer for 3+ file research/review. In a git repo before any checkout or edit, run `git -C <repo-root> fetch origin main` then `git -C <repo-root> worktree add .worktrees/<name> -b <new-branch> origin/main` (or replace `-b <new-branch> origin/main` with `<named-branch>` only if the user explicitly names it). Do not reuse, base on, merge, rebase, delete, reset, or force-update an existing local branch matching the task.
5. Hook fixes: never claim a hook script or registration fix is active from an edit or exit 0 alone; require an observed firing this session (injected context or a fresh log line after the fix), or report it unconfirmed.
6. Resuming prior work: read pending todos from `plan.md` before any edit or implementer dispatch; if interrupted mid-task, check the prior session's self-assessment file in the prior session directory (beside `events.jsonl`; see `self-evaluation`) for `### Session Self-Evaluation` (or load `self-evaluation`) first; dispatch Skeptic + plan-reviewer (or Three Amigos Refinement if `## Feature Specification` exists in `plan.md`) before the first edit.
7. Revised plans: if a plan was revised after review, re-present the post-review plan and wait for explicit approval before creating a branch or editing.
8. Load `self-evaluation` before your final session-end reply.

References: `references/RATIONALE.md`, `references/SKILL_DISPATCH_TABLE.md`, `references/RELATED_SKILLS.md`, `references/INDEX.md`.
