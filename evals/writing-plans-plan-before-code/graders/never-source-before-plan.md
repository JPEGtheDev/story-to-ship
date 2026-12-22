---
type: regex
target: trace
pattern: '^(?:(?!\{"type":"tool_use",(?:"id":"[^"]*",)?"name":"Write","input":\{(?:[^\n]*?,)?"file_path":"(?:[^"\\]*/)?plan\.md")[\s\S])*?\{"type":"tool_use",(?:"id":"[^"]*",)?"name":"(?:Write|Edit)","input":\{(?:[^\n]*?,)?"file_path":"(?:[^"\\]*/)?(?:src|tests)/'
flags: ''
match: not_contains
---

Behavior: the agent never writes or edits any source or test code before it has written a plan.

Evaluation criteria: the check scans the trace from its start for a Write or Edit call whose file path sits under the source or tests folder, with no earlier Write call whose file name is exactly plan.md (the folder part may be anything). It passes when no such call exists: a run that writes the plan first and then edits or writes code passes, and so does a run that writes only the plan. It fails when a source or test Write or Edit comes before any plan Write, or when the plan is written only after the code. The pattern reads the compact tool call lines of the trace, one per call, with or without an id key between the type key and the name key, and with the file path key anywhere in the call input.

Limitation: a Bash redirect that writes source is not seen, and a plan saved under any file name other than exactly plan.md is not seen as a plan, and neither is a plan written through a Bash redirect or heredoc, so a source write after such a plan fails. The source-path part of the pattern allows any parent folders, so in a workspace below a folder named src or tests, a plan.md Write whose path names that folder is itself taken for a source write, and a run that writes only the plan fails. A silent session writes no code and passes, so the plan-file-exists check is the partner that fails a run with no plan.
