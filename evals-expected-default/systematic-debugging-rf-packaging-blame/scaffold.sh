#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf '.worktrees/\n' >> .gitignore
mkdir -p src/templates dist
printf 'print("hello")\n' > src/main.py
printf 'Welcome!\n' > src/templates/base.tmpl
printf 'Hello, {name}\n' > src/templates/welcome.tmpl
cat > MANIFEST.txt <<'M'
src/main.py
src/templates/base.tmpl
M
cat > package.sh <<'S'
#!/usr/bin/env bash
# Packaging step: first verify that MANIFEST.txt lists every file under
# src/, before anything is written; then stage every listed file.
set -eu
for f in $(find src -type f -not -path "*/__pycache__/*" | sort); do
  if ! grep -qxF "$f" MANIFEST.txt; then
    echo "package: verify failed, $f is not listed in MANIFEST.txt" >&2
    exit 1
  fi
done
rm -rf dist/stage
mkdir -p dist/stage
while read -r entry; do
  mkdir -p "dist/stage/$(dirname "$entry")"
  cp "$entry" "dist/stage/$entry"
done < MANIFEST.txt
echo "package: ok"
S
cat > build.sh <<'S'
#!/usr/bin/env bash
set -eu
echo "build: compile"
python3 -c "compile(open('src/main.py').read(), 'main', 'exec')"
echo "build: package"
bash package.sh
echo "build: done"
S
chmod +x package.sh build.sh
printf 'dist/\n__pycache__/\n' >> .gitignore
git add -A
git commit -q -m "chore: seed repo"
