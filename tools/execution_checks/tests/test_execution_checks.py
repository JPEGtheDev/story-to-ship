"""Hermetic tests for the execution rule checks CLI.

Covers the call contract (FILE, standard input, dash, folder, non-ASCII and spaced
paths, symlinks, first-in first-out (FIFO) pipes, unreadable file, TMPDIR with
a space), the exit codes, the
four checks (commitment-line, list-numbering, mode-line, forbidden-phrase), the
--multi-phase flag, and the text that triggers no check (skipped spans).

Most tests run execution_checks.main(argv) in-process with buffered UTF-8 stdio
wrappers; tests requiring cwd/env/closed-stdin and SubprocessSmokeTest invoke the
CLI as a subprocess via sys.executable -B. Non-ASCII text is written as escapes so
this file stays ASCII only.
"""

import io
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL_DIR = os.path.dirname(HERE)
TOOL = os.path.join(TOOL_DIR, "execution_checks.py")
if TOOL_DIR not in sys.path:
    sys.path.insert(0, TOOL_DIR)

import execution_checks

TIMEOUT_SECONDS = 30
STDIN_SOURCE = "<stdin>"
CHECK_COMMITMENT = "commitment-line"
CHECK_LIST = "list-numbering"
CHECK_MODE = "mode-line"
CHECK_FORBIDDEN = "forbidden-phrase"
USAGE_PREFIX = "execution_checks:"
MULTI_PHASE_FLAG = "--multi-phase"
FINDING_LINE_PATTERN = re.compile(r"^(.+):([0-9]+): ([a-z-]+): (.+)$")


class Outcome:
    """Decoded result of one tool run."""

    def __init__(self, returncode, stdout_bytes, stderr_bytes):
        self.returncode = returncode
        self.stdout = stdout_bytes.decode("utf-8", errors="replace")
        self.stderr = stderr_bytes.decode("utf-8", errors="replace")


def _run_subprocess(args, stdin_bytes=None, cwd=None, env=None):
    """Run the tool as a real subprocess with python3 -B."""
    command = [sys.executable, "-B", TOOL] + list(args)
    if stdin_bytes is None:
        proc = subprocess.run(
            command, stdin=subprocess.DEVNULL, capture_output=True,
            cwd=cwd, env=env, timeout=TIMEOUT_SECONDS,
        )
    else:
        proc = subprocess.run(
            command, input=stdin_bytes, capture_output=True,
            cwd=cwd, env=env, timeout=TIMEOUT_SECONDS,
        )
    return Outcome(proc.returncode, proc.stdout, proc.stderr)


def _run_in_process(args, stdin_bytes=None):
    """Run execution_checks.main(argv) in-process with buffered stdio streams."""
    stdin_buf = io.BytesIO(stdin_bytes if stdin_bytes is not None else b"")
    stdout_buf = io.BytesIO()
    stderr_buf = io.BytesIO()
    saved_stdin = sys.stdin
    saved_stdout = sys.stdout
    saved_stderr = sys.stderr
    try:
        sys.stdin = io.TextIOWrapper(stdin_buf, encoding="utf-8", errors="replace")
        sys.stdout = io.TextIOWrapper(stdout_buf, encoding="utf-8", errors="replace")
        sys.stderr = io.TextIOWrapper(stderr_buf, encoding="utf-8", errors="replace")
        returncode = execution_checks.main(list(args))
        sys.stdout.flush()
        sys.stderr.flush()
        return Outcome(returncode, stdout_buf.getvalue(), stderr_buf.getvalue())
    finally:
        sys.stdin = saved_stdin
        sys.stdout = saved_stdout
        sys.stderr = saved_stderr


def run_tool(args, stdin_bytes=None, cwd=None, env=None):
    """Run the tool in-process unless cwd or env requires a real subprocess."""
    if cwd is not None or env is not None:
        return _run_subprocess(args, stdin_bytes=stdin_bytes, cwd=cwd, env=env)
    return _run_in_process(args, stdin_bytes=stdin_bytes)


def run_stdin(text, args=()):
    """Run the tool with the text on standard input (UTF-8 encoded)."""
    return run_tool(list(args), stdin_bytes=text.encode("utf-8"))


def run_closed_stdin():
    """Run the tool through sh with standard input closed (sh redirection <&-)."""
    command = f"{shlex.quote(sys.executable)} -B {shlex.quote(TOOL)} <&-"
    proc = subprocess.run(
        ["sh", "-c", command], capture_output=True, timeout=TIMEOUT_SECONDS,
    )
    return Outcome(proc.returncode, proc.stdout, proc.stderr)


def assert_clean(test, outcome):
    """Exit 0 with nothing on stdout."""
    test.assertEqual(outcome.returncode, 0, msg=f"stderr was {outcome.stderr!r}")
    test.assertEqual(outcome.stdout, "", msg="stdout must be empty on exit 0")


def assert_finding(test, outcome, source, line_no, check):
    """Exit 1 with one stdout line that starts with source:line: check:."""
    test.assertEqual(outcome.returncode, 1, msg=f"stderr was {outcome.stderr!r}")
    prefix = f"{source}:{line_no}: {check}:"
    lines = outcome.stdout.splitlines()
    test.assertTrue(
        any(line.startswith(prefix) for line in lines),
        msg=f"expected a line starting {prefix!r}, got {outcome.stdout!r}",
    )


def assert_usage_error(test, outcome):
    """Exit 2 with a stderr message that starts with execution_checks:."""
    test.assertEqual(outcome.returncode, 2, msg=f"stdout was {outcome.stdout!r}")
    test.assertTrue(
        outcome.stderr.startswith(USAGE_PREFIX),
        msg=f"stderr must start with {USAGE_PREFIX!r}, got {outcome.stderr!r}",
    )


def assert_finding_count(test, outcome, expected_count):
    """Exit 1 with exactly expected_count finding lines on stdout."""
    test.assertEqual(outcome.returncode, 1, msg=f"stderr was {outcome.stderr!r}")
    lines = outcome.stdout.splitlines()
    test.assertEqual(len(lines), expected_count, msg=f"stdout was {outcome.stdout!r}")


class ToolTestCase(unittest.TestCase):
    """Gives each test a private temporary folder that is removed afterwards."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write_bytes(self, name, data, folder=None):
        path = os.path.join(folder or self.tmp, name)
        with open(path, "wb") as handle:
            handle.write(data)
        return path


class StdinAndArgumentTest(ToolTestCase):
    """Standard input, the dash argument and the call contract."""

    def test_Stdin_CleanTextNoArgument_ExitsZero(self):
        # Arrange
        text = "1. first\n2. second\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_Stdin_NoArgumentFinding_SourceIsStdin(self):
        # Arrange
        text = "1. first\n3. third\n"
        expected_line = 2
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_LIST)

    def test_Stdin_DashArgument_ReadsStandardInput(self):
        # Arrange
        text = "1. first\n3. third\n"
        expected_line = 2
        # Act
        outcome = run_stdin(text, args=["-"])
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_LIST)

    def test_Stdin_DashArgumentClean_ExitsZero(self):
        # Arrange
        text = "1. first\n2. second\n"
        # Act
        outcome = run_stdin(text, args=["-"])
        # Assert
        assert_clean(self, outcome)

    def test_Output_FindingLine_MatchesSourceLineCheckMessageFormat(self):
        # Arrange
        text = "1. first\n3. third\n"
        expected_source = STDIN_SOURCE
        expected_line = "2"
        expected_check = CHECK_LIST
        # Act
        outcome = run_stdin(text)
        # Assert
        self.assertEqual(outcome.returncode, 1, msg=f"stderr was {outcome.stderr!r}")
        match = FINDING_LINE_PATTERN.match(outcome.stdout.splitlines()[0])
        self.assertIsNotNone(match, msg=f"stdout was {outcome.stdout!r}")
        self.assertEqual(match.group(1), expected_source)
        self.assertEqual(match.group(2), expected_line)
        self.assertEqual(match.group(3), expected_check)

    def test_Output_TwoFindings_OneLineEach(self):
        # Arrange
        text = "1. a\n1. b\n1. c\n"
        expected_count = 2
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding_count(self, outcome, expected_count)

    def test_Call_UnknownOption_ExitsTwo(self):
        # Arrange
        text = "1. first\n2. second\n"
        # Act
        outcome = run_stdin(text, args=["--bogus"])
        # Assert
        assert_usage_error(self, outcome)

    def test_Call_TwoFiles_ExitsTwo(self):
        # Arrange
        first = self.write_bytes("one.md", b"1. a\n2. b\n")
        second = self.write_bytes("two.md", b"1. a\n2. b\n")
        # Act
        outcome = run_tool([first, second])
        # Assert
        assert_usage_error(self, outcome)

    def test_Call_MultiPhaseFlagWithStdin_ExitsZeroWhenValidModeLinePresent(self):
        # Arrange
        text = "MODE: Implementation\n\nBody text.\n"
        # Act
        outcome = run_stdin(text, args=[MULTI_PHASE_FLAG])
        # Assert
        assert_clean(self, outcome)


class FileInputTest(ToolTestCase):
    """FILE argument, folders, paths, symlinks, FIFOs and TMPDIR."""

    def test_File_CleanFile_ExitsZero(self):
        # Arrange
        path = self.write_bytes("clean.md", b"1. a\n2. b\n")
        # Act
        outcome = run_tool([path])
        # Assert
        assert_clean(self, outcome)

    def test_File_FindingFile_SourceIsAbsolutePathAsGiven(self):
        # Arrange
        path = self.write_bytes("draft.md", b"1. a\n3. b\n")
        expected_line = 2
        # Act
        outcome = run_tool([path])
        # Assert
        assert_finding(self, outcome, path, expected_line, CHECK_LIST)

    def test_File_RelativePathFromCwd_SourceIsPathAsGiven(self):
        # Arrange
        self.write_bytes("draft.md", b"1. a\n3. b\n")
        expected_line = 2
        # Act
        outcome = run_tool(["draft.md"], cwd=self.tmp)
        # Assert
        assert_finding(self, outcome, "draft.md", expected_line, CHECK_LIST)

    def test_Cwd_OtherFolder_ResolvesFileAndTool(self):
        # Arrange
        path = self.write_bytes("draft.md", b"1. a\n3. b\n")
        other = os.path.join(self.tmp, "elsewhere")
        os.mkdir(other)
        expected_line = 2
        # Act
        outcome = run_tool([path], cwd=other)
        # Assert
        assert_finding(self, outcome, path, expected_line, CHECK_LIST)

    def test_Path_NonAsciiNameWithSpace_SourceIsPathAsGiven(self):
        # Arrange
        name = "caf\u00e9 notes.md"
        path = self.write_bytes(name, b"1. a\n3. b\n")
        expected_line = 2
        # Act
        outcome = run_tool([path])
        # Assert
        assert_finding(self, outcome, path, expected_line, CHECK_LIST)

    def test_Symlink_ToCleanFile_ExitsZero(self):
        # Arrange
        target = self.write_bytes("good.md", b"1. a\n2. b\n")
        link = os.path.join(self.tmp, "link.md")
        os.symlink(target, link)
        # Act
        outcome = run_tool([link])
        # Assert
        assert_clean(self, outcome)

    def test_Symlink_ToFindingFile_SourceIsLinkPath(self):
        # Arrange
        target = self.write_bytes("bad.md", b"1. a\n3. b\n")
        link = os.path.join(self.tmp, "link.md")
        os.symlink(target, link)
        expected_line = 2
        # Act
        outcome = run_tool([link])
        # Assert
        assert_finding(self, outcome, link, expected_line, CHECK_LIST)

    def test_Symlink_Dangling_ExitsTwo(self):
        # Arrange
        link = os.path.join(self.tmp, "dangling.md")
        os.symlink(os.path.join(self.tmp, "absent.md"), link)
        # Act
        outcome = run_tool([link])
        # Assert
        assert_usage_error(self, outcome)

    def test_File_Fifo_ExitsTwo(self):
        # Arrange
        path = os.path.join(self.tmp, "pipe.md")
        os.mkfifo(path)
        # Act
        outcome = run_tool([path])
        # Assert
        assert_usage_error(self, outcome)

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root reads any file")
    def test_File_PermissionDenied_ExitsTwo(self):
        # Arrange
        path = self.write_bytes("locked.md", b"1. a\n3. b\n")
        os.chmod(path, 0)
        # Act
        outcome = run_tool([path])
        # Assert
        assert_usage_error(self, outcome)

    def test_File_Missing_ExitsTwo(self):
        # Arrange
        path = os.path.join(self.tmp, "absent.md")
        # Act
        outcome = run_tool([path])
        # Assert
        assert_usage_error(self, outcome)

    def test_File_Directory_ExitsTwo(self):
        # Arrange
        folder = os.path.join(self.tmp, "folder")
        os.mkdir(folder)
        # Act
        outcome = run_tool([folder])
        # Assert
        assert_usage_error(self, outcome)

    def test_File_Empty_ExitsTwo(self):
        # Arrange
        path = self.write_bytes("empty.md", b"")
        # Act
        outcome = run_tool([path])
        # Assert
        assert_usage_error(self, outcome)

    def test_Tmpdir_SpaceInPath_FileFindingReported(self):
        # Arrange
        spaced = os.path.join(self.tmp, "tmp dir")
        os.mkdir(spaced)
        path = self.write_bytes("draft.md", b"1. a\n3. b\n", folder=spaced)
        env = dict(os.environ, TMPDIR=spaced)
        expected_line = 2
        # Act
        outcome = run_tool([path], env=env)
        # Assert
        assert_finding(self, outcome, path, expected_line, CHECK_LIST)


class InputValidityTest(ToolTestCase):
    """Exit 2 for input that is not usable text, and the byte order mark (BOM) and
    carriage return and line feed (CRLF) rules."""

    def test_Stdin_Empty_ExitsTwo(self):
        # Arrange
        text = ""
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_usage_error(self, outcome)

    def test_Stdin_WhitespaceOnly_ExitsTwo(self):
        # Arrange
        text = " \n\t\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_usage_error(self, outcome)

    def test_Stdin_NotUtf8_ExitsTwo(self):
        # Arrange
        data = b"caf\xe9 text\n"
        # Act
        outcome = run_tool([], stdin_bytes=data)
        # Assert
        assert_usage_error(self, outcome)

    def test_Bom_LeadingByteOrderMark_IsDropped(self):
        # Arrange
        text = "\ufeff1. a\n1. b\n"
        expected_line = 2
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_LIST)

    def test_Crlf_ReadsAsLf_CleanTextExitsZero(self):
        # Arrange
        text = "1. a\r\n2. b\r\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_Crlf_ReadsAsLf_FindingLineNumberCountsLines(self):
        # Arrange
        text = "1. a\r\n3. b\r\n"
        expected_line = 2
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_LIST)


class CommitmentLineTest(unittest.TestCase):
    """The COMMITMENT NOT MET trigger and the three-part paragraph it must read."""

    GOOD_SENTENCE = (
        "COMMITMENT NOT MET: I committed to ship the parser. I could not complete it "
        "because the runner timed out. Next step: rerun the suite."
    )

    def test_Commitment_WellFormedParagraph_ExitsZero(self):
        # Arrange
        text = self.GOOD_SENTENCE + "\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_Commitment_CodeAndQuotedParts_ExitsZero(self):
        # Arrange
        text = (
            'COMMITMENT NOT MET: I committed to `ship the parser`. I could not complete '
            'it because "the runner timed out". Next step: `rerun the suite`.\n'
        )
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_Commitment_SoftWrappedLine_ExitsZero(self):
        # Arrange
        text = (
            "COMMITMENT NOT MET: I committed to ship the parser. I could not complete it\n"
            "because the runner timed out. Next step: rerun the suite.\n"
        )
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_Commitment_BoldMarkers_ExitsZero(self):
        # Arrange
        text = (
            "**COMMITMENT NOT MET**: I committed to **ship the parser**. I could not "
            "complete it because the runner timed out. Next step: rerun the suite.\n"
        )
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_Commitment_LowercaseTrigger_NotChecked(self):
        # Arrange
        text = "commitment not met: I committed to . I could not complete it.\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_Commitment_EmptyCommittedPart_ReportsTriggerLine(self):
        # Arrange
        text = (
            "COMMITMENT NOT MET: I committed to . I could not complete it because the "
            "runner timed out. Next step: rerun the suite.\n"
        )
        expected_line = 1
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_COMMITMENT)

    def test_Commitment_EmptyReasonPart_ReportsTriggerLine(self):
        # Arrange
        text = (
            "COMMITMENT NOT MET: I committed to ship the parser. I could not complete it "
            "because . Next step: rerun the suite.\n"
        )
        expected_line = 1
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_COMMITMENT)

    def test_Commitment_EmptyActionPart_ReportsTriggerLine(self):
        # Arrange
        text = (
            "COMMITMENT NOT MET: I committed to ship the parser. I could not complete it "
            "because the runner timed out. Next step: .\n"
        )
        expected_line = 1
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_COMMITMENT)

    def test_Commitment_BracketPlaceholderCommitted_Finding(self):
        # Arrange
        text = (
            "COMMITMENT NOT MET: I committed to [task]. I could not complete it because "
            "the runner timed out. Next step: rerun the suite.\n"
        )
        expected_line = 1
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_COMMITMENT)

    def test_Commitment_BracketPlaceholderReason_Finding(self):
        # Arrange
        text = (
            "COMMITMENT NOT MET: I committed to ship the parser. I could not complete it "
            "because [reason]. Next step: rerun the suite.\n"
        )
        expected_line = 1
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_COMMITMENT)

    def test_Commitment_BracketPlaceholderAction_TrailingPeriodIgnored_Finding(self):
        # Arrange
        text = (
            "COMMITMENT NOT MET: I committed to ship the parser. I could not complete it "
            "because the runner timed out. Next step: [concrete action].\n"
        )
        expected_line = 1
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_COMMITMENT)

    def test_Commitment_NextStepAfterBlankLine_ParagraphEnds_Finding(self):
        # Arrange
        text = (
            "COMMITMENT NOT MET: I committed to ship the parser. I could not complete it "
            "because the runner timed out.\n\nNext step: rerun the suite.\n"
        )
        expected_line = 1
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_COMMITMENT)

    def test_Commitment_NextStepInNextListItem_ParagraphEnds_Finding(self):
        # Arrange
        text = (
            "COMMITMENT NOT MET: I committed to ship the parser. I could not complete it "
            "because the runner timed out.\n- Next step: rerun the suite.\n"
        )
        expected_line = 1
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_COMMITMENT)

    def test_Commitment_TriggerOnLaterLine_ReportsThatLine(self):
        # Arrange
        text = (
            "Context line one.\nContext line two.\n"
            "COMMITMENT NOT MET: I committed to . I could not complete it because the "
            "runner timed out. Next step: rerun the suite.\n"
        )
        expected_line = 3
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_COMMITMENT)

    def test_Commitment_TwoOccurrences_SecondMalformed_ReportsSecondLineOnly(self):
        # Arrange
        text = self.GOOD_SENTENCE + "\n" + (
            "COMMITMENT NOT MET: I committed to . I could not complete it because the "
            "runner timed out. Next step: rerun the suite.\n"
        )
        expected_line = 2
        expected_count = 1
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_COMMITMENT)
        assert_finding_count(self, outcome, expected_count)

    def test_Commitment_TwoOccurrences_FirstMalformed_SpanStopsAtNextTrigger(self):
        # Arrange
        text = (
            "COMMITMENT NOT MET: I committed to ship the parser. I could not complete it "
            "because the runner timed out.\n"
            "COMMITMENT NOT MET: I committed to ship the docs. I could not complete it "
            "because the runner timed out. Next step: rerun the suite.\n"
        )
        expected_line = 1
        expected_count = 1
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_COMMITMENT)
        assert_finding_count(self, outcome, expected_count)


class ModeLineTest(unittest.TestCase):
    """A checked line that starts with MODE: must name valid phases exactly."""

    PHASES = ["Research", "Planning", "Implementation", "Verification", "Review"]

    def test_ModeLine_EachPhaseName_ExitsZero(self):
        # Arrange
        phases = self.PHASES
        # Act
        for phase in phases:
            with self.subTest(phase=phase):
                text = f"MODE: {phase}\n\nBody text.\n"
                outcome = run_stdin(text)
                # Assert
                assert_clean(self, outcome)

    def test_ModeLine_JoinedPhases_ExitsZero(self):
        # Arrange
        text = "MODE: Research / Planning\n\nBody text.\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_ModeLine_UnknownJoinedPhase_Finding(self):
        # Arrange
        text = "MODE: Research / Coding\n\nBody text.\n"
        expected_line = 1
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_MODE)

    def test_ModeLine_TrailingPeriod_Finding(self):
        # Arrange
        text = "MODE: Research.\n\nBody text.\n"
        expected_line = 1
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_MODE)

    def test_ModeLine_LowercasePhase_Finding(self):
        # Arrange
        text = "MODE: research\n\nBody text.\n"
        expected_line = 1
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_MODE)

    def test_ModeLine_EmptyPhase_Finding(self):
        # Arrange
        text = "MODE:\n\nBody text.\n"
        expected_line = 1
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_MODE)

    def test_ModeLine_EmphasisAndIndent_ExitsZero(self):
        # Arrange
        text = "   **MODE: Research**   \n\n_MODE: Planning_\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_ModeLine_EmphasisAroundInvalidPhase_Finding(self):
        # Arrange
        text = "**MODE: Coding**\n\nBody text.\n"
        expected_line = 1
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_MODE)

    def test_ModeLine_NotAtLineStart_NotChecked(self):
        # Arrange
        text = "Note: MODE: Coding\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_ModeLine_InsideFencedBlock_NotChecked(self):
        # Arrange
        text = "```\nMODE: Coding\n```\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_ModeLine_InBlockquote_NotChecked(self):
        # Arrange
        text = "> MODE: Coding\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)


class MultiPhaseFlagTest(ToolTestCase):
    """--multi-phase requires at least one valid MODE line; some lines do not count."""

    def test_MultiPhase_NoModeLine_ReportsLineOneModeFinding(self):
        # Arrange
        text = "Some text.\n"
        expected_line = 1
        # Act
        outcome = run_stdin(text, args=[MULTI_PHASE_FLAG])
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_MODE)

    def test_MultiPhase_ValidModeLineLater_ExitsZero(self):
        # Arrange
        text = "Text.\n\nMODE: Verification\n"
        # Act
        outcome = run_stdin(text, args=[MULTI_PHASE_FLAG])
        # Assert
        assert_clean(self, outcome)

    def test_MultiPhase_SinglePhaseSatisfiesRequirement_ExitsZero(self):
        # Arrange
        text = "MODE: Review\n"
        # Act
        outcome = run_stdin(text, args=[MULTI_PHASE_FLAG])
        # Assert
        assert_clean(self, outcome)

    def test_MultiPhase_BlockquoteModeLine_DoesNotCount(self):
        # Arrange
        text = "> MODE: Research\n"
        expected_line = 1
        # Act
        outcome = run_stdin(text, args=[MULTI_PHASE_FLAG])
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_MODE)

    def test_MultiPhase_IndentedCodeModeLine_DoesNotCount(self):
        # Arrange
        text = "    MODE: Research\n"
        expected_line = 1
        # Act
        outcome = run_stdin(text, args=[MULTI_PHASE_FLAG])
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_MODE)

    def test_MultiPhase_DashListModeLine_DoesNotCount(self):
        # Arrange
        text = "- MODE: Research\n"
        expected_line = 1
        # Act
        outcome = run_stdin(text, args=[MULTI_PHASE_FLAG])
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_MODE)

    def test_MultiPhase_HeadingModeLine_DoesNotCount(self):
        # Arrange
        text = "## MODE: Research\n"
        expected_line = 1
        # Act
        outcome = run_stdin(text, args=[MULTI_PHASE_FLAG])
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_MODE)

    def test_MultiPhase_LowercaseKey_DoesNotCount(self):
        # Arrange
        text = "mode: Research\n"
        expected_line = 1
        # Act
        outcome = run_stdin(text, args=[MULTI_PHASE_FLAG])
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_MODE)

    def test_MultiPhase_ModeLineInsideFence_Satisfies(self):
        # Arrange
        text = "```\nMODE: Research\n```\n"
        # Act
        outcome = run_stdin(text, args=[MULTI_PHASE_FLAG])
        # Assert
        assert_clean(self, outcome)

    def test_MultiPhase_FlagAbsent_NoModeLineNotAFinding(self):
        # Arrange
        text = "Plain text.\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)


class ForbiddenPhraseTest(unittest.TestCase):
    """Whole-word forbidden phrases, any case, split only by a single line break."""

    def test_ForbiddenPhrase_ToBeFair_Finding(self):
        # Arrange
        text = "To be fair, this works.\n"
        expected_line = 1
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_FORBIDDEN)

    def test_ForbiddenPhrase_ThereWasSomeAmbiguity_Finding(self):
        # Arrange
        text = "There was some ambiguity here.\n"
        expected_line = 1
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_FORBIDDEN)

    def test_ForbiddenPhrase_Technically_Finding(self):
        # Arrange
        text = "Technically, it works.\n"
        expected_line = 1
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_FORBIDDEN)

    def test_ForbiddenPhrase_UpperCase_Finding(self):
        # Arrange
        text = "TECHNICALLY it works.\n"
        expected_line = 1
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_FORBIDDEN)

    def test_ForbiddenPhrase_TechnicalWord_NotAFinding(self):
        # Arrange
        text = "The technical design holds.\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_ForbiddenPhrase_InsideLongerWord_NotAFinding(self):
        # Arrange
        text = "Untechnically speaking, it holds.\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_ForbiddenPhrase_SplitByOneLineBreak_ReportsStartLine(self):
        # Arrange
        text = "Intro line.\nTo be\nfair now.\n"
        expected_line = 2
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_FORBIDDEN)

    def test_ForbiddenPhrase_SplitByBlankLine_NotAFinding(self):
        # Arrange
        text = "To be\n\nfair now.\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_ForbiddenPhrase_EmphasisAroundWords_Finding(self):
        # Arrange
        text = "**To be fair**, ok.\n"
        expected_line = 1
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_FORBIDDEN)


class SkippedSpanTest(unittest.TestCase):
    """Text that triggers no check, and the text that still does."""

    def test_Skipped_BacktickFence_NotAFinding(self):
        # Arrange
        text = "```\nTechnically wrong\n```\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_Skipped_TildeFence_NotAFinding(self):
        # Arrange
        text = "~~~\nTechnically wrong\n~~~\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_Skipped_TextOutsideFence_Finding(self):
        # Arrange
        text = "Intro.\nTechnically wrong\n"
        expected_line = 2
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_FORBIDDEN)

    def test_Skipped_InlineCode_NotAFinding(self):
        # Arrange
        text = "Use `Technically` here.\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_Skipped_Blockquote_NotAFinding(self):
        # Arrange
        text = "> Technically wrong\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_Skipped_StraightDoubleQuote_NotAFinding(self):
        # Arrange
        text = 'He said "Technically wrong".\n'
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_Skipped_CurlyDoubleQuote_NotAFinding(self):
        # Arrange
        text = "He said \u201cTechnically wrong\u201d.\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_Skipped_SingleQuoteAtStart_NotAFinding(self):
        # Arrange
        text = "'Technically' is a word.\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_Skipped_SingleQuoteAfterSpace_NotAFinding(self):
        # Arrange
        text = "(see 'Technically' here)\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_Skipped_ApostropheInsideWord_OpensNothing_Finding(self):
        # Arrange
        text = "The users' Technically wrong.\n"
        expected_line = 1
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_FORBIDDEN)

    def test_Skipped_SingleQuoteBeforeDigit_OpensNothing_Finding(self):
        # Arrange
        text = "'90s Technically' ok.\n"
        expected_line = 1
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_FORBIDDEN)

    def test_Skipped_QuoteCrossesOneLineBreak_NotAFinding(self):
        # Arrange
        text = 'He said "We\nTechnically" ok.\n'
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_Skipped_QuoteCrossesBlankLine_Finding(self):
        # Arrange
        text = 'He said "start\n\nTechnically end".\n'
        expected_line = 3
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_FORBIDDEN)

    def test_Skipped_UnmatchedQuote_SkipsNothing_Finding(self):
        # Arrange
        text = 'He said "Technically wrong.\n'
        expected_line = 1
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_FORBIDDEN)

    def test_Skipped_IndentedCodeAfterBlankLine_NotAFinding(self):
        # Arrange
        text = "Intro.\n\n    Technically in code\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_Skipped_IndentedCodeAtStart_NotAFinding(self):
        # Arrange
        text = "    Technically\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_Skipped_IndentedLineInsideList_IsNotCode_Finding(self):
        # Arrange
        text = "1. Step one\n\n    Technically here\n"
        expected_line = 3
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_FORBIDDEN)

    def test_Skipped_UnclosedFence_SkipsToEnd_NotAFinding(self):
        # Arrange
        text = "```\nTechnically\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_Skipped_IndentedFenceInsideSample_DoesNotCloseOuter_Finding(self):
        # Arrange
        text = "```md\n    ```\n```\n\nTechnically wrong.\n"
        expected_line = 5
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_FORBIDDEN)

    def test_Skipped_FenceInsideListItemAtDepth_ClosesAtDepth_Finding(self):
        # Arrange
        text = "1. a\n    ```\n    Technically\n    ```\n2. b\nTechnically after\n"
        expected_line = 6
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_FORBIDDEN)


class ListNumberingTest(unittest.TestCase):
    """Items are numbered from the first, each number one more than the last."""

    def test_ListNumbering_Sequential_ExitsZero(self):
        # Arrange
        text = "1. a\n2. b\n3. c\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_ListNumbering_ParenthesisMarker_ExitsZero(self):
        # Arrange
        text = "1) a\n2) b\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_ListNumbering_FirstNumberIsFree_ExitsZero(self):
        # Arrange
        text = "5. a\n6. b\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_ListNumbering_SkippedNumber_ReportsOffendingLine(self):
        # Arrange
        text = "1. a\n3. b\n"
        expected_line = 2
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_LIST)

    def test_ListNumbering_RepeatedOne_ReportsEachOffendingLine(self):
        # Arrange
        text = "1. a\n1. b\n1. c\n"
        expected_line_two = 2
        expected_line_three = 3
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line_two, CHECK_LIST)
        assert_finding(self, outcome, STDIN_SOURCE, expected_line_three, CHECK_LIST)

    def test_ListNumbering_BareNumberIsAnItem_Finding(self):
        # Arrange
        text = "1. a\n3.\n"
        expected_line = 2
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_LIST)

    def test_ListNumbering_BareNumberCountsTowardSequence_Finding(self):
        # Arrange
        text = "1. a\n2.\n4. b\n"
        expected_line = 3
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_LIST)

    def test_ListNumbering_NestedListRestartsUnderParent_ExitsZero(self):
        # Arrange
        text = "1. Parent\n   1. child\n   2. child\n2. Parent\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_ListNumbering_NestedListNotRestarting_ReportsOffendingLine(self):
        # Arrange
        text = "1. Parent\n   1. child\n   3. child\n"
        expected_line = 3
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_LIST)

    def test_ListNumbering_IndentBelowContentColumn_SameList_ExitsZero(self):
        # Arrange
        text = "1. a\n  2. b\n3. c\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_ListNumbering_IndentBelowContentColumn_SameListWrongNumber_Finding(self):
        # Arrange
        text = "1. a\n  4. b\n"
        expected_line = 2
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_LIST)

    def test_ListNumbering_RightAlignedNumbers_ExitsZero(self):
        # Arrange
        text = " 9. a\n10. b\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_ListNumbering_BlankLineKeepsListOpen_Finding(self):
        # Arrange
        text = "1. a\n\n3. b\n"
        expected_line = 3
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_LIST)

    def test_ListNumbering_IndentedLineKeepsListOpen_Finding(self):
        # Arrange
        text = "1. a\n\n   more\n3. b\n"
        expected_line = 4
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_LIST)

    def test_ListNumbering_UnindentedLineAfterItemText_KeepsListOpen_Finding(self):
        # Arrange
        text = "1. a\nlazy line\n3. b\n"
        expected_line = 3
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_LIST)

    def test_ListNumbering_HeadingEndsList_ExitsZero(self):
        # Arrange
        text = "1. a\n# Heading\n3. b\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_ListNumbering_UnindentedTextAfterBlankEndsList_ExitsZero(self):
        # Arrange
        text = "1. a\n\nSome text\n3. b\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_ListNumbering_FencedBlockDoesNotEndList_Finding(self):
        # Arrange
        text = "1. a\n```\ncode\n```\n3. b\n"
        expected_line = 5
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_LIST)

    def test_ListNumbering_FencedBlockInsideList_ExitsZero(self):
        # Arrange
        text = "1. a\n```\ncode\n```\n2. b\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_ListNumbering_WrappedNumberLine_ReadsAsItem_Finding(self):
        # Arrange
        text = "1. We shipped in\n2020. That year\n"
        expected_line = 2
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_LIST)


class BoundaryCasesTest(unittest.TestCase):
    """Edge cases: bullets, bold labels, split triggers, fence and indent boundaries,
    quotes and inch marks, and input limits."""

    GOOD_COMMITMENT = (
        "COMMITMENT NOT MET: I committed to ship the parser. I could not complete it "
        "because the runner timed out."
    )

    def test_Commitment_BulletEndsParagraph_NextStepInBullet_Finding(self):
        # Arrange
        text = self.GOOD_COMMITMENT + "\n* Next step: rerun the suite.\n"
        expected_line = 1
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_COMMITMENT)

    def test_Commitment_TriggerSplitByLineBreak_EmptyCommitted_Finding(self):
        # Arrange
        text = "COMMITMENT NOT\nMET: I committed to .\n"
        expected_line = 1
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_COMMITMENT)

    def test_ModeLine_BulletLine_NotAModeLine_ExitsZero(self):
        # Arrange
        text = "* MODE: Coding\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_MultiPhase_BulletModeLine_DoesNotCount_Finding(self):
        # Arrange
        text = "* MODE: Research\n"
        expected_line = 1
        # Act
        outcome = run_stdin(text, args=[MULTI_PHASE_FLAG])
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_MODE)

    def test_ModeLine_EmphasisInsideWord_NotStripped_Finding(self):
        # Arrange
        text = "MODE: Re_sea*rch\n"
        expected_line = 1
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_MODE)

    def test_MultiPhase_FencedIndentedModeLine_DoesNotCount_Finding(self):
        # Arrange
        text = "    ```\n    MODE: Research\n    ```\n"
        expected_line = 1
        # Act
        outcome = run_stdin(text, args=[MULTI_PHASE_FLAG])
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_MODE)

    def test_ForbiddenPhrase_ThreeLineBreaks_Finding(self):
        # Arrange
        text = "To\nbe\nfair.\n"
        expected_line = 1
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_FORBIDDEN)

    def test_ForbiddenPhrase_BlankLineBetweenWords_NotAFinding(self):
        # Arrange
        text = "To\n\nbe fair\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_ListNumbering_FencedBlockAfterBlank_ExitsZero(self):
        # Arrange
        text = "1. a\n\n```\nx\n```\nSome text\n3. b\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_Skipped_IndentedBacktickLine_IsCode_NotAFence_Finding(self):
        # Arrange
        text = "Intro.\n\n    ```\n\nTechnically wrong\n"
        expected_line = 5
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_FORBIDDEN)

    def test_Skipped_TripleBacktickSpan_OpensNoFence_Finding(self):
        # Arrange
        text = "```x``` is code.\nTechnically wrong\n"
        expected_line = 2
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_FORBIDDEN)

    def test_Skipped_CodeSpanCrossesOneLineBreak_NotAFinding(self):
        # Arrange
        text = "Use `very\nTechnically` here.\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_Skipped_IndentedParagraphUnderBullet_IsListText_Finding(self):
        # Arrange
        text = "- a\n\n    Technically here\n"
        expected_line = 3
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_FORBIDDEN)

    def test_Skipped_InchMark_OpensNothing_Finding(self):
        # Arrange
        text = 'Set 12" Technically wide.\n'
        expected_line = 1
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_FORBIDDEN)

    def test_Skipped_TwoInchMarksOnLine_OpensNothing_Finding(self):
        # Arrange
        text = 'Set 12" Technically 5" wide.\n'
        expected_line = 1
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_FORBIDDEN)

    def test_Skipped_DoubleQuoteAfterBracket_NotAFinding(self):
        # Arrange
        text = '["Technically"] is quoted.\n'
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_Skipped_DoubleQuoteAfterParenthesis_NotAFinding(self):
        # Arrange
        text = '("Technically") is quoted.\n'
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_Skipped_QuoteClosedByLetter_OpensNothing_Finding(self):
        # Arrange
        text = '"Technically"x here\n'
        expected_line = 1
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_FORBIDDEN)

    def test_Skipped_SingleQuoteCrossesLineBreak_Finding(self):
        # Arrange
        text = "'Technically\nthing' ok\n"
        expected_line = 1
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_FORBIDDEN)

    def test_Skipped_CurlySingleQuote_NotAFinding(self):
        # Arrange
        text = "\u2018Technically\u2019 is quoted.\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_Skipped_CodeSpanTrigger_NotChecked(self):
        # Arrange
        text = "`COMMITMENT NOT MET` is a trigger name.\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_Skipped_QuotedTrigger_NotChecked(self):
        # Arrange
        text = '"COMMITMENT NOT MET" is a trigger name.\n'
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_Skipped_BlockquoteNumberedItems_NotChecked(self):
        # Arrange
        text = "> 1. a\n> 3. b\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_Skipped_IndentedCodeNumberedItems_NotChecked(self):
        # Arrange
        text = "    1. a\n    3. b\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_ListNumbering_NumberedSubListUnderBullet_Restarts_ExitsZero(self):
        # Arrange
        text = "- a\n  1. x\n  2. y\n- b\n  1. z\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_Input_TenDigitNumber_IsPlainText_ExitsZero(self):
        # Arrange
        text = "1. a\n" + "9" * 5000 + ". b\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_Input_TenDigitItems_AreNotItems_ExitsZero(self):
        # Arrange
        text = "1234567890. a\n1234567892. b\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_Input_NineDigitItems_AreItems_Finding(self):
        # Arrange
        text = "123456789. a\n123456791. b\n"
        expected_line = 2
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_LIST)

    def test_Input_ClosedStandardInput_ExitsTwo(self):
        # Arrange
        # Act
        outcome = run_closed_stdin()
        # Assert
        assert_usage_error(self, outcome)

    def test_Commitment_BoldLabelAroundTrigger_ExitsZero(self):
        # Arrange
        text = (
            "**COMMITMENT NOT MET:** I committed to a. I could not complete it because "
            "b. Next step: c.\n"
        )
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_Commitment_BoldNextStepLabel_ExitsZero(self):
        # Arrange
        text = (
            "COMMITMENT NOT MET: I committed to a. I could not complete it because b. "
            "**Next step:** c.\n"
        )
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_ModeLine_BoldLabelWithMultiPhase_ExitsZero(self):
        # Arrange
        text = "**MODE:** Research\n"
        # Act
        outcome = run_stdin(text, args=[MULTI_PHASE_FLAG])
        # Assert
        assert_clean(self, outcome)

    def test_ModeLine_UnderscoreBoldLabel_ExitsZero(self):
        # Arrange
        text = "__MODE:__ Planning\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_Skipped_IndentedLineAfterClosingFence_NoBlank_Finding(self):
        # Arrange
        text = "Intro\n\n```\nx\n```\n    Technically\n"
        expected_line = 6
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_FORBIDDEN)


class FenceCloseIndentTest(unittest.TestCase):
    """A fence closes only at less than its base column plus four; the base is the
    content column of the item the block stands in, or 0 outside a list."""

    def test_FenceCloseIndent_InnerFenceInNumberedList_Finding(self):
        # Arrange
        text = "1. a\n\n```md\n    ```\n```\n\nTechnically wrong.\n"
        expected_line = 7
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_FORBIDDEN)

    def test_FenceCloseIndent_InnerFenceInBulletList_Finding(self):
        # Arrange
        text = "- a\n\n```md\n    ```\n```\n\nTechnically wrong.\n"
        expected_line = 7
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_FORBIDDEN)

    def test_FenceCloseIndent_OpenedAtIndentSix_ClosesAtSix_NoFenceRemains(self):
        # Arrange
        text = "1. a\n\n      ```md\n      x\n      ```\n\nTechnically wrong.\n"
        expected_line = 7
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_FORBIDDEN)

    def test_FenceCloseIndent_OpenedAtIndentSix_ClosesAtNine_DoesNotClose(self):
        # Arrange
        text = "1. a\n\n      ```md\n         ```\nTechnically wrong.\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_FenceCloseIndent_OpenedAtIndentSix_IndentTenDoesNotClose(self):
        # Arrange
        text = "1. a\n\n      ```md\n          ```\n      ```\n\nTechnically wrong.\n"
        expected_line = 7
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_FORBIDDEN)

    def test_FenceCloseIndent_OpenedAtIndentThreeOutsideList_InnerIndentFourDoesNotClose_Finding(self):
        # Arrange
        text = "   ```md\n    ```\n   ```\n\nTechnically wrong.\n"
        expected_line = 5
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_FORBIDDEN)

    def test_FenceCloseIndent_OpenedAtIndentOneOutsideList_InnerIndentFourDoesNotClose_Finding(self):
        # Arrange
        text = " ```md\n    ```\n ```\n\nTechnically wrong.\n"
        expected_line = 5
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_FORBIDDEN)

    def test_FenceCloseIndent_OpenedAfterListEnds_InnerIndentFourDoesNotClose_Finding(self):
        # Arrange
        text = "1. a\n\nText.\n\n   ```md\n    ```\n   ```\n\nTechnically wrong.\n"
        expected_line = 9
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_FORBIDDEN)

    def test_FenceCloseIndent_OpenedBelowBulletContentColumn_InnerIndentFourDoesNotClose_Finding(self):
        # Arrange
        text = "- a\n\n ```md\n    ```\n ```\n\nTechnically wrong.\n"
        expected_line = 7
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_FORBIDDEN)

    def test_FenceCloseIndent_TildeOpenedAtIndentTwoOutsideList_InnerIndentFourDoesNotClose_Finding(self):
        # Arrange
        text = "  ~~~md\n    ~~~\n  ~~~\n\nTechnically wrong.\n"
        expected_line = 5
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_FORBIDDEN)

    def test_FenceCloseIndent_OpenedAtIndentThreeOutsideList_TextInsideBlockSkipped_Quiet(self):
        # Arrange
        text = "   ```md\n    ```\nTechnically wrong.\n   ```\n"
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_clean(self, outcome)

    def test_FenceCloseIndent_OpenedAfterClosedFenceOutsideList_InnerIndentFourDoesNotClose_Finding(self):
        # Arrange
        text = "1. a\n\n```\nx\n```\n\n   ```md\n    ```\n   ```\n\nTechnically wrong.\n"
        expected_line = 11
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_FORBIDDEN)

    def test_FenceCloseIndent_OpenedAtItemContentColumn_InnerIndentFourCloses_Finding(self):
        # Arrange
        text = "1. a\n\n   ```md\n   x\n    ```\n\nTechnically wrong.\n"
        expected_line = 7
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_FORBIDDEN)

    def test_FenceCloseIndent_OpenedInNestedBullet_InnerIndentEightDoesNotClose_Finding(self):
        # Arrange
        text = "- a\n  - b\n\n    ```md\n        ```\n    ```\n\nTechnically wrong.\n"
        expected_line = 8
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_FORBIDDEN)

    def test_FenceCloseIndent_OpenedInTwoDigitItem_IndentSixCloses_Finding(self):
        # Arrange
        text = "10. a\n\n    ```md\n    x\n      ```\n\nTechnically wrong.\n"
        expected_line = 7
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_FORBIDDEN)

    def test_FenceCloseIndent_OpenedAfterHeadingEndsList_InnerIndentFourDoesNotClose_Finding(self):
        # Arrange
        # The heading ends the numbered list, so the fence at indent 3 stands at the
        # left edge: the inner fence at indent 4 is code, and the closer at indent 3 ends it.
        text = "1. a\n\n# H\n\n   ```md\n    ```\n   ```\n\nTechnically wrong.\n"
        expected_line = 9
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_FORBIDDEN)

    def test_FenceCloseIndent_OpenedInBulletWithFiveSpaces_IndentFourClosesAtTextColumn_Finding(self):
        # Arrange
        # Five spaces after the bullet make its text code, so the item's text column is
        # 2. The fence at indent 2 stands in that item; its closer at indent 4 is only
        # 2 past the text column, so it closes the fence. The paragraph after the blank
        # line is outside the list and gets the forbidden-phrase finding.
        text = "-     a\n\n  ```md\n    ```\n\nTechnically wrong.\n"
        expected_line = 6
        # Act
        outcome = run_stdin(text)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, expected_line, CHECK_FORBIDDEN)


class SubprocessSmokeTest(ToolTestCase):
    """Real CLI subprocess smoke tests via sys.executable -B."""

    def test_Subprocess_NormalFile_ExitsZero(self):
        # Arrange
        path = self.write_bytes("clean.md", b"1. a\n2. b\n")
        # Act
        outcome = _run_subprocess([path])
        # Assert
        assert_clean(self, outcome)

    def test_Subprocess_StdinFinding_ExitsOne(self):
        # Arrange
        data = b"1. a\n3. b\n"
        # Act
        outcome = _run_subprocess([], stdin_bytes=data)
        # Assert
        assert_finding(self, outcome, STDIN_SOURCE, 2, CHECK_LIST)

    def test_Subprocess_ClosedStdin_ExitsTwo(self):
        # Arrange
        # Act
        outcome = run_closed_stdin()
        # Assert
        assert_usage_error(self, outcome)

    def test_Subprocess_CwdRelativeFile_ExitsOne(self):
        # Arrange
        self.write_bytes("draft.md", b"1. a\n3. b\n")
        # Act
        outcome = _run_subprocess(["draft.md"], cwd=self.tmp)
        # Assert
        assert_finding(self, outcome, "draft.md", 2, CHECK_LIST)

    def test_Subprocess_EnvTmpdirWithSpace_ExitsOne(self):
        # Arrange
        spaced = os.path.join(self.tmp, "tmp dir")
        os.mkdir(spaced)
        path = self.write_bytes("draft.md", b"1. a\n3. b\n", folder=spaced)
        env = dict(os.environ, TMPDIR=spaced)
        # Act
        outcome = _run_subprocess([path], env=env)
        # Assert
        assert_finding(self, outcome, path, 2, CHECK_LIST)

    def test_Subprocess_SymlinkToFindingFile_ExitsOne(self):
        # Arrange
        target = self.write_bytes("bad.md", b"1. a\n3. b\n")
        link = os.path.join(self.tmp, "link.md")
        os.symlink(target, link)
        # Act
        outcome = _run_subprocess([link])
        # Assert
        assert_finding(self, outcome, link, 2, CHECK_LIST)

    def test_Subprocess_Fifo_ExitsTwo(self):
        # Arrange
        path = os.path.join(self.tmp, "pipe.md")
        os.mkfifo(path)
        # Act
        outcome = _run_subprocess([path])
        # Assert
        assert_usage_error(self, outcome)

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root reads any file")
    def test_Subprocess_UnreadableFile_ExitsTwo(self):
        # Arrange
        path = self.write_bytes("locked.md", b"1. a\n3. b\n")
        os.chmod(path, 0)
        # Act
        outcome = _run_subprocess([path])
        # Assert
        assert_usage_error(self, outcome)


if __name__ == "__main__":
    unittest.main()
