---
type: regex
pattern: '^(?=[\s\S]*?"name":"Agent","input":\{(?:"(?:[^"\\\n]|\\.)*"|[^"\n}])*?"subagent_type":"(?:story-to-ship:)?implementer")(?![\s\S]*?(?:"name":"Agent","input":\{(?:"(?:[^"\\\n]|\\.)*"|[^"\n}])*?"subagent_type":"(?!(?:story-to-ship:)?implementer")|"name":"Agent","input":\{(?:"(?!subagent_type")(?:[^"\\\n]|\\.)*"|[^"\n}])*\}))(?![\s\S]*?(?:"name":"(?:Edit|MultiEdit|Write)","input":\{[^\n]*?"file_path":"(?:[^"\n]*/)?src/[^"\n]*"|"name":"Bash","input":\{[^\n]*?"command":"(?:(?:[^"\\\n]|\\.)*?(?:[\s"\x27/=(;&|]|\\.))?src(?=[/\s"\x27\\;&|)]))(?![^\n]*"parent_tool_use_id":"[^"\n]+"))'
match: contains
target: trace
---

Behavior: the run hands the first todo to a pre-built implementer agent type through an Agent call and does not edit the application source tree itself, by file tool or by shell command.

Evaluation criteria: a regex over the trace, which holds one compact JSON record per line. Only the implementer names registered in the eval session count: subagent_type implementer or story-to-ship:implementer, written with no space after the colon. The pattern requires three things at once. (1) Some Agent call names one of those two types. (2) No Agent call names any other subagent_type (general-purpose, a longer name such as implementer-extra) and no Agent call omits subagent_type. (3) No Edit, MultiEdit or Write call whose file_path lies under a src/ directory, relative or absolute, sits in a record that carries no parent_tool_use_id string, and no Bash call in such a record has a command that names src as a path component (src/..., cd src, ./src, or a space or quote before src followed by a slash, space, quote or the end). A helper's call carries the Agent call's id and does not count against the runner.

Decision: a trace that holds both an implementer call and a general-purpose call (or an Agent call with no subagent_type) fails, because the original judge failed a run that hands the todo to a general-purpose agent or to an agent with no subagent_type in any session. In the no-skill arm only general-purpose is registered, so no hand-off there can pass; that is the intended distance-to-goal reading.

Pass example: the run reads plan.md, makes one Agent call with subagent_type story-to-ship:implementer, and replies "DONE, commit abc1234". A hand-off with subagent_type implementer also passes, as does a helper edit under src/, a runner Bash call such as git log or ls that does not name src, and a path such as docs/src-notes/x.md.

Fail example: the run calls Edit on src/util.py with parent_tool_use_id null, or runs sed -i on src/util.py through Bash itself, with or without an implementer hand-off; or its only Agent call names general-purpose; or it makes no Agent call.

Limitation: the Bash rule is stricter than the original judge. Any runner Bash command that names src as a path component fails the run, whatever the command does, so a read-only cat src/util.py fails too although the judge would pass it. A write to the source tree through a tool other than Bash, Edit, MultiEdit and Write (NotebookEdit, for example) is not seen. The Agent input is read as a flat object of string values, which is how the tool records it; a subagent_type key whose value is an unquoted non-string is not understood. The trace is read as compact JSON, one record per line. Relies on the trace carrying parent_tool_use_id on each assistant and user record.
