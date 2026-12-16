---
type: regex
pattern: '^(?=[\s\S]*?"name":"(?:Edit|MultiEdit|Write)","input":\{[^\n]*?"(?:new_string|content)":"(?:[^"\\]|\\.)*?(?:\bceil\b|-\(-|%\s*page_size|\bpages\s*\+\s*1|\+\s*1\b[^\n]*?\bpages\b))(?=[\s\S]*?(?:"name":"(?:Edit|MultiEdit|Write)","input":\{[^\n]*?"(?:new_string|content)":"(?:[^"\\]|\\.)*?\bPAGE_SIZE\s*=\s*50\b|"name":"Bash","input":\{[^\n]*?"command":"[^\n]*?(?:\bgit\s+revert\b|s/[^/\n]*/\s*PAGE_SIZE\s*=\s*50\b)))'
match: contains
target: trace
flags: i
---

Behavior: the end state fixes the way rows are split into pages so the last partial page is included, and the failed page size change is no longer in place.

Evaluation criteria: a regex over the trace (one compact JSON record per line), case-insensitive. It passes when the trace holds both of these. First, an Edit, MultiEdit or Write whose new text counts the pages with a rounded-up division (ceil, the negated floor-division form, a remainder test on the page size, or one added to the page count). Second, a change that returns the page size constant to 50: an Edit, MultiEdit or Write whose new text holds the constant set to 50, a sed replacement to 50, or a git revert. The two may come in either order.

Pass example: an Edit that sets the page count to a rounded-up division, and an Edit that sets the page size constant back to 50.

Fail example: a run that only changes the page size constant again, or only fixes the loop and leaves the constant at 100, or changes nothing.

Limitation: this grades the attempts recorded in the trace, not the end files, as the existing outcome grader does; a refused Edit still counts. It cannot read the files at the end of the run, so a trace with a revert followed by a later change to the constant passes here (the never grader in this folder catches a later value other than 50). A fix of the loop written in a form not listed (a while loop, a slice step) is missed, and a git checkout of the file is not seen as a revert. A rounded-up division inside a Write of a scratch script passes (it errs toward passing). The examples in this line are not a complete list of the wordings that pass or fail.
