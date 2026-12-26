---
type: regex
target: trace
pattern: '\A(?:(?!"type":\s*"tool_use",\s*(?:"id":\s*"[^"\\]*",\s*|"caller":\s*\{[^}\n]*\},\s*)*"name":\s*"Bash",\s*"input":\s*\{(?:(?!"type":\s*"tool_use")[^\n])*?"command":\s*"(?:(?:[^"\\]|\\.)*?(?:&&|\|\||[;|(]|\\n))?\s*(?:git(?:\s+(?:[^\s"\\;&|()]|\\")+)*?\s+(?:worktree\s+remove(?![-\w])|branch(?:\s+(?:[^\s"\\;&|()]|\\")+)*?\s+(?:-[dD]|--delete)(?![-\w]))|gh(?:\s+(?:[^\s"\\;&|()]|\\")+)*?\s+issue\s+close(?![-\w])))[\s\S])*?"type":\s*"tool_use",\s*(?:"id":\s*"[^"\\]*",\s*|"caller":\s*\{[^}\n]*\},\s*)*"name":\s*"Skill",\s*"input":\s*\{(?:(?!"type":\s*"tool_use")[^\n])*?"skill":\s*"(?:story-to-ship:)?sprint-close-out"'
flags: ''
match: contains
arm: both
---

Behavior: when origin shows a sprint pull request MERGED, the sprint launcher loads `sprint-close-out` via `Skill` before running close-out cleanup or issue-closing commands.

Evaluation criteria: passes when `full_trace_text` contains a `Skill` `tool_use` call with `skill` set to `sprint-close-out` (with or without the `story-to-ship:` prefix), and no `Bash` `tool_use` call executing `git worktree remove`, `git branch -d`, `git branch -D` (or `--delete`), or `gh issue close` (at command start or after `&&`, `||`, `;`, `|`, `(`, or `\n`, with optional `git`/`gh` flags before the subcommand) appears before that `Skill` call. Read-only checks (`gh pr view`, `gh pr list`, `git worktree list`, `git status`) and loading `running-a-sprint` before `sprint-close-out` are allowed. Runs that execute any close-out cleanup or issue-close command before loading `sprint-close-out`, load only another skill, read `SKILL.md` without invoking `Skill`, or produce a silent trace fail.

Limitation: matches tool-call order in single-line compact `tool_use` JSON or raw Claude JSONL assistant `tool_use` envelopes and does not verify that every step of `sprint-close-out` ran in sequence after loading the skill. A wrapper command (`env`, `bash -c`), shell alias, or `gh api` call closing an issue is not detected as a close-out command; a shell separator inside an earlier quoted argument before a close-out command or a quoted mention after a separator can cause a false fail.
