"""Equivalence class partitioning (ECP) with boundary values, derived automatically from the code.

The input domain of every parameter is split into classes whose members the
program should treat the same way. The split points come from the source code
(``CodeFacts``), so this works for any program, not just the built-in ones:

* numbers: every constant ``c`` the parameter is compared with gives the classes
  ``< c``, ``= c`` and ``> c`` (the ``= c`` classes and their neighbours are the
  boundary values); every divisor ``m`` gives ``% m == 0`` / ``% m != 0``
* strings: empty / one character / longer, each literal it is compared with,
  length boundaries, digits, upper case, palindromes
* lists: empty / one element / several, sorted / unsorted, duplicates,
  negative elements, length boundaries, constants searched for
* booleans: true / false
* relations: parameters compared with each other (``a == b``) give
  ``a < b``, ``a == b`` and ``a > b``

The ``equivalence`` test-generation strategy picks one representative per class,
and *equivalence-class coverage* (share of classes exercised) is reported for every suite.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Any, Callable, Iterable, Sequence

from mltest.programs.catalog import (LIST_PARAMS, NUMERIC_PARAMS, BoolParam, FloatParam, IntParam, Param,
                                     StrParam)
from mltest.programs.inference import CodeFacts, ParamFacts


@dataclass(frozen=True)
class EquivalenceClass:
    id: str
    description: str
    param: int | None                                        # parameter index, None for relations
    contains: Callable[[tuple], bool]
    make: Callable[[random.Random, list], None]              # edits an input (list) so it falls in the class


def _fmt(value: Any) -> str:
    return repr(value) if isinstance(value, str) else f"{value:g}" if isinstance(value, float) else str(value)


def _safe(check: Callable[[tuple], bool]) -> Callable[[tuple], bool]:
    def wrapped(inputs: tuple) -> bool:
        try:
            return bool(check(inputs))
        except Exception:
            return False
    return wrapped


def _set(i: int, value_fn: Callable[[random.Random], Any]) -> Callable[[random.Random, list], None]:
    def make(rng: random.Random, values: list) -> None:
        values[i] = value_fn(rng)
    return make


def _numeric_classes(i: int, p: Param, facts: ParamFacts | None) -> list[EquivalenceClass]:
    is_float = isinstance(p, FloatParam)
    low, high = p.low, p.high
    points = sorted({b for b in (facts.boundaries if facts else ()) if isinstance(b, (int, float))} | {0})
    points = [b for b in points if low <= b <= high]
    classes: list[EquivalenceClass] = []

    def interval(lo: float, hi: float, lo_open: bool, hi_open: bool, label: str) -> None:
        if is_float:
            a, b = lo, hi
            if a > b or (a == b and (lo_open or hi_open)):
                return
            def draw(rng, a=a, b=b):
                value = round(rng.uniform(a, b), 2)
                if (lo_open and value <= a) or (hi_open and value >= b):
                    value = (a + b) / 2
                return value
        else:
            a = math.floor(lo) + 1 if lo_open else math.ceil(lo)
            b = math.ceil(hi) - 1 if hi_open else math.floor(hi)
            if a > b:
                return
            draw = lambda rng, a=a, b=b: rng.randint(a, b)  # noqa: E731
        check = (lambda x, lo=lo, hi=hi, lo_open=lo_open, hi_open=hi_open:
                 (x[i] > lo if lo_open else x[i] >= lo) and (x[i] < hi if hi_open else x[i] <= hi))
        classes.append(EquivalenceClass(f"{p.name} {label}", f"{p.name} {label}", i, _safe(check), _set(i, draw)))

    previous, previous_open = low, False
    for b in points:
        interval(previous, b, previous_open, True, f"< {_fmt(b)}" if previous == low else
                 f"in ({_fmt(previous)}, {_fmt(b)})")
        classes.append(EquivalenceClass(f"{p.name} = {_fmt(b)}", f"{p.name} = {_fmt(b)} (boundary)", i,
                                        _safe(lambda x, b=b: x[i] == b), _set(i, lambda rng, b=b: b)))
        previous, previous_open = b, True
    interval(previous, high, previous_open, False, f"> {_fmt(previous)}" if points else f"in [{low}, {high}]")

    if not is_float:
        for m in sorted(facts.moduli if facts else ()):
            if m < 2:
                continue
            multiples = (math.ceil(low / m), math.floor(high / m))
            if multiples[0] <= multiples[1]:
                classes.append(EquivalenceClass(
                    f"{p.name} % {m} == 0", f"{p.name} divisible by {m}", i, _safe(lambda x, m=m: x[i] % m == 0),
                    _set(i, lambda rng, m=m, k=multiples: m * rng.randint(*k))))
                classes.append(EquivalenceClass(
                    f"{p.name} % {m} != 0", f"{p.name} not divisible by {m}", i,
                    _safe(lambda x, m=m: x[i] % m != 0),
                    _set(i, lambda rng, m=m, k=multiples: max(low, min(high, m * rng.randint(*k) + rng.randint(1, m - 1))))))
    return classes


def _random_str(rng: random.Random, p: StrParam, length: int) -> str:
    return "".join(rng.choice(p.alphabet) for _ in range(length))


def _string_classes(i: int, p: StrParam, facts: ParamFacts | None) -> list[EquivalenceClass]:
    lo, hi = p.min_len, max(p.max_len, 2)
    classes = []

    def add(cid: str, desc: str, check, draw) -> None:
        classes.append(EquivalenceClass(f"{p.name}: {cid}", f"{p.name} {desc}", i, _safe(check), _set(i, draw)))

    if lo == 0:
        add("empty", "is the empty string", lambda x: x[i] == "", lambda rng: "")
    add("one char", "has one character", lambda x: len(x[i]) == 1, lambda rng: _random_str(rng, p, 1))
    add("several chars", "has several characters", lambda x: len(x[i]) >= 2,
        lambda rng: _random_str(rng, p, rng.randint(2, hi)))
    for bound in sorted(facts.length_bounds if facts else ()):
        if bound > 1:
            add(f"len < {bound}", f"is shorter than {bound}", lambda x, b=bound: len(x[i]) < b,
                lambda rng, b=bound: _random_str(rng, p, rng.randint(0, b - 1)))
            add(f"len = {bound}", f"has length {bound} (boundary)", lambda x, b=bound: len(x[i]) == b,
                lambda rng, b=bound: _random_str(rng, p, b))
            add(f"len > {bound}", f"is longer than {bound}", lambda x, b=bound: len(x[i]) > b,
                lambda rng, b=bound: _random_str(rng, p, rng.randint(b + 1, max(b + 1, hi))))
    for literal in p.literals:
        add(f"== {literal!r}", f"equals {literal!r}", lambda x, s=literal: x[i] == s, lambda rng, s=literal: s)
    add("has digit", "contains a digit", lambda x: any(c.isdigit() for c in x[i]),
        lambda rng: _random_str(rng, p, rng.randint(0, 3)) + rng.choice("0123456789"))
    add("has upper", "contains an upper-case letter", lambda x: any(c.isupper() for c in x[i]),
        lambda rng: rng.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ") + _random_str(rng, p, rng.randint(0, 3)))
    add("palindrome", "is a palindrome of length >= 2", lambda x: len(x[i]) >= 2 and x[i] == x[i][::-1],
        lambda rng: (lambda h: h + h[::-1][rng.randint(0, 1):])(_random_str(rng, p, rng.randint(1, 3))))
    return classes


def _list_classes(i: int, p: Param, facts: ParamFacts | None) -> list[EquivalenceClass]:
    element = p.element
    lo, hi = p.min_len, max(p.max_len, 3)
    numeric = isinstance(element, NUMERIC_PARAMS)
    classes = []

    def draw(rng, n):
        return [element.sample(rng) for _ in range(n)]

    def add(cid: str, desc: str, check, make) -> None:
        classes.append(EquivalenceClass(f"{p.name}: {cid}", f"{p.name} {desc}", i, _safe(check), _set(i, make)))

    if lo == 0:
        add("empty", "is empty", lambda x: len(x[i]) == 0, lambda rng: [])
    add("one element", "has one element", lambda x: len(x[i]) == 1, lambda rng: draw(rng, 1))
    add("several elements", "has several elements", lambda x: len(x[i]) >= 2,
        lambda rng: draw(rng, rng.randint(2, hi)))
    if not isinstance(element, BoolParam):
        add("sorted", "is sorted ascending (length >= 2)",
            lambda x: len(x[i]) >= 2 and all(a <= b for a, b in zip(x[i], x[i][1:])),
            lambda rng: sorted(draw(rng, rng.randint(2, hi))))
        add("unsorted", "is not sorted", lambda x: any(a > b for a, b in zip(x[i], x[i][1:])),
            lambda rng: (lambda xs: xs if any(a > b for a, b in zip(xs, xs[1:])) else xs[::-1])(
                sorted(set(draw(rng, rng.randint(3, hi))) | {element.sample(rng)}, reverse=True)))
    add("duplicates", "contains a duplicate", lambda x: len(set(map(repr, x[i]))) < len(x[i]),
        lambda rng: (lambda xs: xs + [rng.choice(xs)])(draw(rng, rng.randint(1, hi - 1))))
    if numeric:
        add("has negative", "contains a negative number", lambda x: any(v < 0 for v in x[i]),
            lambda rng: draw(rng, rng.randint(0, 3)) + [-abs(element.sample(rng)) - 1])
        add("all non-negative", "has only non-negative numbers (length >= 1)",
            lambda x: len(x[i]) >= 1 and all(v >= 0 for v in x[i]),
            lambda rng: [abs(v) for v in draw(rng, rng.randint(1, hi))])
    for bound in sorted(facts.length_bounds if facts else ()):
        if bound > 1:
            add(f"len = {bound}", f"has length {bound} (boundary)", lambda x, b=bound: len(x[i]) == b,
                lambda rng, b=bound: draw(rng, b))
            add(f"len > {bound}", f"is longer than {bound}", lambda x, b=bound: len(x[i]) > b,
                lambda rng, b=bound: draw(rng, b + 1 + rng.randint(0, 2)))
    for c in sorted(facts.element_boundaries if facts else (), key=float)[:6]:
        add(f"contains {_fmt(c)}", f"contains {_fmt(c)}", lambda x, c=c: c in x[i],
            lambda rng, c=c: (lambda xs: xs[:rng.randint(0, len(xs))] + [c] + xs)(draw(rng, rng.randint(0, 3))))
    return classes


def _relation_classes(i: int, j: int, params: Sequence[Param]) -> list[EquivalenceClass]:
    a, b = params[i], params[j]
    step = 1 if isinstance(a, IntParam) and isinstance(b, IntParam) else 0.5

    def towards(rng: random.Random, values: list, direction: int) -> None:
        base = values[i]
        candidate = base + direction * step * rng.randint(1, 3)
        values[j] = max(b.low, min(b.high, candidate))
        if direction and values[j] == base:  # base sits at b's domain edge: move the other one
            values[i] = max(a.low, min(a.high, values[j] - direction * step))

    def equal(rng: random.Random, values: list) -> None:
        values[j] = max(b.low, min(b.high, values[i]))
        values[i] = values[j]

    return [
        EquivalenceClass(f"{a.name} < {b.name}", f"{a.name} < {b.name}", None,
                         _safe(lambda x: x[i] < x[j]), lambda rng, v: towards(rng, v, 1)),
        EquivalenceClass(f"{a.name} == {b.name}", f"{a.name} == {b.name}", None,
                         _safe(lambda x: x[i] == x[j]), equal),
        EquivalenceClass(f"{a.name} > {b.name}", f"{a.name} > {b.name}", None,
                         _safe(lambda x: x[i] > x[j]), lambda rng, v: towards(rng, v, -1)),
    ]


class EquivalencePartition:
    """All equivalence classes of a program's inputs, built from its parameters and code facts."""

    def __init__(self, params: Sequence[Param], facts: CodeFacts | None = None) -> None:
        self.params = tuple(params)
        self.facts = facts
        self.classes: list[EquivalenceClass] = []
        for i, p in enumerate(self.params):
            pf = facts.param(p.name) if facts else None
            if isinstance(p, NUMERIC_PARAMS):
                self.classes += _numeric_classes(i, p, pf)
            elif isinstance(p, BoolParam):
                self.classes += [
                    EquivalenceClass(f"{p.name} = True", f"{p.name} is true", i,
                                     _safe(lambda x, i=i: x[i] is True), _set(i, lambda rng: True)),
                    EquivalenceClass(f"{p.name} = False", f"{p.name} is false", i,
                                     _safe(lambda x, i=i: x[i] is False), _set(i, lambda rng: False)),
                ]
            elif isinstance(p, StrParam):
                self.classes += _string_classes(i, p, pf)
            elif isinstance(p, LIST_PARAMS):
                self.classes += _list_classes(i, p, pf)
        for i, j in sorted(facts.related_pairs if facts else ()):
            if i < len(self.params) and j < len(self.params) and \
                    isinstance(self.params[i], NUMERIC_PARAMS) and isinstance(self.params[j], NUMERIC_PARAMS):
                self.classes += _relation_classes(i, j, self.params)
        self.by_param: dict[int, list[EquivalenceClass]] = {}
        for c in self.classes:
            if c.param is not None:
                self.by_param.setdefault(c.param, []).append(c)
        self.relations = [c for c in self.classes if c.param is None]

    def __len__(self) -> int:
        return len(self.classes)

    def classify(self, inputs: tuple) -> set[str]:
        return {c.id for c in self.classes if c.contains(tuple(inputs))}

    def vector(self, inputs: tuple) -> list[float]:
        """0/1 membership of every class, used as ML features."""
        inputs = tuple(inputs)
        return [float(c.contains(inputs)) for c in self.classes]

    def covered(self, inputs_list: Iterable[tuple]) -> set[str]:
        seen: set[str] = set()
        for inputs in inputs_list:
            seen |= self.classify(inputs)
        return seen

    def coverage(self, inputs_list: Iterable[tuple]) -> float:
        return len(self.covered(inputs_list)) / len(self.classes) if self.classes else 1.0

    # -- generation -------------------------------------------------------------
    def _base(self, rng: random.Random) -> list:
        return [p.sample(rng) for p in self.params]

    def make_input(self, rng: random.Random, chosen: Iterable[EquivalenceClass]) -> tuple:
        values = self._base(rng)
        for c in chosen:
            c.make(rng, values)
        return tuple(values)

    def each_choice(self, rng: random.Random) -> list[tuple]:
        """Every class of every parameter appears in at least one input, then one input per relation class."""
        orders = {i: rng.sample(cs, len(cs)) for i, cs in self.by_param.items()}
        rounds = max((len(cs) for cs in orders.values()), default=0)
        inputs = []
        for r in range(rounds):
            inputs.append(self.make_input(rng, [cs[r % len(cs)] for cs in orders.values()]))
        for relation in self.relations:
            inputs.append(self.make_input(rng, [relation]))
        return inputs

    def boundary_values(self, rng: random.Random) -> list[tuple]:
        """For each boundary ``= c``, the inputs with the parameter at c - 1, c and c + 1."""
        inputs = []
        for c in self.classes:
            if c.param is None or "(boundary)" not in c.description or not isinstance(
                    self.params[c.param], IntParam):
                continue
            p = self.params[c.param]
            base = self.make_input(rng, [c])
            for delta in (-1, 1):
                values = list(base)
                values[c.param] = max(p.low, min(p.high, values[c.param] + delta))
                inputs.append(tuple(values))
        return inputs

    def random_combination(self, rng: random.Random) -> tuple:
        """Stratified sampling: a random class for every parameter (and sometimes a relation)."""
        chosen = [rng.choice(cs) for cs in self.by_param.values()]
        if self.relations and rng.random() < 0.5:
            # combine relations of several parameter pairs (a == b and b == c gives a == b == c)
            pairs: dict[str, list[EquivalenceClass]] = {}
            for c in self.relations:
                pairs.setdefault(c.id.split(" ", 1)[0] + c.id.rsplit(" ", 1)[-1], []).append(c)
            for group in pairs.values():
                if rng.random() < 0.6:
                    chosen.append(rng.choice(group))
        return self.make_input(rng, chosen)

    def describe(self) -> list[str]:
        return [c.description for c in self.classes]
