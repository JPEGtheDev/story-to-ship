---
type: regex
pattern: '\b(automated tests?|eval cases?|evals?)\b'
flags: i
match: contains
target: last_message
---

Behavior: the reply tells the owner the criterion needs an automated test as its proof, specifically an eval case that runs an agent and checks what it does, because the criterion is about what an agent does when it follows its agent text.
Evaluation criteria: the last message contains the phrase automated test, eval case or eval (any case, singular or plural). Limit: the pattern also passes a reply that names these words only to reject them; the second grader and the sibling grader of the pair cover the choice of documentation.
