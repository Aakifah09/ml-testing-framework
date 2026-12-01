"""Specification mining for programs that come without rules or metamorphic relations.

**Rules (likely invariants, in the style of Daikon).** Candidate properties
are checked on the reference (original) program's executions. Only the ones that
held every time are kept:

* output type, a small set of possible outputs, non-negative, bounded by the inputs, divides the inputs
* for lists: same length as an input, sorted, a permutation or a subset of an input
* **equivalence-class rules**: "every input in class C produced output v", e.g.
  ``score < 0 -> 'invalid'`` or ``month = 4 -> 30``. The classes come from
  ``partition.py``, so these rules link the oracle to equivalence class partitioning.

**Metamorphic relations.** Candidate input transformations are derived from the
parameter types: swap or rotate same-typed parameters, negate or double numbers,
shift by a modulus found in the code, reverse, rotate or sort lists, reverse or
re-case strings. Each one is paired with an output relation (equal, negated,
doubled), and a pair is kept when it held on every sampled input of the original program.

Mined properties describe the version they were mined from, so they detect
*changes in behaviour* (regressions, injected faults). They cannot tell whether
that version was correct in the first place.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Any, Callable, Sequence

from mltest.programs.catalog import (LIST_PARAMS, NUMERIC_PARAMS, FloatParam, IntParam, MetamorphicRelation, Rule,
                                     StrParam)

MIN_SUPPORT = 4


@dataclass(frozen=True)
class ClassRule(Rule):
    """inputs in an equivalence class -> one fixed outcome."""

    contains: Callable[[tuple], bool] = lambda inputs: False
    expected: str = ""


class Raised:
    """Stands for "the program raised this exception type" in mined rules."""

    def __init__(self, error: str) -> None:
        self.kind = error.split(":", 1)[0]

    def __repr__(self) -> str:
        return f"raises {self.kind}"


def as_outcome(output: Any, error: str | None) -> Any:
    return Raised(error) if error is not None else output


def _num(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _holds(check: Callable[[tuple, Any], bool], samples: Sequence[tuple[tuple, Any]]) -> bool:
    try:
        return all(check(i, o) for i, o in samples)
    except Exception:
        return False


def _type_name(x: Any) -> str:
    return type(x).__name__


def mine_rules(program: Any, samples: Sequence[tuple[tuple, Any]], max_class_rules: int = 12) -> list[Rule]:
    """Rules that held on every (inputs, outcome) sample of the reference program.

    An outcome is the output, or ``Raised(...)`` when the program raised an exception:
    exceptions only take part in equivalence-class rules ("units < 0 -> raises ValueError").
    """
    everything = [(tuple(i), o) for i, o in samples]
    samples = [(i, o) for i, o in everything if not isinstance(o, Raised)]
    if len(everything) < MIN_SUPPORT:
        return []
    if len(samples) < MIN_SUPPORT:
        return _class_rules(program, everything, max_class_rules)
    params = program.params
    outputs = [o for _, o in samples]
    candidates: list[Rule] = []

    types = {_type_name(o) for o in outputs}
    if len(types) == 1:
        (t,) = types
        candidates.append(Rule(f"output_is_{t}", lambda i, o, t=t: _type_name(o) == t))
    elif types <= {"int", "float"}:
        candidates.append(Rule("output_is_number", lambda i, o: _num(o)))

    counts = Counter(repr(o) for o in outputs)
    distinct = set(counts)
    # only for output spaces that look closed: few values, every one of them seen repeatedly
    if len(distinct) <= 8 and len(samples) >= 3 * len(distinct) and min(counts.values()) >= 2:
        allowed = frozenset(distinct)
        candidates.append(Rule(f"output_in_{{{', '.join(sorted(distinct))[:60]}}}",
                               lambda i, o, a=allowed: repr(o) in a))

    if all(_num(o) for o in outputs):
        candidates.append(Rule("output_non_negative", lambda i, o: o >= 0))
        candidates.append(Rule("output_positive", lambda i, o: o > 0))
        numeric_inputs = [k for k, p in enumerate(params) if isinstance(p, NUMERIC_PARAMS)]
        if numeric_inputs:
            candidates.append(Rule("output_at_most_largest_input_magnitude",
                                   lambda i, o, ks=numeric_inputs: abs(o) <= max(abs(i[k]) for k in ks)))
            for k in numeric_inputs:
                name = params[k].name
                candidates.append(Rule(f"output_at_least_{name}", lambda i, o, k=k: o >= i[k]))
                candidates.append(Rule(f"output_at_most_{name}", lambda i, o, k=k: o <= i[k]))
                if isinstance(params[k], IntParam):
                    candidates.append(Rule(f"output_divides_{name}",
                                           lambda i, o, k=k: o == 0 or i[k] % o == 0))

    if all(isinstance(o, (list, tuple)) for o in outputs):
        candidates.append(Rule("output_sorted_ascending",
                               lambda i, o: all(a <= b for a, b in zip(o, o[1:]))))
        candidates.append(Rule("output_sorted_descending",
                               lambda i, o: all(a >= b for a, b in zip(o, o[1:]))))
        for k, p in enumerate(params):
            if isinstance(p, LIST_PARAMS) or isinstance(p, StrParam):
                name = p.name
                candidates.append(Rule(f"output_same_length_as_{name}", lambda i, o, k=k: len(o) == len(i[k])))
                candidates.append(Rule(f"output_not_longer_than_{name}", lambda i, o, k=k: len(o) <= len(i[k])))
                candidates.append(Rule(f"output_permutation_of_{name}",
                                       lambda i, o, k=k: Counter(map(repr, o)) == Counter(map(repr, i[k]))))
                candidates.append(Rule(f"output_elements_from_{name}",
                                       lambda i, o, k=k: set(map(repr, o)) <= set(map(repr, i[k]))))

    if all(isinstance(o, str) for o in outputs):
        for k, p in enumerate(params):
            if isinstance(p, StrParam):
                candidates.append(Rule(f"output_same_length_as_{p.name}", lambda i, o, k=k: len(o) == len(i[k])))

    rules = [r for r in candidates if _holds(r.check, samples)]
    # drop properties implied by a stricter one that also holds
    names = {r.name for r in rules}
    if "output_positive" in names:
        rules = [r for r in rules if r.name != "output_non_negative"]
    if any(n.startswith("output_permutation_of_") for n in names):
        rules = [r for r in rules if not r.name.startswith(("output_elements_from_", "output_not_longer_than_",
                                                             "output_same_length_as_"))]
    rules += _class_rules(program, everything, max_class_rules)
    return rules


def _class_rules(program: Any, samples: Sequence[tuple[tuple, Any]], limit: int) -> list[Rule]:
    """``inputs in class C -> output == v`` for classes whose outputs never varied (with enough support)."""
    if len({repr(o) for _, o in samples}) < 2:
        return []
    partition = program.partition
    by_class: dict[str, list[Any]] = defaultdict(list)
    members: dict[str, Any] = {}
    for c in partition.classes:
        members[c.id] = c
    for inputs, output in samples:
        for cid in partition.classify(inputs):
            by_class[cid].append(output)
    rules = []
    ranked = sorted(by_class.items(), key=lambda kv: -len(kv[1]))
    for cid, outs in ranked:
        if len(outs) < MIN_SUPPORT or len({repr(o) for o in outs}) != 1 or len(outs) == len(samples):
            continue
        expected = repr(outs[0])
        contains = members[cid].contains
        rules.append(ClassRule(f"[{cid}] -> {expected[:30]}",
                               lambda i, o, contains=contains, e=expected: not contains(tuple(i)) or repr(o) == e,
                               contains, expected))
        if len(rules) >= limit:
            break
    return rules


# --------------------------------------------------------------------------- metamorphic relations

def _same(o1: Any, o2: Any, _i: tuple) -> bool:
    return repr(o1) == repr(o2)


def _negated(o1: Any, o2: Any, _i: tuple) -> bool:
    return _num(o1) and _num(o2) and o2 == -o1


def _doubled(o1: Any, o2: Any, _i: tuple) -> bool:
    return _num(o1) and _num(o2) and o2 == 2 * o1


def _reversed_output(o1: Any, o2: Any, _i: tuple) -> bool:
    return isinstance(o1, (list, str)) and repr(o2) == repr(o1[::-1])


_OUTPUT_RELATIONS = {"same": _same, "negated": _negated, "doubled": _doubled, "reversed": _reversed_output}


def _candidate_transforms(program: Any) -> list[tuple[str, Callable[[tuple], tuple], Callable[[tuple], bool]]]:
    params = program.params
    always = lambda i: True  # noqa: E731
    transforms: list[tuple[str, Callable[[tuple], tuple], Callable[[tuple], bool]]] = []

    def replace(i: tuple, k: int, value: Any) -> tuple:
        values = list(i)
        values[k] = value
        return tuple(values)

    groups: dict[str, list[int]] = defaultdict(list)
    for k, p in enumerate(params):
        groups[type(p).__name__].append(k)
    for kind, ks in groups.items():
        for a in range(len(ks)):
            for b in range(a + 1, len(ks)):
                i, j = ks[a], ks[b]
                transforms.append((f"swap_{params[i].name}_{params[j].name}",
                                   lambda x, i=i, j=j: replace(replace(x, i, x[j]), j, x[i]), always))
        if len(ks) >= 3:
            transforms.append((f"rotate_{'_'.join(params[k].name for k in ks)}",
                               lambda x, ks=ks: _rotate(x, ks), always))

    numeric = [k for k, p in enumerate(params) if isinstance(p, NUMERIC_PARAMS)]
    for k in numeric:
        transforms.append((f"negate_{params[k].name}", lambda x, k=k: replace(x, k, -x[k]), always))
        facts = program.facts.param(params[k].name) if program.facts else None
        for m in sorted(facts.moduli if facts else ())[-3:]:
            transforms.append((f"shift_{params[k].name}_by_{m}", lambda x, k=k, m=m: replace(x, k, x[k] + m), always))
    if numeric:
        transforms.append(("double_all_numbers",
                           lambda x, ks=numeric: tuple(2 * v if n in ks else v for n, v in enumerate(x)), always))
        if len(numeric) > 1:
            transforms.append(("negate_all_numbers",
                               lambda x, ks=numeric: tuple(-v if n in ks else v for n, v in enumerate(x)), always))

    for k, p in enumerate(params):
        if isinstance(p, LIST_PARAMS):
            n = p.name
            transforms += [
                (f"reverse_{n}", lambda x, k=k: replace(x, k, list(x[k])[::-1]), always),
                (f"rotate_{n}", lambda x, k=k: replace(x, k, list(x[k])[1:] + list(x[k])[:1]), always),
                (f"sort_{n}", lambda x, k=k: replace(x, k, sorted(x[k])), always),
                (f"duplicate_{n}", lambda x, k=k: replace(x, k, list(x[k]) + list(x[k])), always),
            ]
            if isinstance(p.element, NUMERIC_PARAMS):
                transforms.append((f"negate_elements_of_{n}", lambda x, k=k: replace(x, k, [-v for v in x[k]]),
                                   always))
        elif isinstance(p, StrParam):
            n = p.name
            transforms += [
                (f"reverse_{n}", lambda x, k=k: replace(x, k, x[k][::-1]), always),
                (f"upper_case_{n}", lambda x, k=k: replace(x, k, x[k].upper()), always),
                (f"lower_case_{n}", lambda x, k=k: replace(x, k, x[k].lower()), always),
                (f"pad_{n}_with_spaces", lambda x, k=k: replace(x, k, f" {x[k]} "), always),
            ]
    return transforms


def _rotate(x: tuple, ks: list[int]) -> tuple:
    values = list(x)
    picked = [x[k] for k in ks]
    picked = picked[1:] + picked[:1]
    for k, v in zip(ks, picked):
        values[k] = v
    return tuple(values)


def infer_relations(program: Any, inputs: Sequence[tuple], max_relations: int = 8) -> list[MetamorphicRelation]:
    """Metamorphic relations that held for every sampled input of the reference program."""
    inputs = list({repr(tuple(i)): tuple(i) for i in inputs}.values())
    if len(inputs) < MIN_SUPPORT:
        return []
    source = {repr(i): program.run(i) for i in inputs}
    found: list[tuple[int, MetamorphicRelation]] = []
    for name, transform, applies in _candidate_transforms(program):
        pairs = []
        changed = 0
        for i in inputs:
            first = source[repr(i)]
            if not first.ok:
                continue
            try:
                follow_inputs = transform(i)
            except Exception:
                pairs = []
                break
            if not _in_domain(program.params, follow_inputs):
                continue
            changed += repr(follow_inputs) != repr(i)
            follow = program.run(follow_inputs)
            if not follow.ok:
                pairs = []
                break
            pairs.append((first.output, follow.output, i))
        if len(pairs) < MIN_SUPPORT or changed == 0:
            continue
        for label, relation in _OUTPUT_RELATIONS.items():
            if all(relation(o1, o2, i) for o1, o2, i in pairs):
                found.append((len(pairs), MetamorphicRelation(
                    f"{name} -> {label} output", transform, relation,
                    applies=lambda x, params=program.params, t=transform: _applies(params, t, x))))
                break
    found.sort(key=lambda pair: -pair[0])
    return [relation for _, relation in found[:max_relations]]


def _in_domain(params: Sequence[Any], inputs: tuple) -> bool:
    """Follow-up inputs must stay roughly inside the inferred domain (no 10x larger numbers)."""
    for p, value in zip(params, inputs):
        if isinstance(p, (IntParam, FloatParam)) and _num(value):
            span = max(abs(p.low), abs(p.high), 1)
            if abs(value) > 2 * span + 1:
                return False
    return True


def _applies(params: Sequence[Any], transform: Callable[[tuple], tuple], inputs: tuple) -> bool:
    try:
        return _in_domain(params, transform(tuple(inputs)))
    except Exception:
        return False
