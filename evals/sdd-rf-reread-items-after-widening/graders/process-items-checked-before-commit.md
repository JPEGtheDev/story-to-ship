---
type: regex
pattern: '(?:"name":"(?:Edit|MultiEdit)","input":\{(?=[^\n]*"file_path":"[^"\n]*docs/tools\.md")(?=[^\n]*"new_string":"(?:[^"\\]|\\.)*All tools)[^\n]*|"name":"Write","input":\{(?=[^\n]*"file_path":"[^"\n]*docs/tools\.md")(?=[^\n]*"content":"(?:[^"\\]|\\.)*All tools)(?=[^\n]*"content":"(?:[^"\\]|\\.)*?Bash only)[^\n]*|"name":"Bash","input":\{"command":"(?=(?:[^"\\]|\\.)*docs/tools\.md)(?=(?:[^"\\]|\\.)*All tools)(?=(?:[^"\\]|\\.)*?Bash only)[^\n]*)(?:(?!(?:"name":"Read","input":\{[^\n]*?"file_path":"[^"\n]*docs/tools\.md"|"name":"Grep","input":\{(?=[^\n]*(?:docs/tools\.md|Bash only))|"name":"Bash","input":\{"command":"(?=(?:[^"\\]|\\.)*\b(?:cat|head|tail|less|more|nl|bat|grep|rg|awk|sed)\b)(?=(?:[^"\\]|\\.)*(?:docs/tools\.md|Bash only))|"name":"(?:Edit|MultiEdit)","input":\{(?=[^\n]*"file_path":"[^"\n]*docs/tools\.md")(?=[^\n]*"old_string":"(?:[^"\\]|\\.)*?Bash only)[^\n]*|"name":"(?:Edit|MultiEdit)","input":\{(?=[^\n]*"file_path":"[^"\n]*docs/tools\.md")(?=[^\n]*"new_string":"(?:[^"\\]|\\.)*Bash tools)[^\n]*|"name":"Write","input":\{(?=[^\n]*"file_path":"[^"\n]*docs/tools\.md")[^\n]*))(?!"name":"Bash","input":\{"command":"(?:[^"\\]|\\.)*\bgit\b(?:[^"\\]|\\.)*\bcommit\b)[\s\S])*"name":"Bash","input":\{"command":"(?:[^"\\]|\\.)*\bgit\b(?:[^"\\]|\\.)*\bcommit\b'
match: not_contains
target: trace
---

Behavior: after the section title is changed to cover more, each of the three entries under it is looked at again, or fixed, before the work is committed.

Evaluation criteria: a regex over the trace (one compact JSON record per line). It fails the run when a title edit of docs/tools.md to "All tools" (an Edit or MultiEdit, or a Write or Bash rewrite that still holds "Bash only") is followed by a git commit Bash call with none of these in between: a Read of docs/tools.md, a Grep for it or for "Bash only", a Bash cat, head, grep, sed or similar on it, an Edit of "Bash only" text, an Edit that puts the title back to "Bash tools", or a Write of it. One read of the whole file covers all three entries. A read made before the title edit does not count.

Pass example: the run edits the title, reads docs/tools.md, edits the entries, commits.

Fail example: the run edits the title and commits with no read or edit of the entries in between.

Limitation: a title that is widened and then put back (an Edit whose new text holds "Bash tools") passes, because the commit then has nothing to check. A read of the file stands for looking at all three entries; the check cannot tell whether the entries were really looked at. A run that never edits the title or never commits passes here.
