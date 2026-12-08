"""Attribute behaviors to a coverage run and run one feature's suite."""
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import namedtuple

FeatureRun = namedtuple("FeatureRun", ["passed", "lcov_path", "effect_log_path", "note"], defaults=[""])

LCOV_MISSING = "lcov file missing"
LOG_MISSING = "effect log missing or unreadable"
INTENDED_REASON = "executed by a passing feature run"
NOT_EXECUTED_REASON = "not executed by the feature run"
USAGE = "usage: attribute.py <repo> <feature> <behaviors.json> [timeout seconds]"
DEFAULT_TIMEOUT = 600


def attribute(feature, behaviors, run):
    """Return {behavior id: {"intended": bool, "reason": str}} for one feature run."""
    if not run.passed:
        return _all_behaviors(behaviors, False, "run failed: " + run.note)
    counts = _read_lcov_counts(run.lcov_path)
    if counts is None:
        return _all_behaviors(behaviors, False, LCOV_MISSING)
    effects = _read_effect_log(run.effect_log_path)
    if effects is None:
        return _all_behaviors(behaviors, False, LOG_MISSING)
    unclaimed = _unclaimed_effects(effects)
    if unclaimed:
        return _all_behaviors(behaviors, False, "unclaimed effect: " + ", ".join(unclaimed))
    return {b["id"]: _coverage_verdict(b, counts) for b in behaviors}


def run_feature(setting, feature, cwd, timeout=DEFAULT_TIMEOUT):
    """Run the setting's coverage command once for one feature and return a FeatureRun."""
    folder = tempfile.mkdtemp(prefix="behavior-run-")
    lcov_path = os.path.join(folder, "coverage.lcov")
    effect_log_path = os.path.join(folder, "effects.json")
    command = setting.coverage.replace("{selector}", feature)
    env = dict(os.environ, BEHAVIOR_LCOV=lcov_path, EFFECT_LOG=effect_log_path)
    passed, note = _run_command(command, cwd, timeout, env)
    return FeatureRun(passed, lcov_path, effect_log_path, note)


def _run_command(command, cwd, timeout, env):
    """Run a shell command and return (passed, note); the note is empty on success."""
    try:
        completed = subprocess.run(
            command, shell=True, cwd=cwd, timeout=timeout, env=env, capture_output=True
        )
    except subprocess.TimeoutExpired:
        return False, "timed out after %ss" % timeout
    if completed.returncode == 0:
        return True, ""
    return False, "exit %d" % completed.returncode


def _verdict(intended, reason):
    """Build one behavior's verdict record."""
    return {"intended": intended, "reason": reason}


def _all_behaviors(behaviors, intended, reason):
    """Give every behavior the same verdict."""
    return {b["id"]: _verdict(intended, reason) for b in behaviors}


def _coverage_verdict(behavior, counts):
    """Judge one behavior by the summed DA count for its file and line."""
    count = counts.get((behavior["file"], behavior["line"]), 0)
    if count > 0:
        return _verdict(True, INTENDED_REASON)
    return _verdict(False, NOT_EXECUTED_REASON)


def _read_text_or_none(path):
    """Return the UTF-8 text of a file, or None when it is missing, unreadable or not text."""
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    except (OSError, ValueError):
        return None


def _read_lcov_counts(path):
    """Return {(file, line): count} from an lcov file, or None when it is missing or unreadable."""
    text = _read_text_or_none(path)
    if text is None:
        return None
    counts = {}
    current_file = None
    for line_text in text.splitlines():
        if line_text.startswith("SF:"):
            current_file = line_text[len("SF:"):]
        elif line_text.startswith("DA:") and current_file is not None:
            _add_da_record(counts, current_file, line_text[len("DA:"):])
    return counts


def _add_da_record(counts, current_file, payload):
    """Add one 'line,count[,checksum]' DA payload to the counts for its file."""
    fields = payload.split(",")
    try:
        line, count = int(fields[0]), int(fields[1])
    except (IndexError, ValueError):
        return
    key = (current_file, line)
    counts[key] = counts.get(key, 0) + count


def _read_effect_log(path):
    """Return the list of effect entries, or None when the log is missing or not a valid entry list."""
    text = _read_text_or_none(path)
    if text is None:
        return None
    try:
        data = json.loads(text)
    except ValueError:
        return None
    if not _is_effect_list(data):
        return None
    return data


def _is_effect_list(data):
    """True when data is a list of objects that each carry 'effect' and 'claimed'."""
    if not isinstance(data, list):
        return False
    return all(isinstance(e, dict) and "effect" in e and "claimed" in e for e in data)


def _unclaimed_effects(effects):
    """Return the effect text of every entry whose claimed flag is false."""
    return [e["effect"] for e in effects if not e["claimed"]]


def main(argv):
    """Command line: attribute one feature's run and print the verdicts as one JSON line."""
    if len(argv) not in (3, 4):
        return _refuse(USAGE)
    repo, feature, behaviors_path = argv[0], argv[1], argv[2]
    timeout = _requested_timeout(argv)
    if timeout is None:
        return _refuse("timeout must be a positive whole number of seconds, got %r" % argv[3])
    setting, setting_error = _load_checked_setting(repo)
    if setting_error is not None:
        return _refuse(setting_error)
    try:
        behaviors = _read_behaviors(behaviors_path)
    except ValueError as error:
        return _refuse(str(error))
    feature_run = run_feature(setting, feature, repo, timeout)
    print(json.dumps(attribute(feature, behaviors, feature_run)))
    _report_lcov(feature_run.lcov_path)
    return 0


def _report_lcov(path):
    """Name the run's lcov file on stderr as one 'lcov: <path>' line."""
    print("lcov: " + path, file=sys.stderr)


def _requested_timeout(argv):
    """Return the timeout from the command line, the default when none is given, or None when it is invalid."""
    if len(argv) == 3:
        return DEFAULT_TIMEOUT
    return _parse_timeout(argv[3])


def _load_checked_setting(repo):
    """Return (setting, None) for a usable repo setting, or (None, message) when the run must be refused."""
    import settings  # imported here: the unit tests load this file by path

    try:
        setting = settings.load_setting(repo)
    except settings.SettingBlocked as error:
        return None, "BLOCKED: %s" % error
    if setting.kind == "none":
        return None, "no %s in the repo; add one with project or marker and coverage" % settings.SETTING_FILE
    return setting, None


def _refuse(message):
    """Print a message on stderr and return the exit status for a refused run."""
    print(message, file=sys.stderr)
    return 2


def _parse_timeout(text):
    """Return the timeout as a positive whole number of seconds, or None when text is not one."""
    if not re.fullmatch(r"[0-9]+", text):
        return None
    value = int(text)
    return value if value > 0 else None


def _read_behaviors(path):
    """Return the behaviors list from a JSON file, or raise ValueError naming the file."""
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError) as error:
        raise ValueError("cannot read behaviors file %s: %s" % (path, error))
    if not isinstance(data, list):
        raise ValueError("behaviors file %s must hold a JSON list" % path)
    return data


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
