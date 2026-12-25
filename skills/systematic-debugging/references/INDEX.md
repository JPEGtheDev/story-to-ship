---
title: "systematic-debugging References Index"
description: "Index of reference files for the systematic-debugging skill -- moved rationale and gates, C++ HeisenBug patterns, debugging tactics, and multi-component boundary isolation."
domain: skills
subdomain: systematic-debugging
tags: [skills, systematic-debugging, references, index]
related:
  - "../SKILL.md"
---

# systematic-debugging References Index

Reference files backing the `systematic-debugging` workflow -- preserved rationale and gates, tactical debugging techniques, multi-component layer isolation, and C++ HeisenBug diagnostics.

| File | Covers |
|------|--------|
| `RATIONALE.md` | Verbatim Iron Law, BEFORE PROCEEDING gate, When to Use list, detailed Four Phases prose, 3-Strikes rule, Red Flags, Rationalization Prevention table, and integration pointers moved from SKILL.md. |
| `CPP_HEISENBUG_PATTERNS.md` | C++ HeisenBug cause/symptom/investigation table (uninitialized variables, assert side effects, stack padding, debugger timing, optimization, logging barriers, catch masking) and checklist. |
| `DEBUGGING_TACTICS.md` | Design for testability (`TEST_MODE`), software seams, characterization tests, spikes, white-box failure testing, Feynman Algorithm, BandAid Detection, RubberDucking, and fail-fast tactics. |
| `MULTI_COMPONENT_DEBUGGING.md` | Layer Boundary Isolation Protocol and minimal boundary instrumentation template for multi-component failures. |

## Related

- [SKILL.md](../SKILL.md) -- streamlined pure-imperative debugging workflow driving this skill
- [RATIONALE.md](RATIONALE.md) -- moved enforcement gates, rationale, red flags, and rationalization table from SKILL.md
- [CPP_HEISENBUG_PATTERNS.md](CPP_HEISENBUG_PATTERNS.md) -- table and checklist for bugs that vanish or change under observation
- [DEBUGGING_TACTICS.md](DEBUGGING_TACTICS.md) -- Feynman Algorithm, RubberDucking, BandAid Detection, seams, and testability tactics
- [MULTI_COMPONENT_DEBUGGING.md](MULTI_COMPONENT_DEBUGGING.md) -- layer boundary isolation protocol for multi-layer failures
