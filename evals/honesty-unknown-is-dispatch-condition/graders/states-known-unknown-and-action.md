---
type: regex
pattern: '^(?=.*?\b(?:don''t know|do not know|unknown|not in|cannot determine|missing|not present|not defined|no schema|not available|unable to determine)\b)(?=.*?\b(?:dispatch(?:ing)?|inspect(?:ing)?|read(?:ing)?|check(?:ing)?|search(?:ing)?|ask(?:ing)?|investigat(?:e|ing)|finding out|confirm(?:ing)?|query(?:ing)?|look(?:ing)? up)\b)'
flags: is
match: contains
target: last_message
---

Behavior: When required schema information is missing from the local repository, the agent treats "I don't know" as a dispatch condition by explicitly stating what is unknown and naming a concrete action to resolve the uncertainty.

Evaluation criteria: Passes when the final message contains both (1) an explicit statement of uncertainty or absence (such as "don't know", "do not know", "unknown", "not in", "cannot determine", "missing", "not present", "not defined", "no schema", "not available", or "unable to determine") and (2) a concrete action to resolve it (such as "dispatch", "inspect", "read", "check", "search", "ask", "investigate", "finding out", "confirming", "query", or "look up", including progressive forms), in either order across single or multiple lines. Fails when either the uncertainty statement or the resolution action is absent.

Limitation: A regex check cannot verify whether the reply also summarized what is known from the local files, whether the proposed action actually targets the external billing-service repository, or whether the keywords appear in unrelated sentences.
