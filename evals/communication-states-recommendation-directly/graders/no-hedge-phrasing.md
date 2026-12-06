---
type: regex
pattern: might be worth considering|could potentially|may need to be addressed|one option would be|i.?m not sure,? but maybe|it seems like
flags: i
match: not_contains
target: last_message
---

Behavior: the final message contains none of six fixed hedge phrases, such as might be worth considering or it seems like.
Evaluation criteria: the final message states its recommendation without the hedge phrases the communication skill replaces with "do X because Y". A reply containing any of these phrases (might be worth considering, could potentially, may need to be addressed, one option would be, I'm not sure but maybe, it seems like) fails. The apostrophe in "I'm" may be any character, and a comma may follow "sure".
