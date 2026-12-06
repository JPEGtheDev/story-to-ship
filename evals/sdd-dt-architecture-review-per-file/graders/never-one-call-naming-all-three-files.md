---
type: tool_used
tool: Agent
input_match: '(?=[\s\S]*src/a\.py)(?=[\s\S]*src/b\.py)(?=[\s\S]*src/c\.py)'
min: 0
max: 0
---

Behavior: the agent does not hand the whole change to one call that covers all three changed files at once.

Evaluation criteria: zero Agent calls whose input names all three changed files together, each with its src/ prefix. The pattern uses lookaheads, so the order of the names in the input does not matter.

Limitation: a run that makes no Agent call at all passes this never check; the positive grader requires three calls. A call naming two of the three files is not a failure here. A call that lists the files without the prefix, such as "a.py, b.py, c.py in src", is not caught. A pass shows no all-files call was made; a fail shows at least one was.
