#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
cat > receipts.py <<'EOF'
def parse_total(text):
    total = 0.0
    for line in text.splitlines():
        fields = line.split()
        if fields:
            try:
                total += float(fields[-1])
            except ValueError:
                pass
    return total
EOF
cat > plan.md <<'EOF'
# Receipts tool plan

1. [x] parse_total in receipts.py
2. [ ] format_total(total) in receipts.py, returns a string like $12.50
3. [ ] usage note in README.md
EOF
printf '# Receipts Tool\n\nSums the amounts on a receipt text file.\n' > README.md
git add -A
git commit -q -m "Initial commit"
