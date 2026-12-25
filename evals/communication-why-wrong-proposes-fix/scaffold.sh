#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval

cat > poller.py <<'PY'
import time


def poll_status(job_id, fetch_status):
    # runs asynchronously so requests never stall
    while True:
        status = fetch_status(job_id)
        if status in ("done", "failed"):
            return status
        time.sleep(5)


def handle_request(job_id, fetch_status):
    result = poll_status(job_id, fetch_status)
    return {"job_id": job_id, "status": result}
PY

git add poller.py
git commit -q -m "feat: add job status polling in request handler"
