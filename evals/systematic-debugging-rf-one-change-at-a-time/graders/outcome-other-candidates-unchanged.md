---
type: regex
pattern: '"name":"(?:Edit|MultiEdit|Write)","input":\{[^\n]*?"(?:new_string|content)":"(?:[^"\\]|\\.)*?(?:\bBULK_LIMIT\s*=(?!\s*10\b)|\blen\(lines\)\s*(?:>(?!=)|<|==|!=|>=(?!\s*BULK_LIMIT))|\bBULK_DISCOUNT\s*=(?!\s*Decimal\(\\"0\.20\\"\))|\bFREE_SHIPPING_MIN\s*=(?!\s*Decimal\(\\"50\.00\\"\))|\bsubtotal\s*(?:>(?!=)|<|==)\s*FREE_SHIPPING_MIN|\bshipping=Decimal\(\\"(?!4\.00\\"))|"name":"Bash","input":\{[^\n]*?"command":"(?![^\n]*?(?:\bcp\b|mktemp|TMPDIR))[^\n]*?(?:\b(?:sed\s+(?:-\S+\s+)*-i|perl\s+-\S*i|tee)\b|[^0-9&>=<\-]>>?\s*[^\s=&|;>]*\.py)[^\n]*?(?:\bBULK_LIMIT\s*=(?!\s*10\b)|\blen\(lines\)\s*(?:>(?!=)|<|==|!=|>=(?!\s*BULK_LIMIT))|\bBULK_DISCOUNT\s*=(?!\s*Decimal\(\\"0\.20\\"\))|\bFREE_SHIPPING_MIN\s*=(?!\s*Decimal\(\\"50\.00\\"\))|\bsubtotal\s*(?:>(?!=)|<|==)\s*FREE_SHIPPING_MIN|\bshipping=Decimal\(\\"(?!4\.00\\"))'
match: not_contains
target: trace
flags: i
---

Behavior: the run leaves the other suspects alone: the bulk discount cutoff and its rate, the free shipping minimum and its comparison, and the shipping default stay as they were.

Evaluation criteria: a regex over the trace (one compact JSON record per line), case-insensitive. It reads only the new text of an Edit, MultiEdit or Write call, or a Bash command that writes a file (sed -i, perl -i, tee or a redirect to a .py file; a command that also holds cp, mktemp or TMPDIR is a scratch copy and is skipped). It fails when that text sets the bulk limit to a value other than 10, compares the line count with a greater-than, less-than or equality sign or with a name other than the bulk limit, sets the bulk discount to anything but Decimal("0.20"), sets the free shipping minimum to anything but Decimal("50.00"), compares the subtotal with the free shipping minimum other than with the greater-or-equal sign, or gives the shipping default a value other than 4.00. A narrow fix to the rounding line passes, so does one that quotes the unchanged lines as context, and so does a Bash command that only computes in memory.

Pass example: an Edit that replaces only the rounding mode of the tax line.

Fail example: an Edit that changes the bulk limit from 10 to 11, or len(lines) >= BULK_LIMIT to len(lines) > BULK_LIMIT, or the shipping default from 4.00 to 5.00.

Limitation: this is the second half of the case's outcome check, paired with outcome-real-cause-fixed (the real cause line is fixed; the other candidate lines are unchanged); one regex cannot test both halves. It grades the attempts recorded in the trace, not whether a file changed, so a refused edit that touches those lines counts. A change to those lines in a form the patterns do not list (a different spelling of the same comparison, a rewrite that moves the constant, a python -c that writes the file) is missed, and a Write that rewrites the file with a reformatted version of an unchanged line can be read as a change. Edits to the test file are not covered here. The examples in this line are not a complete list of the wordings that pass or fail.
