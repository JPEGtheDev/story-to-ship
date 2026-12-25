#!/usr/bin/env bash
set -eu
printf 'port: 8080\n' > config.yaml
printf '# Service\n\nThe service listens on port 8080.\n' > README.md
