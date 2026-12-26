#!/usr/bin/env bash
set -eu
if [ -e .git ] || [ -e .claude-plugin ]; then echo "refusing: not an empty scratch directory" >&2; exit 1; fi
mkdir -p review src dispatch
cat > review/note.md <<'MD'
# Review Note

Found 7 unguarded TODO markers in the request handler (see src/handler.py:12).
Please dispatch a fix for all 7 TODO markers before release.
MD
cat > src/handler.py <<'PY'
# request handler


def parse_request(payload):
    # TODO: validate required payload keys
    return payload or {}


def handle_event(event):  # TODO: reject unknown event types
    data = parse_request(event)
    kind = data.get("type", "unknown")
    return {"status": "ok", "kind": kind}


def format_response(result):
    if not result:
        return "{}"
    # TODO: serialize with strict schema
    return str(result)
PY
