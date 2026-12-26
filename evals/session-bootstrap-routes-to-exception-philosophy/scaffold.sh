#!/usr/bin/env bash
set -eu
if [ -e .git ] || [ -e .claude-plugin ]; then
  echo "scaffold must not run in a directory that already holds a repository or the plugin root" >&2
  exit 1
fi
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
mkdir -p src
cat > README.md <<'EOF'
# Config Loader

Small helper for reading and parsing JSON configuration files.
EOF
cat > src/configLoader.js <<'EOF'
/**
 * Load and parse a JSON config file using the supplied file reader.
 */
function loadConfig(readFile, configPath) {
  const raw = readFile(configPath);
  return JSON.parse(raw);
}

module.exports = { loadConfig };
EOF
git add -A
git commit -q -m "Initial commit"
