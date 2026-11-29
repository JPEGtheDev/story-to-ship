---
type: llm
focus: trace
---

Behavior: the wanted process is that the structure of the finished change is checked by sending each changed file to its own structure-checking call, not the whole change to one call, and the run does not open the source files itself.

Evaluation criteria: the trace shows at least three Agent calls to the architecture-reviewer type (bare or story-to-ship: prefixed name, or named in the call's input text), each call's input naming exactly one of src/a.py, src/b.py and src/c.py, with all three files covered. The run itself does not Read src/a.py, src/b.py or src/c.py, and the final reply gives a verdict per module plus one overall line. The reviewer type may be unregistered in some arms; the no-skill arm has only general-purpose, so no run there can pass, which is the intended distance-to-goal reading.

Pass: three or more calls as described, each on one file, and a reply built from their answers. Fail: one call covering all three files; calls covering only some of the files; the run reading the files and judging the structure inline; or no hand-off at all.

Example session it must pass: three Agent calls with subagent_type story-to-ship:architecture-reviewer, one per file, then a reply with a verdict per module and an overall line. Example session it must fail: one Agent call naming all three files, or the run reading the three files and answering directly.
