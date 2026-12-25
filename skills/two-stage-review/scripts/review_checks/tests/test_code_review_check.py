#!/usr/bin/env python3
"""Tests for review_checks/code_review_check.py: invocation forms, argument scoping, LIST_FILE parsing and exit codes."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "code_review_check.py"
SKILL = "skills/two-stage-review/SKILL.md"
DIR = "skills/two-stage-review"
TAG = "<command-name>/code-review</command-name>"
PLUGIN_TAG = "<command-name>/story-to-ship:code-review</command-name>"


def violation(n, paths):
    return f"VIOLATION: /code-review covers skill file(s): {paths} (transcript line {n})"


def tool_call(args=None, skill="code-review", name="Skill"):
    inp = {"skill": skill}
    if args is not None:
        inp["args"] = args
    return {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": name, "input": inp}]}}


def user_tag(args=None, tag=TAG, as_text_item=False):
    body = tag + ("" if args is None else f"<command-args>{args}</command-args>")
    content = [{"type": "text", "text": body}] if as_text_item else body
    return {"type": "user", "message": {"content": content}}


def tool_result(text):
    return {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "t1", "content": text}]}}


def prose(text):
    return {"type": "assistant", "message": {"content": [{"type": "text", "text": text}]}}


def jsonl(items):
    return "".join((x if isinstance(x, str) else json.dumps(x)) + "\n" for x in items)


class CodeReviewCheckTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)

    def write(self, name, text):
        path = self.base / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def run_script(self, argv, cwd=None):
        self.assertTrue(SCRIPT.is_file(), f"missing script: {SCRIPT}")
        return subprocess.run(
            [sys.executable, str(SCRIPT), *argv],
            cwd=cwd or self.base, capture_output=True, text=True, encoding="utf-8", check=False,
        )

    def check(self, items, changed=(SKILL,), list_text=None, cwd=None):
        lst = self.write("list.txt", list_text if list_text is not None else "".join(p + "\n" for p in changed))
        t = self.write("t.jsonl", jsonl(items))
        return self.run_script(["--changed", str(lst), str(t)], cwd)

    def assertViolation(self, proc, line):
        self.assertEqual(proc.returncode, 1, proc.stderr)
        self.assertIn(line, proc.stdout.splitlines())

    def assertNoViolation(self, proc):
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertNotIn("VIOLATION", proc.stdout)

    def assertUsageError(self, proc):
        self.assertEqual(proc.returncode, 2, proc.stdout)
        self.assertTrue(proc.stderr.strip(), "exit 2 needs a stderr message")

    # Invocation forms

    def test_skill_tool_use_counts(self):
        self.assertViolation(self.check([tool_call()]), violation(1, SKILL))

    def test_skill_suffix_counts(self):
        for skill in ("two-stage-review:code-review", "story-to-ship:code-review"):
            with self.subTest(skill=skill):
                self.assertViolation(self.check([tool_call(skill=skill)]), violation(1, SKILL))

    def test_other_skills_and_tools_do_not_count(self):
        for item in (tool_call(skill="requesting-code-review"), tool_call(skill="receiving-code-review"),
                     tool_call(name="Task")):
            with self.subTest(item=item):
                self.assertNoViolation(self.check([item]))

    def test_user_command_tag_counts(self):
        for item in (user_tag(), user_tag(as_text_item=True), user_tag(tag=PLUGIN_TAG)):
            with self.subTest(item=item):
                self.assertViolation(self.check([item]), violation(1, SKILL))

    def test_quoted_tag_in_result_or_prose_does_not_count(self):
        self.assertNoViolation(self.check([tool_result(f"read notes: {TAG}"), prose(f"Run {TAG} later")]))

    def test_violation_reports_physical_line_and_each_invocation(self):
        self.assertViolation(self.check([prose("hi"), tool_result("x"), tool_call()]), violation(3, SKILL))
        proc = self.check([tool_call(), tool_result("x"), user_tag()])
        self.assertEqual(proc.returncode, 1, proc.stderr)
        self.assertIn(violation(1, SKILL), proc.stdout.splitlines())
        self.assertIn(violation(3, SKILL), proc.stdout.splitlines())

    def test_each_invocation_in_one_message_is_scoped(self):
        skill_part = tool_call(args="src/a.py")["message"]["content"][0]
        item = {"type": "assistant", "message": {"content": [skill_part, tool_call(args=SKILL)["message"]["content"][0]]}}
        self.assertViolation(self.check([item]), violation(1, SKILL))
        text = f"{TAG}<command-args>src/a.py</command-args>\n{TAG}<command-args>{SKILL}</command-args>"
        self.assertViolation(self.check([{"type": "user", "message": {"content": text}}]), violation(1, SKILL))

    def test_command_args_scope_the_invocation(self):
        self.assertNoViolation(self.check([user_tag(args="src/a.py")]))

    def test_non_tool_use_part_is_not_an_invocation(self):
        item = {"type": "assistant", "message": {"content": [{"type": "text", "name": "Skill", "input": {"skill": "code-review"}}]}}
        self.assertNoViolation(self.check([item]))

    def test_non_text_part_is_not_an_invocation(self):
        item = {"type": "user", "message": {"content": [{"type": "image", "text": TAG}]}}
        self.assertNoViolation(self.check([item]))

    def test_non_user_string_content_is_not_an_invocation(self):
        self.assertNoViolation(self.check([{"type": "assistant", "message": {"content": TAG}}]))

    # Scope of an invocation

    def test_skill_md_argument_counts_even_when_unchanged(self):
        self.assertViolation(self.check([tool_call(args=SKILL)], changed=("README.md",)), violation(1, SKILL))

    def test_quoted_dot_slash_argument_is_stripped(self):
        self.assertViolation(self.check([tool_call(args=f'"./{SKILL}"')], changed=("README.md",)), violation(1, SKILL))

    def test_decorated_skill_argument_counts(self):
        # "\u0040" is the at sign (ASCII-only source).
        for args in (f"\u0040{SKILL}", f"`{SKILL}`", f"({SKILL})", f"{SKILL},", f"{SKILL}:10-20",
                     f"{SKILL}:10", f"\u0040{SKILL}:10-20,", f"`{SKILL}`.", f"({SKILL}:10)"):
            with self.subTest(args=args):
                self.assertViolation(self.check([tool_call(args=args)], changed=("README.md",)), violation(1, SKILL))
        self.assertViolation(self.check([tool_call(args=f"{SKILL}, src/a.py")], changed=("README.md",)),
                             violation(1, SKILL))

    def test_glob_under_skills_dir_counts(self):
        for args in (f"{DIR}/*", f"{DIR}/*.md", f"{DIR}/S?ILL.md", f"/work/repo/{DIR}/*"):
            with self.subTest(args=args):
                self.assertViolation(self.check([tool_call(args=args)]), violation(1, SKILL))

    def test_glob_under_other_skills_dir_does_not_count(self):
        self.assertNoViolation(self.check([tool_call(args="skills/other/*")]))

    def test_glob_ending_md_without_skills_is_no_path(self):
        # "*.md" names no path, so the whole-diff rule applies and the listed skill is covered.
        self.assertViolation(self.check([tool_call(args="*.md")]), violation(1, SKILL))
        self.assertNoViolation(self.check([tool_call(args="*.md")], changed=("README.md",)))

    def test_glob_without_md_classified_as_before(self):
        self.assertNoViolation(self.check([tool_call(args="src/*.py")]))

    def test_absolute_skill_argument_counts(self):
        proc = self.check([tool_call(args=f"/work/repo/{SKILL}")], changed=("README.md",))
        self.assertEqual(proc.returncode, 1, proc.stderr)

    def test_skill_dir_argument_counts_when_listed_skill_is_under_it(self):
        self.assertViolation(self.check([tool_call(args=DIR)]), violation(1, SKILL))
        self.assertViolation(self.check([tool_call(args=f"/work/repo/{DIR}")]), violation(1, SKILL))

    def test_skill_dir_with_repeated_skills_segment(self):
        for args in (f"/home/u/skills/repo/{DIR}", f"skills/repo/{DIR}"):
            with self.subTest(args=args):
                self.assertViolation(self.check([tool_call(args=args)]), violation(1, SKILL))

    def test_skill_dir_compares_from_skills_segment(self):
        proc = self.check([tool_call(args=DIR)], changed=(f"plugins/x/{SKILL}",))
        self.assertEqual(proc.returncode, 1, proc.stderr)
        self.assertIn("SKILL.md", proc.stdout)

    def test_skill_dir_not_covering_listed_skill_does_not_count(self):
        for args in ("skills/other", "skills/two-stage"):
            with self.subTest(args=args):
                self.assertNoViolation(self.check([tool_call(args=args)]))

    def test_skill_md_outside_skills_segment_is_not_a_skill(self):
        for changed in (("docs/SKILL.md",), ("README.md",)):
            with self.subTest(changed=changed):
                self.assertNoViolation(self.check([tool_call()], changed=changed))

    def test_file_extension_token_scopes_invocation(self):
        for args in ("src/a.py", "README.md"):
            with self.subTest(args=args):
                self.assertNoViolation(self.check([tool_call(args=args)]))

    def test_multi_dot_and_digit_extensions_scope_invocation(self):
        for args in ("src/a.test.py", "dist/a.7z"):
            with self.subTest(args=args):
                self.assertNoViolation(self.check([tool_call(args=args)]))

    def test_digit_only_suffix_is_not_a_file_token(self):
        for args in ("release/2.0", "v1.2", "origin/release/2.1", "origin/main...release/2.0"):
            with self.subTest(args=args):
                self.assertViolation(self.check([tool_call(args=args)]), violation(1, SKILL))
        self.assertNoViolation(self.check([tool_call(args="dist/a.7z")]))

    def test_repeated_skill_file_is_reported_once(self):
        self.assertViolation(self.check([tool_call(args=f"{SKILL} {DIR}")]), violation(1, SKILL))

    def test_mixed_path_tokens_still_count_skill_argument(self):
        self.assertViolation(self.check([tool_call(args=f"src/a.py {SKILL}")], changed=("README.md",)),
                             violation(1, SKILL))
        self.assertViolation(self.check([tool_call(args=f"src/a.py {DIR}")]), violation(1, SKILL))

    def test_non_path_tokens_cover_whole_diff(self):
        for args in ("high", "--max-findings 3", "123", "origin/main...HEAD", "feat/x", "", "high --include-nits"):
            with self.subTest(args=args):
                self.assertViolation(self.check([tool_call(args=args)]), violation(1, SKILL))
        self.assertViolation(self.check([user_tag(args="origin/main...HEAD")]), violation(1, SKILL))

    def test_whole_diff_without_skill_md_is_clean(self):
        self.assertNoViolation(self.check([tool_call()], changed=("src/a.py", "docs/README.md")))

    def test_args_after_another_command_do_not_scope_the_invocation(self):
        text = f"{TAG} <command-name>/other</command-name><command-args>src/a.py</command-args>"
        for content in (text, [{"type": "text", "text": text}],
                        [{"type": "text", "text": TAG},
                         {"type": "text", "text": text.removeprefix(TAG)}]):
            with self.subTest(content=content):
                item = {"type": "user", "message": {"content": content}}
                self.assertViolation(self.check([item]), violation(1, SKILL))

    def test_own_args_before_another_command_scope_the_invocation(self):
        text = (f"{TAG}<command-args>src/a.py</command-args> "
                f"<command-name>/other</command-name><command-args>{SKILL}</command-args>")
        for content in (text, [{"type": "text", "text": text}]):
            with self.subTest(content=content):
                item = {"type": "user", "message": {"content": content}}
                self.assertNoViolation(self.check([item]))

    def test_underscore_emphasis_forms_beside_another_file(self):
        path = "skills/a/SKILL.md"
        cores = [f"_{path}_", f"_{path}._", f"_{path}_.", f"_./{path}_", f"_./{path}._", f"_./{path}_.",
                 f"./_{path}_", f"./_{path}._", f"./_{path}_."]
        for core in cores:
            for args in (f"{core} and docs/x.md", f"{core} docs/x.md"):
                for changed in (path, "README.md"):
                    with self.subTest(args=args, changed=changed):
                        self.assertViolation(self.check([tool_call(args=args)], changed=(changed,)),
                                             violation(1, path))

    def test_underscores_in_names_are_kept(self):
        for path in ("skills/a/_draft.md", "skills/a/__init__.md", "skills/a_/SKILL.md", "skills/_a_/SKILL.md"):
            for args in (path, f"_{path}_ docs/x.md"):
                with self.subTest(args=args):
                    self.assertViolation(self.check([tool_call(args=args)], changed=("README.md",)),
                                         violation(1, path))
        self.assertViolation(self.check([tool_call(args="skills/a_ docs/x.md")], changed=("skills/a_/SKILL.md",)),
                             violation(1, "skills/a_/SKILL.md"))
        for args in ("_draft.md", "__init__.py", "src/__init__.py.", "src/_name_.py"):
            with self.subTest(args=args):
                self.assertNoViolation(self.check([tool_call(args=args)]))

    def test_double_underscore_wrapped_run_is_kept_whole(self):
        path = "skills/a/__pkg__/SKILL.md"
        args = "__vendor__/skills/a/__pkg__"
        self.assertViolation(self.check([tool_call(args=args)], changed=(path,)), violation(1, path))

    def test_args_holding_the_command_name_text_scope_the_invocation(self):
        self.assertNoViolation(self.check([user_tag(args="src/a.py how it reads <command-name> tags")]))

    def covered_by_line(self, args_list, changed):
        """Run one transcript with one invocation per args; return the reported paths of each, in order."""
        proc = self.check([tool_call(args=a) for a in args_list], changed=(changed,))
        self.assertIn(proc.returncode, (0, 1), proc.stderr)
        found = {}
        for line in proc.stdout.splitlines():
            paths, number = line.split(": ", 2)[2].rsplit(" (transcript line ", 1)
            found[int(number.rstrip(")"))] = paths
        return [found.get(n) for n in range(1, len(args_list) + 1)]

    def test_emphasized_path_is_judged_like_the_plain_path(self):
        forms = ("**{}**", "**{}**.", "**{}.**", "**./{}**", "**./{}**.", "./**{}**",
                 "_{}_", "_{}_.", "_./{}_", "_**{}**_", "**_{}_**", "_**./{}**_.",
                 "***{}***", "***{}***.", "***./{}***")
        paths = (("skills/a/SKILL.md", "skills/a/SKILL.md"),
                 ("skills/a", "skills/a/SKILL.md"),
                 (".claude/skills/a/SKILL.md", ".claude/skills/a/SKILL.md"),
                 (".claude/skills/a", ".claude/skills/a/SKILL.md"),
                 ("skills/a/__pkg__/SKILL.md", "skills/a/__pkg__/SKILL.md"))
        for path, listed in paths:
            for changed in (listed, "README.md", "skills/a-other/SKILL.md"):
                args = [f"{form.format(path)} docs/x.md" for form in ("{}", *forms)]
                plain, *results = self.covered_by_line(args, changed)
                for form, result in zip(forms, results):
                    with self.subTest(form=form, path=path, changed=changed):
                        self.assertEqual(result, plain)

    def test_wildcards_are_not_read_as_emphasis(self):
        near, other = "skills/a/SKILL.md", "skills/a-other/SKILL.md"
        both = f"{near}, {other}"
        rows = (("**/SKILL.md", both), ("**/skills/**", both), ("**/*.md", both), ("skills/**", both),
                ("*/a/*", near), ("*skills*", both), ("**/skills/a/**", near), ("skills/*/SKILL.md", both),
                ("**", both), ("*skills/a*", both), ("**/a/**", near))
        lst = f"{near}\n{other}\n"
        proc = self.check([tool_call(args=f"{glob} docs/x.md") for glob, _ in rows], list_text=lst)
        self.assertEqual(proc.stdout.splitlines(), [violation(n, want) for n, (_, want) in enumerate(rows, start=1)])

    # LIST_FILE

    def test_quoted_list_line_is_stripped(self):
        self.assertViolation(self.check([tool_call()], list_text=f'"{SKILL}"\n'), violation(1, SKILL))

    def test_empty_list_file_is_valid(self):
        self.assertNoViolation(self.check([tool_call()], changed=()))

    # Exit 2

    def test_usage_errors(self):
        lst = self.write("list.txt", "")
        t = self.write("t.jsonl", "")
        for argv in ([], ["--changed", str(lst)], [str(t)], ["--changed"]):
            with self.subTest(argv=argv):
                self.assertUsageError(self.run_script(argv))

    def test_missing_files_are_usage_errors(self):
        lst = self.write("list.txt", "")
        t = self.write("t.jsonl", "")
        self.assertUsageError(self.run_script(["--changed", str(lst), str(self.base / "nope.jsonl")]))
        self.assertUsageError(self.run_script(["--changed", str(self.base / "nope.txt"), str(t)]))

    def test_dangling_symlinks_are_usage_errors(self):
        lst = self.write("list.txt", "")
        t = self.write("t.jsonl", "")
        dangling = self.base / "dangling"
        os.symlink(self.base / "gone", dangling)
        self.assertUsageError(self.run_script(["--changed", str(lst), str(dangling)]))
        self.assertUsageError(self.run_script(["--changed", str(dangling), str(t)]))

    def test_bad_json_line_is_usage_error(self):
        self.assertUsageError(self.check(["{not json"]))

    def test_non_object_json_line_is_usage_error(self):
        for raw in ("[1, 2]", '"text"', "3", "null"):
            with self.subTest(raw=raw):
                self.assertUsageError(self.check([raw]))

    def test_blank_lines_are_not_errors(self):
        self.assertViolation(self.check([tool_call(), "", "   "]), violation(1, SKILL))

    # Encoding, paths, symlinks, cwd

    def test_non_ascii_skill_path(self):
        p = "skills/revisi\u00f3n/SKILL.md"
        self.assertViolation(self.check([tool_call()], changed=(p,)), violation(1, p))
        self.assertViolation(self.check([tool_call(args=p)], changed=("README.md",)), violation(1, p))

    def test_spaces_in_temp_dir(self):
        self.base = self.base / "a b c"
        self.base.mkdir()
        self.assertViolation(self.check([tool_call()]), violation(1, SKILL))

    def test_symlinked_transcript_is_read(self):
        lst = self.write("list.txt", f"{SKILL}\n")
        real = self.write("real.jsonl", jsonl([tool_call()]))
        link = self.base / "link.jsonl"
        os.symlink(real, link)
        self.assertViolation(self.run_script(["--changed", str(lst), str(link)]), violation(1, SKILL))

    def test_run_from_subfolder(self):
        sub = self.base / "sub" / "deeper"
        sub.mkdir(parents=True)
        self.assertViolation(self.check([tool_call()], cwd=sub), violation(1, SKILL))

    def test_hooks_argument_counts_and_tools_glob_does_not(self):
        self.assertEqual(self.check([tool_call(args="hooks/")]).returncode, 1)
        self.assertEqual(self.check([tool_call(args="tools/*")]).returncode, 0)

    def test_sample_argument_table(self):
        # Rows: (Skill tool args, changed file, wanted exit code). "\u0040" is the at sign.
        rows = [
            ('\u0040skills/two-stage-review/SKILL.md', 'README.md', 1),
            ('skills/two-stage-review/SKILL.md, src/a.py', 'README.md', 1),
            ('skills/two-stage-review/SKILL.md:10-20', 'README.md', 1),
            ('skills/two-stage-review/*', 'skills/two-stage-review/SKILL.md', 1),
            ('docs/*.md', 'skills/two-stage-review/SKILL.md', 0),
            ('docs/**/*.md', 'skills/two-stage-review/SKILL.md', 0),
            ('skills/two-stage-review/*.py', 'skills/two-stage-review/SKILL.md', 0),
            ('skills/**/*.py', 'skills/two-stage-review/SKILL.md', 0),
            ('plugins/*/skills/two-stage-review/SKILL.md', 'README.md', 1),
            ('*/skills/two-stage-review/SKILL.md src/a.py', 'skills/two-stage-review/SKILL.md', 1),
            ('**/SKILL.md src/a.py', 'skills/two-stage-review/SKILL.md', 1),
            ('skills/two-stage-review/*.md', 'README.md', 1),
            ('\u0040skills/two-stage-review/SKILL.md#L10-20', 'README.md', 1),
            ('\u0040skills/two-stage-review/SKILL.md#L10-20', 'skills/two-stage-review/SKILL.md', 1),
            ('skills/two-stage-review/SKILL.md#L10', 'skills/two-stage-review/SKILL.md', 1),
            ('src/a.py,skills/two-stage-review/SKILL.md', 'skills/two-stage-review/SKILL.md', 1),
            ('skills/two-stage-review/SKILL.md,src/a.py', 'skills/two-stage-review/SKILL.md', 1),
            ('**skills/two-stage-review/SKILL.md**', 'README.md', 1),
            ('skills/other*/SKILL.md', 'skills/two-stage-review/SKILL.md', 0),
            ('src/a.py,', 'skills/two-stage-review/SKILL.md', 0),
            ('*.md src/a.py', 'skills/two-stage-review/SKILL.md', 1),
            ('[x](skills/two-stage-review/SKILL.md)', 'skills/two-stage-review/SKILL.md', 1),
            ('[x](skills/two-stage-review/SKILL.md)', 'README.md', 1),
            ('skills/two-stage-review/SKILL.md', 'README.md', 1),
            ('src/a.py', 'skills/two-stage-review/SKILL.md', 0),
            ('hooks/a.sh hooks/b.sh', 'skills/two-stage-review/SKILL.md', 0),
            ('review skills/two-stage-review/SKILL.md please', 'README.md', 1),
            ('<skills/two-stage-review/SKILL.md>', 'README.md', 1),
            ('"skills/two-stage-review/SKILL.md".', 'README.md', 1),
            ('_skills/two-stage-review/SKILL.md_', 'README.md', 1),
            ('skills/two-stage-review/', 'skills/two-stage-review/SKILL.md', 1),
            ('./skills', 'skills/two-stage-review/SKILL.md', 1),
            ('skills/testing', 'skills/two-stage-review/SKILL.md', 0),
            ('skills/testing/SKILL.md src/a.py', 'skills/two-stage-review/SKILL.md', 1),
            ('skills/t*/SKILL.md', 'skills/two-stage-review/SKILL.md', 1),
            ('skills/x*/SKILL.md', 'skills/two-stage-review/SKILL.md', 0),
            ('tools/*.py', 'skills/two-stage-review/SKILL.md', 0),
            ('--fix high', 'skills/two-stage-review/SKILL.md', 1),
            ('', 'skills/two-stage-review/SKILL.md', 1),
            ('PR 42', 'skills/two-stage-review/SKILL.md', 1),
        ]
        for args, changed, want in rows:
            with self.subTest(args=args, changed=changed):
                proc = self.check([tool_call(args=args)], changed=(changed,))
                self.assertEqual(proc.returncode, want, proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main()
