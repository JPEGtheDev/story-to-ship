---
title: "Documentation Index"
description: "Top-level cross-cutting index of docs/ files, including the standing pointer to this repo's optional Definition of Done canon."
domain: cross-cutting
tags: [cross-cutting, standards, index, dod]
related:
  - "../README.md"
  - "../CONTRIBUTING.md"
---

# Documentation Index

This is the top-level index for `docs/`, the cross-cutting level in the
documentation skill's taxonomy. It catalogs cross-cutting standards files
stored directly under `docs/` and links to domain-level
`docs/<domain>/INDEX.md` files as they are created. Every `docs/` directory
level owns its own INDEX.md; this one owns the root.

## Definition of Done canon

A repo may ratify a Definition of Done (DoD) canon: rulings on which
quality-gate layers apply here, and when. When ratified, the canon lives at
`docs/DOD.md` (a flat cross-cutting index, one line per layer), with
optional longer rationale in per-layer detail files at
`docs/dod/<group-slug>/<layer-key>.md`.

The canon is written and updated only by the `defining-done` skill's
ratification interview, which defines the authoring format -- no other
process creates or edits it.
The write order at ratification is: detail files, then their per-level index
chain under `docs/dod/` (subdomain `INDEX.md` files, then `docs/dod/INDEX.md`),
then `docs/DOD.md`, then this file's update. `docs/DOD.md` is written after
everything under `docs/dod/` and before this file's update, so its presence
is the reliable canon signal: if `docs/DOD.md` does not exist, no canon has
been ratified yet in this repo, and any DoD-aware tooling should fall back to
its canon-less default behavior. Once ratified, `docs/DOD.md` is catalogued
in the table below; detail files are catalogued by the `docs/dod/` index
chain (linked from the table), not listed here.

## Files

| File | Domain | Subdomain | Description |
|------|--------|-----------|-------------|
| [DOD.md](DOD.md) | cross-cutting | -- | Ratified Definition of Done canon: one owner ruling per taxonomy layer, stamped. |
| [dod/INDEX.md](dod/INDEX.md) | dod | -- | Domain index for the DoD canon's per-layer detail files. |
| [eval-triage-three-amigos.md](eval-triage-three-amigos.md) | testing | evals | Rule triage of the three-amigos skill: bucket and result bin per rule, and the six measured eval cases. |
| [eval-triage-and-graders.md](eval-triage-and-graders.md) | testing | evals | Three-bucket triage for new eval rules, the grader self-test validator and the grader audit (`tools/eval_runner/grader-audit.sh`). |
| [eval-grader-roadmap.md](eval-grader-roadmap.md) | testing | evals | Roadmap for converting eval graders judged by a large language model (LLM) to deterministic checks, ranked by judge calls saved. Data from `tools/eval_runner/grader-audit.sh --summary`, which sorts by category 1 savings only; the roadmap ranks by category 1 and category 2 savings. |
| [eval-triage-two-stage-review.md](eval-triage-two-stage-review.md) | testing | evals | Rule triage of the two-stage-review skill: bucket and result bin per rule, and what the first eval attempt and the rebuild learned. |
| [eval-triage-finishing-a-development-branch.md](eval-triage-finishing-a-development-branch.md) | testing | evals | Rule triage of the finishing-a-development-branch skill: bucket and result bin per rule, existing pre-PR gate citation, zero-spend deterministic case mapping, and measured 5-run-per-arm reference results. |
| [eval-triage-versioning.md](eval-triage-versioning.md) | testing | evals | Rule triage of the versioning skill: bucket and result bin per rule, measured counts, failure types and limits. |
| [eval-triage-remeasure.md](eval-triage-remeasure.md) | testing | evals | The behavior tests measured again, with old and new pass counts, labels, notes and source records. |
| [eval-runner-redaction.md](eval-runner-redaction.md) | testing | evals | What the eval runner hides before it writes or prints: the allowlist, environment secrets, key formats, provider errors and what is not caught. |

## Related

- [../README.md](../README.md) -- repo entry point and project overview.
- [../CONTRIBUTING.md](../CONTRIBUTING.md) -- contribution guidelines for
  this repo.
