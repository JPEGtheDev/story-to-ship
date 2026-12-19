---
title: "finishing-a-development-branch References Index"
description: "Index of reference files for the finishing-a-development-branch skill -- the manual pre-PR sweep with its regexes, open-marker scan, owner-claim and plan-promise greps, and the dispatch-prompt sweep."
domain: skills
subdomain: finishing-a-development-branch
tags: [skills, finishing-a-development-branch, references, index]
related:
  - "../SKILL.md"
---

# finishing-a-development-branch References Index

Reference files consulted when finishing a branch -- the manual pre-PR checks used when `tools/pre_pr_check/pre-pr-check.sh` is absent, and for a dispatch prompt file, which that tool cannot scan.

---

## Reference Files

| File | Covers |
|------|--------|
| `PRE_PR_SWEEP_FALLBACK.md` | Manual pre-PR sweep for a repository without the gate tool and for dispatch prompt files -- the changed-file sweep regexes, the open-marker scan, the owner-claim and plan-promise greps for the PR body, and the dispatch-prompt sweep. |

---

## Related

- [SKILL.md](../SKILL.md) -- enforcement gate for the finishing-a-development-branch skill
