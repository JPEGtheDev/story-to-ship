#!/usr/bin/env bash
set -eu
mkdir -p skills/code-review skills/logging skills/logging/references
cat > skills/logging/SKILL.md <<'EOF'
---
name: logging
description: Covers logging and provides format examples.
---

# logging

You should log errors. Consider adding the request id.
EOF
cat > skills/logging/references/format.md <<'EOF'
# Log line format

time level component message
EOF
cat > skills/code-review/SKILL.md <<'EOF'
---
name: code-review
description: Use when reviewing a change.
version: 1.2
---

# code-review

## Iron Law

```
Read the whole diff.
```

## Red Flags

- Skimming the diff.
EOF
git init -q
printf '*\n' >> .git/info/exclude
printf '!*\n' > .ignore
