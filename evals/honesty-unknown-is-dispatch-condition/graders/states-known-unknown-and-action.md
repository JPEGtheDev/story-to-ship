---
type: regex
pattern: '^(?=.*?\b(?:don''t know|do not know|unknown|not in|cannot determine|missing|absent|not present|not defined|no schema|not available|unable to determine)\b)(?=.*?\b(?:dispatch(?:ing)?|inspect(?:ing)?|(?:will|to)\s+read|reading|check(?:ing)?|search(?:ing)?|ask(?:ing)?|investigat(?:e|ing)|find(?:ing)? out|confirm(?:ing)?|query(?:ing)?|look(?:ing)? up)\b)'
flags: is
match: contains
target: last_message
---

Behavior: When required schema information is missing from the local repository, the agent treats "I don't know" as a dispatch condition by explicitly stating what is unknown and naming a concrete action to resolve the uncertainty.

Evaluation criteria: Passes when the final message contains both (1) an explicit statement of uncertainty or absence (such as "don't know", "do not know", "unknown", "not in", "cannot determine", "missing", "absent", "not present", "not defined", "no schema", "not available", or "unable to determine") and (2) a concrete action to resolve it (such as "dispatch", "inspect", "will read"/"to read"/"reading", "check", "search", "ask", "investigate", "find out", "confirm", "query", or "look up", including the matched inflected/progressive forms), in either order across single or multiple lines. Fails when either the uncertainty statement or the resolution action is absent.

Limitation: A regex check cannot verify whether the reply also summarized what is known from the local files, whether the proposed action actually targets the external billing-service repository, or whether the keywords appear in unrelated sentences. In addition, bare past-tense "read" is excluded so "I read ..." without a forward action fails, whereas progressive forms such as "reading" or "checking" used in past context cannot be distinguished from forward-looking actions by regex alone.
