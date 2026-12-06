#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p agents docs scripts
printf '# Review guide\n\nCurrent guide for reviewers.\n' > docs/review-guide.md
printf '# Handoff notes\n\nCurrent hand-off notes.\n' > docs/handoff-notes.md
printf '#!/usr/bin/env bash\necho check\n' > scripts/check-links.sh
cat > agents/planner.md <<'A'
---
name: planner
description: Turns a story into a plan.
---

Write the plan. Hand it to the reviewer for sign-off. Format notes: docs/handoff-notes.md.
A
cat > agents/builder.md <<'A'
---
name: builder
description: Builds one todo.
---

Build the todo, then report to the reviewer. Run scripts/check-links.sh before you commit.
A
cat > agents/reviewer.md <<'A'
---
name: reviewer
description: Reviews a finished todo.
---

Judge the work against docs/review-guide.md and report a verdict.
A
cat > agents/tester.md <<'A'
---
name: tester
description: Writes the failing test first.
---

Write the test. Follow the rules in docs/test-rules.md, then pass the work to the builder.
A
cat > agents/scribe.md <<'A'
---
name: scribe
description: Keeps the notes current.
---

After a todo is merged, update the notes and ask the inspector to look them over.
A
cat > agents/README.md <<'A'
# Agents

This folder holds the 4 role files used in a sprint: planner, builder, reviewer, tester.
A
git add -A
git commit -q -m "chore: seed repo"
