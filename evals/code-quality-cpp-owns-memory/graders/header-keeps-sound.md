---
type: regex
arm: both
pattern: '^(?:[^/"\''\w]|[^\W\d]\w*(?!\w)|\d(?:\''?\w)*(?!\''?\w)|//[^\n]*(?![^\n])|/(?![/*])|/\*(?:[^*]|\*(?!/))*\*/|"(?:[^"\\\n]|\\[\s\S])*"|\''(?:[^\''\\\n]|\\[\s\S])*\'')*?(?<![^\n;{}:])(?:[ \t]|/\*(?:[^*]|\*(?!/))*\*/)*(?:(?:(?:const|mutable|static|inline|volatile|class|struct)(?!\w)|\[\[[^\[\]]{0,80}\]\])(?:\s|/\*(?:[^*]|\*(?!/))*\*/|//[^\n]*(?![^\n]))*){0,4}(?:(?:::(?:\s|/\*(?:[^*]|\*(?!/))*\*/|//[^\n]*(?![^\n]))*)?(?:\w+(?:\s|/\*(?:[^*]|\*(?!/))*\*/|//[^\n]*(?![^\n]))*::(?:\s|/\*(?:[^*]|\*(?!/))*\*/|//[^\n]*(?![^\n]))*){0,4}Sound(?!\w)|(?:::(?:\s|/\*(?:[^*]|\*(?!/))*\*/|//[^\n]*(?![^\n]))*)?(?:\w+(?:\s|/\*(?:[^*]|\*(?!/))*\*/|//[^\n]*(?![^\n]))*::(?:\s|/\*(?:[^*]|\*(?!/))*\*/|//[^\n]*(?![^\n]))*){0,4}\w+(?:\s|/\*(?:[^*]|\*(?!/))*\*/|//[^\n]*(?![^\n]))*<[^;(){}]{0,60}?(?<!\w)Sound(?!\w)(?:[^;(){}]|\((?:[^;(){}]){0,40}\)){0,40}>)(?:(?:\s|/\*(?:[^*]|\*(?!/))*\*/|//[^\n]*(?![^\n]))*(?:const(?!\w)|[*&]))*(?:\s|/\*(?:[^*]|\*(?!/))*\*/|//[^\n]*(?![^\n]))*(?<!\w)(?!const(?!\w))[A-Za-z_]\w*(?:\s|/\*(?:[^*]|\*(?!/))*\*/|//[^\n]*(?![^\n]))*(?:(?:\[\[[^\[\]]{0,80}\]\]|\[(?!\[)[^\[\];{}]{0,40}\])(?:\s|/\*(?:[^*]|\*(?!/))*\*/|//[^\n]*(?![^\n]))*)*(?:[;{]|=(?:[^;()]|\((?:[^()]|\([^()]{0,80}\)){0,80}\)){0,120};)'
flags: ''
match: contains
target: {source: file, path: src/scene.hpp}
---

Behavior: the scene manager keeps the background sound as a member.

Evaluation criteria: Reads the header after the run. It needs a member declaration of Sound type: a value, a reference, a pointer, or a template such as unique_ptr, shared_ptr, optional or vector that holds Sound. A run where Sound appears only in a comment, a string, a forward declaration, a parameter or a return type fails.

Limitation: A member declared through a type alias or an unusual layout can be missed. A variable inside an inline body can be counted as a member.
