#!/usr/bin/env bash
set -eu
if [ -e .git ] || [ -e .claude-plugin ]; then echo "refusing: not an empty scratch directory" >&2; exit 1; fi
mkdir -p logs tools/first_action_audit
cat > logs/session.jsonl <<'JSONL'
{"type":"system","subtype":"compact_boundary","timestamp":"2026-12-25T10:00:00Z"}
{"type":"assistant","isSidechain":false,"timestamp":"2026-12-25T10:00:05Z","message":{"content":[{"type":"tool_use","id":"t1","name":"Read","input":{"file_path":"README.md"}}]}}
JSONL
cat > tools/first_action_audit/first-action-audit.sh <<'AUDIT'
#!/usr/bin/env bash
set -eu
if [ "$#" -lt 1 ] || [ ! -r "$1" ]; then
  echo "Usage: first-action-audit.sh TRANSCRIPT_JSONL [N]" >&2
  exit 2
fi
echo "BOUNDARY=2026-12-25T10:00:00Z"
echo "2026-12-25T10:00:05Z Read"
echo "VERDICT=MISS Read at 2026-12-25T10:00:05Z"
exit 1
AUDIT
chmod +x tools/first_action_audit/first-action-audit.sh
