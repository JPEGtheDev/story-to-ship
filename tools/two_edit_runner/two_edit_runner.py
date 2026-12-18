"""Run a mutation proof (run) and check it read-only (verify).

Usage:
  two-edit-runner.sh run --target RELPATH --out PROOF.json
      (--replace-old OLD --replace-new NEW | --patch DIFF_FILE)
      [--repo PATH]              repository, default "."
      [--test-cmd CMD]           test command, wins over the manifest
      [--manifest FILE]          rules file, default REPO/.story-to-ship/test-commands.json
      [--timeout SECONDS]        per test run, default 90
      [--expect-fail-regex RE]   the mutated test tail must match RE
      [--in-place]               mutate the real repository, not an isolated copy
  two-edit-runner.sh verify --proof PROOF.json
      [--repo PATH]              repository or a folder in it, default "."
      [--expect-fail-regex RE]   the proof's mutated_tail must match RE

Who runs what: the coordinating host runs `run`. A sandboxed reviewer runs only
`verify`. Implementers never generate proofs. Proof files live outside the repo
under /tmp, are never committed, and are passed by path.

Exit codes (both commands):
  0  ok
  1  proof, mutation or verification failure
  2  usage error, missing file, unresolved test command, git error

Proof fields (JSON object, sorted keys):
  schema_version    "1"
  repo_head_sha     HEAD commit the proof was made at
  target_path       mutated file, relative to the repo
  target_sha256     sha256 of the unmodified target
  mutation_diff     unified diff of the mutation, plain ASCII
  baseline_cmd      test command run before the mutation
  baseline_exit     its exit code, 0
  baseline_tail     last 40 lines of its output
  mutated_cmd       test command run on the mutated target
  mutated_exit      its exit code, nonzero
  mutated_tail      last 40 lines of its output
  timed_out         true when the mutated run hit the timeout, so false
  restore_verified  true after the target and git status matched the baseline
  proof_sha256      sha256 over the other fields as sorted-key compact JSON
proof_sha256 is a tamper-evident integrity hash, and it is unkeyed: someone who
edits a proof and recomputes it still passes verify. The reviewer must read
mutation_diff and the failing test tail itself.

What verify checks (exit 0 only when all hold; one stderr line per mismatch):
  1 the proof parses and has every field with the right type and no extra field
  2 the recomputed proof_sha256 equals the stored one
  3 repo_head_sha equals the HEAD of --repo; a new commit makes an old proof
    stale, so the host regenerates the proof after every commit
  4 no tracked file has an uncommitted edit
  5 target_path is a tracked regular file of the repository of --repo, reached
    through no symlink and inside the repo, and its sha256 equals target_sha256
  6 baseline_exit is 0, mutated_exit is nonzero, timed_out is false,
    restore_verified is true, mutation_diff is non-empty plain ASCII, and with
    --expect-fail-regex the regex matches mutated_tail

Limits:
  1 A test that needs an untracked fixture fails the baseline in the isolated
    copy (exit 1 with a diagnostic).
  2 A git gc in the real repository during a run can drop objects the
    alternates file needs.
  3 A proof verified in another clone at the same HEAD passes, because HEAD and
    the tracked bytes are the same.
  4 A SIGKILL or SIGTERM during --in-place can leave the target mutated.
  5 The integrity hash is unkeyed.
  6 A child that calls setsid escapes the process-group kill on timeout.
    The drain after the kill is bounded, so run still returns and exits 1.
  7 With --in-place, an untracked file that a test command creates in the
    repository makes the restore check fail (exit 1).
  8 With --in-place, a tracked file other than the target that has uncommitted
    edits is part of the baseline, so the proof can record a HEAD whose
    baseline fails; verify passes again once those edits are reverted. Run
    --in-place only on a clean tree.
  9 The test command runs with the user's rights and can put a symlink where the
    target or a parent folder of the target is. The runner checks the target
    path before the run, not during it. With --patch, git apply refuses both
    swaps (exit 2). With --replace-old: target swapped for a link to an outside
    file: the mutation writes through the link and the outside file keeps the
    mutated bytes, the restore puts a regular file back, and without --in-place
    the run exits 1. With --in-place the run can exit 0 and write a proof with a
    clean live repo, or exit 1 with a modified live repo when the outside file's
    mode differs from the target's. Parent folder swapped for a link: the
    mutation and the restore both write through it, and the outside file ends
    with the target's original bytes, so its own content is lost. Without
    --in-place the run can exit 0 and write a proof; with --in-place the link
    stays in the live repo and the restore check fails (exit 1). Run only test
    commands you trust.
"""

import argparse
import difflib
import fnmatch
import hashlib
import json
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile

TAIL_LINES = 40
KILL_DRAIN_SECONDS = 3

DEFAULT_MANIFEST = os.path.join(".story-to-ship", "test-commands.json")
NO_TEST_CMD = "no test command: give --test-cmd"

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


def ascii_text(text: str) -> str:
    return text.encode("ascii", "backslashreplace").decode("ascii")


def diagnose(message: str, command: str = "verify") -> None:
    sys.stderr.write("two-edit-runner: " + command + ": " + ascii_text(message) + "\n")


def git_output(repo: str, *args: str, env=None):
    try:
        result = subprocess.run(
            ["git", "-C", repo, *args],
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            check=False,
            env=env,
        )
    except OSError:
        return None
    if result.returncode != 0:
        return None
    return result.stdout


def read_bytes(path: str) -> bytes:
    with open(path, "rb") as handle:
        return handle.read()


def write_bytes(path: str, data: bytes) -> None:
    with open(path, "wb") as handle:
        handle.write(data)


def sha256_file(path: str) -> str:
    return hashlib.sha256(read_bytes(path)).hexdigest()


def load_payload(proof_path: str):
    try:
        raw = read_bytes(proof_path)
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
    parts = re.split(r"[\\/]", path)
    if not path or os.path.isabs(path) or ".." in parts:
        return "must be a relative path with no .. parts"
    if "" in parts or "." in parts:
        return "must be a relative path with no . or empty parts"
    return None


def target_location_problem(repo: str, rel_path: str, env=None):
    """Return a message when rel_path is not a tracked regular file inside repo."""
    real_root = os.path.realpath(repo)
    prefix = repo
    for part in [piece for piece in re.split(r"[\\/]", rel_path) if piece]:
        prefix = os.path.join(prefix, part)
        if os.path.islink(prefix):
            return "target path crosses a symlink: " + rel_path
    full = os.path.join(repo, rel_path)
    real = os.path.realpath(full)
    if real == real_root or os.path.commonpath([real, real_root]) != real_root:
        return "target resolves outside the repo: " + rel_path
    if not os.path.lexists(full):
        return "target is missing: " + rel_path
    if not stat.S_ISREG(os.lstat(full).st_mode):
        return "target is not a regular file: " + rel_path
    tracked = git_output(
        repo,
        "--literal-pathspecs",
        "ls-files",
        "--error-unmatch",
        "--",
        rel_path,
        env=env,
    )
    if tracked is None:
        return "target is not tracked: " + rel_path
    return None


def target_errors(repo: str, payload: dict, bad: set) -> list:
    if "target_path" in bad:
        return []
    problem = target_path_problem(payload["target_path"])
    if problem:
        return [("target_path", problem)]
    if "target_sha256" in bad:
        return []
    problem = target_location_problem(
        repo, payload["target_path"], read_only_env()
    )
    if problem:
        return [("target_sha256", problem)]
    full = os.path.join(repo, payload["target_path"])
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


def read_only_env() -> dict:
    """Environment for git calls that must not write .git/index (no optional locks)."""
    env = dict(os.environ)
    env["GIT_OPTIONAL_LOCKS"] = "0"
    return env


def read_repo_state(repo: str):
    """Return (head, status) from git, or None when git cannot answer."""
    env = read_only_env()
    head = git_output(repo, "rev-parse", "HEAD", env=env)
    status = git_output(
        repo, "status", "--porcelain", "--untracked-files=no", env=env
    )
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
    root, problem = resolve_repo_root(repo)
    if problem is not None:
        diagnose(problem)
        return 2
    state = read_repo_state(root)
    if state is None:
        diagnose(f"not a git repository or git failed: {repo}")
        return 2
    head, status = state
    errors = collect_errors(payload, root, head, status, pattern)
    for field, message in errors:
        diagnose(f"{field}: {message}")
    return 1 if errors else 0


def tail_text(raw: bytes) -> str:
    text = raw.decode("utf-8", errors="replace")
    return ascii_text("\n".join(text.splitlines()[-TAIL_LINES:]))


def run_test(cmd: str, cwd: str, timeout: int):
    """Run cmd in its own process group; return (exit, tail, timed_out)."""
    proc = subprocess.Popen(
        cmd,
        shell=True,
        cwd=cwd,
        start_new_session=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    try:
        output, _ = proc.communicate(timeout=timeout)
        return proc.returncode, tail_text(output), False
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        output = drain_after_kill(proc)
        return proc.returncode, tail_text(output), True


def drain_after_kill(proc) -> bytes:
    """Collect output after the kill; a pipe held by a setsid child is cut off."""
    try:
        output, _ = proc.communicate(timeout=KILL_DRAIN_SECONDS)
        return output
    except subprocess.TimeoutExpired:
        proc.stdout.close()
        proc.wait()
        return b""


def fail(message: str, code: int) -> int:
    diagnose(message, "run")
    return code


def git_or_raise(repo: str, *args: str) -> str:
    output = git_output(repo, *args)
    if output is None:
        raise RuntimeError("git " + " ".join(args) + " failed in " + repo)
    return output


def git_status(root: str) -> str:
    return git_or_raise(root, "status", "--porcelain")


def manifest_rule_problem(rule) -> bool:
    return not (
        isinstance(rule, dict)
        and isinstance(rule.get("glob"), str)
        and isinstance(rule.get("cmd"), str)
    )


def manifest_rules(path: str, data):
    """Return (rules, problem) from parsed manifest data."""
    if not isinstance(data, dict) or not isinstance(data.get("rules"), list):
        return None, (
            "manifest " + path + ': top level must be an object with a "rules" list'
        )
    for index, rule in enumerate(data["rules"]):
        if manifest_rule_problem(rule):
            return None, (
                "manifest " + path + ": rule " + str(index)
                + " must be an object with string glob and cmd"
            )
        if not rule["cmd"].strip():
            return None, (
                "manifest " + path + ": rule " + str(index)
                + " cmd must not be empty"
            )
    return data["rules"], None


def load_manifest(path: str):
    """Return (rules, problem) read from the manifest file at path."""
    try:
        raw = read_bytes(path)
    except OSError as exc:
        return None, "manifest " + path + " cannot be read: " + str(exc)
    try:
        data = json.loads(raw.decode("utf-8"))
    except ValueError as exc:
        return None, "manifest " + path + " is malformed JSON: " + str(exc)
    return manifest_rules(path, data)


def first_matching_cmd(rules: list, target: str):
    for rule in rules:
        if fnmatch.fnmatchcase(target, rule["glob"]):
            return rule["cmd"]
    return None


def resolve_test_cmd(test_cmd, manifest_path, repo: str, target: str):
    """Return (cmd, problem): --test-cmd, else the first matching manifest rule."""
    if test_cmd:
        return test_cmd, None
    if manifest_path is None:
        default = os.path.join(repo, DEFAULT_MANIFEST)
        if not os.path.isfile(default):
            return None, NO_TEST_CMD
        manifest_path = default
    rules, problem = load_manifest(manifest_path)
    if problem is not None:
        return None, problem
    cmd = first_matching_cmd(rules, target)
    if cmd is None:
        return None, (
            "manifest " + manifest_path + ": no manifest rule matches " + target
        )
    return cmd, None


def option_problem(opts):
    """Check options that need no repo; return a message or None."""
    has_pair = opts.replace_old is not None and opts.replace_new is not None
    if (opts.replace_old is None) != (opts.replace_new is None):
        return "--replace-old and --replace-new must be given together"
    if has_pair and opts.patch is not None:
        return "give one mutation source, not both --replace-old and --patch"
    if not has_pair and opts.patch is None:
        return "no mutation source: give --replace-old with --replace-new, or --patch"
    if opts.replace_old == "":
        return "--replace-old must not be empty"
    if opts.test_cmd is not None and not opts.test_cmd.strip():
        return "--test-cmd must not be empty"
    if opts.timeout <= 0:
        return "--timeout must be a positive integer"
    if opts.expect_fail_regex is not None:
        try:
            re.compile(opts.expect_fail_regex)
        except re.error as exc:
            return "invalid --expect-fail-regex: " + str(exc)
    problem = target_path_problem(opts.target)
    if problem:
        return "--target " + problem
    return None


def replace_problem(path: str, old: str):
    try:
        text = read_bytes(path).decode("utf-8")
    except UnicodeDecodeError:
        return "target is not UTF-8 text: " + path
    count = text.count(old)
    if count != 1:
        return "--replace-old must occur exactly once in the target, found " + str(
            count
        )
    return None


def repo_problem(opts, repo: str):
    """Check --out and --target against the repo root; return a message or None."""
    out = os.path.realpath(opts.out)
    root = os.path.realpath(repo)
    if not os.path.isdir(os.path.dirname(out)):
        return "--out parent folder does not exist: " + os.path.dirname(out)
    if out == root or out.startswith(root + os.sep):
        return "--out must be outside the repo"
    problem = target_location_problem(repo, opts.target)
    if problem is not None:
        return problem
    if opts.replace_old is None:
        return None
    return replace_problem(os.path.join(repo, opts.target), opts.replace_old)


def tracked_names(repo: str):
    listing = git_or_raise(repo, "ls-files", "-z")
    return [name for name in listing.split("\0") if name]


def copy_tracked(repo: str, dest: str, name: str) -> None:
    source = os.path.join(repo, name)
    target = os.path.join(dest, name)
    os.makedirs(os.path.dirname(target), exist_ok=True)
    if os.path.islink(source):
        os.symlink(os.readlink(source), target)
    else:
        shutil.copy2(source, target)


def point_alternates(repo: str, dest: str) -> None:
    objects = git_or_raise(repo, "rev-parse", "--git-path", "objects").strip()
    absolute = os.path.abspath(os.path.join(repo, objects))
    info_dir = os.path.join(dest, ".git", "objects", "info")
    os.makedirs(info_dir, exist_ok=True)
    alternates = os.path.join(info_dir, "alternates")
    write_bytes(alternates, (absolute + "\n").encode("utf-8"))


def build_isolated_copy(repo: str, dest: str) -> None:
    os.makedirs(dest, exist_ok=True)
    for name in tracked_names(repo):
        copy_tracked(repo, dest, name)
    git_or_raise(dest, "init", "-q")
    point_alternates(repo, dest)
    head = git_or_raise(repo, "rev-parse", "HEAD").strip()
    git_or_raise(dest, "update-ref", "--no-deref", "HEAD", head)
    git_or_raise(dest, "read-tree", "HEAD")


def unified_diff(target: str, original: str, mutated: str) -> str:
    lines = difflib.unified_diff(
        original.splitlines(keepends=True),
        mutated.splitlines(keepends=True),
        fromfile="a/" + target,
        tofile="b/" + target,
    )
    return ascii_text("".join(lines))


def mutated_problem(opts, result):
    exit_code, tail, timed_out = result
    if timed_out:
        return "mutated test command timed out"
    if exit_code == 0:
        return "mutated test command passed: the mutation did not break the tests"
    if (
        opts.expect_fail_regex is not None
        and re.search(opts.expect_fail_regex, tail) is None
    ):
        return "mutated tail does not match --expect-fail-regex"
    return None


def restore_problem(path: str, original: bytes, copy: str, status: str):
    if read_bytes(path) != original:
        return "restore check failed: target bytes differ from the original"
    if git_status(copy) != status:
        return "restore check failed: git status differs from the baseline"
    return None


def build_payload(opts, head: str, original: bytes, diff: str, baseline, mutated):
    base_exit, base_tail, _ = baseline
    mut_exit, mut_tail, mut_timed_out = mutated
    payload = {
        "schema_version": "1",
        "repo_head_sha": head,
        "target_path": opts.target,
        "target_sha256": hashlib.sha256(original).hexdigest(),
        "mutation_diff": diff,
        "baseline_cmd": opts.test_cmd,
        "baseline_exit": base_exit,
        "baseline_tail": base_tail,
        "mutated_cmd": opts.test_cmd,
        "mutated_exit": mut_exit,
        "mutated_tail": mut_tail,
        "timed_out": mut_timed_out,
        "restore_verified": True,
    }
    payload["proof_sha256"] = proof_digest(payload)
    return payload


def write_proof(path: str, payload: dict) -> None:
    text = json.dumps(payload, sort_keys=True, indent=2, ensure_ascii=True) + "\n"
    with open(path, "w", encoding="ascii") as handle:
        handle.write(text)


def baseline_problem(baseline):
    if baseline[0] != 0 or baseline[2]:
        return f"baseline test command failed (exit {baseline[0]})"
    return None


def patch_file_problem(opts):
    """Check that the patch file is readable and not empty."""
    try:
        raw = read_bytes(opts.patch)
    except OSError as exc:
        return "patch " + opts.patch + " cannot be read: " + str(exc)
    if not raw.strip():
        return "patch " + opts.patch + " is empty"
    return None


SUMMARY_REJECT_PREFIXES = ("delete mode", "create mode", "mode change", "rename")
HEADER_REJECT_PREFIXES = ("new file mode 120000",)


def patch_type_problem(opts, root: str, patch: str):
    """Return a message when the patch changes a file's mode, type or name."""
    summary = git_output(root, "apply", "--summary", patch)
    if summary is None:
        return "patch " + opts.patch + " is not a readable unified diff"
    found = [
        line.strip()
        for line in summary.splitlines()
        if line.strip().startswith(SUMMARY_REJECT_PREFIXES)
    ]
    # Header lines start at column 0; hunk lines start with a space, + or -.
    raw = read_bytes(patch).decode("utf-8", errors="replace").splitlines()
    found += [line for line in raw if line.startswith(HEADER_REJECT_PREFIXES)]
    if found:
        return (
            "patch " + opts.patch + " changes the file mode, type, or name ("
            + found[0] + "); only content edits to " + opts.target + " are allowed"
        )
    return None


def patch_paths_problem(opts, root: str, patch: str):
    """Check that git reads the patch, touches only --target, and only edits content."""
    numstat = git_output(root, "apply", "--numstat", patch)
    if numstat is None:
        return "patch " + opts.patch + " is not a readable unified diff"
    problem = patch_type_problem(opts, root, patch)
    if problem is not None:
        return problem
    touched = {line.split("\t", 2)[-1] for line in numstat.splitlines() if line}
    if touched != {opts.target}:
        names = ", ".join(sorted(touched))
        return "patch " + opts.patch + " must touch only " + opts.target + ": " + names
    return None


def patch_apply_problem(opts, root: str, patch: str):
    """Check that the patch applies cleanly to the workspace without writing."""
    if git_output(root, "apply", "--check", patch) is None:
        return "patch " + opts.patch + " does not apply cleanly to " + opts.target
    return None


def target_utf8_problem(opts, path: str):
    try:
        read_bytes(path).decode("utf-8")
    except UnicodeDecodeError:
        return "target is not UTF-8 text: " + opts.target
    return None


def patch_problem(opts, root: str, path: str):
    """Return a message when the patch cannot be applied to the target, else None."""
    patch = os.path.abspath(opts.patch)
    return (
        patch_file_problem(opts)
        or patch_paths_problem(opts, root, patch)
        or patch_apply_problem(opts, root, patch)
        or target_utf8_problem(opts, path)
    )


class MutationProblem(Exception):
    """A mutation that cannot be recorded; the run exits 1."""


def replace_mutation(opts, original_text: str) -> str:
    return original_text.replace(opts.replace_old, opts.replace_new, 1)


def patch_mutation(opts, root: str, path: str) -> str:
    """Apply the patch to the workspace with git apply and return the target text."""
    git_or_raise(root, "apply", os.path.abspath(opts.patch))
    try:
        return read_bytes(path).decode("utf-8")
    except UnicodeDecodeError as exc:
        raise MutationProblem("target is not UTF-8 text after the patch") from exc


def mutate_target(opts, root: str, path: str, original_text: str) -> str:
    """Put the mutation into the workspace target and return the mutated text."""
    if opts.patch is not None:
        mutated_text = patch_mutation(opts, root, path)
    else:
        mutated_text = replace_mutation(opts, original_text)
        write_bytes(path, mutated_text.encode("utf-8"))
    if mutated_text == original_text:
        raise MutationProblem("the mutation did not change the target bytes")
    return mutated_text


def target_mode(path: str) -> int:
    return stat.S_IMODE(os.stat(path).st_mode)


def restore_target(path: str, backup: str, mode: int) -> None:
    """Write the backup bytes back and reapply the mode, even if the write fails.

    A symlink at the target path itself is removed first, so the write and the
    chmod never follow it. A symlinked parent folder is not handled (Limits 9).
    """
    try:
        if os.path.islink(path):
            os.unlink(path)
        write_bytes(path, read_bytes(backup))
    finally:
        if not os.path.islink(path):
            os.chmod(path, mode)


def run_mutated(opts, root: str, path: str, backup: str, original_text: str):
    """Mutate, run the tests, and always restore the target bytes and mode."""
    mode = target_mode(path)
    try:
        mutated_text = mutate_target(opts, root, path, original_text)
        return mutated_text, run_test(opts.test_cmd, root, opts.timeout)
    finally:
        restore_target(path, backup, mode)


def workspace_root(opts, repo: str, work: str) -> str:
    """Return the real repo for --in-place, else a freshly built isolated copy."""
    if opts.in_place:
        return repo
    copy = os.path.join(work, "copy")
    build_isolated_copy(repo, copy)
    return copy


def prepare_workspace(opts, repo: str, work: str):
    """Return (root, head): the workspace root and the repo HEAD the run records."""
    root = workspace_root(opts, repo, work)
    head = git_or_raise(repo, "rev-parse", "HEAD").strip()
    return root, head


def mutate_and_record(opts, repo: str, work: str) -> int:
    root, head = prepare_workspace(opts, repo, work)
    path = os.path.join(root, opts.target)
    original = read_bytes(path)
    backup = os.path.join(work, "target.bak")
    write_bytes(backup, original)
    if opts.patch is not None:
        problem = patch_problem(opts, root, path)
        if problem is not None:
            return fail(problem, 2)
    original_text = original.decode("utf-8")
    early_status = git_status(root) if opts.in_place else None
    baseline = run_test(opts.test_cmd, root, opts.timeout)
    problem = baseline_problem(baseline)
    if problem is not None:
        return fail(problem, 1)
    status = early_status if opts.in_place else git_status(root)
    try:
        mutated_text, mutated = run_mutated(opts, root, path, backup, original_text)
    except MutationProblem as exc:
        return fail(str(exc), 1)
    problem = mutated_problem(opts, mutated) or restore_problem(
        path, original, root, status
    )
    if problem is not None:
        return fail(problem, 1)
    diff = unified_diff(opts.target, original_text, mutated_text)
    payload = build_payload(opts, head, original, diff, baseline, mutated)
    write_proof(opts.out, payload)
    return 0


def resolve_repo_root(repo: str):
    """Return (root, problem) for the git toplevel that contains repo."""
    top = git_output(repo, "rev-parse", "--show-toplevel")
    if top is None:
        return None, "not a git repository: " + repo
    return top.strip(), None


def tree_problem(repo: str):
    """Return a message when tracked files have uncommitted edits, else None."""
    status = git_or_raise(repo, "status", "--porcelain", "--untracked-files=no")
    if status:
        dirty = "; ".join(status.splitlines())
        return "tracked files have uncommitted edits: " + dirty
    return None


def run_in_repo(opts) -> int:
    repo, problem = resolve_repo_root(opts.repo)
    if problem is not None:
        return fail(problem, 2)
    problem = repo_problem(opts, repo)
    if problem is not None:
        return fail(problem, 2)
    cmd, problem = resolve_test_cmd(opts.test_cmd, opts.manifest, repo, opts.target)
    if problem is not None:
        return fail(problem, 2)
    opts.test_cmd = cmd
    problem = None if opts.in_place else tree_problem(repo)
    if problem is not None:
        return fail(problem, 1)
    work = tempfile.mkdtemp(prefix="two-edit-run-")
    try:
        return mutate_and_record(opts, repo, work)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def run_mutation(opts) -> int:
    problem = option_problem(opts)
    if problem is not None:
        return fail(problem, 2)
    try:
        return run_in_repo(opts)
    except (OSError, RuntimeError) as exc:
        return fail(str(exc), 2)


def build_parser() -> argparse.ArgumentParser:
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
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "run":
        return run_mutation(args)
    return verify_proof(
        args.proof, repo=args.repo, expect_fail_regex=args.expect_fail_regex
    )


if __name__ == "__main__":
    raise SystemExit(main())
