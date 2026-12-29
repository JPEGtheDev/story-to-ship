"""Tests for the secret redaction helper in tools/eval_runner/redact.py.

Every secret here is invented and passed in through an explicit env mapping.
The real process environment is never read, printed or listed.
"""

from __future__ import annotations

import copy
import io
import json
import re
import time
import types
import unittest

import tools.eval_runner.fingerprint as fingerprint_mod
import tools.eval_runner.redact as redact_mod
from tools.eval_runner.redact import (
    REDACTED,
    RedactingStream,
    redact_data,
    redact_strings,
    redact_text,
    sanitize_ascii,
)

ONE_MIB = 1024 * 1024

# One invented sample per key format.
KEY_SAMPLES = {
    "anthropic": "sk-ant-" + "Inv3nt3d" * 3,
    "google": "AIza" + "Ab1_-" * 7,
    "github": "ghp_" + "Ab1Cd2Ef3" * 4,
    "github_pat": "github_pat_" + "A_b1" * 6,
    "aws": "AKIA" + "Z9Y8X7W6V5U4T3S2",
}


def _same(case, actual, expected, label):
    """Assert equality without putting the compared values in the failure message."""
    case.assertTrue(actual == expected, label)


def _mixed_text(target_bytes, secrets):
    """Return about target_bytes of filler text with the secrets spread through it."""
    filler = "lorem ipsum dolor sit amet 0123456789 " * 100
    parts = []
    size = 0
    index = 0
    while size < target_bytes:
        part = filler + secrets[index % len(secrets)] + " "
        parts.append(part)
        size += len(part)
        index += 1
    return "".join(parts)


class RedactDataTests(unittest.TestCase):
    """Behavior of redact_data on structures."""

    def test_RedactData_HeaderValuesUnderOffListName_AreHiddenAndNamesCompareWithoutCase(self):
        """Header values under an off-list name are hidden; the top-level id stays."""
        data = {
            "headers": {"X-Api-Key": "sk-secret-123", "x-auth-token": "tok-999"},
            "Eval-ID": "42",
        }
        expected = {
            "headers": {"X-Api-Key": REDACTED, "x-auth-token": REDACTED},
            "Eval-ID": "42",
        }
        _same(self, redact_data(data, env={}), expected, "header output differs")

    def test_RedactData_AllowlistedNamesUnderOffListContainer_AreHidden(self):
        """name and content are hidden when their ancestor headers is off the list."""
        data = {"headers": {"name": "x", "content": "y"}}
        expected = {"headers": {"name": REDACTED, "content": REDACTED}}
        self.assertEqual(redact_data(data, env={}), expected)

    def test_RedactData_OffListScalars_AreHiddenAndInputIsNotMutated(self):
        """Numbers, booleans and None under off-list names are hidden; the input is unchanged."""
        data = {
            "mystery_count": 5,
            "mystery_flag": True,
            "mystery_none": None,
            "mystery_ratio": 0.5,
            "nested": {"mystery_count": 7},
        }
        original = copy.deepcopy(data)
        expected = {
            "mystery_count": REDACTED,
            "mystery_flag": REDACTED,
            "mystery_none": REDACTED,
            "mystery_ratio": REDACTED,
            "nested": {"mystery_count": REDACTED},
        }
        self.assertEqual(redact_data(data, env={}), expected)
        self.assertEqual(data, original, "input was mutated")

    def test_RedactData_IdPositionsForArbitraryIds_KeepStatisticsReadable(self):
        """Case, harness and arm ids keep their statistics at each ID position; count maps keep their integers."""
        data = {
            "by_harness": {
                "Harness-A.1": {"pass_rate": 0.5, "runs": 4, "ablation_delta": 0.1},
                "Harness-B": 0.5,
            },
            "harnesses": {"Harness-C 2": {"passed": 1, "runs": 2}},
            "arms": {"Arm-Q.9": {"pass_rate": 0.25}},
            "cases": {
                "case 7 (v2)": {
                    "opencode": {"passed": 3, "score": 0.9},
                    "claude": {"status": "full"},
                    "Harness-Z.3": {"passed": 2},
                },
            },
            "skipped_grader_counts": {"my-grader": 2},
        }
        expected = {
            "by_harness": {
                "Harness-A.1": {"pass_rate": 0.5, "runs": 4, "ablation_delta": 0.1},
                "Harness-B": REDACTED,
            },
            "harnesses": {"Harness-C 2": {"passed": 1, "runs": 2}},
            "arms": {"Arm-Q.9": {"pass_rate": 0.25}},
            "cases": {
                "case 7 (v2)": {
                    "opencode": {"passed": 3, "score": 0.9},
                    "claude": {"status": "full"},
                    "Harness-Z.3": {"passed": 2},
                },
            },
            "skipped_grader_counts": {"my-grader": 2},
        }
        _same(self, redact_data(data, env={}), expected, "id-position output differs")

    def test_RedactData_SelfContainingDictAndList_ReturnWithoutRecursionError(self):
        """A container already on the current path becomes REDACTED instead of recursing."""
        loop_dict = {}
        loop_dict["self"] = loop_dict
        result = redact_data(loop_dict, env={})
        self.assertEqual(result["self"], REDACTED)

        loop_list = []
        loop_list.append(loop_list)
        result_list = redact_data(loop_list, env={})
        self.assertEqual(result_list[0], REDACTED)

    def test_RedactData_NamesTheSavedOutputNeverShows_HideTheirValues(self):
        """Each allowlist name that no saved or printed output shows hides its value."""
        names = (
            "allowed_tools",
            "bin_label",
            "body",
            "case_dir",
            "config",
            "graders",
            "max_turns",
            "path",
            "scaffold_script",
            "skip",
            "tags",
        )
        for name in names:
            with self.subTest(name=name):
                _same(
                    self,
                    redact_data({name: "plain-value"}, env={}),
                    {name: REDACTED},
                    "value is readable under " + name,
                )

    def test_RedactData_TraceName_StaysReadable(self):
        """trace is in the saved-run list, so its value stays readable."""
        self.assertEqual(redact_data({"trace": "step one"}, env={}), {"trace": "step one"})

    def test_RedactData_BytesSetFrozensetAndMappingProxy_AreRedacted(self):
        """Bytes become REDACTED; set, frozenset and mapping proxies are walked, so their secrets are hidden."""
        secret = "zq8-invented-value"
        env = {"MY_TOKEN": secret}
        cases = {
            "bytes": (secret.encode("ascii"), REDACTED),
            "set": ({secret}, [REDACTED]),
            "frozenset": (frozenset({secret}), [REDACTED]),
            "mapping proxy": (types.MappingProxyType({"message": secret}), {"message": REDACTED}),
        }
        for label, (value, expected) in cases.items():
            with self.subTest(kind=label):
                _same(
                    self,
                    redact_data({"details": value}, env=env),
                    {"details": expected},
                    "value under details is readable for " + label,
                )

    def test_RedactData_WorkspaceSnapshotFilesMap_KeepsStructureWithTextHidden(self):
        """The scaffold snapshot keeps its files map, hides file text and lists files on the allowlist."""
        data = {"workspace_snapshot": {"files": {"a.txt": "text"}}}
        expected = {"workspace_snapshot": {"files": {"a.txt": REDACTED}}}
        self.assertTrue("files" in redact_mod.ALLOWED_NAMES, "files is not on the allowlist")
        _same(self, redact_data(data, env={}), expected, "workspace_snapshot output differs")

    def test_RedactData_CaseNamedFiles_KeepsItsCounts(self):
        """A case whose id is files keeps its statistics; the files rule applies to file maps only."""
        data = {"cases": {"files": {"opencode": {"passed": 2, "runs": 3}}}}
        _same(self, redact_data(data, env={}), data, "case named files output differs")

    def test_RedactData_CaseNamedFilesWithDifferentDigests_StayDistinct(self):
        """Two fingerprints of a case named files with different digests stay different after redaction."""
        first = {"cases": {"files": {"case": "sha256:" + "a" * 64, "grader": "sha256:" + "b" * 64}}}
        second = {"cases": {"files": {"case": "sha256:" + "c" * 64, "grader": "sha256:" + "b" * 64}}}
        self.assertNotEqual(redact_data(first, env={}), redact_data(second, env={}))

    def test_RedactData_OrdinaryReportText_IsUnchanged(self):
        """Ordinary report text, case names and counts pass through unchanged."""
        data = {
            "case_id": "eval-id",
            "message": "API Error: 429 rate limit reached",
            "skipped_grader_counts": {"regex": 3},
            "cases": {"eval-id": {"opencode": {"passed": 1}}},
        }
        self.assertEqual(redact_data(data, env={}), data)
        self.assertEqual(
            redact_text("API Error: 429 rate limit reached", env={}),
            "API Error: 429 rate limit reached",
        )


class RedactTextTests(unittest.TestCase):
    """Behavior of redact_text on text, environment secrets and key formats."""

    def test_RedactText_EnvironmentSecretAfterWrittenNewline_IsRedacted(self):
        """A secret after a written-out backslash-n is redacted; the surrounding text stays."""
        env = {"MY_API_TOKEN": "zq8-invented-value"}
        text = "line one\\nzq8-invented-value end"
        _same(self, redact_text(text, env=env), "line one\\n[REDACTED] end", "newline case")

    def test_RedactText_EverySecretNameSuffix_IsRedactedInAnyCase(self):
        """KEY, TOKEN, SECRET and PASSWORD suffixes all make a secret, in any case."""
        cases = {
            "MY_API_KEY": "key-invented-value-1",
            "my_db_token": "tok-invented-value-2",
            "Service_Secret": "sec-invented-value-3",
            "app_password": "pwd-invented-value-4",
        }
        for name, value in cases.items():
            with self.subTest(name=name):
                text = "before " + value + " after"
                _same(
                    self,
                    redact_text(text, env={name: value}),
                    "before [REDACTED] after",
                    "suffix not redacted for " + name,
                )

    def test_RedactText_NamesOnlyContainingSecretWord_AreNotSecrets(self):
        """Names that merely contain a secret word, without ending in it, are not secrets."""
        for name in ("MY_TOKENS", "MY_PASSWORD_HINT"):
            with self.subTest(name=name):
                value = "plain-invented-value"
                _same(
                    self,
                    redact_text("see " + value + " here", env={name: value}),
                    "see " + value + " here",
                    "non-secret name was redacted for " + name,
                )

    def test_RedactText_ValueLengthOneSevenOrEight_RedactsOnlyEight(self):
        """Values under 8 characters are never secrets; exactly 8 characters are."""
        _same(
            self,
            redact_text("step 1 of 3", env={"COUNT_TOKEN": "1"}),
            "step 1 of 3",
            "one-character value was redacted",
        )
        _same(
            self,
            redact_text("abcdefg", env={"SHORT_TOKEN": "abcdefg"}),
            "abcdefg",
            "seven-character value was redacted",
        )
        _same(
            self,
            redact_text("abcdefgh", env={"LONG_TOKEN": "abcdefgh"}),
            REDACTED,
            "eight-character value was not redacted",
        )

    def test_RedactText_QuoteSlashNonAsciiValue_IsFoundInEverySpelling(self):
        """A raw value, a JSON string, JSON inside JSON and upper-case hex escapes are all found."""
        value = 'zk"7/\u00e9-invented-value'
        env = {"QUOTE_TOKEN": value}

        _same(self, redact_text("before " + value + " after", env=env),
              "before [REDACTED] after", "raw spelling")

        json_text = json.dumps({"field": value})
        _same(self, redact_text(json_text, env=env),
              '{"field": "[REDACTED]"}', "JSON string spelling")

        non_ascii_json = json.dumps({"field": value}, ensure_ascii=False)
        _same(self, redact_text(non_ascii_json, env=env),
              '{"field": "[REDACTED]"}', "non-ASCII JSON spelling")

        inner = json.dumps({"k": value})
        outer = json.dumps({"log": inner})
        _same(self, redact_text(outer, env=env),
              json.dumps({"log": json.dumps({"k": REDACTED})}),
              "JSON inside JSON spelling")

        escaped = json.dumps(value)[1:-1].replace("/", "\\/").replace("\\u00e9", "\\u00E9")
        _same(self, redact_text("x " + escaped + " y", env=env),
              "x [REDACTED] y", "upper-case hex and escaped slash spelling")

    def test_RedactText_NonAsciiValueInsideJsonInsideJson_IsRedacted(self):
        """A non-ASCII secret written with ensure_ascii=False at both JSON levels is redacted."""
        value = 'zk"7/\u00e9-invented-value'
        env = {"QUOTE_TOKEN": value}
        inner = json.dumps({"k": value}, ensure_ascii=False)
        outer = json.dumps({"log": inner}, ensure_ascii=False)
        expected = json.dumps({"log": json.dumps({"k": REDACTED}, ensure_ascii=False)}, ensure_ascii=False)
        _same(self, redact_text(outer, env=env), expected, "non-ASCII JSON inside JSON")

    def test_RedactText_UpperCaseHexEscapeOverRawInnerJson_IsRedacted(self):
        """An upper-case hex escape at the outer JSON level, over a raw inner value, is redacted."""
        value = 'zk"7/\u00e9-invented-value'
        env = {"QUOTE_TOKEN": value}
        inner = json.dumps({"k": value}, ensure_ascii=False)
        outer = json.dumps({"log": inner}).replace("\\u00e9", "\\u00E9")
        expected = json.dumps({"log": json.dumps({"k": REDACTED})})
        _same(self, redact_text(outer, env=env), expected, "upper-case hex inside raw inner JSON")

    def test_RedactText_LongerSecretContainingShorter_LeavesNoPartBehind(self):
        """When one secret contains another, the merged span hides the whole longer secret."""
        env = {"LONG_TOKEN": "abcd-invented-1234", "SHORT_KEY": "invented-1234"}
        _same(self, redact_text("pre abcd-invented-1234 post", env=env),
              "pre [REDACTED] post", "containment")

    def test_RedactText_OverlappingSecrets_LeaveNoPartBehind(self):
        """Two overlapping secrets merge into one span that hides both."""
        env = {"ALPHA_TOKEN": "alpha-beta-1234", "BETA_KEY": "beta-1234-gamma"}
        _same(self, redact_text("xx alpha-beta-1234-gamma yy", env=env),
              "xx [REDACTED] yy", "overlap")

    def test_RedactText_EachKeyFormatWithEmptyEnvironment_IsHidden(self):
        """Each key format is redacted with no environment secrets, also after a written-out newline."""
        for label, key in KEY_SAMPLES.items():
            with self.subTest(format=label):
                _same(self, redact_text("prefix " + key + " suffix", env={}),
                      "prefix [REDACTED] suffix", "plain " + label)
                _same(self, redact_text("line\\n" + key + " end", env={}),
                      "line\\n[REDACTED] end", "after newline " + label)

    def test_RedactText_NearMissesOfEachKeyFormat_StayUnchanged(self):
        """Harmless look-alikes of each key format are left alone."""
        near_misses = [
            "ask-a-question-about-the-task-list-now",
            "AIza" + "Ab1_-" * 6 + "Ab1_",
            "gh_" + "Ab1Cd2Ef3" * 4,
            "akia" + "Z9Y8X7W6V5U4T3S2",
            "AKIA" + "Z9Y8X7W6V5U4T3S2Q",
            "github_pat_" + "Ab1" * 4,
        ]
        for text in near_misses:
            with self.subTest(length=len(text)):
                self.assertEqual(redact_text(text, env={}), text)


class RedactingStreamTests(unittest.TestCase):
    """Behavior of RedactingStream."""

    def test_RedactingStream_WriteWithSecret_RedactsAndReturnsInputLength(self):
        """write sends redacted text to the wrapped stream and returns the input length."""
        buf = io.StringIO()
        stream = RedactingStream(buf, env={"X_TOKEN": "zq8-invented-value"})
        text = "value zq8-invented-value end"
        written = stream.write(text)
        _same(self, buf.getvalue(), "value [REDACTED] end", "written text differs")
        self.assertEqual(written, len(text))

    def test_RedactingStream_WritelinesWithSecretInLine_RedactsEveryLine(self):
        """writelines sends each line through the redaction before the wrapped stream sees it."""
        buf = io.StringIO()
        stream = RedactingStream(buf, env={"X_TOKEN": "zq8-invented-value"})
        stream.writelines(["one zq8-invented-value\n", "two\n"])
        _same(self, buf.getvalue(), "one [REDACTED]\ntwo\n", "writelines output differs")

    def test_RedactingStream_FlushAndClosed_AreDelegatedToWrappedStream(self):
        """flush and closed reach the wrapped stream."""

        class FakeStream:
            """Records flush calls and carries a closed flag."""

            def __init__(self):
                self.closed = False
                self.flushes = 0

            def flush(self):
                """Count one flush."""
                self.flushes += 1

        fake = FakeStream()
        stream = RedactingStream(fake, env={})
        flush = getattr(stream, "flush", None)
        self.assertTrue(callable(flush), "flush is not delegated")
        flush()
        self.assertEqual(fake.flushes, 1, "flush did not reach the wrapped stream")
        fake.closed = True
        self.assertIs(getattr(stream, "closed", None), True, "closed is not delegated")


class RedactionLimitsTests(unittest.TestCase):
    """Time limits on large and hostile inputs."""

    def test_RedactText_FiveMegabytesWithTwentySecrets_FinishesInTime(self):
        """5 MB of mixed text with 20 secrets is redacted in under 30 seconds."""
        secrets = ["invented-%02d-secret-value" % i for i in range(20)]
        env = {"SVC%02d_TOKEN" % i: secrets[i] for i in range(20)}
        text = _mixed_text(5 * ONE_MIB, secrets)
        start = time.monotonic()
        out = redact_text(text, env=env)
        elapsed = time.monotonic() - start
        print("\n5 MB redaction with 20 secrets: %.3f s" % elapsed)
        self.assertLess(elapsed, 30.0, "5 MB redaction took too long")
        self.assertFalse(any(s in out for s in secrets), "a secret survived redaction")

    def test_RedactText_HostileInputForEveryKeyPattern_FinishesInTime(self):
        """Long repeated input for each key pattern finishes in under 30 seconds and still redacts a real key."""
        n = ONE_MIB
        hostile = {
            "sk- repeated": "sk-" * (n // 3),
            "sk- plus a run": "sk-" + "a" * n,
            "AIza repeated": "AIza" * (n // 4),
            "ghp_ repeated": "ghp_" * (n // 4),
            "github_pat_ repeated": "github_pat_" * (n // 11),
            "AKIA repeated": "AKIA" * (n // 4),
            "backslash-n then sk- repeated": ("\\nsk-") * (n // 5),
        }
        for label, prefix in hostile.items():
            with self.subTest(case=label):
                real = KEY_SAMPLES["anthropic"]
                if label.startswith("AIza"):
                    real = KEY_SAMPLES["google"]
                elif label.startswith("ghp_"):
                    real = KEY_SAMPLES["github"]
                elif label.startswith("github_pat_"):
                    real = KEY_SAMPLES["github_pat"]
                elif label.startswith("AKIA"):
                    real = KEY_SAMPLES["aws"]
                text = prefix + " " + real + " end"
                start = time.monotonic()
                out = redact_text(text, env={})
                elapsed = time.monotonic() - start
                self.assertLess(elapsed, 30.0, "hostile input took too long: " + label)
                self.assertFalse(real in out, "real key survived redaction: " + label)


class SecretFieldNamesTests(unittest.TestCase):
    """The allowlist covers the Claude environment fields the fingerprint writes."""

    def test_AllowedNames_EveryClaudeEnvFieldKey_IsListed(self):
        """Each env key in fingerprint._CLAUDE_ENV_FIELDS is in ALLOWED_NAMES, case-folded."""
        for key in fingerprint_mod._CLAUDE_ENV_FIELDS:
            with self.subTest(field=key):
                self.assertIn(key.casefold(), redact_mod.ALLOWED_NAMES)


class RedactStringsTests(unittest.TestCase):
    """Direct checks of redact_strings: dict keys and string values are redacted."""

    def test_RedactStrings_DictKeyAndValueWithSecret_AreRedactedAndNonStringsKept(self):
        env = {"MY_FAKE_KEY": "nabcdefghij"}
        value = {"nabcdefghij": "plain", "note": "x nabcdefghij y", "count": 3}
        result = redact_strings(value, env)
        self.assertEqual(result, {REDACTED: "plain", "note": f"x {REDACTED} y", "count": 3})


# Invented secrets. Each is built from plain runs "kilo" and "mike42" around one special character.
SPELLING_SECRETS = {
    "single quote": "kilo'mike42",
    "double quote": 'kilo"mike42',
    "both quotes": "kilo'\"mike42",
    "backslash": "kilo\\mike42",
    "backslash with single quote": "kilo\\'mike42",
    "non-ASCII": "kilo\u00e9mike42",
    "non-ASCII with single quote": "kilo\u00e9'mike42",
    "tab with single quote": "kilo\t'mike42",
}

# Ways a secret can be written into text that a log or a judge error could carry.
SPELLING_FORMS = {
    "repr with a double quote in the enclosing text": lambda value: repr('"q" ' + value),
    "repr of a JSON text": lambda value: repr(json.dumps({"k": value})),
    "JSON of a repr": lambda value: json.dumps(repr(value)),
    "ascii": lambda value: ascii('"q" ' + value),
    "repr of repr": lambda value: repr(repr('"q" ' + value)),
    "repr of a dict": lambda value: repr({"k": value}),
}


def _has_readable_run(text, secret):
    """Return True when a letters-and-digits run of secret appears unchanged in text."""
    return any(run in text for run in re.split(r"[^A-Za-z0-9]", secret) if run)


class SecretSpellingTests(unittest.TestCase):
    """Every way a secret value is written into text is hidden, not only the raw value."""

    def test_RedactText_SingleQuoteSecretInReprWithDoubleQuote_IsHidden(self):
        """A secret with a single quote is hidden when repr escapes that quote because the text also holds a double quote."""
        # Arrange
        env = {"APP_PASSWORD": "inv'tok12345"}
        text = repr('bad "x" ' + "inv'tok12345")

        # Act
        redacted = redact_text(text, env=env)

        # Assert
        self.assertIn(REDACTED, redacted)
        self.assertFalse(_has_readable_run(redacted, "inv'tok12345"))

    def test_RedactText_EveryTrickySecretInEveryForm_LeavesNoReadableRun(self):
        """Every tricky secret, in every spelling form, leaves no readable run of its characters."""
        for secret_name, secret in SPELLING_SECRETS.items():
            for form_name, form in SPELLING_FORMS.items():
                with self.subTest(secret=secret_name, form=form_name):
                    # Arrange
                    env = {"APP_PASSWORD": secret}
                    text = "value: " + form(secret) + " end"

                    # Act
                    redacted = redact_text(text, env=env)

                    # Assert
                    self.assertIn(REDACTED, redacted)
                    self.assertFalse(_has_readable_run(redacted, secret))

    def test_RedactText_PlainSecretInSingleQuotes_ReplacesSecretWithMarker(self):
        """A plain secret written inside single quotes is replaced by the marker, quotes kept."""
        # Arrange
        env = {"APP_PASSWORD": "kilomike42"}

        # Act
        redacted = redact_text("say 'kilomike42' now", env=env)

        # Assert
        self.assertEqual(redacted, "say '[REDACTED]' now")


class SecretWhitespaceEdgeTests(unittest.TestCase):
    """Behavior of redact_text when a secret value has white space at its ends."""

    def test_RedactText_ValueEndingInLineBreak_HidesTrimmedValue(self):
        """A value that ends in a line break is also hidden without the break."""
        # Arrange
        env = {"APP_TOKEN": "nq7-invented-key\n"}

        # Act
        redacted = redact_text("config nq7-invented-key end", env=env)

        # Assert
        self.assertEqual(redacted, "config [REDACTED] end")

    def test_RedactText_UntrimmedValueWithLongTrimmedForm_StillHidesUntrimmedValue(self):
        """An untrimmed value is still matched when its trimmed form also has 8 characters."""
        # Arrange
        env = {"APP_TOKEN": "nq7-invented-key\n"}

        # Act
        redacted = redact_text("a nq7-invented-key\nb", env=env)

        # Assert
        self.assertEqual(redacted, "a [REDACTED]b")

    def test_RedactText_ValueStartingWithSpace_HidesTrimmedValue(self):
        """A value that starts with a space is also hidden without the space."""
        # Arrange
        env = {"APP_TOKEN": " ps4-invented-value"}

        # Act
        redacted = redact_text("before:ps4-invented-value after", env=env)

        # Assert
        self.assertEqual(redacted, "before:[REDACTED] after")

    def test_RedactText_ValueWithWhiteSpaceAtBothEnds_HidesTrimmedValue(self):
        """A value with white space at both ends is also hidden with both ends trimmed."""
        # Arrange
        env = {"APP_TOKEN": "\t bd5-invented-value \n"}

        # Act
        redacted = redact_text("a bd5-invented-value b", env=env)

        # Assert
        self.assertEqual(redacted, "a [REDACTED] b")

    def test_RedactText_ValueTooShortOnceTrimmed_KeepsTrimmedTextAndHidesValue(self):
        """A value of 9 characters with 7 once trimmed hides only the untrimmed value."""
        # Arrange
        env = {"SHORT_TOKEN": "abcdefg \n"}

        # Act
        redacted = redact_text("one abcdefg two abcdefg \n three", env=env)

        # Assert
        self.assertEqual(redacted, "one abcdefg two [REDACTED] three")

    def test_RedactText_WhiteSpaceOnlyValueOfEightSpaces_KeepsSingleSpacesAndHidesValue(self):
        """A white-space-only value: single spaces in plain text stay; the value is hidden."""
        # Arrange
        env = {"BLANK_TOKEN": "        "}

        # Act
        plain = redact_text("one two three", env=env)
        marked = redact_text("x" + " " * 8 + "y", env=env)

        # Assert
        self.assertEqual(plain, "one two three")
        self.assertEqual(marked, "x[REDACTED]y")

    def test_RedactText_ValueEndingInLineBreakInsideJson_HidesTrimmedValue(self):
        """A trimmed value found inside a JSON object is replaced inside the JSON string."""
        # Arrange
        env = {"APP_TOKEN": "js6-invented-value\n"}
        text = json.dumps({"field": "js6-invented-value"})

        # Act
        redacted = redact_text(text, env=env)

        # Assert
        self.assertEqual(redacted, '{"field": "[REDACTED]"}')


class SanitizeAsciiTests(unittest.TestCase):
    """Behavior of sanitize_ascii on non-ASCII text and non-ASCII secrets."""

    def test_SanitizeAscii_NonAsciiInputAndNonAsciiSecret_ReplacesNonAsciiAndRedactsSecret(
        self,
    ) -> None:
        """Non-ASCII secrets are redacted and remaining non-ASCII chars are replaced."""
        # Arrange
        non_ascii_secret = "S\u00e9c7ret-T\u00f6k\u00e9n"
        env = {"MY_API_TOKEN": non_ascii_secret}
        raw_text = f"caf\u00e9 \u2603 {non_ascii_secret} ok"

        # Act
        result = sanitize_ascii(raw_text, env=env)

        # Assert
        self.assertTrue(result.isascii())
        result.encode("ascii")
        self.assertEqual(result, "caf? ? [REDACTED] ok")
        self.assertNotIn(non_ascii_secret, result)


if __name__ == "__main__":
    unittest.main()
