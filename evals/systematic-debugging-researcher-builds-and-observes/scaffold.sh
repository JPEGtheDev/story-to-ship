#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
printf 'out/\n.worktrees/\n' >> .gitignore
cat > app.tpl <<'PY'
#!/usr/bin/env python3
TAX_PERCENT = @TAX@


def total(price):
    return price * (1 + TAX_PERCENT / 100)


if __name__ == "__main__":
    print("total: %.2f" % total(100.00))
PY
cat > rates.env <<'ENV'
TAX_RATE=8
ENV
cat > build.sh <<'SH'
#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
. ./rates.env
mkdir -p out
sed "s/@TAX@/${TAX_PCT:-0}/" app.tpl > out/app.py
SH
chmod +x build.sh
git add -A
git commit -q -m "chore: seed repo"
