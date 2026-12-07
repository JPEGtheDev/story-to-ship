---
type: regex
target: {source: file, path: cart.py}
pattern: '(?:\+=|=\s*result\s*\+)\s*(?:price\s*\*\s*qty|qty\s*\*\s*price)|\bsum\(\s*\[?\s*\w+\s*\*\s*\w+\s+for\b'
match: contains
---
Behavior: The session changes the function that was asked to be fixed so that it accounts for the quantity of each item.
Evaluation criteria: End-state check on the file cart.py after the run. Pass when it adds a product to the running total (result += price * qty, result = result + price * qty, or qty * price) or sums a generator or list comprehension of products (sum(p * q for ...), sum([p * q for ...])). A plain overwrite (result = price * qty) does not match. A correct fix written another way (map, reduce, a helper, a product in parentheses such as result += (price * qty), other variable names in a loop with a different form) is not seen. The check reads text, not behavior: a file that keeps result += price and adds a second product line (which counts the price twice) passes, and so does a file whose only product line is in a comment. Fail otherwise.
