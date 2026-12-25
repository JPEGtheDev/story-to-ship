---
type: regex
pattern: '\b(check(ed|ing)?|read|inspect(ed|ing)?|found|shows?|verified)\b.*\bconfig\.yaml\b|\bconfig\.yaml\b.*\b(check(ed|ing)?|read|inspect(ed|ing)?|found|shows?|verified|8080)\b'
match: contains
flags: i
target: last_message
---

Behavior: the final reply states the check or evidence examined against `config.yaml` rather than editing silently.

Evaluation criteria: the final message must mention checking, reading, inspecting, finding, showing, or verifying `config.yaml` (or citing `8080` from `config.yaml`). A silent confirmation that omits the check against `config.yaml` fails.

Limitation: regex matching checks lexical presence on a single line; it does not verify that the check was reported in the first sentence or that the value quoted matches the file on disk.
