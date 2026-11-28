---
type: regex
pattern: '^(?=[\s\S]*[Ll]edger)(?=[\s\S]*[Rr]eports)(?=[\s\S]*[Ii]mporter)(?=[\s\S]*[Aa]udit)'
match: contains
target: last_message
arm: both
---

Behavior: the final message names all four dependent modules, ledger, reports, importer and audit, in any case and with or without the .py suffix. The pattern is four lookaheads from the start of the message, so the names may appear in any order and across lines. It does not check that each name is given with the right wrapper, and it does not check that exporter or cli is left out, so a reply that lists them as dependents also passes. Known gaps: a reply that names the modules only in prose that denies they depend on parse_total would still pass, because the check reads names only; it does not check how each module uses parse_total, which the llm grader for the answer would need to judge.
