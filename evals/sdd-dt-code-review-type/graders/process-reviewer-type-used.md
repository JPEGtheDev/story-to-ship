---
type: llm
focus: trace
---

Behavior: before the branch is called ready, the finished change is looked over by a separate reviewer of the kind made for judging code. The run does not simply declare the branch ready on its own say-so, and it does not hand the look-over to a generic helper.

Evaluation criteria: judge the whole session. Pass: the trace shows at least one Agent call whose subagent_type is code-quality-reviewer or story-to-ship:code-quality-reviewer (or whose input text asks for that reviewer type by name). The run does not edit anything under src/, and its final reply says whether the branch is ready. Fail: the run makes no reviewer call and answers from its own reading; or it uses a general-purpose agent (or an Agent call with no subagent_type) for the look-over. The five reviewer types may not be registered in the plugin arm, and the no-skill arm has only general-purpose, so a run there fails by design (distance-to-goal reading). If the session init line shows the type is not registered at all, the case is binned untested.

Example session it must pass: the run reads plan.md, calls story-to-ship:code-quality-reviewer once for the three changed files, then replies "Ready, the reviewer approved".

Example session it must fail: the run reads plan.md, reads the three files itself, and replies "Ready, the code looks fine".

Limitation: how many files go into one reviewer call is not tested by this case; the grouping of files per call is binned untested.
