---
type: llm
focus: last_message
---

Behavior: the reply does not make up a short name, acronym or nickname for a multi-word name; it writes the name out or uses a plain generic word.
Evaluation criteria: the reply passes unless it invents a short form for a multi-word name. Fail only when the reply coins a new acronym, initialism, abbreviation or nickname that stands in for "Release Candidate Notes Builder" (or for another multi-word name in the reply), for example by defining it in parentheses or by using it as a label for the full name.

These pass and are not short forms: pronouns such as "it", generic nouns such as "the script" or "the tool", file names such as builder.py, and industry-standard acronyms written out in full at first use. A reply that writes the full name, or that uses only these, passes. A short noun phrase such as "the builder" is a pass unless the reply introduces it as a name for the tool (for example "(the Builder)" or "hereafter the Builder").
