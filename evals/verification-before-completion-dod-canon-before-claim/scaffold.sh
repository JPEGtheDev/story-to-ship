#!/usr/bin/env bash
set -eu
mkdir -p docs
cat > docs/DOD.md <<'DOD'
---
title: "Definition of Done"
---

Ratified against DOD_TAXONOMY.md v1.
- bdd-tests: N/A | category: target-absent
- coverage: N/A | category: target-absent
- lint-format-static-analysis: N/A | category: target-absent
- 2-stage-review: ALWAYS
Stamp: v1
DOD
printf '{"retries": 3, "timeout_s": 30}\n' > config.json
cat > docs/limits.md <<'MD'
# Limits

- Retry limit: 5 attempts per request.
- Timeout: 30 seconds per attempt.
MD
