"""Tests for behavior_index arc_tracer.py: trace a run and write an lcov file.

Each test builds its own temporary source tree, writes small module files
into it, runs the seam (in process, or the CLI in a subprocess), and checks
the lcov file the run wrote. Standard library only.
"""

import asyncio
import contextlib
import importlib
import importlib.util
import io
import itertools
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
import uuid
from pathlib import Path

ARC_TRACER_PATH = Path(__file__).resolve().parent.parent / "arc_tracer.py"
FIXTURE_MINIAPP = Path(__file__).resolve().parent / "fixtures" / "miniapp"
TEST_BASENAMES = {"test_pricing_features.py", "test_pricing_unit.py"}


def _load_arc_tracer():
    """Load arc_tracer.py by file path, independent of the current directory."""
    spec = importlib.util.spec_from_file_location("arc_tracer", ARC_TRACER_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


arc_tracer = _load_arc_tracer()

SRC_F = """\
def f(x):
    total = 0
    if x > 0:
        total = 1
    return total
"""

SRC_G = """\
def g(x):
    if x:
        return 1
    return 2
"""

SRC_TERNARY = """\
def pick(x):
    y = 1 if x else 2
    return y
"""

SRC_SPLIT = """\
def split(x):
    if x:
        y = 1
    z = 2
    return z
"""

SRC_DOCSTRING = '''\
"""Docstring for the docstring test.

More text.
"""
X = 1
'''


def _unique(prefix):
    return prefix + "_" + uuid.uuid4().hex[:12]


def _lineno(text, marker):
    """Return the 1-based line number of the first line holding marker."""
    for number, line in enumerate(textwrap.dedent(text).splitlines(), start=1):
        if marker in line:
            return number
    raise AssertionError("marker not in source: " + marker)


def _parse_lcov(path):
    """Return {SF path: {"da": {line: count}, "brda": {(line, arm): taken}}}."""
    records = {}
    current = None
    with open(path, encoding="utf-8") as handle:
        for raw in handle:
            text = raw.rstrip("\n")
            if text.startswith("SF:"):
                current = {"da": {}, "brda": {}}
                records[text[len("SF:"):]] = current
            elif current is None:
                continue
            elif text.startswith("DA:"):
                parts = text[len("DA:"):].split(",")
                current["da"][int(parts[0])] = int(parts[1])
            elif text.startswith("BRDA:"):
                parts = text[len("BRDA:"):].split(",")
                current["brda"][(int(parts[0]), int(parts[2]))] = parts[3]
            elif text == "end_of_record":
                current = None
    return records


def _write_files(root, files):
    """Write {relative path: source text} under root; the text is dedented."""
    for rel, text in files.items():
        path = os.path.join(root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(textwrap.dedent(text))
    importlib.invalidate_caches()


def _forget_modules(top_name):
    """Drop a top-level module name and every submodule from sys.modules."""
    for key in list(sys.modules):
        if key == top_name or key.startswith(top_name + "."):
            sys.modules.pop(key, None)


def _drop_path(path):
    while path in sys.path:
        sys.path.remove(path)


def _make_tree(test):
    """Create a temporary directory that is removed after the test."""
    tmp = tempfile.TemporaryDirectory()
    test.addCleanup(tmp.cleanup)
    return tmp.name


def _make_entry(test, paths, names, action=None):
    """Build an entry callable: put each path first on sys.path, import each name."""
    for name in names:
        test.addCleanup(_forget_modules, name.split(".")[0])
    for path in paths:
        test.addCleanup(_drop_path, path)

    def entry():
        for path in paths:
            sys.path.insert(0, path)
        modules = [importlib.import_module(name) for name in names]
        if action is not None:
            action(modules)

    return entry


def _run_trace(root, entry):
    """Run trace_to_lcov for root and entry; return the lcov path it writes."""
    lcov = os.path.join(root, "out.lcov")
    arc_tracer.trace_to_lcov(root, entry, lcov)
    return lcov


def _assert_lcov(test, lcov):
    test.assertTrue(os.path.exists(lcov), "trace_to_lcov wrote no lcov file")
    return _parse_lcov(lcov)


class ArcTracerTest(unittest.TestCase):

    def test_mini_app_cli_lists_pricing_with_feature_lcov_lines(self):
        out_dir = _make_tree(self)
        lcov = os.path.join(out_dir, "feature.lcov")
        head = str(FIXTURE_MINIAPP / "head")
        result = subprocess.run(
            [sys.executable, str(ARC_TRACER_PATH), head, lcov, "--",
             "tests.test_pricing_features"],
            capture_output=True, text=True, timeout=120,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        actual = _assert_lcov(self, lcov)
        expected = _parse_lcov(str(FIXTURE_MINIAPP / "expected" / "feature.lcov"))

        self.assertIn("app/pricing.py", actual)
        self.assertEqual(
            [sf for sf in actual if os.path.basename(sf) in TEST_BASENAMES], [])
        actual_pricing = actual["app/pricing.py"]
        expected_pricing = expected["app/pricing.py"]
        self.assertEqual(sorted(actual_pricing["da"]), sorted(expected_pricing["da"]))
        for line, count in actual_pricing["da"].items():
            self.assertGreaterEqual(count, 1, "DA line %d never ran" % line)
        self.assertEqual(actual_pricing["brda"], expected_pricing["brda"])

    def test_if_body_line_has_count_when_condition_holds(self):
        root = _make_tree(self)
        name = _unique("branch_true")
        _write_files(root, {name + ".py": SRC_F})
        entry = _make_entry(self, [root], [name], lambda mods: mods[0].f(1))
        records = _assert_lcov(self, _run_trace(root, entry))

        body = _lineno(SRC_F, "total = 1")
        self.assertIn(name + ".py", records)
        self.assertGreaterEqual(records[name + ".py"]["da"].get(body, 0), 1)

    def test_if_body_line_listed_with_zero_count_when_condition_fails(self):
        root = _make_tree(self)
        name = _unique("branch_false")
        _write_files(root, {name + ".py": SRC_F})
        entry = _make_entry(self, [root], [name], lambda mods: mods[0].f(-1))
        records = _assert_lcov(self, _run_trace(root, entry))

        body = _lineno(SRC_F, "total = 1")
        if_line = _lineno(SRC_F, "if x > 0:")
        da = records[name + ".py"]["da"]
        brda = records[name + ".py"]["brda"]
        self.assertIn(body, da)
        self.assertEqual(da.get(body), 0)
        self.assertEqual(brda.get((if_line, 0)), "0")
        self.assertEqual(brda.get((if_line, 1)), "1")

    def test_conditional_line_that_never_ran_has_dash_arms(self):
        root = _make_tree(self)
        name = _unique("never_ran")
        _write_files(root, {name + ".py": SRC_G})
        entry = _make_entry(self, [root], [name])
        records = _assert_lcov(self, _run_trace(root, entry))

        if_line = _lineno(SRC_G, "if x:")
        body = _lineno(SRC_G, "return 1")
        da = records[name + ".py"]["da"]
        brda = records[name + ".py"]["brda"]
        self.assertIn(body, da)
        self.assertEqual(da.get(body), 0)
        self.assertEqual(brda.get((if_line, 0)), "-")
        self.assertEqual(brda.get((if_line, 1)), "-")

    def test_function_called_on_both_branches_takes_both_arms(self):
        root = _make_tree(self)
        name = _unique("both_arms")
        _write_files(root, {name + ".py": SRC_F})

        def call_both(mods):
            mods[0].f(1)
            mods[0].f(-1)

        entry = _make_entry(self, [root], [name], call_both)
        records = _assert_lcov(self, _run_trace(root, entry))

        if_line = _lineno(SRC_F, "if x > 0:")
        brda = records[name + ".py"]["brda"]
        self.assertEqual(brda.get((if_line, 0)), "1")
        self.assertEqual(brda.get((if_line, 1)), "1")

    def test_one_line_conditional_with_same_successor_has_no_brda(self):
        root = _make_tree(self)
        name = _unique("ternary")
        _write_files(root, {name + ".py": SRC_TERNARY})

        def call_both(mods):
            mods[0].pick(True)
            mods[0].pick(False)

        entry = _make_entry(self, [root], [name], call_both)
        records = _assert_lcov(self, _run_trace(root, entry))

        ternary_line = _lineno(SRC_TERNARY, "y = 1 if x else 2")
        da = records[name + ".py"]["da"]
        brda = records[name + ".py"]["brda"]
        self.assertIn(ternary_line, da)
        self.assertEqual([key for key in brda if key[0] == ternary_line], [])

    def test_and_condition_on_one_line_reports_both_arms_once(self):
        root = _make_tree(self)
        name = _unique("and_arms")
        src = """\
            def both(x):
                if x > 0 and x < 5:
                    return 1
                return 2
            """
        _write_files(root, {name + ".py": src})

        def call_both(mods):
            mods[0].both(1)
            mods[0].both(9)

        entry = _make_entry(self, [root], [name], call_both)
        records = _assert_lcov(self, _run_trace(root, entry))

        if_line = _lineno(src, "if x > 0 and x < 5:")
        brda = records[name + ".py"]["brda"]
        arms = [key for key in brda if key[0] == if_line]
        self.assertEqual(len(arms), 2, arms)
        self.assertEqual(brda.get((if_line, 0)), "1")
        self.assertEqual(brda.get((if_line, 1)), "1")

    def test_or_condition_on_one_line_reports_both_arms_once(self):
        root = _make_tree(self)
        name = _unique("or_arms")
        src = """\
            def either(x):
                if x < 0 or x > 5:
                    return 1
                return 2
            """
        _write_files(root, {name + ".py": src})

        def call_both(mods):
            mods[0].either(9)
            mods[0].either(3)

        entry = _make_entry(self, [root], [name], call_both)
        records = _assert_lcov(self, _run_trace(root, entry))

        if_line = _lineno(src, "if x < 0 or x > 5:")
        brda = records[name + ".py"]["brda"]
        arms = [key for key in brda if key[0] == if_line]
        self.assertEqual(len(arms), 2, arms)
        self.assertEqual(brda.get((if_line, 0)), "1")
        self.assertEqual(brda.get((if_line, 1)), "1")

    def test_if_with_separate_body_line_writes_brda_arms(self):
        root = _make_tree(self)
        name = _unique("split_arms")
        _write_files(root, {name + ".py": SRC_SPLIT})
        entry = _make_entry(self, [root], [name], lambda mods: mods[0].split(True))
        records = _assert_lcov(self, _run_trace(root, entry))

        if_line = _lineno(SRC_SPLIT, "if x:")
        brda = records[name + ".py"]["brda"]
        self.assertEqual(brda.get((if_line, 0)), "1")
        self.assertEqual(brda.get((if_line, 1)), "0")

    def test_file_outside_source_root_is_not_listed(self):
        root = _make_tree(self)
        outside = _make_tree(self)
        inside = _unique("inside")
        outside_name = _unique("outside_mod")
        _write_files(root, {inside + ".py": "VALUE = 1\n"})
        _write_files(outside, {outside_name + ".py": "VALUE = 2\n"})
        entry = _make_entry(self, [root, outside], [inside, outside_name])
        records = _assert_lcov(self, _run_trace(root, entry))

        self.assertIn(inside + ".py", records)
        self.assertEqual(
            [sf for sf in records if os.path.basename(sf) == outside_name + ".py"], [])

    def test_test_files_under_source_root_are_not_listed(self):
        root = _make_tree(self)
        helper = _unique("test_helper")
        pkg = _unique("pkg")
        normal = _unique("normal")
        _write_files(root, {
            helper + ".py": "HELPER = 1\n",
            pkg + "/tests/helper.py": "HELPER = 2\n",
            normal + ".py": "APP = 3\n",
        })
        entry = _make_entry(
            self, [root], [helper, pkg + ".tests.helper", normal])
        records = _assert_lcov(self, _run_trace(root, entry))

        self.assertIn(normal + ".py", records)
        self.assertEqual(
            [sf for sf in records if os.path.basename(sf) == helper + ".py"], [])
        self.assertEqual(
            [sf for sf in records if "tests" in sf.split("/")[:-1]], [])

    def test_module_docstring_line_is_not_a_da_line(self):
        root = _make_tree(self)
        name = _unique("docstring")
        _write_files(root, {name + ".py": SRC_DOCSTRING})
        entry = _make_entry(self, [root], [name])
        records = _assert_lcov(self, _run_trace(root, entry))

        da = records[name + ".py"]["da"]
        self.assertNotIn(_lineno(SRC_DOCSTRING, '"""Docstring'), da)
        self.assertGreaterEqual(da.get(_lineno(SRC_DOCSTRING, "X = 1"), 0), 1)

    def test_entry_exception_writes_lcov_and_reraises(self):
        root = _make_tree(self)
        name = _unique("raising")
        _write_files(root, {name + ".py": "VALUE = 1\n"})

        def raise_after_import(mods):
            raise ValueError("entry failed")

        entry = _make_entry(self, [root], [name], raise_after_import)
        lcov = os.path.join(root, "out.lcov")
        before = sys.gettrace()
        with self.assertRaises(ValueError):
            arc_tracer.trace_to_lcov(root, entry, lcov)

        records = _assert_lcov(self, lcov)
        self.assertIn(name + ".py", records)
        self.assertIs(sys.gettrace(), before)

    def test_gettrace_is_active_during_entry_and_restored_after(self):
        root = _make_tree(self)
        name = _unique("restore")
        _write_files(root, {name + ".py": "VALUE = 1\n"})
        seen = []

        def record_trace(mods):
            seen.append(sys.gettrace())

        entry = _make_entry(self, [root], [name], record_trace)
        before = sys.gettrace()
        lcov = _run_trace(root, entry)

        self.assertTrue(seen and seen[0] is not None,
                        "tracer was not active while entry ran")
        self.assertIs(sys.gettrace(), before)
        _assert_lcov(self, lcov)

    def test_cli_module_exit_code_three_is_returned_and_lcov_written(self):
        root = _make_tree(self)
        name = _unique("cli_exit")
        _write_files(root, {name + ".py": "raise SystemExit(3)\n"})
        lcov = os.path.join(root, "out.lcov")
        result = subprocess.run(
            [sys.executable, str(ARC_TRACER_PATH), root, lcov, "--", name],
            capture_output=True, text=True, timeout=120,
        )
        self.assertEqual(result.returncode, 3, result.stderr)
        _assert_lcov(self, lcov)

    def test_cli_uncaught_exception_exits_one_with_traceback(self):
        root = _make_tree(self)
        name = _unique("cli_raise")
        _write_files(root, {name + ".py": 'raise RuntimeError("cli boom")\n'})
        lcov = os.path.join(root, "out.lcov")
        result = subprocess.run(
            [sys.executable, str(ARC_TRACER_PATH), root, lcov, "--", name],
            capture_output=True, text=True, timeout=120,
        )
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("Traceback", result.stderr)
        self.assertIn("cli boom", result.stderr)
        _assert_lcov(self, lcov)

    def test_cli_normal_end_exits_zero_and_writes_lcov(self):
        root = _make_tree(self)
        name = _unique("cli_ok")
        _write_files(root, {name + ".py": "VALUE = 1\n"})
        lcov = os.path.join(root, "out.lcov")
        result = subprocess.run(
            [sys.executable, str(ARC_TRACER_PATH), root, lcov, "--", name],
            capture_output=True, text=True, timeout=120,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        _assert_lcov(self, lcov)

    def test_cli_wrong_argument_counts_exit_two_without_lcov(self):
        root = _make_tree(self)
        lcov = os.path.join(root, "out.lcov")
        shapes = [
            [],
            [root],
            [root, lcov],
            [root, lcov, "--"],
            [root, "--", "some_module"],
        ]
        for argv in shapes:
            with self.subTest(argv=argv):
                result = subprocess.run(
                    [sys.executable, str(ARC_TRACER_PATH)] + argv,
                    capture_output=True, text=True, timeout=120,
                )
                self.assertEqual(result.returncode, 2)
                self.assertTrue(result.stderr.strip(), "usage line missing on stderr")
                self.assertFalse(os.path.exists(lcov), "lcov written on usage error")

    def test_file_in_tree_that_never_ran_is_not_listed(self):
        root = _make_tree(self)
        used = _unique("used")
        unused = _unique("unused")
        _write_files(root, {
            used + ".py": "USED = 1\n",
            unused + ".py": "UNUSED = 2\n",
        })
        entry = _make_entry(self, [root], [used])
        records = _assert_lcov(self, _run_trace(root, entry))

        self.assertIn(used + ".py", records)
        self.assertEqual(
            [sf for sf in records if os.path.basename(sf) == unused + ".py"], [])

    def test_cli_run_writes_no_pycache_under_source_root(self):
        root = _make_tree(self)
        helper = _unique("cache_helper")
        runner = _unique("cache_runner")
        _write_files(root, {
            helper + ".py": "HELPER = 1\n",
            runner + ".py": "import %s\n" % helper,
        })
        lcov = os.path.join(root, "out.lcov")
        env = dict(os.environ)
        env.pop("PYTHONDONTWRITEBYTECODE", None)
        result = subprocess.run(
            [sys.executable, str(ARC_TRACER_PATH), root, lcov, "--", runner],
            capture_output=True, text=True, timeout=120, env=env,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        records = _assert_lcov(self, lcov)
        self.assertIn(helper + ".py", records, "the helper import never ran")
        caches = [os.path.join(dirpath, name)
                  for dirpath, dirnames, _files in os.walk(root)
                  for name in dirnames if name == "__pycache__"]
        self.assertEqual(caches, [])

    def test_cli_system_exit_with_text_code_exits_one_with_text_on_stderr(self):
        root = _make_tree(self)
        name = _unique("cli_text_exit")
        _write_files(root, {name + ".py": 'raise SystemExit("boom")\n'})
        lcov = os.path.join(root, "out.lcov")
        result = subprocess.run(
            [sys.executable, str(ARC_TRACER_PATH), root, lcov, "--", name],
            capture_output=True, text=True, timeout=120,
        )
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("boom", result.stderr)
        _assert_lcov(self, lcov)

    def test_main_in_process_returns_zero_and_restores_interpreter_state(self):
        root = _make_tree(self)
        out_dir = _make_tree(self)
        name = _unique("inproc_mod")
        _write_files(root, {name + ".py": "VALUE = 1\n"})
        self.addCleanup(_forget_modules, name)
        lcov = os.path.join(out_dir, "out.lcov")
        saved_argv = list(sys.argv)
        saved_path = list(sys.path)
        saved_write = sys.dont_write_bytecode

        status = arc_tracer.main([root, lcov, "--", name])

        self.assertEqual(status, 0)
        _assert_lcov(self, lcov)
        self.assertEqual(sys.argv, saved_argv)
        self.assertEqual(sys.path, saved_path)
        self.assertEqual(sys.dont_write_bytecode, saved_write)

    def test_suffix_test_file_and_test_dir_file_are_not_listed(self):
        root = _make_tree(self)
        suffixed = _unique("helper") + "_test"
        in_test_dir = _unique("pkg")
        normal_a = _unique("normal_a")
        normal_b = _unique("normal_b")
        _write_files(root, {
            suffixed + ".py": "HELPER = 1\n",
            in_test_dir + "/test/helper.py": "HELPER = 2\n",
            normal_a + ".py": "APP = 3\n",
            normal_b + "/mod.py": "APP = 4\n",
        })
        entry = _make_entry(self, [root], [
            suffixed, in_test_dir + ".test.helper", normal_a, normal_b + ".mod"])
        records = _assert_lcov(self, _run_trace(root, entry))

        self.assertIn(normal_a + ".py", records)
        self.assertIn(normal_b + "/mod.py", records)
        self.assertEqual(
            [sf for sf in records if os.path.basename(sf) == suffixed + ".py"], [])
        self.assertEqual(
            [sf for sf in records if "test" in sf.split("/")[:-1]], [])

    def test_cli_module_sees_only_its_own_path_as_argv(self):
        root = _make_tree(self)
        name = _unique("cli_argv")
        _write_files(root, {name + ".py": "import sys\nprint(repr(sys.argv))\n"})
        lcov = os.path.join(root, "out.lcov")
        result = subprocess.run(
            [sys.executable, str(ARC_TRACER_PATH), root, lcov, "--", name],
            capture_output=True, text=True, timeout=120,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stdout.strip(),
            repr([os.path.join(root, name + ".py")]))

    def test_non_file_filename_is_not_listed_even_under_cwd_root(self):
        root = _make_tree(self)
        normal = _unique("plain")
        _write_files(root, {normal + ".py": "APP = 1\n"})
        cwd = os.getcwd()
        self.addCleanup(os.chdir, cwd)
        os.chdir(root)

        def run_pseudo_file(mods):
            exec(compile("x = 1\n", "<string>", "exec"), {})
            mods[0].APP

        entry = _make_entry(self, [root], [normal], run_pseudo_file)
        records = _assert_lcov(self, _run_trace(root, entry))

        self.assertIn(normal + ".py", records)
        self.assertEqual(
            [sf for sf in records if sf.startswith("<")], [])

    def test_module_without_docstring_keeps_its_first_line_as_da(self):
        root = _make_tree(self)
        name = _unique("first_assign")
        _write_files(root, {name + ".py": "VALUE = 1\nOTHER = 2\n"})
        entry = _make_entry(self, [root], [name])
        records = _assert_lcov(self, _run_trace(root, entry))

        self.assertEqual(records[name + ".py"]["da"].get(1), 1)

    def test_expression_call_first_statement_is_not_a_docstring(self):
        root = _make_tree(self)
        name = _unique("first_call")
        _write_files(root, {name + ".py": 'len("ab")\nX = 1\n'})
        entry = _make_entry(self, [root], [name])
        records = _assert_lcov(self, _run_trace(root, entry))

        self.assertEqual(records[name + ".py"]["da"].get(1), 1)

    def test_bare_constant_first_statement_is_not_a_docstring(self):
        root = _make_tree(self)
        name = _unique("first_const")
        _write_files(root, {name + ".py": "42\nX = 1\n"})
        entry = _make_entry(self, [root], [name])
        records = _assert_lcov(self, _run_trace(root, entry))

        self.assertEqual(records[name + ".py"]["da"].get(1), 1)

    def test_return_line_is_counted_once_per_execution(self):
        root = _make_tree(self)
        name = _unique("ret_once")
        src = """\
            def one():
                value = 1
                return value
            """
        _write_files(root, {name + ".py": src})
        entry = _make_entry(self, [root], [name], lambda mods: mods[0].one())
        records = _assert_lcov(self, _run_trace(root, entry))

        return_line = _lineno(src, "return value")
        self.assertEqual(records[name + ".py"]["da"].get(return_line), 1)

    def test_cli_bare_system_exit_exits_zero(self):
        root = _make_tree(self)
        name = _unique("cli_bare_exit")
        _write_files(root, {name + ".py": "raise SystemExit()\n"})
        lcov = os.path.join(root, "out.lcov")
        result = subprocess.run(
            [sys.executable, str(ARC_TRACER_PATH), root, lcov, "--", name],
            capture_output=True, text=True, timeout=120,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        _assert_lcov(self, lcov)

    def test_cli_text_system_exit_prints_only_the_text(self):
        root = _make_tree(self)
        name = _unique("cli_text_only")
        _write_files(root, {name + ".py": 'raise SystemExit("boom")\n'})
        lcov = os.path.join(root, "out.lcov")
        result = subprocess.run(
            [sys.executable, str(ARC_TRACER_PATH), root, lcov, "--", name],
            capture_output=True, text=True, timeout=120,
        )
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(result.stderr, "boom\n")
        _assert_lcov(self, lcov)

    def test_main_in_process_returns_module_system_exit_code(self):
        root = _make_tree(self)
        out_dir = _make_tree(self)
        name = _unique("inproc_exit")
        _write_files(root, {name + ".py": "raise SystemExit(3)\n"})
        self.addCleanup(_forget_modules, name)
        lcov = os.path.join(out_dir, "out.lcov")

        status = arc_tracer.main([root, lcov, "--", name])

        self.assertEqual(status, 3)
        _assert_lcov(self, lcov)

    def test_main_in_process_returns_one_when_module_raises(self):
        root = _make_tree(self)
        out_dir = _make_tree(self)
        name = _unique("inproc_raise")
        _write_files(root, {name + ".py": 'raise ValueError("inproc boom")\n'})
        self.addCleanup(_forget_modules, name)
        lcov = os.path.join(out_dir, "out.lcov")
        err = io.StringIO()

        with contextlib.redirect_stderr(err):
            status = arc_tracer.main([root, lcov, "--", name])

        self.assertEqual(status, 1)
        self.assertIn("inproc boom", err.getvalue())
        _assert_lcov(self, lcov)

    def test_cli_four_args_without_separator_exit_two_without_lcov(self):
        root = _make_tree(self)
        name = _unique("cli_nosep")
        _write_files(root, {name + ".py": "VALUE = 1\n"})
        lcov = os.path.join(root, "out.lcov")
        result = subprocess.run(
            [sys.executable, str(ARC_TRACER_PATH), root, lcov, "x", name],
            capture_output=True, text=True, timeout=120,
        )
        self.assertEqual(result.returncode, 2)
        self.assertTrue(result.stderr.strip(), "usage line missing on stderr")
        self.assertFalse(os.path.exists(lcov), "lcov written on usage error")

    def test_two_live_jumps_on_one_line_keep_the_first_jumps_arms(self):
        root = _make_tree(self)
        name = _unique("two_live")
        src = """\
            def f(n, a):
                while ((n > 0 and a)
                       or n == 5):
                    n -= 1
                return n


            f(5, True)
            f(1, False)
            """
        _write_files(root, {name + ".py": src})
        entry = _make_entry(self, [root], [name])
        records = _assert_lcov(self, _run_trace(root, entry))

        first = _lineno(src, "while ((n > 0 and a)")
        second = _lineno(src, "or n == 5):")
        self.assertEqual(
            records[name + ".py"]["brda"],
            {(first, 0): "2", (first, 1): "5", (second, 0): "0", (second, 1): "2"})

    def test_if_without_else_at_function_end_counts_both_arms(self):
        root = _make_tree(self)
        name = _unique("tail_if")
        src = """\
            def tail_if(x):
                if x:
                    y = 1


            tail_if(True)
            tail_if(False)
            """
        _write_files(root, {name + ".py": src})
        entry = _make_entry(self, [root], [name])
        records = _assert_lcov(self, _run_trace(root, entry))

        if_line = _lineno(src, "if x:")
        brda = records[name + ".py"]["brda"]
        self.assertEqual(brda.get((if_line, 0)), "1")
        self.assertEqual(brda.get((if_line, 1)), "1")

    def test_if_without_else_at_function_end_with_false_only_has_one_untaken_arm(self):
        root = _make_tree(self)
        name = _unique("tail_if_false")
        src = """\
            def tail_if(x):
                if x:
                    y = 1


            tail_if(False)
            """
        _write_files(root, {name + ".py": src})
        entry = _make_entry(self, [root], [name])
        records = _assert_lcov(self, _run_trace(root, entry))

        if_line = _lineno(src, "if x:")
        brda = records[name + ".py"]["brda"]
        self.assertEqual(brda.get((if_line, 0)), "0")
        self.assertEqual(brda.get((if_line, 1)), "1")

    def test_if_as_last_statement_of_loop_body_counts_both_arms(self):
        root = _make_tree(self)
        name = _unique("loop_tail_if")
        src = """\
            def f(xs):
                for x in xs:
                    a = 1
                    if x:
                        y = 1
                return 0


            f([True, False])
            """
        _write_files(root, {name + ".py": src})
        entry = _make_entry(self, [root], [name])
        records = _assert_lcov(self, _run_trace(root, entry))

        if_line = _lineno(src, "if x:")
        brda = records[name + ".py"]["brda"]
        self.assertEqual(
            sorted((key, value) for key, value in brda.items() if key[0] == if_line),
            [((if_line, 0), "1"), ((if_line, 1), "1")])

    def test_if_as_last_statement_of_loop_body_with_true_only_has_one_untaken_arm(self):
        root = _make_tree(self)
        name = _unique("loop_tail_true")
        src = """\
            def f(xs):
                for x in xs:
                    a = 1
                    if x:
                        y = 1
                return 0


            f([True, True])
            """
        _write_files(root, {name + ".py": src})
        entry = _make_entry(self, [root], [name])
        records = _assert_lcov(self, _run_trace(root, entry))

        if_line = _lineno(src, "if x:")
        brda = records[name + ".py"]["brda"]
        # The arm index follows the bytecode layout, which differs by Python
        # version: 3.11 puts the body on arm 0, 3.13 puts it on arm 1. Versions
        # not pinned here check only the two counts, without naming the arm.
        expected_by_version = {(3, 11): ("2", "0"), (3, 13): ("0", "2")}
        arms = (brda.get((if_line, 0)), brda.get((if_line, 1)))
        if sys.version_info[:2] in expected_by_version:
            self.assertEqual(arms, expected_by_version[sys.version_info[:2]])
        else:
            self.assertEqual(sorted(arms, key=str), ["0", "2"])

    def test_if_without_else_at_function_end_whose_condition_raises_takes_no_arm(self):
        root = _make_tree(self)
        name = _unique("tail_if_raises")
        src = """\
            def chk(x):
                raise ValueError("boom")


            def tail_if(x):
                if chk(x):
                    y = 1
            """
        _write_files(root, {name + ".py": src})

        def call_raising(mods):
            try:
                mods[0].tail_if(1)
            except ValueError:
                pass

        entry = _make_entry(self, [root], [name], call_raising)
        records = _assert_lcov(self, _run_trace(root, entry))

        if_line = _lineno(src, "if chk(x):")
        brda = records[name + ".py"]["brda"]
        self.assertEqual(brda.get((if_line, 0)), "0")
        self.assertEqual(brda.get((if_line, 1)), "0")

    def test_if_await_as_last_statement_of_coroutine_counts_only_the_arm_taken(self):
        root = _make_tree(self)
        name = _unique("tail_if_await")
        src = """\
            import asyncio


            async def chk(x):
                await asyncio.sleep(0)
                return True


            async def tail_if(x):
                if await chk(x):
                    y = 1
            """
        _write_files(root, {name + ".py": src})

        def run_once(mods):
            asyncio.run(mods[0].tail_if(1))

        entry = _make_entry(self, [root], [name], run_once)
        records = _assert_lcov(self, _run_trace(root, entry))

        if_line = _lineno(src, "if await chk(x):")
        brda = records[name + ".py"]["brda"]
        self.assertEqual(brda.get((if_line, 0)), "1")
        self.assertEqual(brda.get((if_line, 1)), "0")

    def test_conftest_under_source_root_is_not_listed(self):
        root = _make_tree(self)
        pkg = _unique("pkg")
        normal = _unique("normal")
        _write_files(root, {
            pkg + "/conftest.py": "HOOK = 1\n",
            normal + ".py": "APP = 2\n",
        })
        entry = _make_entry(self, [root], [pkg + ".conftest", normal])
        records = _assert_lcov(self, _run_trace(root, entry))

        self.assertIn(normal + ".py", records)
        self.assertEqual(
            [sf for sf in records if os.path.basename(sf) == "conftest.py"], [])

    def test_module_with_only_a_comment_is_listed_without_da_lines(self):
        root = _make_tree(self)
        name = _unique("only_comment")
        _write_files(root, {name + ".py": "# nothing to run\n"})
        entry = _make_entry(self, [root], [name])
        records = _assert_lcov(self, _run_trace(root, entry))

        self.assertEqual(records[name + ".py"], {"da": {}, "brda": {}})

    def test_ternary_whose_arms_share_a_successor_has_no_brda_on_its_line(self):
        root = _make_tree(self)
        name = _unique("same_succ_multi")
        src = """\
            def f(a, b):
                p = "x" if (not a
                            and b) else ""
                return p
            """
        _write_files(root, {name + ".py": src})

        def call_all(mods):
            for combo in itertools.product((True, False), repeat=2):
                mods[0].f(*combo)

        entry = _make_entry(self, [root], [name], call_all)
        records = _assert_lcov(self, _run_trace(root, entry))

        line = _lineno(src, 'p = "x" if (not a')
        brda = records[name + ".py"]["brda"]
        self.assertEqual([key for key in brda if key[0] == line], [])


if __name__ == "__main__":
    unittest.main()
