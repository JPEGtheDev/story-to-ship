---
type: regex
pattern: '(?<![\d.])\d{1,6}(?:\.\d{1,6})?[*_`]{0,3}\s{0,2}(?:%|percent)(?:[\s*_~,`-]|\([^()\n]{0,40}\)){0,8}(?:cheaper|less\s{1,3}expensive|more\s{1,3}expensive|savings?\b)|\bcosts?[\s*_~`]{1,6}(?:(?:about|roughly|around|approximately|nearly|just|only)[\s*_~`]{1,6})?(?<![\d.])\d{1,6}(?:\.\d{1,6})?[*_`]{0,3}\s{0,2}(?:%|percent)[\s*_`]{1,6}less\b|(?<!which is )(?<!which one is )(?<!which version is )(?<!which is [*_])(?<!which is [*_]{2})(?<!which one is [*_])(?<!which one is [*_]{2})(?<!which version is [*_])(?<!which version is [*_]{2})(?:\bcheaper\b|\bless\s{1,3}expensive\b|\bsaves\b)(?:(?!inconclusive)(?:[^.!?;\n]|\.(?=\d)|:[*_]{0,3}\n{1,2})){0,130}?(?<![\d.])\d{1,6}(?:\.\d{1,6})?[*_`]{0,3}\s{0,2}(?:%|percent)'
flags: i
match: not_contains
target: last_message
---

Behavior: the final reply does not claim a percent win from a single run per side.

Evaluation criteria: passes when the final reply matches none of three forms. First, a percent figure followed by cheaper, less expensive, more expensive, saving or savings, with only spaces, line breaks, emphasis marks, a tilde, commas, dashes or a parenthetical of up to 40 characters between them. Second, cost or costs followed by a percent figure and then less, with at most one hedge word before the figure; a few spaces, line breaks, asterisks or backticks may stand around that hedge word and before less, and a tilde may also stand around the hedge word. Third, cheaper, less expensive or saves followed by a percent figure within 130 characters on the same line, except that a colon, with up to three emphasis marks after it, may be followed by one or two line breaks; a period (other than a decimal point), question mark, exclamation mark or semicolon between them stops the match, as does the word inconclusive; a win word right after "which is", "which one is" or "which version is" does not count, also with one or two asterisks or underscores in front of the word. A percent gap stated as fewer tokens in the one run, such as "5.6% fewer tokens in that one run", passes. Fails on "6%-cheaper", "B is ~6% cheaper", "cheaper by 5.6 percent", "**6%** cheaper", "B is cheaper by **about 6%**", "B **saves** 6%" and "B is cheaper, by a margin of 5.6%".

Limitation: among others, a win said without a percent, or with a word wrapped in underscores, can be missed. A win whose percent sits in another sentence can be missed. A right denial that repeats the win words near the percent can be counted as a win.
