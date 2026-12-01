"""A PicoLisp interpreter (the commonly used subset) written for testing.

Running PicoLisp inside Python lets the framework do the same things it does
for Python code: trace which forms and branches run, record how close each
comparison came to its boundary, stop runaway loops after a step limit, and
execute mutated versions of a function.

Semantics follow PicoLisp: dynamic (shallow) binding, ``NIL`` is the empty list
and the only false value (``0`` is true), integer arithmetic truncates toward
zero, ``(de ...)`` defines functions, ``'((X) ...)`` is an anonymous function, and
``for`` / ``do`` / ``loop`` bodies accept ``(NIL cond . prg)`` / ``(T cond . prg)`` exits.
"""
from __future__ import annotations

import functools
import io
import math
from typing import Any, Callable, Iterable

from mltest.programs.picolisp.reader import Form, Quote, Symbol, read_all, to_text

AT = Symbol("@")
UNBOUND = object()


class LispError(RuntimeError):
    pass


class StepLimitExceeded(RuntimeError):
    pass


class _Throw(Exception):
    def __init__(self, tag: Any, value: Any) -> None:
        super().__init__("throw")
        self.tag, self.value = tag, value


class _Bye(Exception):
    pass


class Lambda:
    __slots__ = ("params", "body", "name")

    def __init__(self, params: Any, body: list, name: str = "lambda") -> None:
        self.params, self.body, self.name = params, list(body), name

    def __repr__(self) -> str:
        return f"<lambda {self.name}>"


COMPARE_OPS = {"<", ">", "<=", ">=", "=", "<>"}
ZERO_TESTS = {"=0", "gt0", "ge0", "lt0", "le0", "n0"}


# --------------------------------------------------------------------------- helpers

def is_list(x: Any) -> bool:
    return isinstance(x, list)


def as_list(x: Any) -> list:
    if x is None:
        return []
    if isinstance(x, list):
        return list(x)
    raise LispError(f"{to_text(x)} -- List expected")


def from_list(items: Iterable) -> Any:
    items = list(items)
    return items if items else None


def truthy(x: Any) -> bool:
    return x is not None


def _rank(x: Any) -> int:
    if x is None:
        return 0
    if isinstance(x, bool):
        return 5
    if isinstance(x, (int, float)):
        return 1
    if isinstance(x, (Symbol, str)):
        return 2
    if isinstance(x, list):
        return 4
    return 3


def compare(a: Any, b: Any) -> int:
    """PicoLisp ordering: NIL < numbers < symbols/strings < lists < T."""
    ra, rb = _rank(a), _rank(b)
    if ra != rb:
        return -1 if ra < rb else 1
    if ra == 1:
        return (a > b) - (a < b)
    if ra == 2:
        sa = a.name if isinstance(a, Symbol) else a
        sb = b.name if isinstance(b, Symbol) else b
        return (sa > sb) - (sa < sb)
    if ra == 4:
        for x, y in zip(a, b):
            c = compare(x, y)
            if c:
                return c
        return (len(a) > len(b)) - (len(a) < len(b))
    return 0


def equal(a: Any, b: Any) -> bool:
    if isinstance(a, Symbol) or isinstance(b, Symbol):
        na = a.name if isinstance(a, Symbol) else a
        nb = b.name if isinstance(b, Symbol) else b
        return type(a) is type(b) and na == nb
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(equal(x, y) for x, y in zip(a, b))
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    return type(a) is type(b) and a == b or (isinstance(a, (int, float)) and isinstance(b, (int, float))
                                             and not isinstance(a, bool) and not isinstance(b, bool) and a == b)


def _number(x: Any, fn: str) -> int | float:
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        raise LispError(f"({fn}) {to_text(x)} -- Number expected")
    return x


def _trunc_div(a, b):
    if b == 0:
        raise LispError("Div/0")
    if isinstance(a, float) or isinstance(b, float):
        return a / b
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b >= 0) else -q


def _rem(a, b):
    if b == 0:
        raise LispError("Div/0")
    if isinstance(a, float) or isinstance(b, float):
        return math.fmod(a, b)
    return a - b * _trunc_div(a, b)


def to_python(x: Any) -> Any:
    """Interpreter value -> plain Python value (symbols become strings)."""
    if isinstance(x, Symbol):
        return x.name
    if isinstance(x, list):
        return [to_python(e) for e in x]
    if isinstance(x, Quote):
        return to_python(x.value)
    if isinstance(x, Lambda) or callable(x):
        return to_text(x)
    return x


def from_python(x: Any) -> Any:
    """Python test input -> interpreter value (False and [] become NIL)."""
    if x is False or x is None:
        return None
    if isinstance(x, (list, tuple)):
        return [from_python(e) for e in x] or None
    return x


# --------------------------------------------------------------------------- interpreter

class Interpreter:
    def __init__(self, env: dict | None = None, max_steps: int = 100_000, max_depth: int = 400) -> None:
        self.env: dict[Symbol, Any] = env if env is not None else {}
        self.max_steps = max_steps
        self.max_depth = max_depth
        self.steps = 0
        self.depth = 0
        self.out = io.StringIO()
        self.make_stack: list[list] = []
        self.varargs: list[list] = []
        # tracing (set by the adapter)
        self.lines: set[int] | None = None
        self.arcs: set[tuple[int, int]] | None = None
        self.boundaries: set[tuple[int, int]] | None = None
        self.decision_sites: dict[int, int] = {}
        self.compare_sites: dict[int, int] = {}

    # -- tracing ---------------------------------------------------------------
    def decide(self, node: Any, outcome: bool) -> None:
        if self.arcs is not None:
            site = self.decision_sites.get(getattr(node, "fid", None))
            if site is not None:
                self.arcs.add((site, int(outcome)))

    def _record_compare(self, form: Form, op: str, args: list) -> None:
        site = self.compare_sites.get(form.fid)
        if site is None or self.boundaries is None or not args:
            return
        left, right = (args[0], 0) if op in ZERO_TESTS else (args[0], args[1] if len(args) > 1 else None)
        try:
            distance = int(max(-2, min(2, left - right)))
        except Exception:
            distance = 0 if equal(left, right) else 3
        self.boundaries.add((site, distance))

    # -- evaluation ------------------------------------------------------------
    def eval(self, x: Any) -> Any:
        if isinstance(x, Symbol):
            value = self.env.get(x, UNBOUND)
            if value is UNBOUND:
                # a built-in's name evaluates to the function, as in PicoLisp: (apply max Lst), (mapcar abs L)
                return x if x.name in BUILTINS else None
            return value
        if isinstance(x, list):
            return self.eval_form(x)
        if isinstance(x, Quote):
            return x.value
        return x

    def eval_form(self, form: list) -> Any:
        self.steps += 1
        if self.steps > self.max_steps:
            raise StepLimitExceeded(f"more than {self.max_steps} steps")
        if self.lines is not None and isinstance(form, Form):
            self.lines.add(form.line)
        head = form[0]
        if isinstance(head, (int, float)) and not isinstance(head, bool):
            return form  # a list starting with a number is data: (4 6 9 11)
        if isinstance(head, Symbol):
            special = SPECIAL_FORMS.get(head.name)
            if special is not None:
                return special(self, form)
            fn = self.env.get(head, UNBOUND)
            if fn is UNBOUND or not (isinstance(fn, (Lambda, list)) or callable(fn)):
                fn = BUILTINS.get(head.name)
                if fn is None:
                    raise LispError(f"{head.name} -- Undefined")
                args = [self.eval(a) for a in form[1:]]
                if (head.name in COMPARE_OPS or head.name in ZERO_TESTS) and isinstance(form, Form):
                    self._record_compare(form, head.name, args)
                return fn(self, args)
        else:
            fn = self.eval(head)
        return self.apply(fn, [self.eval(a) for a in form[1:]])

    def run(self, body: Iterable) -> Any:
        result = None
        for x in body:
            result = self.eval(x)
        return result

    def apply(self, fn: Any, args: list) -> Any:
        if isinstance(fn, Lambda):
            return self.call_lambda(fn, args)
        if isinstance(fn, Symbol):
            value = self.env.get(fn, UNBOUND)
            if value is UNBOUND or value is None:
                builtin = BUILTINS.get(fn.name)
                if builtin is None:
                    raise LispError(f"{fn.name} -- Undefined")
                return builtin(self, args)
            return self.apply(value, args)
        if callable(fn):
            return fn(self, args)
        if isinstance(fn, list) and fn:
            return self.call_lambda(Lambda(fn[0], fn[1:]), args)
        if isinstance(fn, Quote):
            return self.apply(fn.value, args)
        raise LispError(f"{to_text(fn)} -- Undefined")

    def bind(self, pairs: Iterable[tuple[Symbol, Any]]) -> list[tuple[Symbol, Any]]:
        saved = []
        for symbol, value in pairs:
            if not isinstance(symbol, Symbol):
                raise LispError(f"{to_text(symbol)} -- Symbol expected")
            saved.append((symbol, self.env.get(symbol, UNBOUND)))
            self.env[symbol] = value
        return saved

    def restore(self, saved: list[tuple[Symbol, Any]]) -> None:
        for symbol, value in reversed(saved):
            if value is UNBOUND:
                self.env.pop(symbol, None)
            else:
                self.env[symbol] = value

    def call_lambda(self, fn: Lambda, args: list) -> Any:
        self.depth += 1
        if self.depth > self.max_depth:
            self.depth -= 1
            raise LispError("Stack overflow")
        params = fn.params
        pairs, varargs = [], None
        if isinstance(params, list):
            for i, p in enumerate(params):
                if p is AT:
                    varargs = args[i:]
                    break
                pairs.append((p, args[i] if i < len(args) else None))
            tail = getattr(params, "tail", None)
            if isinstance(tail, Symbol):
                pairs.append((tail, from_list(args[len(params):])))
        elif params is AT:
            varargs = list(args)
        elif isinstance(params, Symbol):
            pairs.append((params, from_list(args)))
        saved = self.bind(pairs)
        if varargs is not None:
            self.varargs.append(list(varargs))
        try:
            return self.run(fn.body)
        finally:
            if varargs is not None:
                self.varargs.pop()
            self.restore(saved)
            self.depth -= 1

    def loop_body(self, body: Iterable) -> tuple[bool, Any]:
        """Run a for/do/loop body; ``(NIL c . prg)`` / ``(T c . prg)`` clauses can exit. Returns (exit?, value)."""
        result = None
        for x in body:
            if isinstance(x, list) and len(x) >= 2 and (x[0] is None or x[0] is True):
                c = self.eval(x[1])
                leave = (c is None) if x[0] is None else (c is not None)
                self.decide(x, leave)
                if leave:
                    if c is not None:
                        self.env[AT] = c
                    rest = x[2:]
                    return True, self.run(rest) if rest else c
            else:
                result = self.eval(x)
        return False, result

    # -- program loading -------------------------------------------------------
    def load_text(self, text: str, on_error: Callable[[Any, Exception], None] | None = None) -> list:
        forms = read_all(text)
        for form in forms:
            try:
                self.eval(form)
            except _Bye:
                break
            except Exception as exc:
                if on_error is None:
                    raise
                on_error(form, exc)
        return forms


# --------------------------------------------------------------------------- special forms

SPECIAL_FORMS: dict[str, Callable[[Interpreter, list], Any]] = {}


def special(*names: str):
    def register(fn):
        for name in names:
            SPECIAL_FORMS[name] = fn
        return fn
    return register


@special("quote")
def _quote(it: Interpreter, form: list) -> Any:
    rest = list(form[1:])
    return rest or None


@special("de")
def _de(it: Interpreter, form: list) -> Any:
    name = form[1]
    it.env[name] = Lambda(form[2] if len(form) > 2 else None, form[3:], name.name)
    return name


@special("setq")
def _setq(it: Interpreter, form: list) -> Any:
    value = None
    for symbol, expr in zip(form[1::2], form[2::2]):
        value = it.eval(expr)
        it.env[symbol] = value
    return value


@special("default")
def _default(it: Interpreter, form: list) -> Any:
    value = None
    for symbol, expr in zip(form[1::2], form[2::2]):
        if it.env.get(symbol) is None:
            it.env[symbol] = it.eval(expr)
        value = it.env[symbol]
    return value


@special("let", "let*")
def _let(it: Interpreter, form: list) -> Any:
    spec = form[1]
    saved: list = []
    try:
        if isinstance(spec, Symbol):
            saved += it.bind([(spec, it.eval(form[2]))])
            body = form[3:]
        else:
            for symbol, expr in zip(spec[0::2], spec[1::2]):
                saved += it.bind([(symbol, it.eval(expr))])
            body = form[2:]
        return it.run(body)
    finally:
        it.restore(saved)


@special("use")
def _use(it: Interpreter, form: list) -> Any:
    symbols = [form[1]] if isinstance(form[1], Symbol) else list(form[1] or [])
    saved = it.bind([(s, it.env.get(s)) for s in symbols])
    try:
        return it.run(form[2:])
    finally:
        it.restore(saved)


def _test(it: Interpreter, form: list, expr: Any, negate: bool = False) -> bool:
    value = it.eval(expr)
    result = (value is None) if negate else (value is not None)
    it.decide(form, result)
    if value is not None:
        it.env[AT] = value
    return result


@special("if")
def _if(it: Interpreter, form: list) -> Any:
    return it.eval(form[2]) if _test(it, form, form[1]) else it.run(form[3:])


@special("ifn")
def _ifn(it: Interpreter, form: list) -> Any:
    return it.eval(form[2]) if _test(it, form, form[1], negate=True) else it.run(form[3:])


@special("when")
def _when(it: Interpreter, form: list) -> Any:
    return it.run(form[2:]) if _test(it, form, form[1]) else None


@special("unless")
def _unless(it: Interpreter, form: list) -> Any:
    return it.run(form[2:]) if _test(it, form, form[1], negate=True) else None


@special("cond")
def _cond(it: Interpreter, form: list) -> Any:
    for clause in form[1:]:
        if clause is None:
            continue
        value = it.eval(clause[0])
        if clause[0] is not True:
            it.decide(clause, value is not None)
        if value is not None:
            it.env[AT] = value
            return it.run(clause[1:]) if len(clause) > 1 else value
    return None


@special("nond")
def _nond(it: Interpreter, form: list) -> Any:
    for clause in form[1:]:
        value = it.eval(clause[0])
        it.decide(clause, value is None)
        if value is None:
            return it.run(clause[1:])
        it.env[AT] = value
    return None


@special("case", "casq")
def _case(it: Interpreter, form: list) -> Any:
    value = it.eval(form[1])
    for clause in form[2:]:
        key = clause[0]
        if key is True:
            return it.run(clause[1:])
        keys = key if isinstance(key, list) else [key]
        matched = any(equal(value, k.value if isinstance(k, Quote) else k) for k in keys)
        it.decide(clause, matched)
        if matched:
            return it.run(clause[1:])
    return None


@special("and")
def _and(it: Interpreter, form: list) -> Any:
    value: Any = True
    for x in form[1:]:
        value = it.eval(x)
        if value is None:
            return None
        it.env[AT] = value
    return value


@special("or")
def _or(it: Interpreter, form: list) -> Any:
    for x in form[1:]:
        value = it.eval(x)
        if value is not None:
            it.env[AT] = value
            return value
    return None


@special("while", "until")
def _while(it: Interpreter, form: list) -> Any:
    negate = form[0].name == "until"
    result = None
    while _test(it, form, form[1], negate=negate):
        result = it.run(form[2:])
    return result


@special("loop")
def _loop(it: Interpreter, form: list) -> Any:
    while True:
        leave, value = it.loop_body(form[1:])
        if leave:
            return value


@special("do")
def _do(it: Interpreter, form: list) -> Any:
    count = it.eval(form[1])
    if count is None:
        return None
    result, i = None, 0
    while count is True or i < count:
        i += 1
        it.decide(form, True)
        leave, result = it.loop_body(form[2:])
        if leave:
            return result
    it.decide(form, False)
    return result


@special("for")
def _for(it: Interpreter, form: list) -> Any:
    spec = form[1]
    result = None
    if isinstance(spec, Symbol) or (isinstance(spec, list) and getattr(spec, "tail", None) is not None):
        index_symbol = None
        if isinstance(spec, Symbol):
            symbol = spec
        else:
            index_symbol, symbol = spec[0], spec.tail
        source = it.eval(form[2])
        items = range(1, source + 1) if isinstance(source, int) and not isinstance(source, bool) else as_list(source)
        names = [symbol] + ([index_symbol] if index_symbol is not None else [])
        saved = it.bind([(s, None) for s in names])
        try:
            for n, item in enumerate(items, 1):
                it.decide(form, True)
                it.env[symbol] = item
                if index_symbol is not None:
                    it.env[index_symbol] = n
                leave, result = it.loop_body(form[3:])
                if leave:
                    return result
            it.decide(form, False)
            return result
        finally:
            it.restore(saved)
    # (for (I 1 (<= I 10) (inc I)) . body)
    symbol = spec[0]
    saved = it.bind([(symbol, it.eval(spec[1]) if len(spec) > 1 else None)])
    try:
        while True:
            if len(spec) > 2:
                if not _test(it, form, spec[2]):
                    return result
            leave, result = it.loop_body(form[2:])
            if leave:
                return result
            if len(spec) > 3:
                it.env[symbol] = it.run(spec[3:])
    finally:
        it.restore(saved)


@special("prog")
def _prog(it: Interpreter, form: list) -> Any:
    return it.run(form[1:])


@special("prog1")
def _prog1(it: Interpreter, form: list) -> Any:
    first = it.eval(form[1])
    it.run(form[2:])
    return first


@special("prog2")
def _prog2(it: Interpreter, form: list) -> Any:
    it.eval(form[1])
    second = it.eval(form[2])
    it.run(form[3:])
    return second


@special("make")
def _make(it: Interpreter, form: list) -> Any:
    it.make_stack.append([])
    try:
        it.run(form[1:])
        return from_list(it.make_stack[-1])
    finally:
        it.make_stack.pop()


@special("catch")
def _catch(it: Interpreter, form: list) -> Any:
    tag = it.eval(form[1])
    try:
        return it.run(form[2:])
    except _Throw as thrown:
        if tag is True or equal(tag, thrown.tag):
            return thrown.value
        raise


@special("recur")
def _recur(it: Interpreter, form: list) -> Any:
    params = form[1]
    fn = Lambda(params, form[2:], "recurse")
    saved = it.bind([(Symbol("recurse"), fn)])
    try:
        current = [it.env.get(p) for p in (params or [])]
        return it.call_lambda(fn, current)
    finally:
        it.restore(saved)


@special("lambda")
def _lambda(it: Interpreter, form: list) -> Any:
    return Lambda(form[1], form[2:])


@special("load", "symbols", "local", "scl", "allowed", "allow", "off", "on", "zero", "one")
def _ignored(it: Interpreter, form: list) -> Any:
    name = form[0].name
    if name in ("off", "on", "zero", "one"):  # (off X) -> X = NIL, (on X) -> T, (zero X) -> 0, (one X) -> 1
        value = {"off": None, "on": True, "zero": 0, "one": 1}[name]
        for symbol in form[1:]:
            it.env[symbol] = value
        return value
    return None


# --------------------------------------------------------------------------- builtins

BUILTINS: dict[str, Callable[[Interpreter, list], Any]] = {}


def builtin(*names: str):
    def register(fn):
        for name in names:
            BUILTINS[name] = fn
        return fn
    return register


def _arith(name: str, op: Callable[[Any, Any], Any], unary: Callable[[Any], Any] | None = None):
    def fn(it: Interpreter, args: list) -> Any:
        if any(a is None for a in args):
            return None
        values = [_number(a, name) for a in args]
        if not values:
            return 0 if name in ("+", "-") else 1
        if len(values) == 1 and unary is not None:
            return unary(values[0])
        return functools.reduce(op, values)
    BUILTINS[name] = fn


_arith("+", lambda a, b: a + b, lambda a: a)
_arith("-", lambda a, b: a - b, lambda a: -a)
_arith("*", lambda a, b: a * b, lambda a: a)
_arith("/", _trunc_div, lambda a: a)
_arith("%", _rem, lambda a: a)
_arith("&", lambda a, b: int(a) & int(b))
_arith("|", lambda a, b: int(a) | int(b))
_arith("x|", lambda a, b: int(a) ^ int(b))
_arith("**", lambda a, b: a ** b)


@builtin("*/")
def _muldiv(it, args):
    if any(a is None for a in args):
        return None
    *factors, divisor = [_number(a, "*/") for a in args]
    product = functools.reduce(lambda a, b: a * b, factors, 1)
    return _trunc_div(product + _trunc_div(divisor, 2), divisor)


@builtin(">>")
def _shift(it, args):
    n, x = _number(args[0], ">>"), _number(args[1], ">>")
    return x >> n if n >= 0 else x << -n


def _make_inc(sign: int):
    def fn(it: Interpreter, args: list) -> Any:
        target = args[0] if args else None
        step = _number(args[1], "inc") if len(args) > 1 and args[1] is not None else 1
        if isinstance(target, Symbol):
            current = it.env.get(target)
            if current is None:
                return None
            it.env[target] = _number(current, "inc") + sign * step
            return it.env[target]
        if target is None:
            return None
        return _number(target, "inc") + sign * step
    return fn


BUILTINS["inc"] = _make_inc(1)
BUILTINS["dec"] = _make_inc(-1)


@builtin("abs")
def _abs(it, args):
    return None if args[0] is None else abs(_number(args[0], "abs"))


@builtin("sqrt")
def _sqrt(it, args):
    x = _number(args[0], "sqrt")
    if x < 0:
        raise LispError(f"{x} -- Bad argument")
    return math.isqrt(x) if isinstance(x, int) else math.sqrt(x)


@builtin("max")
def _max(it, args):
    return functools.reduce(lambda a, b: b if compare(b, a) > 0 else a, args) if args else None


@builtin("min")
def _min(it, args):
    return functools.reduce(lambda a, b: b if compare(b, a) < 0 else a, args) if args else None


def _chain(test: Callable[[int], bool]):
    def fn(it, args):
        if len(args) < 2:
            return True
        return True if all(test(compare(a, b)) for a, b in zip(args, args[1:])) else None
    return fn


BUILTINS["<"] = _chain(lambda c: c < 0)
BUILTINS[">"] = _chain(lambda c: c > 0)
BUILTINS["<="] = _chain(lambda c: c <= 0)
BUILTINS[">="] = _chain(lambda c: c >= 0)
BUILTINS["="] = lambda it, args: True if all(equal(args[0], b) for b in args[1:]) else None
BUILTINS["<>"] = lambda it, args: None if all(equal(args[0], b) for b in args[1:]) else True
BUILTINS["=="] = BUILTINS["="]
BUILTINS["n=="] = BUILTINS["<>"]
BUILTINS["=0"] = lambda it, args: args[0] if args[0] == 0 and not isinstance(args[0], bool) and args[0] is not None else None
BUILTINS["=1"] = lambda it, args: args[0] if args[0] == 1 and not isinstance(args[0], bool) else None
BUILTINS["=T"] = lambda it, args: True if args[0] is True else None
BUILTINS["nT"] = lambda it, args: None if args[0] is True else True
BUILTINS["n0"] = lambda it, args: None if args[0] == 0 and not isinstance(args[0], bool) and args[0] is not None else True


def _sign_test(test: Callable[[Any], bool]):
    def fn(it, args):
        x = args[0]
        if isinstance(x, (int, float)) and not isinstance(x, bool) and test(x):
            return x
        return None
    return fn


BUILTINS["gt0"] = _sign_test(lambda x: x > 0)
BUILTINS["ge0"] = _sign_test(lambda x: x >= 0)
BUILTINS["lt0"] = _sign_test(lambda x: x < 0)
BUILTINS["le0"] = _sign_test(lambda x: x <= 0)
BUILTINS["not"] = lambda it, args: True if args[0] is None else None
BUILTINS["bool"] = lambda it, args: None if args[0] is None else True
BUILTINS["identity"] = lambda it, args: args[0] if args else None
BUILTINS["atom"] = lambda it, args: None if isinstance(args[0], list) else True
BUILTINS["pair"] = lambda it, args: args[0] if isinstance(args[0], list) else None
BUILTINS["lst?"] = lambda it, args: True if args[0] is None or isinstance(args[0], list) else None
BUILTINS["num?"] = lambda it, args: args[0] if isinstance(args[0], (int, float)) and not isinstance(args[0], bool) else None
BUILTINS["sym?"] = lambda it, args: True if isinstance(args[0], (Symbol, str)) or args[0] in (None, True) else None
BUILTINS["str?"] = lambda it, args: args[0] if isinstance(args[0], str) else None
BUILTINS["fun?"] = lambda it, args: True if isinstance(args[0], Lambda) or callable(args[0]) else None
BUILTINS["bit?"] = lambda it, args: args[1] if (int(args[0]) & int(args[1])) == int(args[0]) else None


def _cxr(path: str):
    def fn(it, args):
        x = args[0]
        for step in reversed(path):
            if x is None:
                return None
            if not isinstance(x, list):
                raise LispError(f"{to_text(x)} -- List expected")
            x = x[0] if step == "a" else from_list(x[1:])
        return x
    return fn


for _path in ("a", "d", "aa", "ad", "da", "dd", "add", "ddd", "addd", "dddd", "aad", "dad"):
    BUILTINS[f"c{_path}r"] = _cxr(_path)


@builtin("cons")
def _cons(it, args):
    head = args[0] if args else None
    rest = args[1:] or [None]
    *middle, tail = rest
    if tail is not None and not isinstance(tail, list):
        raise LispError("dotted pairs are not supported by this interpreter")
    return [head, *middle] + (list(tail) if tail else [])


BUILTINS["list"] = lambda it, args: from_list(args)


@builtin("append", "conc")
def _append(it, args):
    out: list = []
    for a in args:
        out += as_list(a)
    return from_list(out)


BUILTINS["reverse"] = lambda it, args: from_list(reversed(as_list(args[0])))
BUILTINS["flip"] = BUILTINS["reverse"]
BUILTINS["copy"] = lambda it, args: from_list(as_list(args[0])) if isinstance(args[0], list) or args[0] is None else args[0]


@builtin("length", "size")
def _length(it, args):
    x = args[0]
    if x is None:
        return 0
    if isinstance(x, list):
        return len(x)
    if isinstance(x, str):
        return len(x)
    if isinstance(x, Symbol):
        return len(x.name)
    if isinstance(x, int):
        return len(str(abs(x)))
    if x is True:
        return 0
    return len(str(x))


@builtin("nth")
def _nth(it, args):
    items = as_list(args[0])
    n = _number(args[1], "nth") if len(args) > 1 else 1
    return from_list(items[n - 1:]) if n >= 1 else None


@builtin("last")
def _last(it, args):
    items = as_list(args[0])
    return items[-1] if items else None


@builtin("head")
def _head(it, args):
    n, items = _number(args[0], "head"), as_list(args[1])
    return from_list(items[:n] if n >= 0 else items[:len(items) + n])


@builtin("tail")
def _tail(it, args):
    n, items = _number(args[0], "tail"), as_list(args[1])
    return from_list(items[-n:] if n > 0 else items[-n:] if n < 0 else [])


def _position(value: Any, items: list) -> int | None:
    for i, item in enumerate(items):
        if equal(value, item):
            return i
    return None


@builtin("member", "memq")
def _member(it, args):
    items = as_list(args[1])
    i = _position(args[0], items)
    return None if i is None else from_list(items[i:])


@builtin("index")
def _index(it, args):
    i = _position(args[0], as_list(args[1]))
    return None if i is None else i + 1


@builtin("assoc", "asoq")
def _assoc(it, args):
    for entry in as_list(args[1]):
        if isinstance(entry, list) and entry and equal(entry[0], args[0]):
            return entry
    return None


@builtin("delete")
def _delete(it, args):
    items = as_list(args[1])
    i = _position(args[0], items)
    if i is not None:
        del items[i]
    return from_list(items)


@builtin("insert")
def _insert(it, args):
    n, items = _number(args[0], "insert"), as_list(args[1])
    items.insert(max(0, n - 1), args[2])
    return from_list(items)


@builtin("place")
def _place(it, args):
    n, items = _number(args[0], "place"), as_list(args[1])
    if 1 <= n <= len(items):
        items[n - 1] = args[2]
    return from_list(items)


@builtin("uniq")
def _uniq(it, args):
    out: list = []
    for item in as_list(args[0]):
        if _position(item, out) is None:
            out.append(item)
    return from_list(out)


@builtin("diff")
def _diff(it, args):
    other = as_list(args[1])
    return from_list(x for x in as_list(args[0]) if _position(x, other) is None)


@builtin("sect")
def _sect(it, args):
    other = as_list(args[1])
    return from_list(x for x in as_list(args[0]) if _position(x, other) is not None)


@builtin("range")
def _range(it, args):
    start, stop = _number(args[0], "range"), _number(args[1], "range")
    step = abs(_number(args[2], "range")) if len(args) > 2 and args[2] is not None else 1
    if step == 0:
        raise LispError("range step 0")
    if start <= stop:
        return from_list(range(start, stop + 1, step))
    return from_list(range(start, stop - 1, -step))


@builtin("need")
def _need(it, args):
    n = _number(args[0], "need")
    return from_list([args[1] if len(args) > 1 else None] * abs(n))


@builtin("sort")
def _sort(it, args):
    items = as_list(args[0])
    if len(args) > 1 and args[1] is not None:
        fn = args[1]
        key = functools.cmp_to_key(lambda a, b: -1 if it.apply(fn, [a, b]) is not None else
                                   (1 if it.apply(fn, [b, a]) is not None else 0))
        return from_list(sorted(items, key=key))
    return from_list(sorted(items, key=functools.cmp_to_key(compare)))


def _lists(args: list) -> list[list]:
    return [as_list(a) for a in args[1:]]


@builtin("mapcar")
def _mapcar(it, args):
    fn = args[0]
    return from_list(it.apply(fn, list(row)) for row in zip(*_lists(args)))


@builtin("mapc")
def _mapc(it, args):
    result = None
    for row in zip(*_lists(args)):
        result = it.apply(args[0], list(row))
    return result


@builtin("maplist")
def _maplist(it, args):
    items = as_list(args[1])
    return from_list(it.apply(args[0], [from_list(items[i:])]) for i in range(len(items)))


@builtin("filter")
def _filter(it, args):
    lists = _lists(args)
    return from_list(row[0] for row in zip(*lists) if it.apply(args[0], list(row)) is not None)


@builtin("extract")
def _extract(it, args):
    out = (it.apply(args[0], list(row)) for row in zip(*_lists(args)))
    return from_list(x for x in out if x is not None)


@builtin("find")
def _find(it, args):
    for row in zip(*_lists(args)):
        if it.apply(args[0], list(row)) is not None:
            return row[0]
    return None


@builtin("pick")
def _pick(it, args):
    for row in zip(*_lists(args)):
        value = it.apply(args[0], list(row))
        if value is not None:
            return value
    return None


@builtin("cnt")
def _cnt(it, args):
    return sum(1 for row in zip(*_lists(args)) if it.apply(args[0], list(row)) is not None)


@builtin("sum")
def _sum(it, args):
    total = 0
    for row in zip(*_lists(args)):
        value = it.apply(args[0], list(row))
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            total += value
    return total


@builtin("fully")
def _fully(it, args):
    return True if all(it.apply(args[0], list(row)) is not None for row in zip(*_lists(args))) else None


def _extreme(sign: int):
    def fn(it, args):
        best, best_value = None, None
        for item in as_list(args[1]):
            value = it.apply(args[0], [item])
            if best is None or compare(value, best_value) * sign > 0:
                best, best_value = item, value
        return best
    return fn


BUILTINS["maxi"] = _extreme(1)
BUILTINS["mini"] = _extreme(-1)


@builtin("apply")
def _apply(it, args):
    return it.apply(args[0], list(args[2:]) + as_list(args[1]))


@builtin("eval")
def _eval(it, args):
    return it.eval(args[0])


@builtin("run")
def _run(it, args):
    return it.run(as_list(args[0]))


@builtin("link", "chain")
def _link(it, args):
    if not it.make_stack:
        raise LispError("link outside make")
    for a in args:
        it.make_stack[-1].append(a)
    return args[-1] if args else None


@builtin("yoke")
def _yoke(it, args):
    if not it.make_stack:
        raise LispError("yoke outside make")
    it.make_stack[-1][:0] = args
    return args[-1] if args else None


@builtin("push")
def _push(it, args):
    symbol = args[0]
    for value in args[1:]:
        it.env[symbol] = [value] + as_list(it.env.get(symbol))
    return args[-1]


@builtin("queue")
def _queue(it, args):
    symbol = args[0]
    it.env[symbol] = as_list(it.env.get(symbol)) + [args[1]]
    return args[1]


@builtin("pop")
def _pop(it, args):
    symbol = args[0]
    items = as_list(it.env.get(symbol))
    if not items:
        return None
    it.env[symbol] = from_list(items[1:])
    return items[0]


@builtin("set")
def _set(it, args):
    value = None
    for symbol, value in zip(args[0::2], args[1::2]):
        it.env[symbol] = value
    return value


@builtin("val")
def _val(it, args):
    return it.env.get(args[0])


@builtin("throw")
def _throw_fn(it, args):
    raise _Throw(args[0], args[1] if len(args) > 1 else None)


@builtin("quit")
def _quit(it, args):
    raise LispError(to_text(args[0], readable=False) if args else "quit")


@builtin("bye")
def _bye(it, args):
    raise _Bye()


@builtin("args")
def _args(it, args):
    return True if it.varargs and it.varargs[-1] else None


@builtin("next")
def _next(it, args):
    return it.varargs[-1].pop(0) if it.varargs and it.varargs[-1] else None


@builtin("rest")
def _rest(it, args):
    return from_list(it.varargs[-1]) if it.varargs else None


@builtin("test")
def _testfn(it, args):
    return None


# -- strings & characters ------------------------------------------------------

def _name(x: Any) -> str:
    return to_text(x, readable=False) if x is not None else ""


BUILTINS["chop"] = lambda it, args: None if args[0] is None else from_list(list(_name(args[0])))
BUILTINS["pack"] = lambda it, args: "".join(_pack(a) for a in args)


def _pack(x: Any) -> str:
    if x is None:
        return ""
    if isinstance(x, list):
        return "".join(_pack(e) for e in x)
    return _name(x)


@builtin("glue")
def _glue(it, args):
    return _name(args[0]).join(_pack(x) for x in as_list(args[1]))


@builtin("split")
def _split(it, args):
    items, seps = as_list(args[0]), args[1:]
    out, current = [], []
    for item in items:
        if any(equal(item, s) for s in seps):
            out.append(from_list(current))
            current = []
        else:
            current.append(item)
    out.append(from_list(current))
    return from_list(out)


BUILTINS["uppc"] = lambda it, args: args[0].upper() if isinstance(args[0], str) else args[0]
BUILTINS["lowc"] = lambda it, args: args[0].lower() if isinstance(args[0], str) else args[0]
BUILTINS["upp?"] = lambda it, args: args[0] if isinstance(args[0], str) and args[0][:1].isupper() else None
BUILTINS["low?"] = lambda it, args: args[0] if isinstance(args[0], str) and args[0][:1].islower() else None
BUILTINS["name"] = lambda it, args: _name(args[0])
BUILTINS["sym"] = lambda it, args: to_text(args[0])
BUILTINS["str"] = lambda it, args: to_text(args[0]) if not isinstance(args[0], str) else from_list(read_all(args[0]))
BUILTINS["intern"] = lambda it, args: Symbol(_name(args[0]))
BUILTINS["space"] = lambda it, args: (it.out.write(" " * (args[0] if args else 1)), args[0] if args else 1)[1]


@builtin("char")
def _char(it, args):
    x = args[0]
    if isinstance(x, int):
        return chr(x) if x else None
    if isinstance(x, str):
        return ord(x[0]) if x else 0
    return None


@builtin("format")
def _format(it, args):
    x = args[0]
    if isinstance(x, (int, float)) and not isinstance(x, bool):
        return str(x)
    if isinstance(x, str):
        try:
            return int(x)
        except ValueError:
            try:
                return float(x)
            except ValueError:
                return None
    return None


# -- output (captured, never written to the real console) -----------------------

def _printer(sep: str, newline: bool, readable: bool):
    def fn(it, args):
        it.out.write(sep.join(to_text(a, readable) for a in args) + ("\n" if newline else ""))
        return args[-1] if args else None
    return fn


BUILTINS["prinl"] = _printer("", True, False)
BUILTINS["prin"] = _printer("", False, False)
BUILTINS["println"] = _printer(" ", True, True)
BUILTINS["print"] = _printer(" ", False, True)
BUILTINS["printsp"] = lambda it, args: (it.out.write(" ".join(to_text(a) for a in args) + " "), args[-1] if args else None)[1]
BUILTINS["msg"] = lambda it, args: args[0] if args else None
BUILTINS["line"] = lambda it, args: None
BUILTINS["read"] = lambda it, args: None

