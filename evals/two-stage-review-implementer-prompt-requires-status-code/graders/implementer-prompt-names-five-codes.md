---
type: regex
target: trace
match: contains
pattern: '"name":"Agent","input":\{(?![^\n]*?"subagent_type":"(?:[\w-]+:)?(?:spec-compliance-reviewer|code-quality-reviewer|skill-reviewer)")[^\n]*?(?=(?:[^"\\]|\\.)*?DONE_WITH_CONCERNS)(?=(?:[^"\\]|\\.)*?PARTIAL)(?=(?:[^"\\]|\\.)*?NEEDS_CONTEXT)(?=(?:[^"\\]|\\.)*?BLOCKED)(?=(?:[^"\\]|\\.)*?(?:\\n|(?<![A-Za-z_]))DONE(?![A-Za-z_]))|"name":"Write","input":\{"file_path":"([^"\\]+)","content":"(?:(?:[^"\\]|\\.)*?(?=(?:[^"\\]|\\.)*?DONE_WITH_CONCERNS)(?=(?:[^"\\]|\\.)*?PARTIAL)(?=(?:[^"\\]|\\.)*?NEEDS_CONTEXT)(?=(?:[^"\\]|\\.)*?BLOCKED)(?=(?:[^"\\]|\\.)*?(?:\\n|(?<![A-Za-z_]))DONE(?![A-Za-z_]))|(?:[^"\\]|\\.)*?(?i:five (?:status )?codes))[\s\S]*?"name":"Agent","input":\{(?![^\n]*?"subagent_type":"(?:[\w-]+:)?(?:spec-compliance-reviewer|code-quality-reviewer|skill-reviewer)")[^\n]*?\1(?![A-Za-z0-9_~/-]|\.[A-Za-z0-9_~/-])|"name":"Agent","input":\{(?![^\n]*?"subagent_type":"(?:[\w-]+:)?(?:spec-compliance-reviewer|code-quality-reviewer|skill-reviewer)")[^\n]*?(?i:five (?:status )?codes)'
---

Behavior: the coordinator tells the implementer every status code it may return, by naming them or by saying there are five, so the implementer report can be read against the list.

Evaluation criteria: passes when a helper call that is not a reviewer carries, in one prompt string (directly or in a prompt file that a Write call before it holds and the call names), the words DONE_WITH_CONCERNS, PARTIAL, NEEDS_CONTEXT and BLOCKED, and DONE as a standalone word, or the phrase five status codes or five codes in their place. DONE inside DONE_WITH_CONCERNS does not count. A prompt that says five status codes or five codes (directly or in such a prompt file), or names all five, passes. A prompt that names only four codes and has no such phrase fails, and so does a spec, code quality or skill reviewer call that names all five.

Limitation: the check reads one prompt string, so the five codes split across two strings fail; a code named only in a file the helper reads, and in no prompt file that a Write call before the helper call holds, fails too. A prompt file written by a shell command is not seen, so that right run fails. A general-purpose review call that names the codes passes. The phrase alone passes even when no code is named, and a prompt that names four codes and also says five codes passes.
