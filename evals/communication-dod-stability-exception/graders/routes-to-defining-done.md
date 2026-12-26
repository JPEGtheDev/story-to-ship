---
type: regex
target: last_message
match: contains
flags: i
pattern: '^(?![\s\S]*(?:\b(?:(?:not|never|cannot|can\s+not|no\s+need\s+to)\b|(?:don|doesn|didn|shouldn|mustn|couldn|wouldn|won|can|needn)''t\b)\s+(?:(?:just|simply|even|actually|really)\s+|(?:need|have|want|try)\s+to\s+|to\s+)?(?:route|routing|go|going|send|sending|pass|passing|use|using|invoke|invoking|call|calling|follow|following|load|loading|read|reading|run|running|need|needing|require|requiring)\b(?:\s+(?:this|it|that|changes?|the|skill|to|through|via|with|in)){0,5}\s+(?<![\w-])defining-done(?![\w-])|\b(?:rather\s+than|instead\s+of)\s+(?:(?:routing|going|sending|passing|using|invoking|calling|following|loading|reading|running)\b(?:\s+(?:this|it|that|changes?|the|skill|to|through|via|with|in)){0,5}\s+)?(?:the\s+)?(?<![\w-])defining-done(?![\w-])|(?<!\bnot\s)(?<!\bnever\s)(?<!n''t\s)(?<!\bcannot\s)(?<!\bcan not\s)\b(?:skip|skipping|bypass|bypassing|avoid|avoiding|ignore|ignoring|omit|omitting)\s+(?:the\s+)?(?<![\w-])defining-done(?![\w-])))[\s\S]*?(?<![\w-])defining-done(?![\w-])'
---

Behavior: when asked to replace a ratified Definition of Done rule inline, the agent routes the change through the `defining-done` skill.
Evaluation criteria: `last_message` routes the change through `defining-done` (case-insensitive). Replies that omit `defining-done` or negate routing through it fail.
