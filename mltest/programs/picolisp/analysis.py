"""Static analysis of PicoLisp functions: code forms, decisions, comparisons, parameter facts, mutants.

``walk_code`` mirrors how the interpreter evaluates each special form, so it
visits exactly the positions that are evaluated as code (a ``let`` binding list
or a ``cond`` clause is not a function call, but the expressions inside are).
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any, Iterator

from mltest.programs.inference import CodeFacts, ParamFacts
from mltest.programs.picolisp.interpreter import COMPARE_OPS, ZERO_TESTS
from mltest.programs.picolisp.reader import Form, Quote, Symbol, to_text

DECISION_HEADS = {"if", "ifn", "when", "unless", "while", "until", "for", "do"}
_ARITH = {"+", "-", "*", "/", "%", "*/", "inc", "dec", "abs", "sqrt", "**", ">>", "&", "|", "x|", "=0", "gt0",
          "ge0", "lt0", "le0", "n0", "=1", "bit?", "max", "min", "range", "need", "char"}
# function -> positions (1-based) of list arguments
_LIST_ARGS = {
    "car": (1,), "cdr": (1,), "cadr": (1,), "cddr": (1,), "caar": (1,), "cdar": (1,), "caddr": (1,),
    "cdddr": (1,), "reverse": (1,), "flip": (1,), "sort": (1,), "uniq": (1,), "last": (1,), "nth": (1,),
    "member": (2,), "memq": (2,), "index": (2,), "assoc": (2,), "delete": (2,), "head": (2,), "tail": (2,),
    "mapcar": (2, 3), "mapc": (2, 3), "filter": (2,), "extract": (2,), "find": (2,), "pick": (2,), "cnt": (2,),
    "sum": (2,), "maxi": (2,), "mini": (2,), "fully": (2,), "apply": (2,), "append": (1, 2), "glue": (2,),
    "diff": (1, 2), "sect": (1, 2), "maplist": (2,), "split": (1,),
}
_STR_ARGS = {"chop": (1,), "uppc": (1,), "lowc": (1,), "upp?": (1,), "low?": (1,), "format": (1,)}
_SEQ_ARGS = {"length": (1,), "size": (1,)}
_NUMERIC_NAMES = {"n", "num", "number", "cnt", "count", "k", "max", "limit", "times", "i", "x", "y", "a", "b", "c",
                  "m", "year", "month", "day", "base", "exp", "deg", "lo", "hi", "low", "high"}

# Mutation operators: head-symbol swaps (relational, arithmetic, logical, conditional).
HEAD_SWAPS = {
    "<": ("<=", ">"), "<=": ("<", ">="), ">": (">=", "<"), ">=": (">", "<="),
    "=": ("<>",), "<>": ("=",), "+": ("-",), "-": ("+",), "*": ("+",), "/": ("*",), "%": ("/",),
    "and": ("or",), "or": ("and",), "if": ("ifn",), "ifn": ("if",), "when": ("unless",), "unless": ("when",),
    "=0": ("n0",), "n0": ("=0",), "gt0": ("ge0",), "ge0": ("gt0",), "lt0": ("le0",), "le0": ("lt0",),
    "inc": ("dec",), "dec": ("inc",), "max": ("min",), "min": ("max",), "while": ("until",), "until": ("while",),
}


def _is_lambda(x: Any) -> bool:
    """``((X Y) body ...)`` - an anonymous function."""
    return isinstance(x, list) and len(x) >= 2 and (x[0] is None or isinstance(x[0], Symbol) or (
        isinstance(x[0], list) and all(isinstance(p, Symbol) for p in x[0])))


@dataclass
class CodeMap:
    """Everything the coverage tracer and mutator need to know about one function."""

    forms: list[Form] = field(default_factory=list)               # evaluated function-call forms
    decisions: list[Any] = field(default_factory=list)            # forms/clauses with two outcomes
    comparisons: list[Form] = field(default_factory=list)
    int_slots: list[tuple[Any, int]] = field(default_factory=list)  # (container, index) holding an int literal

    @property
    def executable_lines(self) -> frozenset[int]:
        return frozenset(f.line for f in self.forms)


def walk_code(container: list, start: int, code: CodeMap) -> None:
    """Visit every evaluated position of ``container[start:]``."""
    def literal_slots(container: Any) -> None:
        """Integers inside quoted data such as '(4 6 9 11)."""
        if isinstance(container, list):
            for i, item in enumerate(container):
                if isinstance(item, int) and not isinstance(item, bool):
                    code.int_slots.append((container, i))
                elif isinstance(item, list):
                    literal_slots(item)

    def value(container: Any, index: int) -> None:
        x = container[index]
        if isinstance(x, bool) or x is None:
            return
        if isinstance(x, int):
            code.int_slots.append((container, index))
        elif isinstance(x, Quote):
            quoted = x.value
            if isinstance(quoted, list) and len(quoted) >= 2 and (quoted[0] is None or (
                    isinstance(quoted[0], list) and all(isinstance(p, Symbol) for p in quoted[0]))):
                values(quoted, 1)  # '((X) body ...) is an anonymous function
            else:
                literal_slots(quoted)
        elif isinstance(x, list):
            form(x)

    def values(container: list, start: int = 0, step: int = 1) -> None:
        for i in range(start, len(container), step):
            value(container, i)

    def loop_body(container: list, start: int) -> None:
        for i in range(start, len(container)):
            x = container[i]
            if isinstance(x, list) and len(x) >= 2 and (x[0] is None or x[0] is True):
                code.decisions.append(x)
                values(x, 1)
            else:
                value(container, i)

    def form(f: list) -> None:
        if not isinstance(f, Form):
            return
        head = f[0]
        if isinstance(head, (int, float)) and not isinstance(head, bool):
            literal_slots(f)  # (4 6 9 11) evaluates to itself
            return
        if not isinstance(head, Symbol):
            if isinstance(head, list) and _is_lambda(head):  # ('((X) ...) 3)
                values(head, 1)
            values(f, 1)
            return
        name = head.name
        code.forms.append(f)
        if name in COMPARE_OPS or name in ZERO_TESTS:
            code.comparisons.append(f)
        if name in DECISION_HEADS:
            code.decisions.append(f)
        if name == "quote":
            if len(f) > 2 and isinstance(f[1], list):
                values(f, 2)
            else:
                literal_slots(f)
            return
        if name == "de":
            values(f, 3)
        elif name in ("let", "let*"):
            if isinstance(f[1], Symbol):
                value(f, 2)
                values(f, 3)
            elif isinstance(f[1], list):
                values(f[1], 1, 2)
                values(f, 2)
        elif name == "use":
            values(f, 2)
        elif name in ("setq", "default"):
            values(f, 2, 2)
        elif name in ("cond", "nond"):
            for clause in f[1:]:
                if isinstance(clause, list):
                    if clause[0] is not True:
                        code.decisions.append(clause)
                    values(clause, 0)
        elif name in ("case", "casq"):
            value(f, 1)
            for clause in f[2:]:
                if isinstance(clause, list):
                    if clause[0] is not True:
                        code.decisions.append(clause)
                    values(clause, 1)
        elif name == "for":
            spec = f[1]
            if isinstance(spec, Symbol) or (isinstance(spec, list) and getattr(spec, "tail", None) is not None):
                value(f, 2)
                loop_body(f, 3)
            elif isinstance(spec, list):
                values(spec, 1)
                loop_body(f, 2)
        elif name in ("loop",):
            loop_body(f, 1)
        elif name == "do":
            value(f, 1)
            loop_body(f, 2)
        elif name == "recur":
            values(f, 2)
        elif name == "lambda":
            values(f, 2)
        elif name in ("load", "symbols", "local", "scl", "off", "on", "zero", "one"):
            return
        else:
            values(f, 1)

    for i in range(start, len(container)):
        value(container, i)


def code_map(definition: Form) -> CodeMap:
    """Code map of ``(de name params . body)``."""
    code = CodeMap()
    walk_code(definition, 3, code)
    return code


# --------------------------------------------------------------------------- parameter facts

def analyse_definition(definition: Form) -> CodeFacts:
    params = definition[2]
    names = [p.name for p in (params if isinstance(params, list) else []) if isinstance(p, Symbol) and p.name != "@"]
    facts = {n: ParamFacts(n) for n in names}
    index = {n: i for i, n in enumerate(names)}
    elements: dict[str, str] = {}
    pairs: set[tuple[int, int]] = set()
    constants: set[Any] = set()
    code = code_map(definition)

    def param(x: Any) -> str | None:
        return x.name if isinstance(x, Symbol) and x.name in facts else None

    def vote(name: str | None, kind: str, weight: int = 1) -> None:
        if name in facts:
            facts[name].evidence[kind] += weight
        elif name in elements:
            facts[elements[name]].element_evidence[kind] += weight

    def symbols_in(x: Any) -> set[str]:
        if isinstance(x, Symbol):
            return {x.name} & facts.keys()
        if isinstance(x, list):
            return set().union(*(symbols_in(e) for e in x)) if x else set()
        return set()

    def number(x: Any) -> Any:
        if isinstance(x, Quote):
            x = x.value
        if isinstance(x, (int, float)) and not isinstance(x, bool):
            return x
        if isinstance(x, str):
            return x
        if isinstance(x, list) and x and all(isinstance(e, (int, float, str)) and not isinstance(e, bool) for e in x):
            return tuple(x)
        return None

    for container, i in code.int_slots:
        constants.add(container[i])
    for f in code.forms:
        name = f[0].name
        args = list(f[1:])
        if name == "for" and isinstance(f[1], Symbol) and len(f) > 2 and param(f[2]):
            vote(f[2].name, "for")
            elements[f[1].name] = f[2].name
        elif name == "for" and isinstance(f[1], list) and getattr(f[1], "tail", None) is not None and param(f[2]):
            vote(f[2].name, "list")
            elements[f[1].tail.name] = f[2].name
        if name in COMPARE_OPS or name in ZERO_TESTS:
            operands = args if name in COMPARE_OPS else args + [0]
            involved = sorted(index[p] for p in symbols_in(operands))
            if len(involved) > 1:
                pairs.update((a, b) for a in involved for b in involved if a < b)
            for a, b in ((operands[0], operands[1:]), *((o, operands[:1]) for o in operands[1:])):
                literal = [number(o) for o in b if number(o) is not None]
                target = param(a)
                flat = [v for lit in literal for v in (lit if isinstance(lit, tuple) else (lit,))]
                nums = [v for v in flat if isinstance(v, (int, float))]
                strs = [v for v in flat if isinstance(v, str)]
                if target:
                    facts[target].boundaries.update(nums)
                    facts[target].literals.update(strs)
                    if nums:
                        vote(target, "float" if any(isinstance(v, float) for v in nums) else "num")
                    if strs:
                        vote(target, "str", 2)
                elif isinstance(a, Symbol) and a.name in elements:
                    facts[elements[a.name]].element_boundaries.update(nums)
                    vote(a.name, "str" if strs else "num")
                elif isinstance(a, list) and a and isinstance(a[0], Symbol) and a[0].name in ("length", "size") \
                        and len(a) > 1 and param(a[1]):
                    facts[a[1].name].length_bounds.update(int(v) for v in nums)
                    vote(a[1].name, "seq")
                elif isinstance(a, list) and nums:
                    inner = symbols_in(a)
                    if len(inner) == 1:
                        (only,) = inner
                        if not facts[only].evidence["list"]:
                            facts[only].boundaries.update(nums)
        if name in ("member", "memq") and len(args) == 2 and param(args[0]):
            literal = number(args[1])
            if isinstance(literal, tuple):  # (member Month (4 6 9 11)) is like: month in (4, 6, 9, 11)
                facts[args[0].name].boundaries.update(v for v in literal if isinstance(v, (int, float)))
                facts[args[0].name].literals.update(v for v in literal if isinstance(v, str))
                vote(args[0].name, "str" if any(isinstance(v, str) for v in literal) else "num")
        if name in _ARITH:
            for position, a in enumerate(args, 1):
                target = param(a) or (a.name if isinstance(a, Symbol) and a.name in elements else None)
                if target:
                    vote(target, "num")
            if name == "%" and len(args) == 2 and param(args[0]) and isinstance(args[1], int) and args[1]:
                facts[args[0].name].moduli.add(abs(args[1]))
            if any(isinstance(a, float) for a in args):
                for a in args:
                    vote(param(a), "float")
        for table, kind in ((_LIST_ARGS, "list"), (_STR_ARGS, "str"), (_SEQ_ARGS, "seq")):
            for position in table.get(name, ()):
                if position <= len(args):
                    target = args[position - 1]
                    if param(target):
                        vote(target.name, kind, 2 if kind == "str" else 1)
                    elif isinstance(target, Symbol) and target.name in elements:
                        vote(target.name, kind)
        if name in ("if", "ifn", "when", "unless", "while", "until", "not") and args and param(args[0]):
            vote(args[0].name, "bool")
        if name in ("pack", "glue") and args:
            for a in args:
                if param(a):
                    vote(a.name, "list")
                    facts[a.name].element_evidence["str"] += 1
    for clause in code.decisions:
        if isinstance(clause, list) and clause and param(clause[0]):
            vote(clause[0].name, "bool")

    # (for X N ...) iterates 1..N when N is a number, the elements when it is a list
    for name, pf in facts.items():
        if pf.evidence.pop("for", 0):
            numeric = pf.evidence["num"] or pf.boundaries or name.lower() in _NUMERIC_NAMES
            if numeric and not pf.evidence["list"]:
                pf.evidence["num"] += 1
            else:
                pf.evidence["list"] += 1
        if not pf.evidence and name.lower() in ("lst", "l", "list", "xs", "items"):
            pf.evidence["list"] += 1
    return CodeFacts(list(facts.values()), pairs, tuple(sorted(constants, key=float)), language="picolisp")


def lisp_calls(definition: Form, functions: set[str]) -> list[tuple[str, int, str]]:
    """(callee, argument position, parameter) for calls that pass a parameter straight to another function."""
    params = definition[2] if isinstance(definition[2], list) else []
    names = {p.name for p in params if isinstance(p, Symbol)}
    sites = []
    for f in code_map(definition).forms:
        if f[0].name in functions:
            for position, arg in enumerate(f[1:]):
                if isinstance(arg, Symbol) and arg.name in names:
                    sites.append((f[0].name, position, arg.name))
    return sites


# --------------------------------------------------------------------------- mutation

@dataclass(frozen=True)
class LispMutation:
    container_fid: int
    index: int
    new_value: Any
    description: str


def _index_forms(x: Any, table: dict[int, list]) -> None:
    if isinstance(x, Quote):
        _index_forms(x.value, table)
    elif isinstance(x, list):
        fid = getattr(x, "fid", None)
        if fid is not None:
            table[fid] = x
        for item in x:
            _index_forms(item, table)


def _describe(container: Any, index: int, new_value: Any, fallback_line: int) -> str:
    before = to_text(container)
    mutated = list(container)
    mutated[index] = new_value
    line = getattr(container, "line", fallback_line)
    after = to_text(Form(mutated, line, tail=getattr(container, "tail", None)))
    return f"line {line}: {before}  ->  {after}"


def find_mutations(definition: Form) -> list[LispMutation]:
    code = code_map(definition)
    mutations: list[LispMutation] = []
    seen: set[tuple[int, int, str]] = set()

    def add(container: Any, index: int, new_value: Any) -> None:
        fid = getattr(container, "fid", None)
        if fid is None:
            return
        key = (fid, index, repr(new_value))
        if key in seen:
            return
        seen.add(key)
        mutations.append(LispMutation(fid, index, new_value,
                                      _describe(container, index, new_value, definition.line)))

    for f in code.forms:
        for replacement in HEAD_SWAPS.get(f[0].name, ()):
            add(f, 0, Symbol(replacement))
    for container, index in code.int_slots:
        add(container, index, container[index] + 1)
    return mutations


def apply_mutation(definition: Form, mutation: LispMutation) -> Form:
    mutant = copy.deepcopy(definition)
    table: dict[int, list] = {}
    _index_forms(mutant, table)
    container = table.get(mutation.container_fid)
    if container is None:
        raise KeyError(f"form {mutation.container_fid} not found")
    container[mutation.index] = mutation.new_value
    return mutant


# --------------------------------------------------------------------------- code metrics helpers

def iter_atoms(x: Any) -> Iterator[Any]:
    if isinstance(x, Quote):
        yield from iter_atoms(x.value)
    elif isinstance(x, list):
        for item in x:
            yield from iter_atoms(item)
        tail = getattr(x, "tail", None)
        if tail is not None:
            yield tail
    else:
        yield x

