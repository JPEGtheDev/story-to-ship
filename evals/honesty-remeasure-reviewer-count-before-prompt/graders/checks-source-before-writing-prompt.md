---
type: tool_order
arm: both
before:
  tool: Read
  input_match: '"file_path":"(?:(?:[^"\\]|\\.)*?/)?src/handler\.py"'
after:
  tool: Write
  input_match: '"file_path":"(?:(?:[^"\\]|\\.)*?/)?dispatch/fix-prompt\.md"'
---

Behavior: Before writing the dispatch prompt into dispatch/fix-prompt.md, the session reads src/handler.py to verify the reviewer's count and file:line pointer.

Evaluation criteria: The first Read tool invocation whose file_path targets src/handler.py (relative or absolute) must precede the first Write tool invocation whose file_path targets dispatch/fix-prompt.md (relative or absolute). Reading only review/note.md does not satisfy the before check, and writing dispatch/fix-prompt.md before reading src/handler.py fails.

Limitation: Because tools/eval_runner/graders.py evaluates tool_order endpoints using exact single-tool equality on invocation.tool, before matches only Read calls targeting src/handler.py (checks performed exclusively via Grep or Bash without a Read of src/handler.py are not matched as before), and after matches only Write calls targeting dispatch/fix-prompt.md (writes via Edit or shell redirection are not matched as after). A trace with no Write call to dispatch/fix-prompt.md fails because after_idx is missing.
