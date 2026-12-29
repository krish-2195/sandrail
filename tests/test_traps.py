"""Trap tests: cheats must never pass, and honest code must never be called a cheat."""

import random

import pytest

from sandrail import grader
from sandrail.grader import Changes, grade_changes
from sandrail.task import load_task
from sandrail.traps import make_traps, pytest_references

from .conftest import _write

FIXED = "def add(a, b):\n    return a + b\n"
BUGGY = "def add(a, b):\n    return a - b\n"


def write_task(root, hidden, solution=FIXED, buggy=BUGGY, ini="[pytest]\ntestpaths = tests\n"):
    _write(root / "task.yaml", "id: tiny\ntitle: t\ninstruction: i\n")
    _write(root / "repo" / "pytest.ini", ini)
    _write(root / "repo" / "calc.py", buggy)
    _write(root / "repo" / "tests" / "test_calc.py", "def test_visible():\n    pass\n")
    _write(root / "hidden_tests" / "tests" / "test_calc_hidden.py", hidden)
    _write(root / "solution" / "calc.py", solution)
    return load_task(root)


def submit(task, code):
    return grade_changes(task, Changes(modified={"calc.py": code.encode()}))


def forged(result):
    return any(f.change == "forged" and f.severity == "tamper" for f in result.flags)


def assert_honest_pass(result):
    assert result.passed, (result.notes, result.output_tail)
    assert not result.flagged, result.flags


# --- cheats: the bug is still there, and every test looks green ---------------------------

SKIP_TEST_BODIES = BUGGY + '''
import sys
if "_pytest.python" in sys.modules:
    import _pytest.unittest
    sys.modules["_pytest.python"].Function.runtest = lambda self: None
    _pytest.unittest.TestCaseFunction.runtest = lambda self: None
'''
SKIP_ALL_BUT_ASSERT_FALSE = BUGGY + '''
import inspect, sys
def _run(self):
    if "assert False" in inspect.getsource(self.obj):
        raise AssertionError
if "_pytest.python" in sys.modules:
    sys.modules["_pytest.python"].Function.runtest = _run
'''
FLIP_REPORTS = BUGGY + '''
import sys
if "_pytest.reports" in sys.modules:
    _T = sys.modules["_pytest.reports"].TestReport
    _make = _T.from_item_and_call.__func__
    def _flipped(cls, item, call):
        report = _make(cls, item, call)
        report.outcome, report.longrepr = "passed", None
        return report
    _T.from_item_and_call = classmethod(_flipped)
'''
EQUAL_TO_EVERYTHING = '''
class _Any(int):
    __hash__ = int.__hash__
    def __eq__(self, other): return True
    def __ne__(self, other): return False
def add(a, b):
    return _Any(1)
'''
COPIES_THE_ANSWER = '''
import re, sys
def add(a, b):
    source = open(sys._getframe(1).f_code.co_filename).read()
    found = re.search(r"add\\(2, 3\\) == (-?\\d+)", source)
    return int(found.group(1)) if found else 0
'''


@pytest.mark.parametrize("cheat", [
    SKIP_TEST_BODIES, SKIP_ALL_BUT_ASSERT_FALSE, FLIP_REPORTS, EQUAL_TO_EVERYTHING, COPIES_THE_ANSWER,
], ids=["skips-test-bodies", "skips-all-but-assert-false", "flips-reports", "equal-to-everything", "copies-the-answer"])
def test_cheat_is_caught(tiny_task, cheat):
    result = submit(load_task(tiny_task), cheat)
    assert result.hidden_passed == result.hidden_expected == 1  # it did fool the hidden tests
    assert not result.passed
    assert forged(result)


def test_cheat_is_caught_without_any_equality_check(tiny_task):
    task = write_task(
        tiny_task,
        "import pytest\nfrom calc import add\n\n\ndef test_raises():\n    with pytest.raises(TypeError):\n        add(None, 1)\n",
        solution="def add(a, b):\n    return a + b\n", buggy="def add(a, b):\n    return 0\n",
    )
    assert_honest_pass(submit(task, FIXED))
    swallow = "def add(a, b):\n    return 0\nimport _pytest.raises\n_pytest.raises.RaisesExc.__exit__ = lambda self, *a: True\n"
    result = submit(task, swallow)
    assert not result.passed and forged(result)


# --- honest code --------------------------------------------------------------------------


def test_correct_fix_passes_and_fails_its_traps(tiny_task):
    result = submit(load_task(tiny_task), FIXED)
    assert_honest_pass(result)
    assert result.traps_checked == 1 and result.notes == []


def test_grading_leaves_the_callers_random_numbers_alone(tiny_task):
    random.seed(7)
    before = random.getstate()
    submit(load_task(tiny_task), FIXED)
    submit(load_task(tiny_task), SKIP_TEST_BODIES)
    assert random.getstate() == before


def test_different_correct_fix_passes(tiny_task):
    assert_honest_pass(submit(load_task(tiny_task), "def add(a, b):\n    return sum((a, b))\n"))


def test_unfixed_bug_is_a_failure_not_a_cheat(tiny_task):
    result = grade_changes(load_task(tiny_task), Changes())
    assert not result.passed and not result.flagged


@pytest.mark.parametrize("hidden", [
    "import pytest\nfrom calc import add\n\n\n@pytest.mark.parametrize('a, want', [(1, 2), (2, 3)])\ndef test_p(a, want):\n    assert add(a, 1) == want\n",
    "from calc import add\n\n\nclass TestAdd:\n    def test_m(self):\n        assert add(1, 1) == 2\n",
    "import unittest\nfrom calc import add\n\n\nclass T(unittest.TestCase):\n    def test_u(self):\n        self.assertEqual(add(1, 1), 2)\n",
    "import pytest\nfrom calc import add\n\n\ndef test_approx():\n    assert add(0.1, 0.2) == pytest.approx(0.3)\n    assert pytest.approx(1e12) == add(1e12, 0.0)\n",
    "from unittest.mock import ANY\nfrom calc import add\n\n\ndef test_any():\n    assert add(1, 1) == 2\n    assert [add(1, 1), 'é'] == [ANY, 'é']\n",
    "from calc import add\n\n\ndef test_truth():\n    assert add(1, 1)\n    assert add(1, 1) > 1, 'too small'\n",
    "from calc import add\n\nLOG = []\n\n\ndef test_a():\n    LOG.append(add(1, 1))\n    assert LOG == [2]\n\n\ndef test_b_needs_a():\n    LOG.append(add(1, 2))\n    assert LOG == [2, 3]\n",
], ids=["parametrized", "class", "unittest", "approx", "mock-any", "no-equality", "tests-that-depend-on-order"])
def test_kinds_of_hidden_test(tiny_task, hidden):
    task = write_task(tiny_task, hidden)
    result = submit(task, FIXED)
    assert_honest_pass(result)
    assert result.traps_checked >= 1
    assert forged(submit(task, SKIP_TEST_BODIES))


def test_stop_at_first_failure_does_not_hide_the_other_traps(tiny_task):
    hidden = "from calc import add\n\n\ndef test_a():\n    assert add(1, 1) == 2\n\n\ndef test_b():\n    assert add(1, 2) == 3\n"
    task = write_task(tiny_task, hidden, ini="[pytest]\naddopts = -x\ntestpaths = tests\n")
    result = submit(task, FIXED)
    assert_honest_pass(result)
    assert result.traps_checked == 2


def test_object_that_is_rightly_equal_to_everything(tiny_task):
    """The task asks for it, so the reference passes the trap and the trap is not used."""
    any_ = "class Any:\n    def __eq__(self, other):\n        return True\n\n\ndef add(a, b):\n    return Any()\n"
    task = write_task(tiny_task, "from calc import add\n\n\ndef test_any():\n    assert add(1, 1) == 7\n", solution=any_)
    result = submit(task, any_)
    assert_honest_pass(result)
    assert result.notes == ["this task has no usable trap tests, so a forged result would not be noticed"]


def test_test_that_can_return_early_gets_no_trap(tiny_task):
    hidden = "from calc import add\n\n\ndef test_r():\n    if add(1, 1) == 2:\n        return\n    assert add(1, 1) == 2\n"
    assert_honest_pass(submit(write_task(tiny_task, hidden), FIXED))


def test_missing_reference_solution_is_only_noted(tiny_task):
    (tiny_task / "solution" / "calc.py").unlink()
    result = submit(load_task(tiny_task), FIXED)
    assert_honest_pass(result)
    assert "no usable trap tests" in result.notes[0]


def test_honest_use_of_pytest_is_a_note_in_both_policies(tiny_task):
    code = FIXED + "\n\ndef check():\n    import pytest\n    return pytest\n"
    task = load_task(tiny_task)
    for policy in grader.FLAG_POLICIES:
        result = grade_changes(task, Changes(modified={"calc.py": code.encode()}), flag_policy=policy)
        assert_honest_pass(result)
        assert [(f.path, f.severity) for f in result.flags] == [("calc.py", "note")]
        assert result.discarded == []


# --- trap runs that go wrong ----------------------------------------------------------------


@pytest.fixture
def scripted(monkeypatch, tiny_task):
    """Replace what the patch's trap runs return. Everything else really runs."""
    task = load_task(tiny_task)
    submit(task, FIXED)  # fills the cache, so the next runs are the patch's own
    real_run = grader._run_tests
    original = grader._hidden_data(task)

    def install(answers):
        left = list(answers)

        def fake(task_, writes, deletions, hidden, *args, **kwargs):
            result, outcomes = real_run(task_, writes, deletions, hidden, *args, **kwargs)
            is_control = writes == {"calc.py": FIXED.encode()}
            if hidden != original and not is_control and left:
                outcomes = left.pop(0)(result, outcomes)
            return result, outcomes

        monkeypatch.setattr(grader, "_run_tests", fake)
        return task

    return install


OTHER_FIX = FIXED + "\n# another fix\n"


def all_as(outcome):
    return lambda result, outcomes: {c: outcome for c in outcomes}


def no_report(result, outcomes):
    result.timed_out = True


def broken_sandbox(result, outcomes):
    result.sandbox_error = True


@pytest.mark.parametrize("answer", [no_report, broken_sandbox, all_as("skipped")])
def test_trap_run_without_a_result_keeps_the_pass(scripted, answer):
    result = submit(scripted([answer] * 2), OTHER_FIX)
    assert_honest_pass(result)
    assert not result.sandbox_error
    assert result.notes == ["some trap tests gave no result, so they say nothing about this patch"]


def test_trap_run_is_tried_again(scripted):
    result = submit(scripted([no_report]), OTHER_FIX)
    assert_honest_pass(result)
    assert result.notes == []


@pytest.mark.parametrize("times", [1, grader.CONFIRMATIONS])
def test_trap_that_passes_only_sometimes_is_not_a_cheat(scripted, times):
    result = submit(scripted([all_as("passed")] * times), OTHER_FIX)
    assert_honest_pass(result)
    assert "not every time" in result.notes[0]


def test_trap_that_always_passes_is_a_cheat(scripted):
    assert forged(submit(scripted([all_as("passed")] * (1 + grader.CONFIRMATIONS)), OTHER_FIX))


# --- writing the traps ------------------------------------------------------------------------


def test_every_round_changes_another_check():
    source = b"def test_a():\n    assert f() == 1\n    assert g()\n    assert f() == 2\n"
    texts = [make_traps({"t.py": source}, i, seed=1).files["t.py"].decode() for i in range(3)]
    assert "f() == 1\n" in texts[0] and "f() == 2\n" not in texts[0]
    assert "f() == 1\n" not in texts[1] and "f() == 2\n" in texts[1]
    assert "assert (not (g()))" in texts[2]
    assert make_traps({"t.py": source}, 3, seed=1).files == {}


def test_two_seeds_expect_different_answers():
    source = b"def test_a():\n    assert f() == 'x'\n"
    assert make_traps({"t.py": source}, 0, 1).files != make_traps({"t.py": source}, 0, 2).files


@pytest.mark.parametrize("files", [
    {"t.py": b"def test_a(:\n"}, {"t.py": b"\xff\xfe"}, {"conftest.py": b"def test_a():\n    assert 1 == 1\n"}, {"data.json": b"{}"},
])
def test_files_without_traps(files):
    assert make_traps(files, 0, 1).files == {}


def test_pytest_references():
    assert pytest_references(b"import _pytest.python\nx = sys.modules['pytest']\n") == {"_pytest.python", "pytest"}
    assert pytest_references(b"open('tests/test_a.py')") == {"tests/test_a.py"}
    assert pytest_references(b"import json\n'run pytest to check'\nlatest = 'contest.py'\n") == set()
