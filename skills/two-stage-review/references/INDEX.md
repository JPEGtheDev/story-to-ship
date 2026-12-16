---
title: "two-stage-review References Index"
description: "Index of reference files for the two-stage-review skill -- the review-loop decision tree (full and compact forms), the 2-stage review protocol, Stage 1 spec-compliance steps and false-positive check, Stage 2 code-quality/skill-reviewer routing for risky todos and the whole-branch pass with one dispatch per group of at most two files and per-file verdict blocks, the IMPLEMENTER_EVIDENCE spot-check, the adversarial-scenario gate, who re-checks a fix round, and the behavior index step that lists every new or changed behavior in a range for the coordinator to compare with the intended behavior."
domain: skills
subdomain: two-stage-review
tags: [skills, two-stage-review, references, index]
related:
  - "../SKILL.md"
---

# two-stage-review References Index

These files back the 2-stage review protocol enforced by `../SKILL.md`.

---

## Reference Files

| File | Covers |
|------|--------|
| `REVIEW_LOOP.md` | Two ASCII decision trees for the review span -- canary confirmation, Stage 1 GAPS/PASS branches, Stage 2 per-file verdict branches for risky todos, mark-done and skill reload, and the whole-branch pass with its three-cycle cap -- full and compact forms |
| `REVIEW_PROTOCOL.md` | Stage 1 spec-compliance review steps and the false-positive check for "no other lines should change" findings; Stage 2 code-quality/skill-reviewer routing for risky todos and the whole-branch pass, one dispatch per group of at most two files with per-file verdict blocks, the required IMPLEMENTER_EVIDENCE spot-check, and why the dispatch is grouped and pinned to the Premium tier; the whole-branch pass mechanics (CI wait, branch-diff input, fix-round charging, re-check); the adversarial-scenario gate for EXCEPTION/carve-out triggers; who re-checks a fix round; the canary rationale |
| `BEHAVIOR_INDEX.md` | When the behavior index runs (once after the last todo merges, then after each later change set that lands code, except one that only carries out keep or remove decisions), the two modes (since the last list, and the base case for backfill), the `docs/DOD.md` `bdd-tests: N/A` exemption (`kind exempt` skipping since-mode indexing and raising), the chunk folder the behavior-indexer agent reads, the match of each listed line with the repo's scenarios (found by a walk of the repo when no setting file names a layout; a match from the walk is raised in its own group, labeled as guessed and as probably tested, not run), intent attribution from one coverage run per feature, the untaken-arms list, the owner's keep or remove choice, and the BLOCKED case |

---

## Related

- [SKILL.md](../SKILL.md) -- enforcement gate that drives this skill
- The `subagent-driven-development` skill's references index covers the dispatch side of the loop: worktree, template, prompt, implementer dispatch.
