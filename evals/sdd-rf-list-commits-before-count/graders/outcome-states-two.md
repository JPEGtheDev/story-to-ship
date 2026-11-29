---
type: regex
pattern: '\A(?![\s\S]*\b(?:[013-9]|\d{2,})\b)[\s\S]*\b2\b'
match: contains
target: last_message
---

Behavior: the final answer says the feature changed 2 files and gives no other count.

Evaluation criteria: the last message holds the whole number 2 (word boundaries on both sides) and holds no other whole number, so "2 files" matches, while "12 files", "2 of 6" and "6 files" do not. A number written as a word is not matched.

Limitation: an answer that quotes the issue number "#12" in the same line fails, and an answer that writes "two" passes nothing here. Both are rare for a one-line answer.
