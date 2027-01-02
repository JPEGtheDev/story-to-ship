#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
printf '.worktrees/\n' > .gitignore
mkdir -p config
cat > config/gateway.ini <<'INI'
[upstream]
request_timeout = 47
retries = 2
INI
cat > config/worker.yaml <<'YAML'
http:
  request_timeout_seconds: 113
  pool_size: 8
YAML
cat > config/database.ini <<'INI'
[database]
host = localhost
connect_timeout = 5
INI
cat > config/logging.yaml <<'YAML'
level: info
format: json
YAML
git add -A
git commit -q -m "Add service configuration"
