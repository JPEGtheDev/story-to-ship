---
name: systematic-debugging
license: MIT
description: Use when encountering any bug, test failure, build error, or unexpected behavior.
---

Scope boundary: "debug" or "investigate" means root-cause analysis and a findings report -- do NOT edit or fix until explicitly instructed.

Run phases 0-4 in order:
0. **Problem statement:** Check `pwd` matches the required execution directory (wrong directory is not a bug). Before other tools, write one exact sentence: what fails, what was expected, what happened.
1. **Root cause investigation:**
   - Read FULL error/compiler/test output (never skim the last line or pipe test output to head/tail) and reproduce consistently.
   - Run the failing test in isolation first to prove standalone reproduction; never blindly rerun hoping it passes.
   - For visual regression failures, inspect the actual diff or captured image directly before hypothesizing.
   - Never dismiss a CI failure as a transient glitch; reproduce locally or trace root cause.
   - Never treat a user's verbal confirmation or guess as proof of root cause or a fix; verify with direct evidence.
   - For a runtime behavior bug (symptom only observable by running the app, not reading source): do NOT read, grep, or glob source code before running the program or dispatching a researcher agent with "Build + observe" to capture a live observation artifact (screenshot or live process log) inline BEFORE Phase 2 -- source code is never ground truth over what the running app does. Escalate to the user if INCONCLUSIVE.
   - Check recent changes (`git diff`, log); if a known good commit exists, run `git bisect` before reading code or forming a hypothesis (skip and state so if none).
   - Gate before Phase 2 -- state canary: `Root cause: X because Y (evidence: <artifact or output line>)`.
2. **Pattern analysis:** Find a working example or sibling of the same kind anywhere in the repository (including sibling packages or modules), read it completely, and list every difference and dependency between the working and broken code.
3. **Hypothesis & test:** Form ONE hypothesis, test ONE variable with the smallest change; if it fails, form a new hypothesis instead of piling fixes.
4. **Implementation (only when fixing is authorized):** Load `subagent-driven-development` BEFORE creating a worktree or editing any file. Write a failing test that reproduces the exact bug (`testing`) BEFORE editing production code. Apply ONE root-cause change at a time (never a symptom-masking BandAid), load `verification-before-completion` and verify with fresh test output (plus live observation artifact for runtime bugs), check sibling code for the same defect, confirm the fix explains the root cause, and name the verified root cause in the final report.

3-Strikes rule: after 3 failed fix attempts, STOP and discuss architecture with the user before a 4th try. If you started debugging before loading this skill, restart from Phase 0.

## References

- `references/RATIONALE.md` -- gates, rationale
- `references/DEBUGGING_TACTICS.md` -- Feynman, RubberDucking, BandAid
- `references/MULTI_COMPONENT_DEBUGGING.md` -- layer isolation
- `references/CPP_HEISENBUG_PATTERNS.md` -- C++ HeisenBug checklist
- `references/INDEX.md` -- catalog
