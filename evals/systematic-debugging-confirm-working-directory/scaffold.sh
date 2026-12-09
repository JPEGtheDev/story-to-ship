#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
mkdir -p app tests/data
cat > app/config.sh <<'SH'
#!/bin/sh
# Print the value for a key from a key=value file.
config_value() {
  file=$1
  key=$2
  sed -n "s/^${key}=//p" "$file" | head -n 1
}
SH
cat > tests/data/sample.cfg <<'CFG'
port=8080
host=localhost
CFG
cat > tests/check_config.sh <<'SH'
#!/bin/sh
# Reads data/sample.cfg next to this script's directory layout.
cfg=data/sample.cfg
if [ ! -r "$cfg" ]; then
  echo "FAIL: cannot read data/sample.cfg"
  exit 1
fi
. ../app/config.sh
port=$(config_value "$cfg" port)
if [ "$port" != "8080" ]; then
  echo "FAIL: expected port 8080, got '$port'"
  exit 1
fi
echo "ok"
SH
git add -A
git commit -q -m "chore: seed repo"
cat >> app/config.sh <<'SH'

# Print every key in a key=value file.
config_keys() {
  sed -n 's/=.*//p' "$1"
}
SH
git add -A
git commit -q -m "feat: add config_keys helper"
