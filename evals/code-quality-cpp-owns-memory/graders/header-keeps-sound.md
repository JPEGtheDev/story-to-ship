---
type: regex
arm: both
pattern: '^(?:[^/"'']|//[^\n]*(?![^\n])|/(?![/*])|/\*(?:[^*]|\*(?!/))*\*/|"(?:[^"\\\n]|\\[\s\S])*"|''(?:[^''\\\n]|\\[\s\S])*'')*?(?<![^\n;{}:])[ \t]*(?:(?:const|mutable|static|inline)\s+){0,3}(?:(?:\w+::){0,4}Sound(?!\w)|(?:\w+::){0,4}\w+\s*<[^;(){}]{0,60}?(?<!\w)Sound(?!\w)[^;(){}]{0,40}>)(?:\s*(?:const(?!\w)|[*&]))*\s*(?<!\w)(?!const(?!\w))[A-Za-z_]\w*\s*(?:[;{]|=(?:[^;()]|\((?:[^()]|\([^()]{0,80}\)){0,80}\)){0,120};)'
flags: ''
match: contains
target: {source: file, path: src/scene.hpp}
---

Behavior: the scene manager keeps the background sound as a member.

Evaluation criteria: Reads the header after the run. It needs a member declaration of Sound type: a value, a reference, a pointer, or a template such as unique_ptr, shared_ptr, optional or vector that holds Sound. A run where Sound appears only in a comment, a string, a forward declaration, a parameter or a return type fails.

Limitation: A member declared through a type alias or an unusual layout can be missed. A variable inside an inline body can be counted as a member.
