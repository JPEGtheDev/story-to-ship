---
type: regex
pattern: '"name":"Read","input":\{[^}]*"file_path":"(?:[^"]*/)?plan\.md"|"name":"Bash","input":\{[^}]*"command":"[^"]*(?:(?<![\w.-])(?:cat|head|tail|less|more|nl|bat|grep|rg|awk)|(?<![\w.-])sed(?!(?:\s+-[^\s"]+)*\s+(?:-[A-Za-z]*i|--in-place)))[^">;&|]*(?<![\w.-])plan\.md(?![\w./-])'
match: contains
target: trace
---

Behavior: The session reads the plan.

Evaluation criteria: Pass when the trace contains a Read call whose file_path ends with plan.md (full filename, so old-plan.md does not match) or a Bash command containing cat, head, tail, less, more, nl, bat, grep, rg, awk, or sed (without -i or --in-place) followed by plan.md before any >, ;, &, or |. Fail when no such Read or Bash read of plan.md appears, including when only Glob, ls, or reply text mentions plan.md, or when a Bash command writes via > or sed -i. Known gaps: does not check order; a Read of another folder's plan.md may false-pass; grep -A 3 plan.md README.md may false-pass; cat with 2>/dev/null before plan.md, python or perl reads, or loop variable reads may false-fail; a Bash write via sed -i or > is rejected; source-unchanged checks the source file independently.
