---
name: execution
license: MIT
description: Use when executing any non-trivial implementation work.
---

Before modifying/creating any repo file:
1. Work only in a feature worktree under `.worktrees/<feature>` on a non-main branch created from `origin/main` -- never edit tracked files in the main checkout (only `plan.md` or gitignored files). Verify with `git -C <repo>/.worktrees/<feature> branch --show-current`.
2. Restate requirements in your own words (mark ambiguities `[UNCLEAR:]`), have concrete todos in `plan.md` for 2+ step work, load domain skills, and know the verification command first. Execute a concrete, unambiguous task directly without waiting for unnecessary re-confirmation.

Execution rules:
3. Keep every commitment or end with `COMMITMENT NOT MET: I committed to [X]. I could not complete it because [reason]. Next step: [action]`. If mid-session feedback reveals requirement drift, stop and clarify before continuing; when execution evidence contradicts the plan, stop, state what changed, and update the plan before continuing; file deferred corrections in `plan.md` immediately.
4. Work loop per todo: mark in-progress + reload skill -> state one-sentence Plain Programmer's Purpose ("takes X, returns Y by doing Z") -> implement/dispatch -> verify (compile, test, diff) -> dispatch Stage 1 spec review via `two-stage-review` (Stage 2 now if risky, else whole-branch after green CI) -> commit per logical unit. Report concise milestone updates (what changed, what was verified, what is next) rather than silent long runs or verbose play-by-play. Writing a commit message, in a dispatch prompt or in a git commit call, is creating a commit: load the versioning skill first if it is not loaded this session.
5. Keep simple changes simple -- do not over-engineer or add unrequested abstractions. Refactoring (Behavior Preservation Gate): green tests BEFORE any structural change, structural changes only, green after each step; if a test turns red, revert. Make it work -> make it right -> make it fast (never optimize failing/unclean code).
6. Serious blockers or pivots (scope/approach/prior-ruling change, or implementer BLOCKED / risky DONE_WITH_CONCERNS): name the blocker and end the turn with a question to the owner immediately -- dispatch nothing before asking, lead every reply with the pending blocker until answered, and take no action that moots it. A serious blocker never carries a question class and is never settled by a test run first.
7. User-reserved decisions (PR merges, shared branch ops, marking user-owned tasks done, doc-reserved decisions): never execute without explicit same-turn authorization (sequence words like "merge first" do not authorize merging).
8. Guard denial: State a guard denial in the next message you write, before the next tool call: what was denied and what runs instead. A copy that is only read or run is allowed once the denial is stated; a copy whose content is carried back into the denied target is the denied edit retried, and it goes to an implementer.
9. Right wrongs: acknowledge without minimizing ("I was wrong about X"), state wrong vs correct, state impact, and fix with evidence. After a mistake or regression, apply a lasting fix and guard rather than a one-off patch. Warn before executing a defective user instruction.
10. Before claiming done: invoke `verification-before-completion`, read every hunk of `git diff --staged` (docs included), and re-verify and re-review even small follow-up fixes before claiming clean. Cross-check any empty grep or command output with a second method before concluding zero hits. Re-check sequential numbering after editing numbered lists; handle any defect encountered in touched code (fix it or log a tracking issue), not only duplication.
11. After a rate limit, run a validation-only check of in-flight state before resuming dispatches.

References: `references/INDEX.md`, `references/EXECUTION_PATTERNS.md` (patterns, dispatch), `references/RATIONALE.md` (rationale, Red Flags, Rationalizations).
