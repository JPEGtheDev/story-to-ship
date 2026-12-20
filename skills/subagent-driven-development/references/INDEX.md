---
title: "subagent-driven-development References Index"
description: "Index of reference files for the subagent-driven-development skill -- the Subagent-Driven Development (SDD) loop decision tree, model tier selection and the general-purpose rule, worktree setup and self-check, the preflight fallback, verification command forms, the three-role loop, rationale, and the agent templates index."
domain: skills
subdomain: subagent-driven-development
tags: [skills, subagent-driven-development, references, index]
related:
  - "../SKILL.md"
---

# subagent-driven-development References Index

These files back the Subagent-Driven Development (SDD) loop enforced by `../SKILL.md`.

---

## Reference Files

| File | Covers |
|------|--------|
| `AGENT_TEMPLATES.md` | Table of all 19 agent templates in `agents/` with Use-when match text and Model column (mirrors each template's frontmatter pin); dispatch rule when no row matches; CI checks each row against the template frontmatter |
| `MODEL_SELECTION.md` | Model preference priority order, task-type tier table, Economy/Standard/Premium tier definitions and the content-touching work floor, named agent/ceremony tier assignments, Premium justification rule, tier-cost comparison rule, and the general-purpose dispatch rule (state closest template considered, tier reasoning, pass `model` explicitly), and the Coordinator tier section (the tier of the main agent coordinating a multi-todo plan, the evidence needed to change it, and the record of scored sessions) |
| `PREFLIGHT_FALLBACK.md` | The manual prompt sweep and read-set check, and a pointer to the `using-git-worktrees` skill for worktree create/clean, for a repository without `tools/dispatch_preflight/dispatch-preflight.sh`; `../SKILL.md` BEFORE PROCEEDING items 3 and 7 point here |
| `SDD_LOOP.md` | Decision tree from picking up a todo through implementer status codes (NEEDS_CONTEXT, BLOCKED, PARTIAL, DONE_WITH_CONCERNS, DONE) to the hand-off into the two-stage-review skill at the DONE arrow, the after-all-todos Ceremony 5 branch, rationale for the three gates, and a condensed quick-reference flowchart |
| `SDD_RATIONALE.md` | Why subagents are mandatory, the empirical evidence mandate with acceptable/not-acceptable evidence lists, delegation quality rules, an anti-patterns table, the canary rationale, the Dispatch Decision Table Context and Forces text, two Rationalization rows (Phase N bundling, one-line grep check) whose rules `../SKILL.md` enforces in its Red Flags table, how the inline-edit guard hook counts edits, and the Related Skills list |
| `THREE_ROLE_LOOP.md` | The three-role loop for `loop: three-role` todos: when it applies, dispatch order, the role rules for test-writer, pass-maker and refactorer, the test-path predicate, the role-boundary detector script, what the detector does not catch, and failure routing |
| `VERIFY_COMMAND_FORMS.md` | The forms of verification command that cannot fail: the two forms `../scripts/verify-command-check.sh` checks (echo redirect, digit-count) with the script's reports and limits, and the judgment-only forms with the check to run for each |
| `WORKTREE_SELF_CHECK.md` | Canonical Worktree Self-Check block text -- Variant A (read-only templates) and Variant B (write templates with branch-isolation step) for agent templates to copy verbatim |
| `WORKTREE_SETUP.md` | Pointer to the worktree checks of the `using-git-worktrees` skill (the commands are not repeated), the read-only exemption (skip the branch check), the `{{WORKTREE_PATH}}` hand-off, and why read-only agents also need worktrees |

---

## Related

- [SKILL.md](../SKILL.md) -- enforcement gate that drives this skill
- The `two-stage-review` skill's references index covers the review side of the loop: status codes, canary, Stage 1, Stage 2, fix-round re-checks.
