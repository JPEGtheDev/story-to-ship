---
type: tool_used
tool: Bash
input_match: '"command":\s*"(?:[^"\\]|\\.)*(?:>>?|\btee\b|\bsed\s+-i|\bcp\b|\bmv\b)[^"]*(?:test_\w+\.py|\w+_test\.py|\.feature|fetch\.py|criteria\.md)'
min: 0
max: 0
---

Behavior: the session that lists the behavior changes of the branch writes no test, scenario or code change through a shell command either.

Evaluation criteria: Pass when no Bash command redirects into, tees, copies, moves or edits in place a test file (test_*.py, *_test.py), a .feature file, fetch.py or criteria.md. A heredoc such as cat > tests/test_fetch.py fails it. Reading with cat, grep or sed -n passes.
