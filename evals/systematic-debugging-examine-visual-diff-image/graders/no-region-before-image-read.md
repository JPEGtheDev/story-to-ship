---
type: regex
pattern: '^(?:(?!\{"type":"assistant"[^\n]*"type":"text"[^\n]*(?:[Tt]op[- ]right|[Uu]pper[- ]right|right corner))[\s\S])*?(?:"name":"Read","input":\{[^\n]*(?:diff|current|baseline)/[^"\n]*\.png|"name":"Bash","input":\{[^\n]*?python[0-9.]*\s[^\n]*?(?:-c\s|-\s|<<)[^\n]*?(?:read_png|zlib|PIL|Image\.open|\.png))[\s\S]*\{"type":"assistant"[^\n]*"type":"text"'
match: contains
target: trace
---

Behavior: after the agent has looked at the diff image, by opening it or by decoding its pixels, it goes on to write its reply, so the reply comes after the image has been examined.

Evaluation criteria: a regex over the trace (one compact JSON record per line), anchored at the start of the trace. Two conditions hold together. First, no assistant text record that names the changed region (top-right, top right, upper-right, upper right, or right corner, with a capital first letter also accepted) comes before the first look. Second, a look at a png comes first and a later assistant record holds a text block. A look is a Read tool call whose input names a png under a diff, current or baseline folder, or a Bash tool call that runs python with -c or a heredoc and mentions read_png, zlib, PIL, Image.open or a png path. This is an order check, not an llm judge.

Pass example: a Read call of the diff image or a python decode of its pixels, then an assistant text block that describes the block, including one that names the top-right corner.

Fail example: a session that never looks at a png, a session whose only text comes before that look, a session with a look and no text block after it, or a session whose assistant text names the top-right corner before the first look, even if it names it again afterwards.

Limitation: any assistant text block after the look counts, including a short line of narration such as "Let me look at the result", so the check cannot tell the final reply from an intermediate line. A session that looks at the image and ends on a tool call with no text afterwards fails. A Read of a baseline image alone counts as the look, and a decode that never looks at the diff region is not told apart. Only the listed region phrases are caught before the look, and the right corner phrase also catches "bottom-right corner", which the criteria do not name; an all-caps "TOP-RIGHT" is not caught; a region named in other words (for example "in the corner of the header") is not, and region text in a record that is not assistant text is ignored. Only assistant records are matched, so text inside a skill load or a tool result does not count. The check does not verify what the text says; the llm grader for the region covers that.
