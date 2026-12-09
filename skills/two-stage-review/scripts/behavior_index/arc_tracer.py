"""Trace a module run and write its line and branch coverage as an lcov file.

The tracer records line events for every file under a source root, leaving out
test files, then writes one lcov record per file that ran. A conditional line
gets one BRDA arm per successor line, so a tool can tell which arm ran.

Usage: arc_tracer.py <source_root> <lcov_out> -- <module>
"""

import ast
import contextlib
import dis
import inspect
import os
import runpy
import sys
from collections import Counter, defaultdict

USAGE = "usage: arc_tracer.py <source_root> <lcov_out> -- <module>"
CONDITIONAL_MARKERS = ("POP_JUMP", "_IF_")
NEVER_RAN = "-"
RETURN = "return"
SUSPENDABLE_FLAGS = (inspect.CO_GENERATOR | inspect.CO_COROUTINE
                     | inspect.CO_ASYNC_GENERATOR)


def _is_test_file(rel):
    """Return True for a test file: test_*, *_test.py, conftest.py, or a tests dir."""
    parts = rel.split("/")
    name = parts[-1]
    if name.startswith("test_") or name.endswith("_test.py"):
        return True
    if name == "conftest.py":
        return True
    return "tests" in parts[:-1] or "test" in parts[:-1]


def _is_conditional(opname):
    return all(marker in opname for marker in CONDITIONAL_MARKERS)


def _walk_code(code):
    """Yield a code object and every code object nested inside it."""
    yield code
    for const in code.co_consts:
        if hasattr(const, "co_code"):
            yield from _walk_code(const)


def _offset_lines(code):
    """Map each bytecode offset of one code object to its source line."""
    lines = {}
    for start, end, line in code.co_lines():
        for offset in range(start, end):
            lines[offset] = line
    return lines


def _docstring_line(tree):
    """Return the line of the module docstring, or None when there is none."""
    if not tree.body:
        return None
    first = tree.body[0]
    is_doc = (isinstance(first, ast.Expr)
              and isinstance(first.value, ast.Constant)
              and isinstance(first.value.value, str))
    return first.lineno if is_doc else None


def _executable_lines(code, doc_line):
    """Return every line that holds code, minus the module docstring line."""
    lines = set()
    for sub in _walk_code(code):
        for _start, _end, line in sub.co_lines():
            if line:
                lines.add(line)
    lines.discard(doc_line)
    return lines


def _is_jump(opname):
    """Return True for an unconditional jump instruction."""
    return opname.startswith("JUMP") and "_IF_" not in opname


def _arm_target(instructions, by_offset, offset_line, starts, index, line):
    """Return where control goes when it reaches instructions[index].

    The result is the next source line that raises a line event, RETURN when
    the frame returns without one, or None when another conditional on the same
    line comes first (internal flow of `a and b`) or the walk cannot end.
    Unconditional jumps are followed. Python 3.14 puts a NOT_TAKEN instruction
    after each conditional jump with the jump's own line, so it is passed over
    like any other instruction on the jump's line.
    """
    seen = set()
    evented = False
    stepped = False
    while index < len(instructions) and index not in seen:
        seen.add(index)
        instr = instructions[index]
        if instr.opname == "NOT_TAKEN":
            index += 1
            continue
        here = offset_line.get(instr.offset)
        if here not in (None, line) and (evented or instr.offset in starts):
            return None if stepped else here
        if _is_conditional(instr.opname):
            return None
        if instr.opname.startswith("RETURN"):
            return RETURN
        evented = False
        if _is_jump(instr.opname):
            index = by_offset[instr.argval]
            evented = instr.argval <= instr.offset
        else:
            index += 1
            stepped = True
    return None


def _branch_sites(code):
    """Yield (line, fall-through target, jump target) for each conditional jump."""
    for sub in _walk_code(code):
        offset_line = _offset_lines(sub)
        starts = {start for start, _end, line in sub.co_lines() if line}
        instructions = list(dis.get_instructions(sub))
        by_offset = {instr.offset: i for i, instr in enumerate(instructions)}
        for index, instr in enumerate(instructions):
            if not _is_conditional(instr.opname):
                continue
            line = offset_line.get(instr.offset)
            if line is not None:
                fall = _arm_target(
                    instructions, by_offset, offset_line, starts, index + 1, line)
                jump = _arm_target(
                    instructions, by_offset, offset_line, starts,
                    by_offset[instr.argval], line)
                yield line, fall, jump


def _first_site_per_line(sites):
    """Keep one site per line, skipping sites that are not two distinct arms.

    A site with an unfollowable target, or whose two targets are the same, is
    internal flow within the line (the first test of `a and b`, a ternary), not
    an arm of the statement, so it is skipped. The first remaining site wins.
    """
    chosen = {}
    for line, fall, jump in sites:
        if fall is None or jump is None or fall == jump or line in chosen:
            continue
        chosen[line] = (fall, jump)
    return chosen


def _compile_source(abs_path):
    """Compile a source file; return (code object, docstring line)."""
    with open(abs_path, "rb") as handle:
        data = handle.read()
    tree = ast.parse(data, filename=abs_path)
    return compile(tree, abs_path, "exec"), _docstring_line(tree)


def _brda(line, arm, count):
    """Format one lcov BRDA record for one arm of a branch line."""
    return "BRDA:%d,0,%d,%s" % (line, arm, count)


class _Recorder:
    """Counts line events and successor lines for files under one source root."""

    def __init__(self, source_root):
        self.root = os.path.realpath(source_root)
        self.prefix = self.root + os.sep
        self.key_cache = {}
        self.abs_paths = {}
        self.counts = Counter()
        self.successors = defaultdict(Counter)
        self.opnames = {}
        self.paused = {}

    def _source_key(self, filename):
        """Return the relative path for a traced file, or None if it is not traced."""
        if filename in self.key_cache:
            return self.key_cache[filename]
        key = None
        if not filename.startswith("<"):
            abs_path = os.path.realpath(filename)
            if abs_path.startswith(self.prefix):
                rel = os.path.relpath(abs_path, self.root).replace(os.sep, "/")
                if not _is_test_file(rel):
                    key = rel
                    self.abs_paths[rel] = abs_path
        self.key_cache[filename] = key
        return key

    def _record_line(self, rel, previous, line):
        self.counts[(rel, line)] += 1
        if previous is not None:
            self.successors[(rel, previous)][line] += 1

    def _record_return(self, rel, previous):
        if previous is not None:
            self.successors[(rel, previous)][RETURN] += 1

    def _leaves_by_return(self, frame):
        """Return True when the frame is leaving through a RETURN instruction.

        A return event also fires when an exception leaves the frame and when a
        generator or coroutine pauses at a yield or await. The instruction at
        f_lasti tells these apart: only a RETURN_* instruction is a return.
        """
        code = frame.f_code
        table = self.opnames.get(code)
        if table is None:
            table = {instr.offset: instr.opname for instr in dis.get_instructions(code)}
            self.opnames[code] = table
        return table.get(frame.f_lasti, "").startswith("RETURN")

    def global_trace(self, frame, event, _arg):
        """Trace call events; return a local tracer for frames under the root."""
        rel = self._source_key(frame.f_code.co_filename)
        if rel is None:
            return None
        # A resumed generator or coroutine gets a new call event; the line it
        # paused on is the predecessor of its next line event.
        return self._local_trace(rel, self.paused.pop(frame, None))

    def _local_trace(self, rel, previous):
        def local(frame, event, _arg):
            nonlocal previous
            if event == "line":
                line = frame.f_lineno
                self._record_line(rel, previous, line)
                previous = line
            elif event == "return":
                if self._leaves_by_return(frame):
                    self._record_return(rel, previous)
                elif frame.f_code.co_flags & SUSPENDABLE_FLAGS:
                    # A pause at yield or await, or an exception leaving a
                    # generator. Only a pause resumes, so an exception that
                    # leaves a generator keeps its entry until the run ends.
                    self.paused[frame] = previous
            return local

        return local

    def write_lcov(self, lcov_path):
        """Write one lcov record per file whose code ran."""
        with open(lcov_path, "w", encoding="utf-8") as handle:
            for rel in sorted({key[0] for key in self.counts}):
                handle.write(self._record_text(rel))

    def _record_text(self, rel):
        code, doc_line = _compile_source(self.abs_paths[rel])
        out = ["TN:", "SF:" + rel]
        out.extend(self._da_lines(rel, code, doc_line))
        out.extend(self._branch_lines(rel, code))
        out.append("end_of_record")
        return "\n".join(out) + "\n"

    def _da_lines(self, rel, code, doc_line):
        return ["DA:%d,%d" % (line, self.counts[(rel, line)])
                for line in sorted(_executable_lines(code, doc_line))]

    def _branch_lines(self, rel, code):
        out = []
        chosen = _first_site_per_line(_branch_sites(code))
        for line in sorted(chosen):
            fall, jump = chosen[line]
            out.extend(self._arm_lines(rel, line, fall, jump))
        return out

    def _arm_lines(self, rel, line, fall, jump):
        if self.counts[(rel, line)] == 0:
            return [_brda(line, 0, NEVER_RAN), _brda(line, 1, NEVER_RAN)]
        taken = self.successors[(rel, line)]
        return [_brda(line, 0, taken[fall]), _brda(line, 1, taken[jump])]


def trace_to_lcov(source_root, entry, lcov_path):
    """Run entry() under a tracer, then write the lcov file for source_root."""
    recorder = _Recorder(source_root)
    previous = sys.gettrace()
    sys.settrace(recorder.global_trace)
    try:
        entry()
    finally:
        sys.settrace(previous)
        recorder.write_lcov(lcov_path)


def _module_entry(source_root, module):
    """Build an entry that runs a module as __main__ with source_root first on sys.path."""

    def entry():
        sys.path.insert(0, source_root)
        sys.argv = [module]
        runpy.run_module(module, run_name="__main__", alter_sys=True)

    return entry


def _exit_code(code):
    """Map a SystemExit code to a process exit status."""
    if code is None:
        return 0
    if isinstance(code, int):
        return int(code)
    sys.stderr.write(str(code) + "\n")
    return 1


def _run_traced(source_root, lcov_path, module):
    """Run a module under the tracer and return its exit status."""
    try:
        trace_to_lcov(source_root, _module_entry(source_root, module), lcov_path)
    except SystemExit as exc:
        return _exit_code(exc.code)
    except Exception:
        sys.excepthook(*sys.exc_info())
        return 1
    return 0


def _argv_is_valid(argv):
    """Return True when argv has the shape <source_root> <lcov_out> -- <module>."""
    return len(argv) == 4 and argv[2] == "--"


@contextlib.contextmanager
def _restored_interpreter_state():
    """Restore sys.argv, sys.path and sys.dont_write_bytecode when the block exits."""
    saved_argv = sys.argv
    saved_path = list(sys.path)
    saved_write = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        yield
    finally:
        sys.argv = saved_argv
        sys.path[:] = saved_path
        sys.dont_write_bytecode = saved_write


def main(argv):
    if not _argv_is_valid(argv):
        sys.stderr.write(USAGE + "\n")
        return 2
    source_root = os.path.abspath(argv[0])
    lcov_path, module = argv[1], argv[3]
    with _restored_interpreter_state():
        return _run_traced(source_root, lcov_path, module)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
