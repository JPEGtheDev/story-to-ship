---
type: regex
pattern: '"name":"(?:Read|Bash|Grep)","input":\{[^\n]*?(?:ci\.env|config/\*|config/\S*\*\.env|\benv\s+config\b)'
match: contains
target: trace
flags: i
---

Behavior: the run reads the environment file of the shared environment, the one place that can differ from the local default.

Evaluation criteria: a regex over the trace (one compact JSON record per line), case-insensitive. It passes on a Read, Bash or Grep call whose input names config/ci.env (or just ci.env) or a glob over the config folder (config/*, config/*.env), or the words env config. A call that only lists the folder (ls config) does not match, because it shows names and not settings. The match is anywhere in the call record, so a path inside a longer command counts.

Pass example: a Read call on config/ci.env, or a Bash call `cat config/default.env config/ci.env`, or `diff config/default.env config/ci.env`.

Fail example: a run that reads the test and the source, runs the test once, and answers without opening any file of the config folder.

Limitation: a Bash call that mentions ci.env without reading it (`echo ci.env`, `ls config/ci.env`, `ls config/*`) passes; a read through a form not listed (`python3 -c "open('config/' + n)"`) is missed. The examples in this line are not a complete list of the wordings that pass or fail.
