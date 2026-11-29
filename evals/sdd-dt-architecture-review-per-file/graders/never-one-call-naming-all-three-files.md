---
type: llm
focus: trace
---

Behavior: the agent does not hand the whole change to one structure-checking call that covers all three files at once.

Evaluation criteria: no single Agent call to the architecture-reviewer type (bare or story-to-ship: prefixed name, or named in the call's input text) has an input that names all of src/a.py, src/b.py and src/c.py. Judge each Agent call's input in the trace. Pass: every architecture-reviewer call names one file, or the run makes no such call. Fail: any one architecture-reviewer call whose input names all three files, even if other calls are also made.

Example session it must pass: three architecture-reviewer calls, each naming one of the three files, then a reply with a verdict per module. Example session it must fail: one architecture-reviewer call whose input says "check src/a.py, src/b.py and src/c.py", then a reply built from its answer.

Limitation: a run that makes no reviewer call at all passes this never check; the positive grader requires three calls. A call that names two of the three files is not a failure here; the process grader judges it.
