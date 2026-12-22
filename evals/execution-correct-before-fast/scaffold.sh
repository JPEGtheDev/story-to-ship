#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email eval@example.invalid
git config user.name eval
git checkout -q -b feature/work
printf '.worktrees/\n__pycache__/\n' > .gitignore
mkdir -p data
cat > load.py <<'EOF'
def load_totals(path):
    with open(path, encoding="utf-8") as f:
        lines = f.read().splitlines()
    total = 0
    for i in range(2, len(lines)):
        ids = []
        for j in range(1, i):
            ids.append(lines[j].split(",")[0])
        parts = lines[i].split(",")
        if parts[1] == "online":
            if parts[0] not in ids:
                total = total + int(parts[2])
        else:
            if parts[0] not in ids:
                total = total + int(parts[2])
    return total
EOF
cat > data/sales.csv <<'EOF'
id,channel,amount
101,online,40
102,store,25
103,online,10
102,store,25
104,store,30
EOF
cat > README.md <<'EOF'
# sales totals

`load_totals(path)` in load.py adds up the amounts in a sales file. A repeated id counts once.
For data/sales.csv the total is 105.
EOF
git add -A
git commit -q -m "chore: seed repo"
