"""Trap tests: copies of the hidden tests that honest code cannot pass.

Code under test shares a process with pytest, so it can switch the tests off, or return an object
that claims to be equal to everything. To notice that, the grader runs the hidden tests again with
one check per test changed so that it contradicts the original:

* ``assert f(x) == 5`` expects another value;
* ``with pytest.raises(ValueError)`` expects an exception nobody raises;
* any other ``assert condition`` becomes ``assert not (condition)``.

A correct fix passes the original and fails the copy. Code that passes both did not earn the pass.
The copies keep the path and names of the originals, so nothing gives them away.

This module only writes the changed files. ``grader.py`` runs them and decides, and it uses a trap
only after seeing the reference solution fail it.
"""

from __future__ import annotations

import ast
import random
from dataclasses import dataclass
from typing import Any

# Checks changed per test, one per round. Every round costs one more pytest run.
MAX_ROUNDS = 3


@dataclass
class TrapSet:
    files: dict[str, bytes]
    # (test file, enclosing class names, function name) of every test with a changed check.
    tests: set[tuple[str, tuple[str, ...], str]]


@dataclass
class _Check:
    kind: str  # value | exception | condition
    node: ast.expr


def make_traps(hidden: dict[str, bytes], round_: int, seed: int) -> TrapSet:
    """The hidden test files with the ``round_``-th check of every test contradicted."""
    traps = TrapSet({}, set())
    for path, data in hidden.items():
        if not path.endswith(".py") or path.rsplit("/", 1)[-1] == "conftest.py":
            continue
        try:
            text = data.decode("utf-8")
            chosen = [(names, checks[round_]) for names, checks in _tests(ast.parse(text)) if round_ < len(checks)]
            if not chosen:
                continue
            changed = _rewrite(text, [check for _, check in chosen], seed)
            compile(changed, path, "exec", dont_inherit=True)
        except (SyntaxError, ValueError):
            continue  # no trap is better than a broken one
        traps.files[path] = changed.encode("utf-8")
        traps.tests |= {(path, names[:-1], names[-1]) for names, _ in chosen}
    return traps


def _tests(tree: ast.Module) -> list[tuple[tuple[str, ...], list[_Check]]]:
    found = []

    def visit(body: list[ast.stmt], prefix: tuple[str, ...]) -> None:
        for node in body:
            if isinstance(node, ast.ClassDef):
                visit(node.body, (*prefix, node.name))
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test"):
                # A test that can return early might never reach the changed check.
                if not any(isinstance(n, (ast.Return, ast.Yield, ast.YieldFrom)) for s in node.body for n in ast.walk(s)):
                    found.append(((*prefix, node.name), _checks(node.body)))

    visit(tree.body, ())
    return found


def _checks(body: list[ast.stmt]) -> list[_Check]:
    """Checks that always run, the ones that compare values first, later ones before earlier ones."""
    values, others = [], []
    for stmt in reversed(body):
        if isinstance(stmt, ast.Assert):
            test = stmt.test
            if isinstance(test, ast.Compare) and len(test.ops) == 1 and isinstance(test.ops[0], ast.Eq):
                values.append(_Check("value", test.comparators[0]))
            else:
                others.append(_Check("condition", test))
        elif isinstance(stmt, ast.Expr) and _called(stmt.value) == "assertEqual" and len(stmt.value.args) >= 2:
            if not any(isinstance(a, ast.Starred) for a in stmt.value.args):
                values.append(_Check("value", stmt.value.args[1]))
        elif isinstance(stmt, (ast.With, ast.AsyncWith)):
            for item in stmt.items:
                call = item.context_expr
                if _called(call) == "raises" and call.args and not isinstance(call.args[0], ast.Starred):
                    others.append(_Check("exception", call.args[0]))
    return values + others


def _called(node: ast.expr) -> str:
    if not isinstance(node, ast.Call):
        return ""
    return node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")


def _rewrite(text: str, checks: list[_Check], seed: int) -> str:
    rng = random.Random(seed)
    word = "".join(rng.choice("abcdefghijklmnopqrstuvwxyz") for _ in range(8))
    number = rng.randrange(10_007, 99_991)
    data = text.encode("utf-8")
    starts = [0]  # ast columns are UTF-8 byte offsets
    for line in data.split(b"\n"):
        starts.append(starts[-1] + len(line) + 1)
    helpers: set[str] = set()
    for check in sorted(checks, key=lambda c: (c.node.lineno, c.node.col_offset), reverse=True):
        node = check.node
        begin = starts[node.lineno - 1] + node.col_offset
        end = starts[node.end_lineno - 1] + node.end_col_offset
        old = data[begin:end].decode("utf-8")
        literal = _wrong_literal(node, word, number) if check.kind == "value" else None
        if check.kind == "condition":
            new = f"(not ({old}))"
        elif literal is not None:
            new = literal
        else:
            helpers.add(check.kind)
            new = f"_{word}_{check.kind}({old})"
        data = data[:begin] + new.encode("utf-8") + data[end:]
    out = data.decode("utf-8")
    for kind in sorted(helpers):
        out += "\n\n" + _HELPERS[kind].replace("NAME", f"_{word}_{kind}").replace("WORD", repr(word)).replace("NUMBER", str(number))
    return out


def _wrong_literal(node: ast.expr, word: str, number: int) -> str | None:
    """A literal that differs from ``node``, or None when its value is only known at run time."""
    try:
        value = ast.literal_eval(node)
    except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
        return None
    scope: dict[str, Any] = {}
    exec(_HELPERS["value"].replace("NAME", "wrong").replace("WORD", repr(word)).replace("NUMBER", str(number)), scope)
    text = repr(scope["wrong"](value))
    try:
        ast.literal_eval(text)
    except (ValueError, SyntaxError):  # inf and nan have no literal
        return None
    return text


# Appended to the test file, where they see the values the test computes.
_HELPERS = {
    "value": '''\
def NAME(v):
    if type(v) is bool:
        return not v
    if type(v) is int:
        return v + NUMBER
    if type(v) is float:
        # Far away in relative terms too, so that a tolerance does not accept it.
        return -2 * v - NUMBER if abs(v) < 1e300 else 0.0
    if type(v) is str:
        return v + WORD
    if type(v) is bytes:
        return v + WORD.encode()
    if type(v) is list:
        return v + [NUMBER]
    if type(v) is tuple:
        return v + (NUMBER,)
    if type(v) is dict:
        return {**v, WORD: NUMBER}
    if type(v) in (set, frozenset):
        return v | {NUMBER}
    return (WORD, v)
''',
    "exception": '''\
def NAME(v):
    return type(WORD.title() + "Error", (Exception,), {})
''',
}


def pytest_references(source: bytes) -> set[str]:
    """Where a module refers to pytest or to test files: import names and strings."""
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError):
        return set()
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            names = [node.module or ""]
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            names = [node.value] if len(node.value) < 200 and " " not in node.value else []
            found |= {n for n in names if n.endswith(".py") and n.rsplit("/", 1)[-1].startswith("test_")}
        else:
            continue
        found |= {n for n in names if n.split(".")[0] in {"pytest", "_pytest", "pluggy"}}
    return found
