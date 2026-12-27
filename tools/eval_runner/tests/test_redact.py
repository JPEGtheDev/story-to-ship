"""Tests for the secret redaction helper in tools/eval_runner/redact.py.

Every secret here is invented and passed in through an explicit env mapping.
The real process environment is never read, printed or listed.
"""

from __future__ import annotations

import copy
import io
import json
import time
import types
import unittest

import tools.eval_runner.fingerprint as fingerprint_mod
import tools.eval_runner.redact as redact_mod
from tools.eval_runner.redact import (
    REDACTED,
    RedactingStream,
    redact_data,
    redact_text,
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

    def test_header_values_are_hidden_and_names_compare_without_case(self):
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

    def test_allowlisted_names_under_off_list_container_are_hidden(self):
        """name and content are hidden when their ancestor headers is off the list."""
        data = {"headers": {"name": "x", "content": "y"}}
        expected = {"headers": {"name": REDACTED, "content": REDACTED}}
        self.assertEqual(redact_data(data, env={}), expected)

    def test_off_list_scalars_are_hidden_and_input_is_not_mutated(self):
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

    def test_id_positions_keep_statistics_readable_for_arbitrary_ids(self):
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

    def test_self_containing_dict_and_list_return_without_recursion_error(self):
        """A container already on the current path becomes REDACTED instead of recursing."""
        loop_dict = {}
        loop_dict["self"] = loop_dict
        result = redact_data(loop_dict, env={})
        self.assertEqual(result["self"], REDACTED)

        loop_list = []
        loop_list.append(loop_list)
        result_list = redact_data(loop_list, env={})
        self.assertEqual(result_list[0], REDACTED)

    def test_names_the_saved_output_never_shows_hide_their_values(self):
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

    def test_trace_stays_readable(self):
        """trace is in the saved-run list, so its value stays readable."""
        self.assertEqual(redact_data({"trace": "step one"}, env={}), {"trace": "step one"})

    def test_bytes_set_frozenset_and_mapping_proxy_under_allowed_name_are_redacted(self):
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

    def test_workspace_snapshot_files_keep_structure_with_text_hidden(self):
        """The scaffold snapshot keeps its files map, hides file text and lists files on the allowlist."""
        data = {"workspace_snapshot": {"files": {"a.txt": "text"}}}
        expected = {"workspace_snapshot": {"files": {"a.txt": REDACTED}}}
        self.assertTrue("files" in redact_mod.ALLOWED_NAMES, "files is not on the allowlist")
        _same(self, redact_data(data, env={}), expected, "workspace_snapshot output differs")

    def test_case_named_files_keeps_its_counts(self):
        """A case whose id is files keeps its statistics; the files rule applies to file maps only."""
        data = {"cases": {"files": {"opencode": {"passed": 2, "runs": 3}}}}
        _same(self, redact_data(data, env={}), data, "case named files output differs")

    def test_case_named_files_keeps_its_fingerprints_distinct(self):
        """Two fingerprints of a case named files with different digests stay different after redaction."""
        first = {"cases": {"files": {"case": "sha256:" + "a" * 64, "grader": "sha256:" + "b" * 64}}}
        second = {"cases": {"files": {"case": "sha256:" + "c" * 64, "grader": "sha256:" + "b" * 64}}}
        self.assertNotEqual(redact_data(first, env={}), redact_data(second, env={}))

    def test_report_text_and_counts_are_unchanged(self):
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

    def test_environment_secret_after_written_out_newline_is_redacted(self):
        """A secret after a written-out backslash-n is redacted; the surrounding text stays."""
        env = {"MY_API_TOKEN": "zq8-invented-value"}
        text = "line one\\nzq8-invented-value end"
        _same(self, redact_text(text, env=env), "line one\\n[REDACTED] end", "newline case")

    def test_every_name_suffix_counts_including_lower_case(self):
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

    def test_other_suffixes_are_not_secrets(self):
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

    def test_count_token_of_one_is_not_a_secret_but_eight_characters_are(self):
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

    def test_value_with_quote_slash_and_non_ascii_is_found_in_every_spelling(self):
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

    def test_non_ascii_json_inside_json_is_redacted(self):
        """A non-ASCII secret written with ensure_ascii=False at both JSON levels is redacted."""
        value = 'zk"7/\u00e9-invented-value'
        env = {"QUOTE_TOKEN": value}
        inner = json.dumps({"k": value}, ensure_ascii=False)
        outer = json.dumps({"log": inner}, ensure_ascii=False)
        expected = json.dumps({"log": json.dumps({"k": REDACTED}, ensure_ascii=False)}, ensure_ascii=False)
        _same(self, redact_text(outer, env=env), expected, "non-ASCII JSON inside JSON")

    def test_upper_case_hex_escape_over_raw_inner_json_is_redacted(self):
        """An upper-case hex escape at the outer JSON level, over a raw inner value, is redacted."""
        value = 'zk"7/\u00e9-invented-value'
        env = {"QUOTE_TOKEN": value}
        inner = json.dumps({"k": value}, ensure_ascii=False)
        outer = json.dumps({"log": inner}).replace("\\u00e9", "\\u00E9")
        expected = json.dumps({"log": json.dumps({"k": REDACTED})})
        _same(self, redact_text(outer, env=env), expected, "upper-case hex inside raw inner JSON")

    def test_longer_secret_containing_shorter_leaves_no_part_behind(self):
        """When one secret contains another, the merged span hides the whole longer secret."""
        env = {"LONG_TOKEN": "abcd-invented-1234", "SHORT_KEY": "invented-1234"}
        _same(self, redact_text("pre abcd-invented-1234 post", env=env),
              "pre [REDACTED] post", "containment")

    def test_overlapping_secrets_leave_no_part_behind(self):
        """Two overlapping secrets merge into one span that hides both."""
        env = {"ALPHA_TOKEN": "alpha-beta-1234", "BETA_KEY": "beta-1234-gamma"}
        _same(self, redact_text("xx alpha-beta-1234-gamma yy", env=env),
              "xx [REDACTED] yy", "overlap")

    def test_each_key_format_is_hidden_with_empty_environment(self):
        """Each key format is redacted with no environment secrets, also after a written-out newline."""
        for label, key in KEY_SAMPLES.items():
            with self.subTest(format=label):
                _same(self, redact_text("prefix " + key + " suffix", env={}),
                      "prefix [REDACTED] suffix", "plain " + label)
                _same(self, redact_text("line\\n" + key + " end", env={}),
                      "line\\n[REDACTED] end", "after newline " + label)

    def test_near_misses_stay_unchanged(self):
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

    def test_write_redacts_text_and_returns_input_length(self):
        """write sends redacted text to the wrapped stream and returns the input length."""
        buf = io.StringIO()
        stream = RedactingStream(buf, env={"X_TOKEN": "zq8-invented-value"})
        text = "value zq8-invented-value end"
        written = stream.write(text)
        _same(self, buf.getvalue(), "value [REDACTED] end", "written text differs")
        self.assertEqual(written, len(text))

    def test_writelines_redacts_every_line(self):
        """writelines sends each line through the redaction before the wrapped stream sees it."""
        buf = io.StringIO()
        stream = RedactingStream(buf, env={"X_TOKEN": "zq8-invented-value"})
        stream.writelines(["one zq8-invented-value\n", "two\n"])
        _same(self, buf.getvalue(), "one [REDACTED]\ntwo\n", "writelines output differs")

    def test_flush_and_closed_are_delegated_to_wrapped_stream(self):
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

    def test_five_megabytes_with_twenty_secrets_finishes_in_time(self):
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

    def test_hostile_inputs_for_every_key_pattern_finish_in_time(self):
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

    def test_every_claude_env_field_key_is_on_the_allowlist(self):
        """Each env key in fingerprint._CLAUDE_ENV_FIELDS is in ALLOWED_NAMES, case-folded."""
        for key in fingerprint_mod._CLAUDE_ENV_FIELDS:
            with self.subTest(field=key):
                self.assertIn(key.casefold(), redact_mod.ALLOWED_NAMES)


if __name__ == "__main__":
    unittest.main()
