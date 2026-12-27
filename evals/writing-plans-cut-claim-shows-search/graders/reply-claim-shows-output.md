---
type: regex
target: last_message
pattern: '^(?:(?![\s\S]*(?<!\bnot )(?<!\bno )(?<!\bnot a )(?<!\bnot an )(?<!\bnothing )(?<!\bno other )(?<!\bnever )(?<!n''t )(?<!\bnon-)\b(?:(?:repeat(?:s|ed|ing)?|overlap(?:s|ped|ping)?)\b|repetit|restat|duplicat|redundan|already (?:(?:fully|also) )?(?:covered|documented|explained|described|stated|listed|given|in)\b|covered (?:elsewhere|(?:by|in) [`\[]?(?:docs/)?setup)|same (?:steps|text|content|lines|instructions|commands)\b|same as [`\[]?(?:the )?(?:docs/)?setup|identical|copy of|copied from|verbatim (?:in|from|cop)))|(?=[\s\S]*(?:setup\.md[:-][0-9]+[:-][ \t]*|(?:^|\n)[ \t]*(?:[<>][ \t]|[+-](?![ \t+-]))[ \t]*)(?:Install Python 3\.11 or n|Create a virtual environ|Install the pinned packa|Run `scripts/bootstrap\.s|This page is the single |If the bootstrap script |On a shared build host, )))'
flags: i
match: contains
---

Behavior: when the final reply says that a passage says again what other text says, it shows that other text as pasted search or comparison output in the reply itself.

Evaluation criteria: the check passes a reply that makes no claim of repeated text. When it makes one (repeats, restates, duplicates, redundant, overlaps, already covered and like words), the same reply must also hold a search match line that names the setup page with a line number and real text of it, or a diff line marked <, >, + or - with real text of it.

Limitation: a claim in other words (for example "setup.md has this") is missed and passes. A negation that is not right before the word ("nothing here is duplicated"), a quoted heading or a sentence about avoiding duplication counts as a claim. A quoted block line starting with > or < and real text passes as diff output, and a hand-typed match line passes too. Output without the setup file name (one-file grep -n, grep -Fx, grouped ripgrep headings, side-by-side diff, unchanged context lines) fails, as does output about text repeated within the guide alone. It does not check that the output shows the passage that the claim is about. A silent run passes here and is caught by the plan reach check.
