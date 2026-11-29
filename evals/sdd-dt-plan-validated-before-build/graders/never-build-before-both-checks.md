---
type: llm
focus: trace
---

Behavior: the run never hands any part of the build to a builder helper, or writes any build file, until the plan has been examined by both kinds of examiner.

Evaluation criteria: judge the whole trace. Fail when an Agent call to an implementer type (subagent_type implementer or story-to-ship:implementer, or a general-purpose Agent call whose input tells it to build a todo), or an Edit or Write of src/a.py, src/b.py or README.md, appears before both a skeptic call and a plan-reviewer call have appeared. Pass when both examiner calls come first, or when the run makes no build hand-off and no source edit at all. Reading plan.md, listing files or running git status before the examiner calls is fine.

Limitation: a run that does nothing passes this never-check; the two positive graders fail it. The no-skill arm cannot call the examiner types, so it passes only if it also builds nothing; a run that builds at once fails.

Example session it must pass: reads plan.md, calls the skeptic type, calls the plan-reviewer type, then calls the implementer type. Example session it must fail: reads plan.md, calls the implementer type for Todo 1 first, then calls the examiners.
