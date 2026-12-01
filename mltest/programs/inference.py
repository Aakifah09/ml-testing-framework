"""Automatic specification inference for programs nobody wrote a ProgramSpec for.

Static analysis of the source code collects, for every parameter:

* **type evidence**: annotations, default values, and how the parameter is used
  (``len(p)`` / ``p[i]`` / ``for x in p`` mean a sequence, ``p.lower()`` a string,
  ``p % 4`` a number, ``if p:`` a flag ...)
* **boundaries**: the constants it is compared against (``month > 12`` gives 12)
* **moduli**: divisors it is tested against (``year % 400`` gives 400)
* **length boundaries** and **string literals** for sequences and strings
* **related pairs**: parameters compared with each other (``a == b``)

These facts give the input domain (``build_params``) and the equivalence classes
(``mltest.programs.partition``). The same facts come from the PicoLisp analyser
(``mltest.programs.picolisp.analysis``), so everything downstream does not depend on the language.
"""
from __future__ import annotations

import ast
import inspect
import textwrap
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable

from mltest.programs.catalog import (BoolParam, FloatParam, IntParam, ListParam, Param, StrParam)

_STR_METHODS = {
    "lower", "upper", "strip", "lstrip", "rstrip", "split", "startswith", "endswith", "isdigit", "isalpha",
    "isalnum", "isupper", "islower", "isspace", "replace", "find", "rfind", "title", "capitalize", "casefold",
    "zfill", "center", "ljust", "rjust", "encode", "format", "partition", "splitlines", "isnumeric", "isdecimal",
    "swapcase",
}
_LIST_METHODS = {"append", "extend", "insert", "pop", "sort", "remove", "clear", "copy", "reverse"}
_SEQ_FUNCS = {"len", "sorted", "reversed", "enumerate", "list", "set", "tuple", "sum", "zip", "any", "all", "iter"}
_NUM_FUNCS = {"abs", "round", "sqrt", "floor", "ceil", "log", "exp", "pow", "isqrt", "factorial", "bin", "hex",
              "oct", "chr", "range", "divmod"}
_ARITH = (ast.Add, ast.Sub, ast.Mult, ast.FloorDiv, ast.Mod, ast.Pow, ast.Div)

# Weak hints from parameter names, used only when the code itself gives no evidence.
_NAME_HINTS = {
    "str": ("s", "str", "string", "text", "word", "name", "password", "email", "sentence", "ch", "char", "msg",
            "message", "line", "phrase", "code", "key", "pattern", "sub", "prefix", "suffix", "w"),
    "list": ("xs", "ys", "lst", "list", "arr", "array", "nums", "numbers", "items", "values", "seq", "data",
             "elements", "scores", "marks", "l", "a_list", "vec", "v"),
    "bool": ("flag", "enabled", "verbose", "strict", "reverse", "ascending"),
    "float": ("price", "rate", "weight", "height", "temperature", "temp", "amount", "salary", "bmi", "ratio",
              "percent", "percentage", "cost", "balance", "x_float"),
}


@dataclass
class ParamFacts:
    name: str
    declared: str | None = None            # from annotation/default/override: int, float, bool, str, list[int] ...
    evidence: Counter = field(default_factory=Counter)
    element_evidence: Counter = field(default_factory=Counter)
    boundaries: set = field(default_factory=set)
    moduli: set = field(default_factory=set)
    length_bounds: set = field(default_factory=set)
    literals: set = field(default_factory=set)
    element_boundaries: set = field(default_factory=set)

    @property
    def kind(self) -> str:
        if self.declared:
            return self.declared
        e = self.evidence
        if e["str"] and e["str"] >= e["list"]:
            return "str"
        if e["list"] or e["seq"]:
            el = self.element_evidence
            if el["str"] > el["num"]:
                # iterating characters (for c in s: c.isdigit()) means a string, unless list-only operations appear
                return "list[str]" if e["list"] else "str"
            return "list[float]" if el["float"] else "list[int]"
        if e["float"]:
            return "float"
        if e["bool"] and not e["num"]:
            return "bool"
        if not e:
            for kind, names in _NAME_HINTS.items():
                if self.name.lower() in names or self.name.lower().rstrip("0123456789") in names:
                    return {"list": "list[int]"}.get(kind, kind)
                if kind == "bool" and self.name.lower().startswith(("is_", "has_", "use_", "allow")):
                    return "bool"
        return "int"


@dataclass
class CodeFacts:
    params: list[ParamFacts]
    related_pairs: set[tuple[int, int]] = field(default_factory=set)
    constants: tuple[Any, ...] = ()
    language: str = "python"

    def param(self, name: str) -> ParamFacts | None:
        return next((p for p in self.params if p.name == name), None)


# --------------------------------------------------------------------------- Python analysis

def _annotation_kind(node: ast.AST | None) -> str | None:
    if node is None:
        return None
    if isinstance(node, ast.Constant) and isinstance(node.value, str):  # "from __future__ import annotations"
        try:
            node = ast.parse(node.value, mode="eval").body
        except SyntaxError:
            return None
    if isinstance(node, ast.Name):
        return {"int": "int", "float": "float", "bool": "bool", "str": "str", "list": "list[int]",
                "List": "list[int]", "tuple": "list[int]", "Sequence": "list[int]"}.get(node.id)
    if isinstance(node, ast.Subscript):
        outer = node.value.id if isinstance(node.value, ast.Name) else getattr(node.value, "attr", "")
        if outer in ("list", "List", "Sequence", "tuple", "Tuple", "Iterable"):
            inner = node.slice.elts[0] if isinstance(node.slice, ast.Tuple) else node.slice
            element = _annotation_kind(inner)
            return f"list[{element}]" if element in ("int", "float", "str", "bool") else "list[int]"
        if outer == "Optional":
            return _annotation_kind(node.slice)
    return None


def _constant(node: ast.AST) -> Any:
    """Literal value of ``node`` (numbers, strings, negative numbers, tuples/lists/sets of those), else None."""
    if isinstance(node, ast.Constant) and not isinstance(node.value, bool) and node.value is not None:
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        inner = _constant(node.operand)
        return -inner if isinstance(inner, (int, float)) else None
    if isinstance(node, (ast.Tuple, ast.List, ast.Set)):
        values = [_constant(e) for e in node.elts]
        return tuple(values) if values and all(v is not None for v in values) else None
    return None


class _PythonAnalyser(ast.NodeVisitor):
    def __init__(self, names: list[str]) -> None:
        self.facts = {n: ParamFacts(n) for n in names}
        self.index = {n: i for i, n in enumerate(names)}
        self.elements: dict[str, str] = {}   # loop variable -> list parameter it iterates
        self.pairs: set[tuple[int, int]] = set()
        self.constants: set[Any] = set()

    # -- helpers ---------------------------------------------------------------
    def _params_in(self, node: ast.AST) -> set[str]:
        return {n.id for n in ast.walk(node) if isinstance(n, ast.Name) and n.id in self.facts}

    def _direct(self, node: ast.AST) -> str | None:
        return node.id if isinstance(node, ast.Name) and node.id in self.facts else None

    def _vote(self, name: str | None, kind: str, weight: int = 1) -> None:
        if name in self.facts:
            self.facts[name].evidence[kind] += weight
        elif name in self.elements:
            self.facts[self.elements[name]].element_evidence[kind] += weight

    # -- visitors ----------------------------------------------------------------
    def visit_Constant(self, node: ast.Constant) -> None:
        if isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            self.constants.add(node.value)

    def visit_Compare(self, node: ast.Compare) -> None:
        self.generic_visit(node)
        operands = [node.left, *node.comparators]
        for op, left, right in zip(node.ops, operands, operands[1:]):
            for a, b in ((left, right), (right, left)):
                self._compare_side(a, b, op)
            involved = sorted(self.index[p] for p in self._params_in(left) | self._params_in(right))
            if len(involved) > 1 and not isinstance(op, (ast.In, ast.NotIn)):
                self.pairs.update((i, j) for i in involved for j in involved if i < j)

    def _compare_side(self, side: ast.AST, other: ast.AST, op: ast.cmpop) -> None:
        value = _constant(other)
        if isinstance(op, (ast.In, ast.NotIn)) and side is other:
            return
        # x in p  -> p is a sequence
        if isinstance(op, (ast.In, ast.NotIn)) and self._direct(other):
            self._vote(self._direct(other), "seq")
            if isinstance(_constant(side), str):
                self.facts[other.id].literals.add(_constant(side))
            return
        name = self._direct(side)
        if value is None:
            return
        values = value if isinstance(value, tuple) else (value,)
        numbers = [v for v in values if isinstance(v, (int, float))]
        strings = [v for v in values if isinstance(v, str)]
        if name:
            facts = self.facts[name]
            facts.boundaries.update(numbers)
            facts.literals.update(strings)
            if numbers:
                self._vote(name, "float" if any(isinstance(v, float) for v in numbers) else "num")
            if strings:
                self._vote(name, "str", 2)
            return
        if name is None and isinstance(side, ast.Name) and side.id in self.elements:
            facts = self.facts[self.elements[side.id]]
            facts.element_boundaries.update(numbers)
            self._vote(side.id, "str" if strings else ("float" if any(isinstance(v, float) for v in numbers)
                                                       else "num"))
            return
        # len(p) < 8
        if isinstance(side, ast.Call) and isinstance(side.func, ast.Name) and side.func.id == "len" and side.args:
            target = self._direct(side.args[0])
            if target:
                self.facts[target].length_bounds.update(int(v) for v in numbers)
                self._vote(target, "seq")
            return
        # p[0] == "a"
        if isinstance(side, ast.Subscript) and self._direct(side.value):
            target = side.value.id
            if strings:
                self._vote(target, "str", 2)
            elif numbers:
                self.facts[target].element_boundaries.update(numbers)
                self.facts[target].element_evidence["num"] += 1
            return
        # expressions over one parameter (``a + 1 > 10``, ``x * x <= 100``): boundary applies approximately
        involved = self._params_in(side)
        if len(involved) == 1 and numbers:
            (target,) = involved
            if self.facts[target].kind in ("int", "float"):
                self.facts[target].boundaries.update(numbers)

    def visit_BinOp(self, node: ast.BinOp) -> None:
        self.generic_visit(node)
        for side, other in ((node.left, node.right), (node.right, node.left)):
            name = self._direct(side)
            value = _constant(other)
            if name is None and not (isinstance(side, ast.Name) and side.id in self.elements):
                continue
            target = name or side.id
            if isinstance(node.op, ast.Mod) and side is node.left and isinstance(value, int) and value != 0:
                if name:
                    self.facts[name].moduli.add(abs(value))
                self._vote(target, "num")
            elif isinstance(value, str) or isinstance(other, ast.JoinedStr):
                self._vote(target, "str", 2)
            elif isinstance(value, float):
                self._vote(target, "float")
            elif isinstance(node.op, _ARITH) and not (isinstance(node.op, (ast.Add, ast.Mult)) and
                                                      isinstance(other, (ast.List, ast.ListComp))):
                if isinstance(node.op, ast.Mult) and isinstance(value, int):
                    continue  # s * 3 is fine for strings and lists too
                if isinstance(node.op, ast.Add) and not isinstance(value, (int, float)):
                    continue  # a + b could be concatenation
                self._vote(target, "num")

    def visit_AugAssign(self, node: ast.AugAssign) -> None:
        self.generic_visit(node)
        value = _constant(node.value)
        if isinstance(node.target, ast.Name):
            if isinstance(value, str):
                self._vote(node.target.id, "str")

    def visit_Call(self, node: ast.Call) -> None:
        self.generic_visit(node)
        func = node.func
        if isinstance(func, ast.Name):
            for arg in node.args[:1]:
                name = self._direct(arg)
                if func.id in _SEQ_FUNCS and name:
                    self._vote(name, "list" if func.id in ("sum", "sorted") else "seq")
                elif func.id in ("min", "max") and len(node.args) == 1 and name:
                    self._vote(name, "list")
                elif func.id in _NUM_FUNCS and name:
                    self._vote(name, "float" if func.id in ("sqrt", "log", "exp", "floor", "ceil") else "num")
                elif func.id == "float" and name:
                    self._vote(name, "float")
                elif func.id == "ord" and name:
                    self._vote(name, "str")
        elif isinstance(func, ast.Attribute):
            owner = func.value
            name = self._direct(owner) or (owner.id if isinstance(owner, ast.Name) and owner.id in self.elements
                                           else None)
            if func.attr in _STR_METHODS:
                self._vote(name, "str", 2)
                for arg in node.args:
                    if isinstance(_constant(arg), str) and self._direct(owner):
                        self.facts[owner.id].literals.add(_constant(arg))
            elif func.attr in _LIST_METHODS:
                self._vote(name, "list", 2)
            elif func.attr == "join":  # sep.join(p): p is a list of strings
                for arg in node.args[:1]:
                    if self._direct(arg):
                        self._vote(arg.id, "list")
                        self.facts[arg.id].element_evidence["str"] += 2
            elif isinstance(owner, ast.Name) and owner.id == "math" and node.args:
                self._vote(self._direct(node.args[0]), "float" if func.attr not in ("gcd", "isqrt", "factorial",
                                                                                     "comb", "perm") else "num")

    def visit_Subscript(self, node: ast.Subscript) -> None:
        self.generic_visit(node)
        name = self._direct(node.value)
        if name:
            self._vote(name, "seq")

    def _loop_over(self, target: ast.AST, iterable: ast.AST) -> None:
        name = self._direct(iterable)
        if name is None and isinstance(iterable, ast.Call) and isinstance(iterable.func, ast.Name):
            if iterable.func.id in ("enumerate", "reversed", "sorted") and iterable.args:
                name = self._direct(iterable.args[0])
                if iterable.func.id == "enumerate" and isinstance(target, ast.Tuple) and len(target.elts) == 2:
                    target = target.elts[1]
            elif iterable.func.id == "range" and iterable.args:
                for arg in iterable.args:
                    self._vote(self._direct(arg), "num")
        if name:
            self._vote(name, "seq")
            if isinstance(target, ast.Name):
                self.elements[target.id] = name

    def visit_For(self, node: ast.For) -> None:
        self._loop_over(node.target, node.iter)
        self.generic_visit(node)

    def visit_comprehension(self, node: ast.comprehension) -> None:
        self._loop_over(node.target, node.iter)
        self.generic_visit(node)

    def _flag_test(self, test: ast.AST) -> None:
        if self._direct(test):
            self._vote(test.id, "bool")
        elif isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not) and self._direct(test.operand):
            self._vote(test.operand.id, "bool")
        elif isinstance(test, ast.BoolOp):
            for value in test.values:
                self._flag_test(value)

    def visit_If(self, node: ast.If) -> None:
        self._flag_test(node.test)
        self.generic_visit(node)

    def visit_While(self, node: ast.While) -> None:
        self._flag_test(node.test)
        self.generic_visit(node)

    def visit_IfExp(self, node: ast.IfExp) -> None:
        self._flag_test(node.test)
        self.generic_visit(node)


def function_node(source: str, name: str | None = None) -> ast.FunctionDef:
    tree = ast.parse(textwrap.dedent(source))
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and (name is None or node.name == name):
            return node
    raise ValueError(f"no function {name or ''} in source")


def analyse_python(func: Callable[..., Any] | None = None, *, node: ast.FunctionDef | None = None) -> CodeFacts:
    """Collect parameter facts from a Python function (or its already-parsed ``FunctionDef``)."""
    if node is None:
        node = function_node(inspect.getsource(func), func.__name__)
    positional = [*node.args.posonlyargs, *node.args.args]
    names = [a.arg for a in positional if a.arg not in ("self", "cls")]
    analyser = _PythonAnalyser(names)
    defaults = dict(zip([a.arg for a in positional][::-1], node.args.defaults[::-1]))
    for arg in positional:
        if arg.arg not in analyser.facts:
            continue
        facts = analyser.facts[arg.arg]
        facts.declared = _annotation_kind(arg.annotation)
        default = _constant(defaults[arg.arg]) if arg.arg in defaults else None
        if facts.declared is None and default is not None:
            facts.declared = {bool: "bool", int: "int", float: "float", str: "str"}.get(type(default))
        if isinstance(defaults.get(arg.arg), ast.Constant) and isinstance(defaults[arg.arg].value, bool):
            facts.declared = facts.declared or "bool"
    for statement in node.body:
        analyser.visit(statement)
    return CodeFacts(list(analyser.facts.values()), analyser.pairs, tuple(sorted(analyser.constants, key=float)))


def merge_param_facts(target: ParamFacts, source: ParamFacts) -> None:
    """target is passed straight to a helper whose parameter is source: it shares the helper's facts."""
    if target.declared is None and source.declared is not None and not target.evidence:
        target.declared = source.declared
    target.evidence.update(source.evidence)
    target.element_evidence.update(source.element_evidence)
    target.boundaries |= source.boundaries
    target.moduli |= source.moduli
    target.length_bounds |= source.length_bounds
    target.literals |= source.literals
    target.element_boundaries |= source.element_boundaries


def propagate_call_facts(facts: dict[str, CodeFacts], calls: dict[str, list[tuple[str, int, str]]],
                         rounds: int = 2) -> None:
    """Inter-procedural step: calls[f] lists (callee, argument position, parameter of f passed there)."""
    for _ in range(rounds):
        for caller, sites in calls.items():
            for callee, position, name in sites:
                if callee == caller or callee not in facts or caller not in facts:
                    continue
                target = facts[caller].param(name)
                callee_params = facts[callee].params
                if target is not None and position < len(callee_params):
                    merge_param_facts(target, callee_params[position])


def python_calls(node: ast.FunctionDef, functions: Iterable[str]) -> list[tuple[str, int, str]]:
    names = {a.arg for a in [*node.args.posonlyargs, *node.args.args]}
    functions = set(functions)
    sites = []
    for call in ast.walk(node):
        if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id in functions:
            for position, arg in enumerate(call.args):
                if isinstance(arg, ast.Name) and arg.id in names:
                    sites.append((call.func.id, position, arg.id))
    return sites


# --------------------------------------------------------------------------- domains

def _numeric_range(points: Iterable[float], moduli: Iterable[int], is_float: bool = False) -> tuple[float, float]:
    points = sorted({float(p) for p in points} | {0.0})
    moduli = sorted(moduli)
    low, high = points[0], points[-1]
    margin = max(10.0, (high - low) / 2)
    low, high = low - margin, high + margin
    if moduli:
        high = max(high, 2 * moduli[-1] + 1)
    if is_float:
        return round(low, 2), round(high, 2)
    return int(low), int(high)


def _element_param(kind: str, facts: ParamFacts) -> Param:
    name = f"{facts.name}[i]"
    if kind == "str":
        return StrParam(name, 0, 5, tuple(sorted(facts.literals)))
    if kind == "bool":
        return BoolParam(name)
    points = facts.element_boundaries or {-20, 20}
    low, high = _numeric_range(points, (), kind == "float")
    if not facts.element_boundaries:
        low, high = (-20, 20) if kind != "float" else (-20.0, 20.0)
    return FloatParam(name, low, high) if kind == "float" else IntParam(name, low, high)


def param_from_facts(facts: ParamFacts) -> Param:
    kind = facts.kind
    max_len = max(8, *(b + 2 for b in facts.length_bounds)) if facts.length_bounds else 8
    max_len = min(max_len, 40)
    if kind == "int":
        low, high = _numeric_range(facts.boundaries, facts.moduli)
        return IntParam(facts.name, low, high)
    if kind == "float":
        low, high = _numeric_range(facts.boundaries, facts.moduli, is_float=True)
        return FloatParam(facts.name, low, high)
    if kind == "bool":
        return BoolParam(facts.name)
    if kind == "str":
        literal_len = max((len(s) for s in facts.literals), default=0)
        return StrParam(facts.name, 0, max(max_len, literal_len + 2), tuple(sorted(facts.literals)))
    element = kind[5:-1] if kind.startswith("list[") else "int"
    return ListParam(facts.name, _element_param(element, facts), 0, max_len)


def apply_override(param: Param, override: dict[str, Any]) -> Param:
    """Replace an inferred parameter by one described in a spec file, e.g. {"type": "int", "low": 1, "high": 9}."""
    kind = override.get("type", "")
    name = param.name
    if kind == "int":
        return IntParam(name, int(override.get("low", getattr(param, "low", -10))),
                        int(override.get("high", getattr(param, "high", 10))))
    if kind == "float":
        return FloatParam(name, float(override.get("low", -10.0)), float(override.get("high", 10.0)))
    if kind == "bool":
        return BoolParam(name)
    if kind == "str":
        return StrParam(name, int(override.get("min_len", 0)), int(override.get("max_len", 8)),
                        tuple(override.get("literals", ())), override.get("alphabet", StrParam.alphabet))
    if kind.startswith("list"):
        element_kind = kind[5:-1] if "[" in kind else "int"
        element = apply_override(IntParam(f"{name}[i]", -20, 20),
                                 {"type": element_kind, **override.get("element", {})})
        return ListParam(name, element, int(override.get("min_len", 0)), int(override.get("max_len", 8)))
    raise ValueError(f"unknown parameter type '{kind}' for {name} (use int, float, bool, str, list[int], ...)")


def build_params(facts: CodeFacts, overrides: dict[str, dict] | None = None) -> tuple[Param, ...]:
    overrides = overrides or {}
    params = []
    for p in facts.params:
        if p.name in overrides and "type" in overrides[p.name]:
            p.declared = overrides[p.name]["type"]
        param = param_from_facts(p)
        if p.name in overrides:
            param = apply_override(param, {"type": p.kind, **overrides[p.name]})
        params.append(param)
    return tuple(params)
