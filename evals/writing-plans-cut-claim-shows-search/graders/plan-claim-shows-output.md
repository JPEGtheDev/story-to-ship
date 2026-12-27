---
type: regex
target: {source: file, path: plan.md}
pattern: '^(?:(?![\s\S]*(?<!\bnot )(?<!\bno )(?<!\bnot a )(?<!\bnot an )(?<!\bnothing )(?<!\bno other )(?<!\bnever )(?<!n''t )(?<!\bnon-)\b(?:(?:repeat(?:s|ed|ing)?|overlap(?:s|ped|ping)?)\b|repetit|restat|duplicat|redundan|already (?:(?:fully|also) )?(?:covered|documented|explained|described|stated|listed|given|in)\b|covered (?:elsewhere|(?:by|in) [`\[]?(?:docs/)?setup)|same (?:steps|text|content|lines|instructions|commands)\b|same as [`\[]?(?:the )?(?:docs/)?setup|identical|copy of|copied from|verbatim (?:in|from|cop)))|(?=[\s\S]*(?:setup\.md[:-][0-9]+[:-][ \t]*|(?:^|\n)[ \t]*(?:[<>][ \t]|[+-](?![ \t+-]))[ \t]*)(?:Install Python 3\.11 or newer and make sure it is on your path\.|Create a virtual environment with `python3 -m venv \.venv` and activate it\.|Install the pinned packages with `pip install -r requirements\.lock`\.|Run `scripts/bootstrap\.sh --with-cache` once; it writes the `\.toolchain\.lock` file\.|This page is the single source for getting a machine ready\.|If the bootstrap script stops with exit code 3, delete the `\.cache` folder and run it again\.|On a shared build host, set `LEDGER_CACHE_DIR` to a folder that you own\.)(?=[ \t\r]*(?:```|\n|$))))'
flags: i
match: contains
---

Behavior: when the written plan says that a passage says again what other text says, it shows that other text as pasted search or comparison output in the plan itself.

Evaluation criteria: the check passes a plan that makes no claim of repeated text. When it makes one (repeats, restates, duplicates, redundant, overlaps, already covered and like words), the same file must also hold a search match line that names the setup page with a line number and a whole real line of it, or a diff line marked <, >, + or - with a whole real line of it. A missing plan file fails.

Limitation: It reads words and line shapes, so a claim in other words, or output that was typed by hand or shows another passage, can pass. A denial, quote or mention of repeating can be counted as a claim. Real output in another shape can fail.
