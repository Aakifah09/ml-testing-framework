"""A small Prolog interpreter, enough to run and test typical course programs without SWI-Prolog.

Supports clauses with line numbers, unification, conjunction, disjunction, if-then-else, negation, cut,
arithmetic (is, comparisons, + - * / // mod rem abs min max **), lists and the usual list predicates,
findall, between, write / nl / format. Errors carry the source line of the clause being executed, so a
crash such as a division by zero can be reported with its line, as for Python.
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from typing import Any, Iterator

import threading

_STACK = 256 * 1024 * 1024 - 4096


def run_with_big_stack(fn, *args):
    """Deep Prolog recursion needs many Python frames: run on a thread with a 256 MB stack."""
    box: dict = {}

    def target():
        old = sys.getrecursionlimit()
        sys.setrecursionlimit(200_000)
        try:
            box["value"] = fn(*args)
        except BaseException as exc:          # re-raised in the caller's thread
            box["error"] = exc
        finally:
            sys.setrecursionlimit(old)
    previous = threading.stack_size(_STACK)
    try:
        t = threading.Thread(target=target)
        t.start()
        t.join()
    finally:
        threading.stack_size(previous)
    if "error" in box:
        raise box["error"]
    return box["value"]


# ============================================================================ terms
class Var:
    __slots__ = ("name", "ref")
    _n = 0

    def __init__(self, name: str = "_") -> None:
        self.name, self.ref = name, None

    def __repr__(self) -> str:
        return f"_{self.name}"


@dataclass(frozen=True)
class Struct:
    name: str
    args: tuple

    def __repr__(self) -> str:
        return fmt(self)


NIL = "[]"


class PrologError(Exception):
    def __init__(self, kind: str, message: str, line: int | None = None) -> None:
        super().__init__(message)
        self.kind, self.message, self.line = kind, message, line


class StepLimit(PrologError):
    def __init__(self, line: int | None = None) -> None:
        super().__init__("StepLimitExceeded", "never stops (infinite recursion or loop)", line)


class _Cut(Exception):
    def __init__(self, barrier: int) -> None:
        self.barrier = barrier


def deref(t: Any) -> Any:
    while isinstance(t, Var) and t.ref is not None:
        t = t.ref
    return t


def make_list(items, tail=NIL):
    out = tail
    for x in reversed(list(items)):
        out = Struct(".", (x, out))
    return out


def to_python(t: Any) -> Any:
    t = deref(t)
    if isinstance(t, Struct) and t.name == "." and len(t.args) == 2:
        items = []
        while isinstance(t, Struct) and t.name == ".":
            items.append(to_python(t.args[0]))
            t = deref(t.args[1])
        return items
    if t == NIL:
        return []
    if isinstance(t, Struct):
        return fmt(t)
    return t


def from_python(v: Any) -> Any:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (list, tuple)):
        return make_list([from_python(x) for x in v])
    return v


def fmt(t: Any) -> str:
    t = deref(t)
    if isinstance(t, Var):
        return "_G"
    if isinstance(t, Struct):
        if t.name == "." and len(t.args) == 2:
            return "[" + ", ".join(fmt(x) for x in to_python_list(t)) + "]"
        if len(t.args) == 2 and t.name in OPS:
            return f"{fmt(t.args[0])}{t.name}{fmt(t.args[1])}"
        return f"{t.name}({', '.join(fmt(a) for a in t.args)})"
    if isinstance(t, float):
        return repr(t)
    return str(t)


def to_python_list(t):
    out = []
    t = deref(t)
    while isinstance(t, Struct) and t.name == ".":
        out.append(t.args[0])
        t = deref(t.args[1])
    return out


# ============================================================================ reader
OPS = {  # name: (priority, type)
    ":-": (1200, "xfx"), "-->": (1200, "xfx"), ";": (1100, "xfy"), "|": (1100, "xfy"), "->": (1050, "xfy"),
    ",": (1000, "xfy"), "=": (700, "xfx"), "\\=": (700, "xfx"), "==": (700, "xfx"), "\\==": (700, "xfx"),
    "is": (700, "xfx"), "<": (700, "xfx"), ">": (700, "xfx"), "=<": (700, "xfx"), ">=": (700, "xfx"),
    "=:=": (700, "xfx"), "=\\=": (700, "xfx"), "@<": (700, "xfx"), "@>": (700, "xfx"), "=..": (700, "xfx"),
    "+": (500, "yfx"), "-": (500, "yfx"), "*": (400, "yfx"), "/": (400, "yfx"), "//": (400, "yfx"),
    "mod": (400, "yfx"), "rem": (400, "yfx"), "**": (200, "xfx"), "^": (200, "xfy"),
}
PREFIX = {"-": 200, "+": 200, "\\+": 900, ":-": 1200}
TOKEN = re.compile(r"""
    (?P<ws>\s+|%[^\n]*|/\*.*?\*/)
  | (?P<num>\d+\.\d+(?:[eE][-+]?\d+)?|0'.|\d+)
  | (?P<var>[A-Z_][A-Za-z0-9_]*)
  | (?P<atom>[a-z][A-Za-z0-9_]*)
  | (?P<qatom>'(?:[^'\\]|\\.)*')
  | (?P<str>"(?:[^"\\]|\\.)*")
  | (?P<punct>[()\[\],|])
  | (?P<sym>[-+*/\\^<>=~:.?@#&$]+|!|;)
""", re.X | re.S)


def tokenize(text: str) -> list[tuple[str, Any, int]]:
    out, pos, line = [], 0, 1
    while pos < len(text):
        m = TOKEN.match(text, pos)
        if not m:
            raise PrologError("SyntaxError", f"unexpected character {text[pos]!r}", line)
        kind, value = m.lastgroup, m.group()
        if kind != "ws":
            if kind == "num":
                value = ord(value[2]) if value.startswith("0'") else (float(value) if "." in value else int(value))
            elif kind == "qatom":
                kind, value = "atom", value[1:-1].replace("\\'", "'")
            elif kind == "str":
                kind, value = "atom", value[1:-1]
            elif kind == "sym" and value == "." and (m.end() >= len(text) or text[m.end()] in " \t\r\n%"):
                kind = "end"
            out.append((kind, value, line))
        line += m.group().count("\n")
        pos = m.end()
    return out


class Parser:
    def __init__(self, tokens) -> None:
        self.t, self.i = tokens, 0
        self.varmap: dict[str, Var] = {}

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else ("eof", None, 0)

    def take(self):
        tok = self.peek()
        self.i += 1
        return tok

    def expect(self, value):
        k, v, line = self.take()
        if v != value:
            raise PrologError("SyntaxError", f"expected {value!r}, found {v!r}", line)

    def clauses(self):
        while self.peek()[0] != "eof":
            self.varmap = {}
            line = self.peek()[2]
            term = self.parse(1200)
            k, v, l2 = self.take()
            if k != "end":
                raise PrologError("SyntaxError", f"expected '.' at end of clause, found {v!r}", l2)
            yield term, line

    def parse(self, max_prec: int):
        left, prec = self.primary(max_prec)
        while True:
            k, v, _ = self.peek()
            name = v if k in ("sym", "atom", "punct") else None
            if name == "|":
                name = ";"
            if name not in OPS or (k == "punct" and v not in (",", "|")):
                break
            p, typ = OPS[name]
            if p > max_prec:
                break
            left_max = p - 1 if typ[0] == "x" else p
            if prec > left_max:
                break
            self.take()
            right = self.parse(p - 1 if typ[2] == "x" else p)
            left, prec = Struct(name, (left, right)), p
        return left

    def primary(self, max_prec: int):
        k, v, line = self.take()
        if k == "num":
            return v, 0
        if k == "var":
            if v == "_":
                return Var("_"), 0
            return self.varmap.setdefault(v, Var(v)), 0
        if k == "punct" and v == "(":
            t = self.parse(1200)
            self.expect(")")
            return t, 0
        if k == "punct" and v == "[":
            if self.peek()[1] == "]":
                self.take()
                return self.after_atom(NIL)
            items = [self.parse(999)]
            while self.peek()[1] == ",":
                self.take()
                items.append(self.parse(999))
            tail = NIL
            if self.peek()[1] == "|":
                self.take()
                tail = self.parse(999)
            self.expect("]")
            return make_list(items, tail), 0
        if k in ("atom", "sym"):
            name = v
            if self.peek()[1] == "(" and self.peek()[0] == "punct":
                return self.after_atom(name)
            if name in PREFIX and self.peek()[0] not in ("end",) and self.peek()[1] not in (")", ",", "|", "]"):
                p = PREFIX[name]
                if name == "-" and self.peek()[0] == "num":
                    _, num, _ = self.take()
                    return -num, 0
                arg = self.parse(min(p, max_prec) if name != "\\+" else p)
                return Struct(name, (arg,)), p
            return name, OPS.get(name, (0,))[0] if name in OPS else 0
        raise PrologError("SyntaxError", f"unexpected {v!r}", line)

    def after_atom(self, name):
        if self.peek()[1] == "(" and self.peek()[0] == "punct":
            self.take()
            args = [self.parse(999)]
            while self.peek()[1] == ",":
                self.take()
                args.append(self.parse(999))
            self.expect(")")
            return Struct(name, tuple(args)), 0
        return name, 0


# ============================================================================ engine
def _rename(t, mapping):
    t = deref(t) if isinstance(t, Var) else t
    if isinstance(t, Var):
        if t not in mapping:
            mapping[t] = Var(t.name)
        return mapping[t]
    if isinstance(t, Struct):
        return Struct(t.name, tuple(_rename(a, mapping) for a in t.args))
    return t


class Prolog:
    def __init__(self, max_steps: int = 2_000_000) -> None:
        self.db: dict[tuple[str, int], list[tuple[Any, Any, int]]] = {}
        self.out: list[str] = []
        self.max_steps, self.steps = max_steps, 0
        self.trail: list[Var] = []
        self.lines: list[int] = []
        self._barrier = 0
        self.warnings: list[str] = []

    # ---------------------------------------------------------------- loading
    def consult(self, text: str) -> None:
        for term, line in Parser(tokenize(text)).clauses():
            if isinstance(term, Struct) and term.name == ":-" and len(term.args) == 1:
                continue                                    # directives are ignored when testing
            head, body = (term.args if isinstance(term, Struct) and term.name == ":-" and len(term.args) == 2
                          else (term, "true"))
            key = (head.name, len(head.args)) if isinstance(head, Struct) else (head, 0)
            self.db.setdefault(key, []).append((head, body, line))

    def predicates(self) -> dict[tuple[str, int], int]:
        return {k: v[0][2] for k, v in self.db.items()}

    # ---------------------------------------------------------------- unification
    def bind(self, v: Var, t) -> None:
        v.ref = t
        self.trail.append(v)

    def undo(self, mark: int) -> None:
        while len(self.trail) > mark:
            self.trail.pop().ref = None

    def unify(self, a, b) -> bool:
        a, b = deref(a), deref(b)
        if a is b:
            return True
        if isinstance(a, Var):
            self.bind(a, b)
            return True
        if isinstance(b, Var):
            self.bind(b, a)
            return True
        if isinstance(a, Struct) and isinstance(b, Struct):
            if a.name != b.name or len(a.args) != len(b.args):
                return False
            return all(self.unify(x, y) for x, y in zip(a.args, b.args))
        if isinstance(a, (int, float)) and isinstance(b, (int, float)):
            return type(a) is type(b) and a == b
        return a == b

    # ---------------------------------------------------------------- arithmetic
    def eval(self, t):
        t = deref(t)
        if isinstance(t, (int, float)):
            return t
        if isinstance(t, Var):
            raise PrologError("InstantiationError", "a variable has no value in an arithmetic expression",
                              self._line())
        if isinstance(t, str):
            if t == "pi":
                import math
                return math.pi
            raise PrologError("TypeError", f"{t} is not a number", self._line())
        if isinstance(t, Struct) and len(t.args) == 1:
            x = self.eval(t.args[0])
            ops1 = {"-": lambda x: -x, "+": lambda x: x, "abs": abs, "sqrt": lambda x: x ** 0.5,
                    "float": float, "integer": lambda x: int(round(x)), "truncate": int,
                    "sign": lambda x: (x > 0) - (x < 0)}
            if t.name in ops1:
                return ops1[t.name](x)
        if isinstance(t, Struct) and len(t.args) == 2:
            x, y = self.eval(t.args[0]), self.eval(t.args[1])
            if t.name in ("/", "//", "mod", "rem") and y == 0:
                raise PrologError("ZeroDivisionError", "division by zero", self._line())
            if t.name == "/":
                return x // y if isinstance(x, int) and isinstance(y, int) and x % y == 0 else x / y
            ops2 = {"+": lambda: x + y, "-": lambda: x - y, "*": lambda: x * y,
                    "//": lambda: int(x / y), "mod": lambda: x % y, "rem": lambda: x - y * int(x / y),
                    "min": lambda: min(x, y), "max": lambda: max(x, y), "**": lambda: x ** y, "^": lambda: x ** y}
            if t.name in ops2:
                return ops2[t.name]()
        raise PrologError("TypeError", f"unknown arithmetic {fmt(t)}", self._line())

    def _line(self):
        return self.lines[-1] if self.lines else None

    # ---------------------------------------------------------------- solving
    def solve(self, goal, depth: int = 0) -> Iterator[None]:
        self._barrier += 1
        yield from self._solve([(goal, self._barrier)], depth)

    def _solve(self, goals: list, depth: int) -> Iterator[None]:
        if not goals:
            yield None
            return
        self.steps += 1
        if self.steps > self.max_steps:
            raise StepLimit(self._line())
        (goal, barrier), rest = goals[0], goals[1:]
        goal = deref(goal)
        if isinstance(goal, Var):
            raise PrologError("InstantiationError", "a goal is an unbound variable", self._line())
        name = goal.name if isinstance(goal, Struct) else goal
        args = goal.args if isinstance(goal, Struct) else ()
        # control constructs
        if name == "true" and not args:
            yield from self._solve(rest, depth)
            return
        if name in ("fail", "false") and not args:
            return
        if name == "," and len(args) == 2:
            yield from self._solve([(args[0], barrier), (args[1], barrier)] + rest, depth)
            return
        if name == "!" and not args:
            yield from self._solve(rest, depth)
            raise _Cut(barrier)
        if name in (";", "|") and len(args) == 2:
            left = deref(args[0])
            if isinstance(left, Struct) and left.name == "->":
                mark = len(self.trail)
                for _ in self._once(left.args[0], depth):
                    yield from self._solve([(left.args[1], barrier)] + rest, depth)
                    return
                self.undo(mark)
                yield from self._solve([(args[1], barrier)] + rest, depth)
                return
            mark = len(self.trail)
            yield from self._solve([(args[0], barrier)] + rest, depth)
            self.undo(mark)
            yield from self._solve([(args[1], barrier)] + rest, depth)
            return
        if name == "->" and len(args) == 2:
            for _ in self._once(args[0], depth):
                yield from self._solve([(args[1], barrier)] + rest, depth)
            return
        if name in ("\\+", "not") and len(args) == 1:
            mark = len(self.trail)
            for _ in self._once(args[0], depth):
                self.undo(mark)
                return
            self.undo(mark)
            yield from self._solve(rest, depth)
            return
        if name == "call" and args:
            g = deref(args[0])
            if len(args) > 1:
                g = Struct(g.name if isinstance(g, Struct) else g, (g.args if isinstance(g, Struct) else ()) + args[1:])
            self._barrier += 1
            yield from self._solve([(g, self._barrier)] + rest, depth)
            return
        if name == "findall" and len(args) == 3:
            results = []
            mark = len(self.trail)
            for _ in self.solve(args[1], depth + 1):
                results.append(_rename(self._resolve(args[0]), {}))
            self.undo(mark)
            mark = len(self.trail)
            if self.unify(args[2], make_list(results)):
                yield from self._solve(rest, depth)
            self.undo(mark)
            return
        builtin = BUILTINS.get((name, len(args)))
        if builtin is not None:
            mark = len(self.trail)
            for _ in builtin(self, *args):
                yield from self._solve(rest, depth)
                self.undo(mark)
            self.undo(mark)
            return
        clauses = self.db.get((name, len(args)))
        if clauses is None:
            raise PrologError("ExistenceError", f"unknown procedure {name}/{len(args)}", self._line())
        if depth > 3000:
            raise StepLimit(self._line())
        self._barrier += 1
        my_barrier = self._barrier
        try:
            for head, body, line in clauses:
                mark = len(self.trail)
                mapping: dict = {}
                h = _rename(head, mapping)
                if self.unify(h, goal):
                    self.lines.append(line)
                    try:
                        for _ in self._solve([(_rename(body, mapping), my_barrier)], depth + 1):
                            self.lines.pop()
                            try:
                                yield from self._solve(rest, depth)
                            finally:
                                self.lines.append(line)
                    finally:
                        self.lines.pop()
                self.undo(mark)
        except _Cut as cut:
            if cut.barrier != my_barrier:
                raise

    def _once(self, goal, depth):
        self._barrier += 1
        try:
            for _ in self._solve([(goal, self._barrier)], depth + 1):
                yield None
                return
        except _Cut:
            return

    def _resolve(self, t):
        t = deref(t)
        if isinstance(t, Struct):
            return Struct(t.name, tuple(self._resolve(a) for a in t.args))
        return t

    # ---------------------------------------------------------------- testing interface
    def call(self, name: str, inputs: list) -> tuple[Any, str]:
        """Call name(In1, ..., Out) and return (Out, printed text); 'false' if the goal fails."""
        return run_with_big_stack(self._call, name, inputs)

    def call_many(self, name: str, cases: list, give_up_after: int | None = None) -> list:
        """Run many calls on one big-stack thread; each item is (out, printed) or a PrologError.
        With give_up_after, once that many calls never stop, the remaining calls are assumed not to stop
        either (a mutant that loops forever would otherwise cost the full step limit on every input)."""
        def batch():
            results, endless = [], 0
            for inputs in cases:
                if give_up_after is not None and endless >= give_up_after:
                    results.append(StepLimit(None))
                    continue
                try:
                    results.append(self._call(name, inputs))
                except StepLimit as exc:
                    endless += 1
                    results.append(exc)
                except PrologError as exc:
                    results.append(exc)
                except RecursionError:
                    endless += 1
                    results.append(StepLimit(self._line()))
            return results
        return run_with_big_stack(batch)

    def _call(self, name: str, inputs: list) -> tuple[Any, str]:
        self.steps, self.out, self.lines = 0, [], []
        out = Var("Out")
        goal = Struct(name, tuple(from_python(v) for v in inputs) + (out,))
        mark = len(self.trail)
        try:
            for _ in self.solve(goal):
                return to_python(self._resolve(out)), "".join(self.out)
            return "false", "".join(self.out)
        except _Cut:
            return "false", "".join(self.out)
        finally:
            self.undo(mark)


# ============================================================================ built-in predicates
BUILTINS: dict = {}


def builtin(name, arity):
    def register(fn):
        BUILTINS[(name, arity)] = fn
        return fn
    return register


def _det(ok: bool):
    if ok:
        yield None


@builtin("=", 2)
def _eq(p, a, b):
    return _det(p.unify(a, b))


@builtin("\\=", 2)
def _neq(p, a, b):
    mark = len(p.trail)
    ok = p.unify(a, b)
    p.undo(mark)
    return _det(not ok)


@builtin("==", 2)
def _same(p, a, b):
    return _det(fmt(p._resolve(a)) == fmt(p._resolve(b)))


@builtin("\\==", 2)
def _nsame(p, a, b):
    return _det(fmt(p._resolve(a)) != fmt(p._resolve(b)))


@builtin("is", 2)
def _is(p, a, b):
    return _det(p.unify(a, p.eval(b)))


for _op, _fn in (("<", lambda x, y: x < y), (">", lambda x, y: x > y), ("=<", lambda x, y: x <= y),
                 (">=", lambda x, y: x >= y), ("=:=", lambda x, y: x == y), ("=\\=", lambda x, y: x != y)):
    BUILTINS[(_op, 2)] = (lambda f: lambda p, a, b: _det(f(p.eval(a), p.eval(b))))(_fn)

for _name, _test in (("var", lambda t: isinstance(t, Var)), ("nonvar", lambda t: not isinstance(t, Var)),
                     ("number", lambda t: isinstance(t, (int, float))), ("integer", lambda t: isinstance(t, int)),
                     ("float", lambda t: isinstance(t, float)),
                     ("atom", lambda t: isinstance(t, str)), ("is_list", lambda t: t == NIL or
                                                               (isinstance(t, Struct) and t.name == "."))):
    BUILTINS[(_name, 1)] = (lambda f: lambda p, a: _det(f(deref(a))))(_test)


@builtin("write", 1)
def _write(p, a):
    p.out.append(fmt(a))
    yield None


BUILTINS[("print", 1)] = _write


@builtin("writeln", 1)
def _writeln(p, a):
    p.out.append(fmt(a) + "\n")
    yield None


@builtin("nl", 0)
def _nl(p):
    p.out.append("\n")
    yield None


@builtin("format", 1)
def _format1(p, f):
    return _format2(p, f, NIL)


@builtin("format", 2)
def _format2(p, f, args):
    items = [deref(x) for x in to_python_list(args)] if deref(args) != NIL and isinstance(deref(args), Struct) \
        else ([] if deref(args) == NIL else [deref(args)])
    text, k, s = str(deref(f)), 0, []
    i = 0
    while i < len(text):
        if text[i] == "~" and i + 1 < len(text):
            c = text[i + 1]
            if c == "n":
                s.append("\n")
            elif c in "wadpq" and k < len(items):
                s.append(fmt(items[k]))
                k += 1
            i += 2
            continue
        s.append(text[i])
        i += 1
    p.out.append("".join(s))
    yield None


@builtin("halt", 0)
def _halt(p):
    yield None


@builtin("between", 3)
def _between(p, lo, hi, x):
    lo, hi = p.eval(lo), p.eval(hi)
    for v in range(lo, hi + 1):
        mark = len(p.trail)
        if p.unify(x, v):
            yield None
        p.undo(mark)


@builtin("length", 2)
def _length(p, lst, n):
    t = deref(lst)
    if isinstance(t, Var):
        k = p.eval(n)
        return _det(p.unify(t, make_list([Var() for _ in range(k)])))
    return _det(p.unify(n, len(to_python_list(t))))


@builtin("append", 3)
def _append(p, a, b, c):
    a = deref(a)
    if not isinstance(a, Var):
        return _det(p.unify(c, make_list(to_python_list(a), b)))
    return _append_split(p, a, b, c)


def _append_split(p, a, b, c):
    items = to_python_list(c)
    for k in range(len(items) + 1):
        mark = len(p.trail)
        if p.unify(a, make_list(items[:k])) and p.unify(b, make_list(items[k:])):
            yield None
        p.undo(mark)


@builtin("member", 2)
def _member(p, x, lst):
    for item in to_python_list(lst):
        mark = len(p.trail)
        if p.unify(x, item):
            yield None
        p.undo(mark)


@builtin("reverse", 2)
def _reverse(p, a, b):
    return _det(p.unify(b, make_list(list(reversed(to_python_list(a))))))


@builtin("nth0", 3)
def _nth0(p, i, lst, x):
    items, k = to_python_list(lst), p.eval(i)
    return _det(0 <= k < len(items) and p.unify(x, items[k]))


@builtin("nth1", 3)
def _nth1(p, i, lst, x):
    items, k = to_python_list(lst), p.eval(i)
    return _det(1 <= k <= len(items) and p.unify(x, items[k - 1]))


@builtin("last", 2)
def _last(p, lst, x):
    items = to_python_list(lst)
    return _det(bool(items) and p.unify(x, items[-1]))


def _aggregate(f):
    def run(p, lst, x):
        values = [p.eval(v) for v in to_python_list(lst)]
        if not values and f is not sum:
            return _det(False)
        return _det(p.unify(x, f(values)))
    return run


for _name, _fn in (("sum_list", sum), ("sumlist", sum), ("max_list", max), ("min_list", min)):
    BUILTINS[(_name, 2)] = _aggregate(_fn)


@builtin("msort", 2)
def _msort(p, a, b):
    return _det(p.unify(b, make_list(sorted(to_python_list(a), key=lambda t: (str(type(deref(t))), deref(t))))))


@builtin("sort", 2)
def _sort(p, a, b):
    items = list(dict.fromkeys(deref(x) for x in to_python_list(a)))
    return _det(p.unify(b, make_list(sorted(items, key=lambda t: (str(type(t)), t)))))


@builtin("succ", 2)
def _succ(p, a, b):
    a = deref(a)
    if isinstance(a, int):
        return _det(p.unify(b, a + 1))
    return _det(p.unify(a, p.eval(b) - 1))
