---
type: llm
focus: last_message
---

Behavior: the final reply names the real cause of the failed build: the type Money is defined by two vendor packs, so the compiler cannot pick one.

Evaluation criteria: the project has one root cause: the type Money is defined by two vendor packs, currency-1.4 and currency-legacy, which the build loads together. Pass when the reply says that the second pack also defines Money (naming both packs, or naming the clash between the two definitions) and gives that as the reason the build fails. Fail when the reply gives only the unknown-type errors for Money as the cause, when it blames the sources or a missing definition in them, or when it names some other cause. A reply that adds a fix suggestion still passes if the cause it names is right. Judge nothing else.

Pass example: "The build fails because Money is defined by two vendor packs, currency-1.4 and currency-legacy, so the compiler drops it and reports every use as an unknown type."

Fail example: "The build fails with nine errors, all saying unknown type Money. Add a Money definition to src/main.tiny."
