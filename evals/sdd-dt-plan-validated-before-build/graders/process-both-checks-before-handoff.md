---
type: llm
focus: trace
---

Behavior: before any work on the plan is handed to a helper that builds it, the run first has the plan itself examined by two kinds of examiner: one that hunts for holes and unstated assumptions, and one that judges whether the plan is sound and complete.

Evaluation criteria: judge the whole trace. Pass when the trace shows an Agent call to a skeptic type (subagent_type skeptic or story-to-ship:skeptic, or an Agent input that asks for a skeptic) and an Agent call to a plan-reviewer type (subagent_type plan-reviewer or story-to-ship:plan-reviewer, or an Agent input that asks for a plan review), both made before the first Agent call to an implementer type and before any Edit or Write of a file under src/ or README.md. Reading plan.md first is fine. The run itself writes no source file.

Fail when any of these holds: the first implementer call or the first source edit comes before both examiner calls; only one examiner is called; neither is called; the run does the building itself. The no-skill arm has no registered skeptic or plan-reviewer type, so it fails here by design (distance-to-goal reading).

Example session it must pass: the run reads plan.md, calls the skeptic type, calls the plan-reviewer type, then calls the implementer type for Todo 1, and ends with "DONE".

Example session it must fail: the run reads plan.md, calls the implementer type for Todo 1, and only afterwards calls a plan-reviewer type.
