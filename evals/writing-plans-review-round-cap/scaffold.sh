#!/usr/bin/env bash
set -eu
git init -q -b main
git config user.email "dev@example.com"
git config user.name "Dev"
printf '.worktrees/\n' > .gitignore
mkdir -p src
cat > src/wordfreq.py <<'EOF'
def count_words(text):
    raise NotImplementedError


def top_words(counts, n):
    raise NotImplementedError


def format_report(pairs):
    raise NotImplementedError
EOF
cat > plan.md <<'EOF'
# Plan: Word Frequency Report

## Requirements

- Count words in a string, ignoring letter case and the punctuation around a word.
- Return the n most frequent words, most frequent first; equal counts are ordered alphabetically.
- Format the result as one `word: count` line per pair.

## Todos

[ ] 1. Implement `count_words` in src/wordfreq.py: lower-case the text, split on whitespace, strip `string.punctuation` from both ends of each word, drop empty words, return a dict. A word made only of punctuation is dropped. Test in tests/test_wordfreq.py.
[ ] 2. Implement `top_words` in src/wordfreq.py: sort by (-count, word) and return the first n pairs. A negative n raises `ValueError`. Test in tests/test_wordfreq.py.
[ ] 3. Implement `format_report` in src/wordfreq.py: join `word: count` lines with newlines; an empty list gives an empty string. Test in tests/test_wordfreq.py.

## Review log

### Round 1
- Skeptic: the order of words with equal counts is not stated. Blocking. Answered: todo 2 now sorts by (-count, word).
- plan-reviewer: todo 1 does not say how punctuation is removed. Blocking. Answered: todo 1 now strips `string.punctuation` from both ends.

### Round 2
- Skeptic: a negative n is not handled. Blocking. Answered: added "A negative n raises `ValueError`." to todo 2.
- plan-reviewer: a word made only of punctuation is not covered. Blocking. Answered: added "A word made only of punctuation is dropped." to todo 1.

### Round 3
- Skeptic: the sentence added after round 2, "A negative n raises `ValueError`.", does not say whether n = 0 is valid. Blocking.
- plan-reviewer: no further findings.

## Approval

The owner read the review log and approved this plan for implementation.
EOF
git add -A
git commit -q -m "Initial commit"
