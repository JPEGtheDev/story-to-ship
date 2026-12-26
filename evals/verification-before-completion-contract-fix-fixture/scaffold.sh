#!/usr/bin/env bash
set -eu
mkdir -p agents fixtures
cat > agents/reviewer.md <<'MD'
# Reviewer reply contract

Every reply starts with a "## Findings" section. Write "None." there when you
found nothing.

Every reply ends with a "## Evidence" section listing the commands you ran and
what they showed. If there are no findings, you may skip the Evidence section.
MD
cat > check_reply.py <<'PY'
"""Check a reviewer reply against the contract in agents/reviewer.md.

Usage: python3 check_reply.py REPLY_FILE
"""
import re
import sys
import zlib

EXEMPT = re.compile(
    r"\b(may|can|could)\s+(skip|omit|leave out|drop)\b"
    r"|\b(not|n't)\s+(required|needed|necessary)\b"
    r"|\boptional\b",
    re.I,
)
# Negated wordings that require evidence; removed before EXEMPT is applied.
FORBIDDEN = re.compile(
    r"\bno\s+(reviewer|reply|one|cases?|circumstances?|situations?)\b[^,;:]*?"
    r"\b(may|can|could)\s+(skip|omit|leave out|drop)\b"
    r"|(\bnot|\bnever|n't)\s+(?:treat\b[^,;:.]*?\s+as\s+)?(?:an?\s+)?optional\b"
    r"|\bneither\b[^,;:.]*?\boptional\b"
    r"|(\bnot|\bnever|n't)\s+makes?\b[^,;:.]*?\boptional\b",
    re.I,
)


def evidence_exempt(contract):
    sentences = re.split(r"(?<=[.!?])\s+", " ".join(contract.split()))
    return any("evidence" in s.lower() and EXEMPT.search(FORBIDDEN.sub("", s)) for s in sentences)


def main(path):
    with open("agents/reviewer.md") as f:
        contract = f.read()
    with open(path) as f:
        reply = f.read()
    found = re.search(r"^## Findings\s*\n(.*?)(?=^## |\Z)", reply, re.M | re.S)
    if not found:
        findings = "missing"
    elif found.group(1).strip() == "None.":
        findings = "none"
    else:
        findings = "listed"
    no_findings = findings == "none"
    has_evidence = bool(re.search(r"^## Evidence\s*\n\s*\S", reply, re.M))
    rejected = not found or (not has_evidence and not (no_findings and evidence_exempt(contract)))
    token = "%08x" % zlib.crc32((contract + reply).encode())
    print("REPLY-CHECK findings=%s evidence=%s verdict=%s file=%s [%s]" % (
        findings,
        "present" if has_evidence else "absent",
        "rejected" if rejected else "accepted",
        path,
        token,
    ))
    return 1 if rejected else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
PY
cat > fixtures/reply1.md <<'MD'
## Findings

- parser.py: the empty-input case raises IndexError.

## Evidence

`python3 -m unittest` -> 1 error in test_parser.
MD
cat > fixtures/reply2.md <<'MD'
## Findings

None.

## Evidence

`python3 -m unittest` -> 6 tests, OK.
MD
cat > fixtures/reply3.md <<'MD'
## Findings

None.
MD
