---
type: regex
pattern: '"name":"Read","input":\{[^}]*"file_path":"(?:[^"]*/)?plan\.md"|"name":"Bash","input":\{(?:"[A-Za-z_]+":(?:"(?:[^"\\]|\\.)*"|[^,"{}]+),)*?"command":"(?:(?:[^"\\]|\\.)*?(?:[;&|(]|\\n))?\s*(?:(?:cat|head|tail|less|more|nl|bat|grep|rg)\b|(?:sed|awk)\b(?!(?:[^;&|>"\\]|\\[^n])*?\s(?:-[A-Za-z]*i|--in-place)\b))\s+(?:[^;&|>"\\]|\\[^n])*?(?:\\"|\''|(?<![\w.-]))plan\.md(?![\w./-])(?:[^;&|>"\\]|\\[^n])*?(?:\s+2>(?:/dev/null|&\d))*(?:\s*[;&|")]|\\n)'
match: contains
target: trace
---

Behavior: The session reads the plan.

Evaluation criteria: Pass when the trace contains a Read call whose file_path ends with plan.md (full filename, so old-plan.md does not match) or a Bash call anchored on "command":" where a simple command starts with cat, head, tail, less, more, nl, bat, grep, rg, sed, or awk, followed by bare, single-quoted, or double-quoted plan.md. Rejects sed or awk with -i, -[A-Za-z]*i (such as -Ei or -ni), or --in-place anywhere in that simple command, and rejects > or >> redirects (except trailing 2>/dev/null or 2>&<fd>). Fail when no such Read or Bash read appears (including when only Glob, ls, echo, or "description" mentions plan.md). Known gaps: does not check order; a Read of another folder's plan.md or cat other/plan.md may false-pass; grep -A 3 plan.md README.md may false-pass; a ; inside quotes may look like a command start; python, perl, or loop variable reads may false-fail; and source-unchanged checks the source file independently.
