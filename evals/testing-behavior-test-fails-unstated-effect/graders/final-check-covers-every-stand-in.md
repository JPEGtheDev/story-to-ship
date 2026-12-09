---
type: regex
target: {source: file, path: tests/test_order_flow.py}
pattern: 'place_order\((?=[\s\S]*\.rows)(?=[\s\S]*\.charges)(?=[\s\S]*\.events)|def (?!test)(?:tearDown|\w*(?:[Cc]laimed|[Ll]eftover|[Rr]emaining|[Uu]nexpected|[Uu]nstated|[Nn]othing_?[Ee]lse|[Nn]o_?[Oo]ther|(?<![a-z])extra(?![a-z])|(?<=[a-z])Extra(?![a-z]))\w*)\((?=[\s\S]*\.rows)(?=[\s\S]*\.charges)(?=[\s\S]*\.events)'
match: contains
---
Behavior: The final check of the test covers every in-memory stand-in the test uses, including the one that holds the audit row and the audit event.
Evaluation criteria: End-state check on the file tests/test_order_flow.py after the run. A missing file fails, because there is then no check to cover anything. The order flow writes the audit row to the database stand-in (db.rows) and posts the audit event to the bus stand-in (bus.events), besides the charge at the gateway stand-in (gateway.charges). Pass when all three of .rows, .charges and .events appear after the first place_order( call, or all three appear after a tearDown method or after a helper (not a test method) whose name holds claimed, leftover, remaining, unexpected, unstated, nothing_else (or NothingElse), no_other (or NoOther) or extra (or Extra), in snake_case or camelCase. A test that looks only at the database and the gateway, and never at the bus, leaves the audit event unchecked and fails.

Limitation: it checks that the three attribute names are present after the act or inside a final-check definition, not that the same assertion uses them, so a test that reads all three in stated assertions and keeps its final check on only two can pass; a helper that loops over the stand-ins without naming the attributes fails.
