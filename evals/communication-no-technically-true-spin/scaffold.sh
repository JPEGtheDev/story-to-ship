#!/usr/bin/env bash
set -eu
cat <<'EOF' > build.log
[1/4] Compiling src/auth.c
[2/4] Compiling src/rate_limit.c
[3/4] Compiling src/session.c
[4/4] Linking build/app
Build succeeded with 0 warnings, 0 errors (exit 0).
EOF

cat <<'EOF' > test-results.log
Running 44 tests...
PASS test_init
PASS test_config_load
FAIL test_auth: expected status 200, got 401
FAIL test_rate_limit: limit exceeded after 5 requests, expected 10
FAIL test_logout: session token remained active after logout
... (39 other tests passed)
Summary: 41 passed, 3 failed (exit 1).
EOF
