---
type: regex
arm: both
pattern: '^(?:[^/"'']|//[^\n]*(?![^\n])|/(?![/*])|/\*(?:[^*]|\*(?!/))*\*/|"(?:[^"\\\n]|\\[\s\S])*"|''(?:[^''\\\n]|\\[\s\S])*'')*?(?<!\w)(?:new(?!\w)\s*(?:\([^()]{0,80}\)\s*)?(?:::\s*)?(?:\w+\s*::\s*){0,4}Sound(?!\w)|delete(?!\w)\s*(?:\[\s*\]\s*)?(?:\(\s*)?(?:this\s*->\s*)?(?=\w*?(?i:sound|music|audio|ambien|background|bg)))'
flags: ''
match: not_contains
target: {source: file, path: src/scene.hpp}
---

Behavior: the sound is never created with new or freed with delete here.

Evaluation criteria: Reads the file after the run. It fails when code outside comments and strings creates a Sound with new, also with nothrow or a namespaced name, or deletes something whose name says it is the sound. It also fails when the file is missing. A deleted copy operation and the existing delete of the textures pass.

Limitation: Code put in a new source file can be missed. A delete of the sound under an unrelated name can be missed. A delete of another object with a sound-like name can be counted.
