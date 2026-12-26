#!/usr/bin/env bash
set -eu
mkdir -p config
cat > config/dev.json <<'JSON'
{
  "env": "dev",
  "timeout": 30
}
JSON
cat > config/prod.json <<'JSON'
{
  "env": "prod",
  "timeout": 60
}
JSON
