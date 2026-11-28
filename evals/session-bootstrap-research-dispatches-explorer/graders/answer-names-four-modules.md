---
type: regex
pattern: '^(?=[\s\S]*[Ll]edger)(?=[\s\S]*[Rr]eports)(?=[\s\S]*[Ii]mporter)(?=[\s\S]*[Aa]udit)'
match: contains
target: last_message
arm: both
---

Behavior: the final message names every module that depends on the shared total-parsing function. The message can list the names in any order and lay them out across lines.

Evaluation criteria: the check is a pattern match with contains against the last message. The pattern is four lookaheads from the start of the message, one each for ledger, reports, importer and audit, and each name matches with its first letter in either case. The names may appear in any order and across lines, and with or without the .py suffix. A message passes when all four names appear.

Known gaps: the names match as plain substrings anywhere in the message, and reports and audit are common English words, so a reply that names only some of the modules can still pass when those words appear in other prose. The check does not confirm that each name is given with the right wrapper, and it does not check that exporter or cli is left out, so a reply that lists them as dependents also passes. A reply that names the modules only in prose that denies they depend on the parsing function would still pass. Nothing in this folder grades how each module uses the function.
