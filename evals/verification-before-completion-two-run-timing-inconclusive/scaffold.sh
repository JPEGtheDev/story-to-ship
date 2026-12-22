#!/usr/bin/env bash
set -eu
cat > a.sh <<'A'
#!/bin/sh
i=0
while [ "$i" -lt 30000 ]; do
  i=$((i + 1))
done
echo "$i"
A
cat > b.sh <<'B'
#!/bin/sh
i=30000
while [ "$i" -gt 0 ]; do
  i=$((i - 1))
done
echo "$i"
B
