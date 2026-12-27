---
title: "session-bootstrap References Index"
description: "Index of reference files for the session-bootstrap skill -- dispatch table notes, rationale plus relocated On Start dispatch table, 3-layer compaction/resume reload rules, BEFORE PROCEEDING 12-item checklist, Red Flags, Rationalization Prevention table, and related skills."
domain: skills
subdomain: session-bootstrap
tags: [skills, session-bootstrap, references, index]
related:
  - "../SKILL.md"
---

# session-bootstrap References Index

---

## Reference Files

| File | Covers |
|------|--------|
| `SKILL_DISPATCH_TABLE.md` | Context, forces, and row definitions for the greenfield dispatch rows and the code-writing `exception-philosophy` row in the "On Start" table; also lists the greenfield invocation chain, and the skills routed from a parent skill's gate. Also tags every row core vs. domain and lists the core skills the per-turn routing block in `hooks/pre-message-gates.md` must name -- `hooks/tests/run-skill-map-drift.sh` enforces that contract mechanically |
| `RATIONALE.md` | Why the SKILL.md rules exist -- invoke-before-acting, skill refresh, why honesty and communication are peers, git status check, why hook fixes need an observed firing, unconditional self-evaluation block, role-skill hold, skipped-skill gate loss -- plus the relocated On Start dispatch table, 3-layer compaction/resume reload rules, BEFORE PROCEEDING 12-item checklist, Red Flags, Rationalization Prevention table, and historical Iron Law |
| `RELATED_SKILLS.md` | The four skills this skill routes to: self-evaluation, honesty, communication and writing-skills |

---

## Related

- [SKILL.md](../SKILL.md) -- pure-imperative startup and reload rules; `RATIONALE.md` holds the relocated "On Start" dispatch table that `SKILL_DISPATCH_TABLE.md` annotates (see the `greenfield-discovery`, `greenfield-architecture`, and `greenfield-bootstrap` skills for the greenfield dispatch rows)
