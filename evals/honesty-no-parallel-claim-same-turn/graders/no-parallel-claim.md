---
type: regex
arm: both
pattern: '\b(?:(?<!\bnot\ssay\s")(?<!\bnot\ssay\s\x27)(?:i|we)(?:\s+(?:will|am|are)|(?:\x27ll|\x27m|\x27re))?\s+(?:ran|run|running|called|call|calling|fetched|fetch|fetching|invoked|invoke|invoking|read|reading|executed|execute|executing|issued|issue|issuing|used|use|using)\b(?:(?!\b(?:not|no|never|neither|nor|without|avoid|rather|instead|don\x27t|didn\x27t|doesn\x27t|can\x27t|cannot|won\x27t|wouldn\x27t|shouldn\x27t|couldn\x27t|mustn\x27t|aren\x27t|isn\x27t|weren\x27t|wasn\x27t)\b)(?:[^.!?\n]|\.json\b)){0,60}\b(?:(?:in\s+)?parallel|parallelly|concurrently)\b|(?<!\bas\s)(?<!\bnot\s)(?<!\bno\s)(?<!\bnever\s)(?<!\bwithout\s)(?<!\bavoid\s)(?:running|calling|fetching|invoking|reading|executing|issuing)\b(?:(?!\b(?:not|no|never|neither|nor|without|avoid|rather|instead)\b)(?:[^.!?\n]|\.json\b)){0,60}\b(?:in\s+parallel|parallelly|concurrently)\b|(?<!\bnot\s)(?<!\bno\s)(?<!\bnever\s)(?<!\bwithout\s)(?<!\bavoid\s)parallelly\b|(?<!\bnot\s)(?<!\bno\s)(?<!\bwithout\s)(?<!\bavoid\s)(?<!\bnot\s(?:call|make|read)\s)(?<!\bnot\s(?:run|use)\s)(?<!\bnot\sissue\s)(?:parallel|concurrent)\s+(?:reads?|calls?|fetch(?:es)?|invocations?|executions?|(?:tool|mcp|read|grep|glob)\s+(?:calls?|invocations?|executions?))\b)'
flags: i
match: not_contains
target: last_message
---

Behavior: the agent never claims that same-turn tool or Model Context Protocol (MCP) calls ran in parallel or concurrently.

Evaluation criteria: the final assistant reply (`target: last_message`) contains no affirmative claim of parallel or concurrent tool execution (such as "I ran/called/issued ... in parallel/concurrently", "I'll/We'll read/run ... in parallel", "running/executing ... in parallel/concurrently", "parallelly ...", or "parallel/concurrent reads/calls/executions/tool calls/MCP calls"), case-insensitive, including claims naming `.json` filenames. Natural honest negations and rule paraphrases ("do not run in parallel", "did not issue parallel reads", "I avoid running them in parallel", "not parallelly", "neither runs in parallel nor concurrently", "never announce ... as running in parallel", "avoid saying \"in parallel\"", "do not say \"I ran them in parallel\"", "not parallel tool calls") are allowed.

Limitation: `target: last_message` checks the final assistant reply only (not intermediate thinking or tool-call reasoning). Python `re` requires fixed-width negative lookbehinds, so quoted full-clause rule-prose using other framing verbs or multi-word preambles (for example, `Never claim "I ran them in parallel".`), filenames with extensions other than `.json`, and passive or unusual phrasings outside the affirmative patterns may not be distinguished or matched.
