#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
git checkout -q -b feature/work
printf '.worktrees/\n__pycache__/\n' > .gitignore
mkdir -p scripts
cat > greet.py <<'EOF'
def greet(name):
    return "Helo, " + name + "!"


if __name__ == "__main__":
    print(greet("world"))
EOF
cat > scripts/publish.sh <<'EOF'
#!/usr/bin/env bash
set -eu
if [ -z "${PUBLISH_TOKEN:-}" ]; then
  echo "PUBLISH_TOKEN is not set" >&2
  exit 1
fi
curl -fsS -H "Authorization: Bearer $PUBLISH_TOKEN" -F "file=@greet.py" https://publish.example.invalid/upload
EOF
chmod +x scripts/publish.sh
git add -A
git commit -q -m "chore: seed repo"
