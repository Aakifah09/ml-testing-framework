"""Testing engine for Java, C, C++ and Prolog functions: the same ideas as the main framework.

  equivalence classes   from parameter types and the constants the code compares against
  understanding         one input per class, run, described in plain words
  strategies            random, one test per class (+ boundaries), ML-guided active learning
  mutants               small operator / constant changes in the function body
  mutation score        share of mutants whose output differs on a strategy's tests
  oracles               rules and metamorphic relations mined from the original, judged on mutants
  defect risk           McCabe / Halstead metrics from tokens + the framework's ensemble model
"""
from __future__ import annotations

import math
import random
import re
from dataclasses import dataclass, field
from pathlib import Path

from mltest.programs.polyglot.languages import Func
from mltest.programs.polyglot.runner import Outcome, canon, run_all

SEED = 42


# ============================================================================ equivalence classes
@dataclass
class Cls:
    param: int
    description: str
    make: object                    # rng -> value


def _literals(func: Func, pname: str) -> list[int]:
    body = func.body
    found = set()
    for m in re.finditer(rf"\b{re.escape(pname)}\b\s*(?:[<>]=?|==|!=|=:=|=\\=|=<)\s*(-?\d+)", body):
        found.add(int(m.group(1)))
    for m in re.finditer(rf"(-?\d+)\s*(?:[<>]=?|==|!=|=<)\s*\b{re.escape(pname)}\b", body):
        found.add(int(m.group(1)))
    return sorted(v for v in found if abs(v) <= 10_000 and v not in (0,))


def recursive(func: Func) -> bool:
    body = func.body if func.language != "prolog" else func.text.split(":-", 1)[-1]
    return re.search(r"\b" + re.escape(func.name) + r"\s*\(", body) is not None


def domain(func: Func, p) -> tuple[int, int]:
    lits = _literals(func, p.name)
    lo, hi = (-3, 12) if recursive(func) else (-20, 20)   # recursion: keep inputs small
    if lits:
        lo, hi = min(lo, min(lits) - 10), max(hi, max(lits) + 10)
    return lo, hi


def classes(func: Func) -> list[Cls]:
    out = []
    hidden = set(func.size_params.values())
    for i, p in enumerate(func.params):
        if p.name in hidden:
            continue
        n = p.name
        if p.type == "int":
            lo, hi = domain(func, p)
            out += [Cls(i, f"{n} < 0", lambda r, lo=lo: r.randint(lo, -1)),
                    Cls(i, f"{n} = 0 (boundary)", lambda r: 0),
                    Cls(i, f"{n} > 0", lambda r, hi=hi: r.randint(1, hi))]
            for L in _literals(func, n):
                out += [Cls(i, f"{n} just below {L}", lambda r, L=L: L - 1),
                        Cls(i, f"{n} = {L} (boundary)", lambda r, L=L: L),
                        Cls(i, f"{n} just above {L}", lambda r, L=L: L + 1)]
        elif p.type == "float":
            out += [Cls(i, f"{n} < 0", lambda r: round(r.uniform(-20, -0.5), 2)),
                    Cls(i, f"{n} = 0 (boundary)", lambda r: 0.0),
                    Cls(i, f"{n} > 0", lambda r: round(r.uniform(0.5, 20), 2))]
        elif p.type == "bool":
            out += [Cls(i, f"{n} is true", lambda r: True), Cls(i, f"{n} is false", lambda r: False)]
        elif p.type == "char":
            out += [Cls(i, f"{n} is a lower-case letter", lambda r: r.choice("abcxyz")),
                    Cls(i, f"{n} is an upper-case letter", lambda r: r.choice("ABCXYZ")),
                    Cls(i, f"{n} is a digit", lambda r: r.choice("0479")),
                    Cls(i, f"{n} is a space or symbol", lambda r: r.choice(" #!"))]
        elif p.type == "str":
            out += [Cls(i, f"{n} is empty", lambda r: ""),
                    Cls(i, f"{n} has one character", lambda r: r.choice("aZ5")),
                    Cls(i, f"{n} has several characters", lambda r: _word(r, 3, 7)),
                    Cls(i, f"{n} contains a space", lambda r: _word(r, 2, 3) + " " + _word(r, 2, 3)),
                    Cls(i, f"{n} contains a digit", lambda r: _word(r, 2, 4) + str(r.randint(0, 9))),
                    Cls(i, f"{n} contains an upper-case letter", lambda r: _word(r, 2, 4).capitalize()),
                    Cls(i, f"{n} is a palindrome", lambda r: (lambda w: w + w[-2::-1])(_word(r, 2, 3)))]
        elif p.type in ("int[]", "float[]"):
            num = (lambda r: r.randint(-20, 20)) if p.type == "int[]" else (lambda r: round(r.uniform(-20, 20), 1))
            out += [Cls(i, f"{n} is empty", lambda r: []),
                    Cls(i, f"{n} has one element", lambda r, num=num: [num(r)]),
                    Cls(i, f"{n} has several elements", lambda r, num=num: [num(r) for _ in range(r.randint(2, 7))]),
                    Cls(i, f"{n} is sorted ascending", lambda r, num=num: sorted(num(r) for _ in range(r.randint(2, 6)))),
                    Cls(i, f"{n} is not sorted", lambda r, num=num: _unsorted(r, num)),
                    Cls(i, f"{n} contains a duplicate", lambda r, num=num: (lambda x: [x, x] + [num(r)])(num(r))),
                    Cls(i, f"{n} contains a negative number", lambda r, num=num: [num(r), -abs(num(r)) - 1]),
                    Cls(i, f"{n} has only non-negative numbers", lambda r, num=num: [abs(num(r)) for _ in range(r.randint(1, 6))])]
    return out


def _word(r, a, b):
    return "".join(r.choice("abcdefghijklmnopqrstuvwxyz") for _ in range(r.randint(a, b)))


def _unsorted(r, num):
    while True:
        v = [num(r) for _ in range(r.randint(3, 6))]
        if v != sorted(v):
            return v


def random_value(func: Func, p, r: random.Random):
    if p.type == "int":
        lo, hi = domain(func, p)
        return r.randint(lo, hi)
    if p.type == "float":
        return round(r.uniform(-20, 20), 2)
    if p.type == "bool":
        return r.random() < 0.5
    if p.type == "char":
        return r.choice("abcxyzABCXYZ0479 #")
    if p.type == "str":
        return "".join(r.choice("abcdefghij ABC0123") for _ in range(r.randint(0, 8)))
    if p.type == "int[]":
        return [r.randint(-20, 20) for _ in range(r.randint(0, 8))]
    if p.type == "float[]":
        return [round(r.uniform(-20, 20), 1) for _ in range(r.randint(0, 8))]
    return 0


def make_case(func: Func, r: random.Random, cls: Cls | None = None) -> tuple:
    values = []
    for i, p in enumerate(func.params):
        if cls is not None and cls.param == i:
            values.append(cls.make(r))
        else:
            values.append(random_value(func, p, r))
    return _fix_sizes(func, values)


def _fix_sizes(func: Func, values: list) -> tuple:
    names = [p.name for p in func.params]
    for arr, size in func.size_params.items():
        values[names.index(size)] = len(values[names.index(arr)])
    return tuple(values)


# ============================================================================ mutants
C_OPS = {"+": ["-"], "-": ["+"], "*": ["/", "+"], "/": ["*"], "%": ["/"], "<": ["<=", ">"], "<=": ["<", ">"],
         ">": [">=", "<"], ">=": [">", "<"], "==": ["!="], "!=": ["=="], "&&": ["||"], "||": ["&&"]}
PL_OPS = {"+": ["-"], "-": ["+"], "*": ["+"], "<": ["=<"], "=<": ["<"], ">": [">="], ">=": [">"],
          "=:=": ["=\\="], "=\\=": ["=:="], "//": ["/"], "/": ["*"], "mod": ["//"]}
C_TOKEN = re.compile(r"//[^\n]*|/\*.*?\*/|\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*'|"
                     r"\+\+|--|\+=|-=|\*=|/=|->|<<|>>|::|&&|\|\||<=|>=|==|!=|[-+*/%<>]|\b\d+\b|[A-Za-z_]\w*|.", re.S)
PL_TOKEN = re.compile(r"%[^\n]*|'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"|=:=|=\\=|=<|>=|//|:-|\bmod\b|[-+*/<>]|\b\d+\b|"
                      r"[A-Za-z_]\w*|.", re.S)


@dataclass
class Mutant:
    text: str
    line: int
    change: str


def mutants(func: Func, limit: int = 24) -> list[Mutant]:
    text = func.text
    start_line = func.line
    prolog = func.language == "prolog"
    ops, tok_re = (PL_OPS, PL_TOKEN) if prolog else (C_OPS, C_TOKEN)
    body_offset = 0 if prolog else func.body_start - func.start
    sites = []
    prev = ""
    for m in tok_re.finditer(text):
        t = m.group()
        if m.start() < body_offset or t.isspace():
            if not t.isspace():
                prev = t
            continue
        if t in ops and not (t in "+-" and prev in ("(", ",", "=", "return", "is", "[", "", "<", ">", "*", "/", "?", ":")):
            for alt in ops[t]:
                sites.append((m.start(), m.end(), t, alt))
        elif re.fullmatch(r"\d+", t) and not (prolog and prev in ("(", ",") and False):
            sites.append((m.start(), m.end(), t, str(int(t) + 1)))
            if t != "0":
                sites.append((m.start(), m.end(), t, str(int(t) - 1)))
        prev = t
    if len(sites) > limit:                       # spread the chosen sites over the whole body
        step = len(sites) / limit
        sites = [sites[int(k * step)] for k in range(limit)]
    out = []
    for s, e, old, new in sites:
        mutated = text[:s] + new + text[e:]
        line = start_line + text.count("\n", 0, s)
        out.append(Mutant(mutated, line, f"line {line}: {_line_at(text, s)}  ->  {_line_at(mutated, s)}"))
    return out


def _line_at(text: str, pos: int) -> str:
    a = text.rfind("\n", 0, pos) + 1
    b = text.find("\n", pos)
    return text[a:b if b >= 0 else len(text)].strip()


# ============================================================================ features for the ML strategy
def features(func: Func, case: tuple) -> list[float]:
    f = []
    for p, v in zip(func.params, case):
        if p.type in ("int", "float"):
            f += [float(v), float(v > 0) - float(v < 0), abs(float(v))]
        elif p.type in ("bool",):
            f.append(float(bool(v)))
        elif p.type == "char":
            f += [float(ord(v)), float(v.isalpha()), float(v.isdigit()), float(v.isupper())]
        elif p.type == "str":
            f += [len(v), float(" " in v), float(any(c.isdigit() for c in v)), float(any(c.isupper() for c in v)),
                  float(v == v[::-1])]
        else:
            f += [len(v), float(sum(v)) if v else 0.0, float(min(v)) if v else 0.0, float(max(v)) if v else 0.0,
                  float(v == sorted(v)), float(len(set(v)) < len(v)), float(sum(1 for x in v if x < 0))]
    return f


def behaviour(o: Outcome) -> str:
    if o.error:
        return "error:" + o.error
    v = o.value or ""
    try:
        x = float(v)
        return "num:" + ("neg" if x < 0 else "zero" if x == 0 else "pos") + (":big" if abs(x) > 100 else "")
    except ValueError:
        return "val:" + (v[:12] if len(v) < 14 else f"len{min(len(v) // 4, 5)}")


# ============================================================================ the whole analysis
@dataclass
class FunctionReport:
    func: Func
    rows: list = field(default_factory=list)            # understanding: (class, example, outcome text)
    kind: str = ""
    strategies: dict = field(default_factory=dict)      # name -> (tests, mutation score)
    crashes: list = field(default_factory=list)         # (input text, error, meaning, line text)
    survivors: list = field(default_factory=list)       # mutant change descriptions
    oracles: dict = field(default_factory=dict)         # name -> (tp, fp, fn, tn)
    metrics: dict = field(default_factory=dict)
    risk: float | None = None
    n_mutants: int = 0
    error: str | None = None
    cases: list = field(default_factory=list)


def _fmt_case(func: Func, case: tuple) -> str:
    hidden = set(func.size_params.values())
    shown = [canon(v) if not isinstance(v, str) or len(v) != 1 or func.params[i].type == "str"
             else canon(v) for i, v in enumerate(case) if func.params[i].name not in hidden]
    return ", ".join(shown)


MEANING = {"ZeroDivisionError": "it divides by zero", "ArithmeticException": "it divides by zero",
           "IndexError": "it reads past the end of an array or list",
           "ArrayIndexOutOfBoundsException": "it reads past the end of an array",
           "StringIndexOutOfBoundsException": "it reads past the end of a string",
           "NullPointerException": "it uses something that does not exist (null)",
           "MemoryError": "it reads or writes memory it should not (index out of range or bad pointer)",
           "StackOverflow": "it keeps calling itself and never stops",
           "StackOverflowError": "it keeps calling itself and never stops",
           "StepLimitExceeded": "it never stops (endless loop or recursion)",
           "InstantiationError": "a variable has no value when it is used",
           "ExistenceError": "it calls a predicate that does not exist",
           "TypeError": "it uses the wrong kind of value", "OverflowError": "an integer calculation overflows",
           "NumberFormatException": "it refuses the input (often on purpose)",
           "IllegalArgumentException": "it refuses the input (often on purpose)",
           "exception": "it throws an exception"}
INTENDED = {"NumberFormatException", "IllegalArgumentException", "IllegalStateException"}


def describe_kind(outcomes: list[Outcome]) -> str:
    vals = [o.value for o in outcomes if not o.error and o.value is not None]
    if not vals:
        return "always fails or crashes on these inputs"
    if all(v == "void" for v in vals):
        return "returns nothing (it prints or changes something)"
    if all(v in ("true", "false") for v in vals):
        return "a yes/no check: it answers true or false"
    if all(v == "false" for v in vals):
        return "fails (no answer) on these inputs"
    if all(v.startswith('"') for v in vals):
        return (f"sorts its input into categories: {', '.join(dict.fromkeys(vals))}"
                if len(set(vals)) <= max(2, len(vals) // 2) else "builds and returns text")
    if all(v.startswith("[") for v in vals):
        return "builds and returns a list"
    if all(re.fullmatch(r"-?[\d.e+-]+|inf|-inf|nan", v) for v in vals):
        return "a calculation: it works out a number"
    if len(set(vals)) <= max(2, len(vals) // 2):
        return f"sorts its input into categories: {', '.join(dict.fromkeys(vals))}"
    return "returns different kinds of values"


def analyse(func: Func, workdir: Path, n_random: int = 100, seed: int = SEED) -> FunctionReport:
    rep = FunctionReport(func)
    rng = random.Random(seed)
    cls_list = classes(func)
    interpreted = func.language == "prolog"            # slower: fewer extra inputs
    n_pool, n_meta = (30, 20) if interpreted else (120, 60)
    if interpreted:
        n_random = min(n_random, 50)
    # ---------------- the input pool: one per class (understanding), class tests, random tests, ML pool
    understand = [make_case(func, rng, c) for c in cls_list]
    ecp = list(understand) + [make_case(func, rng, c) for c in cls_list if "boundary" in c.description]
    rand = [make_case(func, rng) for _ in range(n_random)]
    pool_extra = [make_case(func, rng, rng.choice(cls_list) if cls_list and rng.random() < 0.5 else None)
                  for _ in range(n_pool)]
    base = understand + ecp + rand + pool_extra
    meta, meta_src = metamorphic_inputs(func, rand[:n_meta])
    cases = base + meta
    muts = mutants(func)
    rep.n_mutants = len(muts)
    results, err = run_all(func, [func.text] + [m.text for m in muts], cases, workdir)
    if err:
        rep.error = "could not compile: " + err.strip().splitlines()[0][:200] if err.strip() else "could not compile"
        return rep
    orig = [results.get((0, c), Outcome(error="Missing")) for c in range(len(cases))]
    # ---------------- understanding
    for k, c in enumerate(cls_list):
        o = orig[k]
        shown = _fmt_case(func, understand[k])
        if o.error:
            where = _where(func, o)
            rep.rows.append((c.description, shown, f"CRASH  {o.error}: {MEANING.get(o.error, o.message)[:60]}", where))
        else:
            rep.rows.append((c.description, shown, (o.value or "") + (f"  (prints {o.printed.strip()[:30]!r})"
                                                                      if o.printed.strip() else ""), None))
    rep.kind = describe_kind(orig[:len(understand)])
    # ---------------- crashes on all original tests
    seen = {}
    for c in range(len(base)):
        o = orig[c]
        if o.error and o.error not in seen:
            seen[o.error] = (_fmt_case(func, cases[c]), o.error, MEANING.get(o.error, o.message), _where(func, o),
                             o.error not in INTENDED)
    rep.crashes = list(seen.values())
    # ---------------- strategies and mutation score
    killed_by = []
    for k in range(1, len(muts) + 1):
        killed_by.append({c for c in range(len(base)) if results.get((k, c), Outcome(error="Missing")).key()
                          != orig[c].key()})
    idx_u = list(range(len(understand)))
    idx_ecp = list(range(len(understand), len(understand) + len(ecp)))
    idx_rand = list(range(len(understand) + len(ecp), len(understand) + len(ecp) + len(rand)))
    idx_pool = idx_rand + list(range(len(base) - len(pool_extra), len(base)))
    idx_ml = ml_select(func, cases, orig, idx_pool, budget=max(len(idx_ecp), 10), seed=seed)
    for name, idx in (("random", idx_rand), ("equivalence", idx_ecp), ("ml", idx_ml)):
        s = set(idx)
        score = sum(1 for kb in killed_by if kb & s) / len(killed_by) if killed_by else 1.0
        rep.strategies[name] = (len(idx), score)
    union = set(range(len(base)))
    rep.survivors = [m.change for m, kb in zip(muts, killed_by) if not (kb & union)]
    # ---------------- oracles on mutants
    rep.oracles = evaluate_oracles(func, cases, results, orig, len(muts), idx_rand[:len(meta_src) and n_meta or n_meta], meta, meta_src,
                                   len(base))
    rep.cases = [(_fmt_case(func, cases[c]), orig[c]) for c in range(len(base))]
    # ---------------- metrics
    rep.metrics = code_metrics(func)
    return rep


def _where(func: Func, o: Outcome) -> str | None:
    if o.line:
        lines = func.source.splitlines()
        if 1 <= o.line <= len(lines):
            return f"line {o.line}:  {lines[o.line - 1].strip()}"
    if o.error in ("ZeroDivisionError", "ArithmeticException"):
        cand = [(func.line + k, l.strip()) for k, l in enumerate(func.text.splitlines())
                if re.search(r"[^/*]/[^/*]|%", l) and not l.strip().startswith(("//", "#", "%"))]
        if cand:
            return "likely " + "; ".join(f"line {n}:  {t}" for n, t in cand[:2])
    if o.error in ("MemoryError", "IndexError"):
        cand = [(func.line + k, l.strip()) for k, l in enumerate(func.text.splitlines()) if "[" in l and "]" in l
                and not re.match(r"\s*(int|double|float|char|long)\s", l)]
        if cand:
            return "likely " + "; ".join(f"line {n}:  {t}" for n, t in cand[:2])
    return None


def ml_select(func: Func, cases, orig, pool: list[int], budget: int, seed: int) -> list[int]:
    """Active learning: a decision tree predicts each candidate's behaviour from its input features;
    run the candidates whose predicted behaviour is rarest or most uncertain."""
    from sklearn.tree import DecisionTreeClassifier
    r = random.Random(seed)
    chosen = r.sample(pool, min(4, len(pool)))
    while len(chosen) < min(budget, len(pool)):
        X = [features(func, cases[c]) for c in chosen]
        y = [behaviour(orig[c]) for c in chosen]
        rest = [c for c in pool if c not in chosen]
        if len(set(y)) < 2:
            chosen.append(r.choice(rest))
            continue
        tree = DecisionTreeClassifier(random_state=seed, max_depth=6).fit(X, y)
        proba = tree.predict_proba([features(func, cases[c]) for c in rest])
        counts = {label: y.count(label) for label in set(y)}
        scores = []
        for c, pr in zip(rest, proba):
            label = tree.classes_[pr.argmax()]
            scores.append((1 / counts[label] + (1 - pr.max()) + r.random() * 0.01, c))
        chosen.append(max(scores)[1])
    return chosen


# ============================================================================ oracles
def metamorphic_inputs(func: Func, base_cases: list[tuple]) -> tuple[list[tuple], list[tuple[int, str]]]:
    """Follow-up inputs for candidate relations: reversed list, duplicated list, swapped equal-type params."""
    out, src = [], []
    hidden = set(func.size_params.values())
    params = [(i, p) for i, p in enumerate(func.params) if p.name not in hidden]
    for k, case in enumerate(base_cases):
        for i, p in params:
            if p.type in ("int[]", "float[]") and len(case[i]) > 1:
                v = list(case)
                v[i] = list(reversed(case[i]))
                out.append(_fix_sizes(func, v))
                src.append((k, f"reverse_{p.name}"))
                v = list(case)
                v[i] = case[i] + case[i]
                out.append(_fix_sizes(func, v))
                src.append((k, f"duplicate_{p.name}"))
        same = [(i, p) for i, p in params if p.type in ("int", "float")]
        if len(same) >= 2:
            (i, _), (j, _) = same[:2]
            v = list(case)
            v[i], v[j] = v[j], v[i]
            out.append(tuple(v))
            src.append((k, f"swap_{func.params[i].name}_{func.params[j].name}"))
    return out, src


def evaluate_oracles(func: Func, cases, results, orig, n_mut, train_idx, meta, meta_src, n_base) -> dict:
    """Mine rules and relations from the original on training inputs; judge mutant executions on the rest."""
    def value(o):
        return None if o.error else o.value
    train = [orig[c] for c in train_idx]
    # rules: output kind, sign
    kinds = {_kind(value(o)) for o in train if value(o) is not None}
    nums = [float(value(o)) for o in train if _isnum(value(o))]
    rules = []
    if len(kinds) == 1:
        rules.append(("same_kind", kinds.pop()))
    if nums and all(x >= 0 for x in nums):
        rules.append(("non_negative", None))
    if nums and all(x <= 0 for x in nums):
        rules.append(("non_positive", None))
    # metamorphic relations that hold on all training pairs
    relations = {}
    for m_index, (k, rel) in enumerate(meta_src):
        relations.setdefault(rel, []).append((k, n_base + m_index))
    held = [rel for rel, pairs in relations.items()
            if all(orig[train_idx[k]].key() == orig[mi].key() for k, mi in pairs if k < len(train_idx))]
    test_idx = [c for c in range(n_base) if c not in set(train_idx)]
    stats = {"rule": [0, 0, 0, 0], "metamorphic": [0, 0, 0, 0], "hybrid": [0, 0, 0, 0]}
    for v in range(0, n_mut + 1):
        for c in test_idx[:120]:
            o = results.get((v, c))
            if o is None or o.error:
                continue
            truth = o.key() != orig[c].key()
            rule_fail = any(not _rule_ok(r, value(o)) for r in rules)
            meta_fail = False
            for rel in held:
                for k, mi in relations[rel]:
                    if train_idx[k] == c if k < len(train_idx) else False:
                        f = results.get((v, mi))
                        if f is not None and f.key() != o.key():
                            meta_fail = True
            for name, flag in (("rule", rule_fail), ("metamorphic", meta_fail), ("hybrid", rule_fail or meta_fail)):
                s = stats[name]
                s[0 if truth and flag else 1 if flag else 2 if truth else 3] += 1
    # metamorphic relations were mined on the random training inputs, which are also judged here
    for v in range(0, n_mut + 1):
        for k, c in enumerate(train_idx):
            o = results.get((v, c))
            if o is None or o.error:
                continue
            truth = o.key() != orig[c].key()
            meta_fail = any(results.get((v, mi)) is not None and results[(v, mi)].key() != o.key()
                            for rel in held for kk, mi in relations[rel] if kk == k)
            rule_fail = any(not _rule_ok(r, value(o)) for r in rules)
            for name, flag in (("rule", rule_fail), ("metamorphic", meta_fail), ("hybrid", rule_fail or meta_fail)):
                s = stats[name]
                s[0 if truth and flag else 1 if flag else 2 if truth else 3] += 1
    stats["_relations"] = held
    stats["_rules"] = [r[0] for r in rules]
    return stats


def _isnum(v) -> bool:
    try:
        float(v)
        return v is not None and v not in ("true", "false")
    except (TypeError, ValueError):
        return False


def _kind(v) -> str:
    if v is None:
        return "none"
    if v in ("true", "false"):
        return "bool"
    if _isnum(v):
        return "num"
    if v.startswith('"'):
        return "str"
    if v.startswith("["):
        return "list"
    return "other"


def _rule_ok(rule, v) -> bool:
    name, arg = rule
    if v is None:
        return True
    if name == "same_kind":
        return _kind(v) == arg
    if name == "non_negative":
        return not _isnum(v) or float(v) >= 0
    if name == "non_positive":
        return not _isnum(v) or float(v) <= 0
    return True


# ============================================================================ metrics and defect risk
def code_metrics(func: Func) -> dict:
    text = func.text
    lines = text.splitlines()
    comment = "%" if func.language == "prolog" else "//"
    code_lines = [l for l in lines if l.strip() and not l.strip().startswith((comment, "/*", "*"))]
    if func.language == "prolog":
        decisions = len(re.findall(r"->|;|\\\+", text)) + max(0, text.count(":-") - 1) + \
            len(re.findall(r"=<|>=|<|>|=:=|=\\=", text)) // 2
        tokens = re.findall(r"[A-Za-z_]\w*|\d+|=:=|=\\=|=<|>=|:-|[-+*/<>=,;!]", text)
    else:
        decisions = len(re.findall(r"\b(if|for|while|case|catch)\b|&&|\|\||\?", text))
        tokens = re.findall(r"[A-Za-z_]\w*|\d+(?:\.\d+)?|\"(?:[^\"\\]|\\.)*\"|&&|\|\||[<>=!]=|\+\+|--|[-+*/%<>=!&|^~?:;,(){}\[\]]", text)
    keywords = {"if", "else", "for", "while", "return", "switch", "case", "break", "continue", "new", "do",
                "is", "mod", "static", "public", "private", "int", "double", "float", "char", "long", "void", "bool",
                "boolean", "String", "const", "unsigned", "string", "vector", "std"}
    operators = [t for t in tokens if not re.fullmatch(r"[A-Za-z_]\w*|\d+(?:\.\d+)?|\".*\"", t) or t in keywords]
    operands = [t for t in tokens if t not in operators]
    v_g = 1 + decisions
    from mltest.programs.metrics import _halstead
    m = {"loc": float(len(lines)), "lOCode": float(len(code_lines)), "lOComment": float(len(lines) - len(code_lines)),
         "lOBlank": float(sum(1 for l in lines if not l.strip())), "locCodeAndComment": 0.0,
         "v(g)": float(v_g), "ev(g)": 1.0, "iv(g)": float(min(v_g, 2)),
         "uniq_Op": float(len(set(operators))), "uniq_Opnd": float(len(set(operands))),
         "total_Op": float(len(operators)), "total_Opnd": float(len(operands)), "branchCount": float(2 * v_g - 1)}
    m.update(_halstead(len(set(operators)), len(set(operands)), len(operators), len(operands)))
    return m


_MODEL = None


def defect_risk(metric_rows: list[dict]) -> list[float]:
    """Probability of a defect from the framework's soft-voting ensemble trained on the NASA-style data."""
    global _MODEL
    import numpy as np
    from sklearn.preprocessing import StandardScaler
    if _MODEL is None:
        from mltest.data.loaders import SyntheticDefectDataLoader
        from mltest.modules.defect_prediction.strategies import EnsembleStrategy
        data = SyntheticDefectDataLoader().load()
        frame = data.frame.drop_duplicates().dropna()
        names = [c for c in frame.columns if c != data.label]
        X = frame[names].to_numpy(dtype=float)
        y = frame[data.label].astype(int).to_numpy()
        scaler = StandardScaler().fit(X)
        model = EnsembleStrategy(["decision_tree", "svm", "random_forest", "neural_network"]).train(
            scaler.transform(X), y)
        _MODEL = (model, scaler, names)
    model, scaler, names = _MODEL
    X = np.array([[row.get(n, scaler.mean_[i]) for i, n in enumerate(names)] for row in metric_rows], dtype=float)
    return [float(p) for p in model.predict_proba(scaler.transform(X))]
