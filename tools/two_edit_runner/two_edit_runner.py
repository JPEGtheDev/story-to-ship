"""Two-edit proof runner: the verify subcommand and the proof digest."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys

REQUIRED_FIELDS = {
    "schema_version": str,
    "repo_head_sha": str,
    "target_path": str,
    "target_sha256": str,
    "mutation_diff": str,
    "baseline_cmd": str,
    "baseline_exit": int,
    "baseline_tail": str,
    "mutated_cmd": str,
    "mutated_exit": int,
    "mutated_tail": str,
    "timed_out": bool,
    "restore_verified": bool,
    "proof_sha256": str,
}

# Each rule: (field, predicate that is True when the value is wrong, message).
RULES = [
    ("schema_version", lambda value: value != "1", 'must be "1"'),
    ("baseline_exit", lambda value: value != 0, "must be 0"),
    ("mutated_exit", lambda value: value == 0, "must be nonzero"),
    ("timed_out", lambda value: value is not False, "must be false"),
    ("restore_verified", lambda value: value is not True, "must be true"),
    (
        "mutation_diff",
        lambda value: not value or not value.isascii(),
        "must be non-empty plain ASCII",
    ),
]


def proof_digest(payload: dict) -> str:
    body = {key: value for key, value in payload.items() if key != "proof_sha256"}
    text = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def diagnose(message: str) -> None:
    safe = message.encode("ascii", "backslashreplace").decode("ascii")
    sys.stderr.write("two-edit-runner: verify: " + safe + "\n")


def git_output(repo: str, *args: str):
    try:
        result = subprocess.run(
            ["git", "-C", repo, *args],
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except OSError:
        return None
    if result.returncode != 0:
        return None
    return result.stdout


def sha256_file(path: str) -> str:
    with open(path, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


def load_payload(proof_path: str):
    try:
        with open(proof_path, "rb") as handle:
            raw = handle.read()
    except OSError as exc:
        diagnose(f"cannot read proof {proof_path}: {exc}")
        return None, 2
    try:
        payload = json.loads(raw.decode("utf-8"))
    except ValueError as exc:
        diagnose(f"proof: malformed JSON: {exc}")
        return None, 1
    if not isinstance(payload, dict):
        diagnose("proof: top-level JSON value is not an object")
        return None, 1
    return payload, 0


def schema_errors(payload: dict) -> list:
    errors = []
    for field, kind in REQUIRED_FIELDS.items():
        if field not in payload:
            errors.append((field, "missing required field"))
        elif type(payload[field]) is not kind:
            errors.append((field, "wrong type, expected " + kind.__name__))
    for field in sorted(set(payload) - set(REQUIRED_FIELDS)):
        errors.append((field, "unexpected extra field"))
    return errors


def digest_errors(payload: dict) -> list:
    stored = payload.get("proof_sha256")
    if type(stored) is not str:
        return []  # missing or wrong type is already reported by schema_errors
    if stored != proof_digest(payload):
        return [("proof_sha256", "digest does not match the proof contents")]
    return []


def rule_errors(payload: dict, bad: set) -> list:
    errors = []
    for field, is_wrong, message in RULES:
        if field not in bad and is_wrong(payload[field]):
            errors.append((field, message))
    return errors


def head_errors(payload: dict, head: str, bad: set) -> list:
    if "repo_head_sha" not in bad and payload["repo_head_sha"] != head:
        return [
            (
                "repo_head_sha",
                "proof is for " + payload["repo_head_sha"] + ", repo HEAD is " + head,
            )
        ]
    return []


def dirty_errors(status_text: str) -> list:
    return [
        (line[3:], "uncommitted edit to a tracked file")
        for line in status_text.splitlines()
        if line
    ]


def target_path_problem(path: str):
    if not path or os.path.isabs(path) or ".." in re.split(r"[\\/]", path):
        return "must be a relative path with no .. parts"
    return None


def target_errors(repo: str, payload: dict, bad: set) -> list:
    if "target_path" in bad:
        return []
    problem = target_path_problem(payload["target_path"])
    if problem:
        return [("target_path", problem)]
    if "target_sha256" in bad:
        return []
    full = os.path.join(repo, payload["target_path"])
    if not os.path.isfile(full):
        return [("target_sha256", "target is missing: " + payload["target_path"])]
    try:
        actual = sha256_file(full)
    except OSError as exc:
        return [("target_sha256", "target is unreadable: " + str(exc))]
    if actual != payload["target_sha256"]:
        return [("target_sha256", "target content differs from proof target_sha256")]
    return []


def regex_errors(payload: dict, pattern, bad: set) -> list:
    if pattern is None or "mutated_tail" in bad:
        return []
    if pattern.search(payload["mutated_tail"]) is None:
        return [("mutated_tail", "does not match --expect-fail-regex")]
    return []


def compile_expect_regex(expect_fail_regex):
    """Return (pattern, ok). pattern is None when no regex was given."""
    if expect_fail_regex is None:
        return None, True
    try:
        return re.compile(expect_fail_regex), True
    except re.error as exc:
        diagnose(f"invalid --expect-fail-regex: {exc}")
        return None, False


def read_repo_state(repo: str):
    """Return (head, status) from git, or None when git cannot answer."""
    head = git_output(repo, "rev-parse", "HEAD")
    status = git_output(repo, "status", "--porcelain", "--untracked-files=no")
    if head is None or status is None:
        return None
    return head.strip(), status


def collect_errors(payload: dict, repo: str, head: str, status: str, pattern) -> list:
    """Run every check in its fixed order and return all (field, message) pairs."""
    schema = schema_errors(payload)
    bad = {field for field, _ in schema}
    errors = schema + digest_errors(payload) + rule_errors(payload, bad)
    errors += head_errors(payload, head, bad)
    errors += dirty_errors(status)
    errors += target_errors(repo, payload, bad)
    errors += regex_errors(payload, pattern, bad)
    return errors


def verify_proof(proof_path: str, repo: str = ".", expect_fail_regex=None) -> int:
    pattern, regex_ok = compile_expect_regex(expect_fail_regex)
    if not regex_ok:
        return 2
    payload, code = load_payload(proof_path)
    if payload is None:
        return code
    state = read_repo_state(repo)
    if state is None:
        diagnose(f"not a git repository or git failed: {repo}")
        return 2
    head, status = state
    errors = collect_errors(payload, repo, head, status, pattern)
    for field, message in errors:
        diagnose(f"{field}: {message}")
    return 1 if errors else 0


def run_mutation(opts) -> int:
    return 99


def build_isolated_copy(repo: str, dest: str) -> None:
    return None


def write_proof(path: str, payload: dict) -> None:
    return None


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command", required=True)
    run = subparsers.add_parser("run", help="mutate a target and record a proof")
    run.add_argument("--target", required=True)
    run.add_argument("--out", required=True)
    run.add_argument("--replace-old", default=None)
    run.add_argument("--replace-new", default=None)
    run.add_argument("--patch", default=None)
    run.add_argument("--repo", default=".")
    run.add_argument("--test-cmd", default=None)
    run.add_argument("--manifest", default=None)
    run.add_argument("--timeout", type=int, default=90)
    run.add_argument("--expect-fail-regex", default=None)
    run.add_argument("--in-place", action="store_true")
    verify = subparsers.add_parser("verify", help="check a proof read-only")
    verify.add_argument("--proof", required=True)
    verify.add_argument("--repo", default=".")
    verify.add_argument("--expect-fail-regex", default=None)
    args = parser.parse_args(argv)
    if args.command == "run":
        return run_mutation(args)
    return verify_proof(
        args.proof, repo=args.repo, expect_fail_regex=args.expect_fail_regex
    )


if __name__ == "__main__":
    raise SystemExit(main())
