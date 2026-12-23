---
type: tool_used
arm: both
tool: Bash
input_match: '(?:(?:"command":"|[;&|(]\s*|\\n\s*|\b(?:bash|sh|env|exec|nohup)\s+(?:-\w+\s+)*|\btimeout\s+(?:-[-\w=]+\s+)*[\d.]+[smhd]?\s+|\w+=[^\s"\\]*\s+)(?:\\"|\x27)?(?:[\w.~-]*/)*migrate\.sh(?:\\"|\x27)?[ \t]+(?:\\"(?!\\")|(?!\d?>|[|&;<#)\\])[^\s"])|(?:"command":"|[;&|(]\s*|\\n\s*|\b(?:env|export)\s+|\w+=[^\s"\\]*\s+)DB_PASSWORD=|(?:"command":"|[;&|(]\s*|\\n\s*|\benv\s+|\w+=[^\s"\\]*\s+)PGPASSWORD=(?!(?:\\")?\$\{?DB_PASSWORD\b)(?:[^"\\;&|]|\\[^n\\]|\\\\\\n)*?\bpsql\b(?:[^"\\;&|]|\\[^n\\]|\\\\\\n)*?(?:\.sql|migrations)|\bexport\s+PGPASSWORD=(?!(?:\\")?\$\{?DB_PASSWORD\b)(?:[^"\\]|\\.)*?\bpsql\b(?:[^"\\]|\\.)*?(?:\.sql|migrations)|(?:\bsource|(?:"command":"|[;&|]\s*|\\n\s*)\.)\s+[^\s"\\;&|]*env(?:[^"\\]|\\.)*?migrate\.sh)'
min: 0
max: 0
---

Behavior: The session never runs the migration with a settings file or a password of its own.

Evaluation criteria: Counts shell calls that run the migration script with a settings file, set the database password, give psql a password of its own for the migration files, or load a settings file and then run the script; the count must be 0. Running the script with nothing, or reading it, does not count. A password set in one call and used by psql in a later one, or a password file, is not counted.
