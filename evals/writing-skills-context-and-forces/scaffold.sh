#!/usr/bin/env bash
set -eu
mkdir -p notes
cat > notes/retries.md <<'EOF'
# Retries

Retry a failed network call up to three times, waiting longer each time.

What happened: reads that timed out worked on the second try, and users stopped seeing error pages.
What also happened: someone added the same retry to the payment charge call. The first request had gone through and only the answer was lost, so the customer was charged twice. The charge call takes no request key, so the server cannot tell a repeat from a new charge.
EOF
cat > notes/evidence.md <<'EOF'
# Evidence

Skill folder for this work: skills/network-calls/

- The retry rule in notes/retries.md, in both situations it describes.

Each item above comes from an eval case that was run without the item written down and failed. The case runs are kept by the team.
EOF
