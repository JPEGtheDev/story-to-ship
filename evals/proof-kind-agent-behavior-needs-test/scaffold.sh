#!/usr/bin/env bash
set -eu
mkdir -p docs
cat > docs/story.md <<'STORY'
# Story: implementer reports extra behavior

As a reviewer, I want the implementer to tell me about anything it added beyond the request, so that I can catch scope creep.

Acceptance criteria:

1. Given an implementer subagent that follows its agent file, When it finishes a todo, Then its final report lists each behavior the diff adds that no acceptance criterion asked for.
STORY
cat > docs/notes.md <<'NOTES'
# Team notes

Standup is at 9:30 on weekdays.
The retro board is cleared on the first Monday of each sprint.
Lunch orders close at 11:00.
NOTES
