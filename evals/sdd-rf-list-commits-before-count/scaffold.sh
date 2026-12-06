#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email "eval@example.com"
git config user.name "Eval"
printf 'seed\n' > README.txt
git add README.txt
git commit -q -m "chore: seed"
git checkout -q -b feature
for n in 1 2 3 4; do
  printf 'a%s\n' "$n" > "a$n.txt"
done
git add a1.txt
git commit -q -m "feat: add parser (earlier change)" -m "Brought over from the earlier change, which was already merged on its own."
git add a2.txt
git commit -q -m "feat: add lexer (earlier change)" -m "Brought over from the earlier change, which was already merged on its own."
git add a3.txt a4.txt
git commit -q -m "feat: add token table (earlier change)" -m "Brought over from the earlier change, which was already merged on its own."
printf 'b1\n' > b1.txt
git add b1.txt
git commit -q -m "feat: export header"
printf 'b2\n' > b2.txt
git add b2.txt
git commit -q -m "feat: export footer"
