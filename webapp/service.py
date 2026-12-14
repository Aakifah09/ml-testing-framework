"""Everything the web page can *do*, for every language the framework supports.

Python runs on the main framework (mltest.programs: tracing adapter, equivalence partitions).
Java, C and C++ run on the multi-language engine (mltest.programs.polyglot).

Actions (each one changes or produces something, not only a number):
  extract     find the programs in an uploaded document / code file
  analyse     behaviour per input group, crashes with the bug line, planted-bug score, weak spots, risk
  call        run one function on arguments you type
  check       run a saved test suite against the current code (pass / fail per test)
  repair      search for a one-edit fix that makes the code pass your tests and stop crashing
  strengthen  find new inputs that catch the planted bugs no test caught, as ready-made tests
  export      a downloadable test file in the language's own test format (pytest, C, C++, Java) plus a CSV
"""
from __future__ import annotations

import ast
import copy
import csv
import io
import json
import random
import re
import traceback
import textwrap
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "results" / "web"
FRAMEWORK = {"python"}
POLYGLOT = {"java", "c", "cpp"}
EXT = {"python": ".py", "java": ".java", "c": ".c", "cpp": ".cpp"}
INTENDED = {"ValueError", "NumberFormatException", "IllegalArgumentException", "IllegalStateException"}
MEANING = {"ZeroDivisionError": "divides by zero", "ArithmeticException": "divides by zero",
           "IndexError": "reads past the end of a list", "MemoryError": "bad memory access",
           "TypeError": "uses the wrong kind of value", "KeyError": "looks up a missing key",
           "AttributeError": "uses something that does not exist", "RecursionError": "never stops calling itself",
           "StepLimitExceeded": "runs forever (infinite loop)", "Timeout": "runs forever (infinite loop)",
           "ValueError": "refuses the input (often on purpose)", "UndefinedBehaviour": "does something C does not allow"}
SEED = 7


def _workdir() -> Path:
    d = WORK / "tmp" / uuid.uuid4().hex[:12]
    d.mkdir(parents=True, exist_ok=True)
    return d


# ============================================================================ extraction
def extract(path: Path) -> list[dict]:
    """Programs found in a document or code file: [{language, code, origin, note}]."""
    import multilang
    return [{"language": b.language, "code": b.code, "origin": b.origin, "note": ""} for b in multilang.find_code(path)]


def detect(code: str) -> str | None:
    from mltest.programs.polyglot import languages as L
    lang = L.detect(code)
    return lang if lang in FRAMEWORK | POLYGLOT else None


# ============================================================================ one function, either engine
@dataclass
class Run:
    """One execution: a display value or an error, and the source line of the error when known."""
    value: str | None = None
    error: str | None = None
    message: str = ""
    line: int | None = None

    @property
    def shown(self) -> str:
        return f"error: {self.error}" if self.error else (self.value if self.value is not None else "")

    def key(self) -> str:
        return "!" + self.error if self.error else "=" + (self.value or "")


@dataclass
class Target:
    language: str
    name: str
    code: str                     # the whole program text
    line: int                     # first line of the function
    span: tuple[int, int]         # character offsets of the function in `code`
    body_from: int                # offset where mutable code starts (after the header)
    signature: str
    obj: Any = None               # ProgramAdapter (Python), or polyglot Func
    skipped: str | None = None
    extra: dict = field(default_factory=dict)

    # ---------------------------------------------------------------- inputs
    def groups(self, rng: random.Random) -> list[tuple[str, tuple]]:
        if self.language in FRAMEWORK:
            part = self.obj.partition
            out = []
            for cls in part.classes:
                if cls.param is None:
                    continue
                try:
                    out.append((cls.description, part.make_input(rng, [cls])))
                except Exception:          # a class that cannot be built
                    continue
            return out
        from mltest.programs.polyglot import engine
        return [(c.description, engine.make_case(self.obj, rng, c)) for c in engine.classes(self.obj)]

    def random_input(self, rng: random.Random) -> tuple:
        if self.language in FRAMEWORK:
            part = self.obj.partition
            chosen = [rng.choice(part.classes)] if part.classes and rng.random() < 0.6 else []
            chosen = [c for c in chosen if c.param is not None]
            return part.make_input(rng, chosen)
        from mltest.programs.polyglot import engine
        cls = engine.classes(self.obj)
        return engine.make_case(self.obj, rng, rng.choice(cls) if cls and rng.random() < 0.6 else None)

    def show_args(self, case: tuple) -> str:
        if self.language in FRAMEWORK:
            return ", ".join(repr(v) for v in case)
        from mltest.programs.polyglot import engine
        return engine._fmt_case(self.obj, case)

    def parse_args(self, text: str) -> tuple:
        text = text.strip()
        if self.language in FRAMEWORK:
            return tuple(ast.literal_eval(f"({text},)")) if text else ()
        from mltest.programs.polyglot import engine
        text = re.sub(r"\btrue\b", "True", re.sub(r"\bfalse\b", "False", text))
        given = list(ast.literal_eval(f"({text},)")) if text else []
        func = self.obj
        hidden = set(func.size_params.values())
        visible = [p for p in func.params if p.name not in hidden]
        if len(given) != len(visible):
            raise ValueError(f"{self.name} takes {len(visible)} argument(s): {self.signature}")
        values, it = [], iter(given)
        for p in func.params:
            if p.name in hidden:
                values.append(0)
                continue
            v = next(it)
            if p.type == "float":
                v = float(v)
            elif p.type == "float[]":
                v = [float(x) for x in v]
            elif p.type == "char" and (not isinstance(v, str) or len(v) != 1):
                raise ValueError(f"{p.name} must be one character, e.g. 'a'")
            values.append(v)
        return engine._fix_sizes(func, values)

    # ---------------------------------------------------------------- running
    def run(self, cases: list[tuple], variants: list[str] | None = None) -> list[list[Run]]:
        """Run every case on the original function and on each variant (function texts).
        Returns runs[version][case]; version 0 is the current code."""
        texts = [None] + list(variants or [])
        if self.language in POLYGLOT:
            return self._run_poly(cases, texts)
        out = []
        for k, text in enumerate(texts):
            if k == 0:
                out.append([self._run_framework(self.obj, c) for c in cases])
                continue
            program = self._variant(text, k)
            if program is None:
                out.append([Run(error="SyntaxError", message="this version does not load")] * len(cases))
            else:
                out.append([self._run_framework(program, c) for c in cases])
        return out

    def _variant(self, function_text: str, k: int):
        """The adapter for an edited version of this function, without reloading the whole file."""
        program = self.obj
        try:
            func = program.spec.func
            namespace = dict(func.__globals__)
            padded = "\n" * (self.line - 1) + textwrap.dedent(function_text)
            exec(compile(padded, f"<variant {self.name}#{k}>", "exec"), namespace)  # noqa: S102
            name = getattr(func, "__name__", self.name)
            return program.with_function(namespace[name], f"variant{k}")
        except Exception:  # noqa: BLE001 - an edit may not compile
            return None

    def _run_framework(self, program, case: tuple) -> Run:
        try:
            r = program.run(copy.deepcopy(case))
        except Exception as exc:  # noqa: BLE001 - user code may fail in any way
            return Run(error=type(exc).__name__, message=str(exc)[:200])
        if r.error:
            kind, _, msg = r.error.partition(":")
            return Run(error=kind.strip(), message=msg.strip()[:200], line=self._python_line(program, case))
        return Run(value=repr(r.output))

    def _python_line(self, program, case: tuple) -> int | None:
        func = getattr(program.spec, "func", None)
        if self.language != "python" or func is None or not hasattr(func, "__code__"):
            return None
        try:
            func(*copy.deepcopy(tuple(case)))
        except Exception as exc:  # noqa: BLE001
            frames = [f for f in traceback.extract_tb(exc.__traceback__) if f.filename == func.__code__.co_filename]
            return frames[-1].lineno if frames else None
        return None

    def _run_poly(self, cases: list[tuple], texts: list) -> list[list[Run]]:
        from mltest.programs.polyglot import runner
        func = self.obj
        versions = [func.text] + [t for t in texts[1:]]
        results, err = runner.run_all(func, versions, cases, _workdir())
        if err:
            msg = err.strip().splitlines()[0][:200] if err.strip() else "could not compile"
            return [[Run(error="CompileError", message=msg)] * len(cases) for _ in versions]
        out = []
        for k in range(len(versions)):
            row = []
            for c in range(len(cases)):
                o = results.get((k, c))
                if o is None:
                    row.append(Run(error="Missing"))
                elif o.error:
                    row.append(Run(error=o.error, message=o.message[:200], line=o.line))
                else:
                    value = o.value if o.value not in (None, "") else ""
                    if o.printed.strip():
                        value = (value + "  " if value else "") + f"prints {o.printed.strip()[:40]!r}"
                    row.append(Run(value=value))
            out.append(row)
        return out

    # ---------------------------------------------------------------- source edits
    def replaced(self, function_text: str) -> str:
        a, b = self.span
        return self.code[:a] + function_text + self.code[b:]

    @property
    def text(self) -> str:
        a, b = self.span
        return self.code[a:b]

    def edits(self, limit: int = 120) -> list[tuple[str, str, int]]:
        """Single-token edits of the function body: (new function text, description, line)."""
        if self.language in POLYGLOT:
            from mltest.programs.polyglot import engine
            return [(m.text, m.change, m.line) for m in engine.mutants(self.obj, limit=limit)]
        return _token_edits(self.text, self.body_from - self.span[0], self.line, limit)

    def metrics(self) -> dict:
        if self.language in POLYGLOT:
            from mltest.programs.polyglot import engine
            return engine.code_metrics(self.obj)
        from mltest.programs.metrics import program_metrics
        return program_metrics(self.obj)


# ---------------------------------------------------------------------------- loading
def load_targets(code: str, language: str) -> list[Target]:
    if language in POLYGLOT:
        return _poly_targets(code, language)
    if language in FRAMEWORK:
        return _framework_targets(code, language)
    raise ValueError(f"unsupported language: {language}")


def load_target(code: str, language: str, name: str) -> Target | None:
    try:
        for t in load_targets(code, language):
            if t.name == name:
                return t
    except Exception:  # noqa: BLE001 - an edited program may not load
        return None
    return None


def _poly_targets(code: str, language: str) -> list[Target]:
    from mltest.programs.polyglot import languages as L
    out = []
    for f in L.parse(code, language):
        out.append(Target(language, f.name, code, f.line, (f.start, f.end), f.body_start, f.signature(), f,
                          skipped=f.skipped))
    return out


def _framework_targets(code: str, language: str) -> list[Target]:
    from mltest.programs.external import load_programs
    folder = _workdir()
    path = folder / f"program{EXT[language]}"
    path.write_text(code, encoding="utf-8")
    ast.parse(code)                                        # a clear SyntaxError instead of an import failure
    out = []
    for program in load_programs([str(path)]):
        name = program.spec.metadata.get("func_name") or program.spec.name
        span = _python_span(code, name)
        if span is None:                                   # e.g. a whole script turned into a function
            span = (0, len(code), 0, 1)
        a, b, body, line = span
        params = "; ".join(p.describe() for p in program.spec.params)
        out.append(Target(language, program.spec.name, code, line, (a, b), body,
                          f"{program.spec.name}({params})", program))
    return out


def _python_span(code: str, name: str) -> tuple[int, int, int, int] | None:
    tree = ast.parse(code)
    starts = [0]
    for ln in code.splitlines(keepends=True):
        starts.append(starts[-1] + len(ln))
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
            a = starts[node.lineno - 1]
            b = starts[min(node.end_lineno, len(starts) - 1)]
            body = starts[node.body[0].lineno - 1] if node.body[0].lineno > node.lineno else \
                a + code[a:b].index(":") + 1
            return a, b, body, node.lineno
    return None


PY_TOKEN = re.compile(r"#[^\n]*|'''.*?'''|\"\"\".*?\"\"\"|[rbfu]*'(?:[^'\\\n]|\\.)*'|[rbfu]*\"(?:[^\"\\\n]|\\.)*\"|"
                      r"\*\*|//|<=|>=|==|!=|->|[-+*/%<>]|\b\d+\b|[A-Za-z_]\w*|\S", re.S)
PY_OPS = {"<": ["<=", ">"], "<=": ["<", ">="], ">": [">=", "<"], ">=": [">", "<="], "==": ["!="], "!=": ["=="],
          "+": ["-"], "-": ["+"], "*": ["+", "//"], "/": ["//", "*"], "//": ["/", "%"], "%": ["//"],
          "and": ["or"], "or": ["and"], "True": ["False"], "False": ["True"]}
UNARY_BEFORE = {"(", ",", "=", "return", "[", "", "<", ">", "*", "/", ":", "and", "or", "not", "if", "elif", "while",
                "in", "==", "!=", "<=", ">=", "+", "-", "%", "//", "**", "{"}


def _token_edits(text: str, body_offset: int, first_line: int, limit: int) -> list[tuple[str, str, int]]:
    sites, prev = [], ""
    for m in PY_TOKEN.finditer(text):
        t = m.group()
        if m.start() < body_offset or t.startswith(("#", '"', "'")) or re.match(r"[rbfu]+['\"]", t):
            prev = t if m.start() < body_offset else prev
            continue
        if t in PY_OPS and not (t in "+-" and prev in UNARY_BEFORE):
            sites += [(m.start(), m.end(), alt) for alt in PY_OPS[t]]
        elif re.fullmatch(r"-?\d+", t):
            n = int(t)
            sites += [(m.start(), m.end(), str(n + 1)), (m.start(), m.end(), str(n - 1))]
        elif t == "not":
            sites.append((m.start(), m.end() + 1 if text[m.end():m.end() + 1] == " " else m.end(), ""))
        prev = t
    if len(sites) > limit:
        step = len(sites) / limit
        sites = [sites[int(k * step)] for k in range(limit)]
    out = []
    for s, e, new in sites:
        mutated = text[:s] + new + text[e:]
        line = first_line + text.count("\n", 0, s)
        out.append((mutated, f"line {line}: {_line_at(text, s)}  ->  {_line_at(mutated, s)}", line))
    return out


def _line_at(text: str, pos: int) -> str:
    a = text.rfind("\n", 0, pos) + 1
    b = text.find("\n", pos)
    return text[a:b if b >= 0 else len(text)].strip()


# ============================================================================ actions
def _kind(runs: list[Run]) -> str:
    values = [r.value for r in runs if not r.error]
    if not values:
        return "crashes on every input group" if runs else "no input groups"
    if all(v in ("True", "False", "true", "false") for v in values):
        return "a yes/no check"
    nums = 0
    for v in values:
        try:
            float(v)
            nums += 1
        except ValueError:
            pass
    if nums == len(values):
        return "a calculation: it works out a number"
    if all(v.startswith(("[", "(")) for v in values):
        return "builds and returns a list"
    if all(v.startswith(("'", '"')) for v in values):
        distinct = list(dict.fromkeys(values))
        if len(distinct) <= max(2, len(values) // 2):
            return "sorts its input into categories: " + ", ".join(distinct[:6])
        return "builds and returns text"
    return "returns different kinds of values"


MODEL_CACHE = WORK / "risk_model.pkl"


def warm_risk_model() -> None:
    """Train the soft-voting defect model once (about 20 s) and keep it on disk for the next start."""
    import pickle
    from mltest.programs.polyglot import engine
    if engine._MODEL is not None:
        return
    if MODEL_CACHE.exists():
        try:
            engine._MODEL = pickle.loads(MODEL_CACHE.read_bytes())
            return
        except Exception:  # noqa: BLE001 - stale cache: retrain
            pass
    engine.defect_risk([{}])
    try:
        MODEL_CACHE.parent.mkdir(parents=True, exist_ok=True)
        MODEL_CACHE.write_bytes(pickle.dumps(engine._MODEL))
    except Exception:  # noqa: BLE001 - caching is optional
        pass


def _risk_rows(targets: list[Target]) -> list[float | None]:
    from mltest.programs.polyglot import engine
    warm_risk_model()
    rows, idx = [], []
    for i, t in enumerate(targets):
        try:
            rows.append(t.metrics())
            idx.append(i)
        except Exception:  # noqa: BLE001
            pass
    risks: list[float | None] = [None] * len(targets)
    if rows:
        try:
            for i, p in zip(idx, engine.defect_risk(rows)):
                risks[i] = p
        except Exception:  # noqa: BLE001 - risk is a guide only
            pass
    return risks


def analyse(code: str, language: str, n_random: int = 60) -> dict:
    """Behaviour per input group, crashes with lines, planted-bug scores, weak spots and risk, per function."""
    from mltest.programs.polyglot import runner
    if language in POLYGLOT and not runner.available(language):
        return {"error": f"no {language} compiler found on this computer"}
    try:
        targets = load_targets(code, language)
    except SyntaxError as exc:
        return {"error": f"the code does not parse: line {exc.lineno}: {exc.msg}", "line": exc.lineno}
    except Exception as exc:  # noqa: BLE001
        return {"error": f"the code could not be loaded: {type(exc).__name__}: {exc}"}
    if not targets:
        return {"error": "no testable function was found in this code"}
    risks = _risk_rows([t for t in targets if not t.skipped])
    risk_by = dict(zip([t.name for t in targets if not t.skipped], risks))
    functions = []
    for t in targets:
        if t.skipped:
            functions.append({"name": t.name, "line": t.line, "signature": t.signature, "skipped": t.skipped})
            continue
        functions.append(_analyse_one(t, n_random, risk_by.get(t.name)))
    functions.sort(key=lambda f: -(f.get("risk") or 0))
    return {"functions": functions}


def _analyse_one(t: Target, n_random: int, risk: float | None) -> dict:
    rng = random.Random(SEED)
    groups = t.groups(rng)
    rand = [t.random_input(rng) for _ in range(n_random)]
    cases = [c for _, c in groups] + rand
    edits = t.edits(limit=40)
    runs = t.run(cases, [e[0] for e in edits])
    orig = runs[0]
    if orig and all(r.error == "CompileError" for r in orig):
        return {"name": t.name, "line": t.line, "signature": t.signature, "error": orig[0].message}
    rows = []
    for k, (desc, case) in enumerate(groups):
        r = orig[k]
        rows.append({"group": desc, "args": t.show_args(case), "result": r.shown, "crash": bool(r.error),
                     "meaning": MEANING.get(r.error, r.message) if r.error else "", "line": r.line})
    crashes, seen = [], set()
    for c, r in enumerate(orig):
        if r.error and r.error not in seen and r.error not in ("Missing", "CompileError"):
            seen.add(r.error)
            crashes.append({"args": t.show_args(cases[c]), "error": r.error, "message": r.message,
                            "meaning": MEANING.get(r.error, r.message), "line": r.line,
                            "real": r.error not in INTENDED})
    n_groups = len(groups)
    killed = [{c for c in range(len(cases)) if runs[k][c].key() != orig[c].key()} for k in range(1, len(runs))]
    ecp_idx, rand_idx = set(range(n_groups)), set(range(n_groups, len(cases)))
    scores = {}
    for name, idx in (("equivalence", ecp_idx), ("random", rand_idx)):
        scores[name] = {"tests": len(idx), "score": (sum(1 for kb in killed if kb & idx) / len(killed)) if killed else 1.0}
    survivors = [{"change": e[1], "line": e[2]} for e, kb in zip(edits, killed) if not kb]
    try:
        m = t.metrics()
        metrics = {"loc": int(m.get("lOCode", m.get("loc", 0))), "vg": int(m.get("v(g)", 1))}
    except Exception:  # noqa: BLE001
        metrics = {}
    return {"name": t.name, "line": t.line, "signature": t.signature, "kind": _kind([orig[k] for k in range(n_groups)]),
            "groups": rows, "crashes": crashes, "scores": scores, "mutants": len(edits), "survivors": survivors,
            "metrics": metrics, "risk": risk}


def call(code: str, language: str, name: str, args: str) -> dict:
    t = load_target(code, language, name)
    if t is None:
        return {"error": f"function {name} not found (does the code still load?)"}
    try:
        case = t.parse_args(args)
    except Exception as exc:  # noqa: BLE001
        return {"error": f"could not read the arguments: {exc}"}
    r = t.run([case])[0][0]
    return {"args": t.show_args(case), "result": r.shown, "crash": bool(r.error), "message": r.message,
            "meaning": MEANING.get(r.error, "") if r.error else "", "line": r.line}


def same(actual: str, expected: str) -> bool:
    a, e = actual.strip(), expected.strip()
    if a == e:
        return True
    if e.startswith("error") or a.startswith("error"):
        return a.replace(" ", "").lower() == e.replace(" ", "").lower()
    for conv in (ast.literal_eval, json.loads, float):
        try:
            if conv(a) == conv(e):
                return True
        except Exception:  # noqa: BLE001
            pass
    return a.strip("'\"") == e.strip("'\"")


def check(code: str, language: str, name: str, tests: list[dict]) -> dict:
    t = load_target(code, language, name)
    if t is None:
        return {"error": f"function {name} not found (does the code still load?)"}
    cases, bad = [], {}
    for i, test in enumerate(tests):
        try:
            cases.append(t.parse_args(test["args"]))
        except Exception as exc:  # noqa: BLE001
            bad[i] = str(exc)
            cases.append(None)
    good = [c for c in cases if c is not None]
    runs = iter(t.run(good)[0] if good else [])
    out = []
    for i, (test, case) in enumerate(zip(tests, cases)):
        if case is None:
            out.append({"status": "invalid", "actual": bad[i]})
            continue
        r = next(runs)
        ok = same(r.shown, test["expected"])
        out.append({"status": "pass" if ok else "fail", "actual": r.shown, "line": r.line})
    return {"results": out}


def repair(code: str, language: str, name: str, tests: list[dict], fix_crashes: bool = True) -> dict:
    """Search one-token edits (operator, comparison, constant +-1, `not`) for a version that passes every saved test,
    stops crashing on the inputs that crashed, and keeps every other input group's behaviour."""
    t = load_target(code, language, name)
    if t is None:
        return {"error": f"function {name} not found (does the code still load?)"}
    rng = random.Random(SEED)
    goals: list[tuple[tuple, str, str]] = []           # (case, kind, expected)  kind: expect | nocrash | keep
    for test in tests:
        try:
            goals.append((t.parse_args(test["args"]), "expect", test["expected"]))
        except Exception:  # noqa: BLE001
            continue
    probe = [c for _, c in t.groups(rng)] + [t.random_input(rng) for _ in range(20)]
    base = t.run(probe)[0]
    tested = {t.show_args(g[0]) for g in goals}
    for case, r in zip(probe, base):
        if t.show_args(case) in tested:
            continue
        if r.error and r.error not in INTENDED:
            if fix_crashes:
                goals.append((case, "nocrash", ""))
        else:
            goals.append((case, "keep", r.shown))
    must = [g for g in goals if g[1] != "keep"]
    if not must:
        return {"error": "nothing to repair: add a test with the answer you expect, or find a crashing input first"}
    current = _score(t.run([g[0] for g in goals])[0], goals)
    edits = t.edits(limit=200)
    if not edits:
        return {"error": "no single-token edits were possible in this function"}
    runs = t.run([g[0] for g in goals], [e[0] for e in edits])
    candidates = []
    for (text, change, line), result in zip(edits, runs[1:]):
        s = _score(result, goals)
        if s["must"] > current["must"] or (s["must"] == current["must"] == len(must) and s["keep"] > current["keep"]):
            changed = [{"args": t.show_args(case), "before": expected, "after": r.shown}
                       for r, (case, kind, expected) in zip(result, goals) if kind == "keep" and not same(r.shown, expected)]
            new_crashes = sum(1 for r, g in zip(result, goals) if g[1] == "keep" and r.error)
            candidates.append({"change": change, "line": line, "code": t.replaced(text), **s,
                               "new_crashes": new_crashes, "changed": changed[:6], "changed_total": len(changed)})
    # most goals met first; then no new crashes; then the smallest change in behaviour elsewhere
    candidates.sort(key=lambda c: (-c["must"], c["new_crashes"], -c["keep"]))
    only_crashes = all(g[1] == "nocrash" for g in must)
    return {"only_crashes": only_crashes, "needed": len(must), "kept_total": len(goals) - len(must), "before": current, "tried": len(edits),
            "candidates": candidates[:5]}


def _score(runs: list[Run], goals: list) -> dict:
    must = keep = 0
    for r, (case, kind, expected) in zip(runs, goals):
        if kind == "expect" and same(r.shown, expected):
            must += 1
        elif kind == "nocrash" and not r.error:
            must += 1
        elif kind == "keep" and same(r.shown, expected):
            keep += 1
    return {"must": must, "keep": keep}


def strengthen(code: str, language: str, name: str, tries: int = 200) -> dict:
    """For every planted bug no test catches, search for an input that catches it and return it as a test."""
    t = load_target(code, language, name)
    if t is None:
        return {"error": f"function {name} not found (does the code still load?)"}
    rng = random.Random(SEED)
    groups = [c for _, c in t.groups(rng)]
    rand = [t.random_input(rng) for _ in range(60)]
    edits = t.edits(limit=40)
    runs = t.run(groups + rand, [e[0] for e in edits])
    survivors = [e for e, r in zip(edits, runs[1:]) if all(a.key() == b.key() for a, b in zip(r, runs[0]))]
    if not survivors:
        return {"tests": [], "equivalent": [], "message": "every planted bug is already caught"}
    rng = random.Random(SEED + 1)
    pool = [t.random_input(rng) for _ in range(tries)]
    pool += _neighbours(t, groups, rng)
    found = t.run(pool, [e[0] for e in survivors])
    tests, equivalent = [], []
    for k, (text, change, line) in enumerate(survivors, 1):
        hit = next((c for c in range(len(pool)) if found[k][c].key() != found[0][c].key()), None)
        if hit is None:
            equivalent.append(change)
        else:
            tests.append({"args": t.show_args(pool[hit]), "expected": found[0][hit].shown,
                          "kills": change, "mutant_gives": found[k][hit].shown})
    return {"tests": tests, "equivalent": equivalent}


def _neighbours(t: Target, cases: list[tuple], rng: random.Random) -> list[tuple]:
    """Each input with every whole number moved by -2..+2: boundary probes around the groups' examples."""
    out = []
    for case in cases:
        for i, v in enumerate(case):
            if isinstance(v, int) and not isinstance(v, bool):
                for d in (-2, -1, 1, 2):
                    new = list(case)
                    new[i] = v + d
                    if t.language in POLYGLOT:
                        from mltest.programs.polyglot import engine
                        out.append(engine._fix_sizes(t.obj, new))
                    else:
                        out.append(tuple(new))
    rng.shuffle(out)
    return out[:150]


# ============================================================================ export
def export(code: str, language: str, tests_by_function: dict[str, list[dict]], stem: str = "program") -> list[dict]:
    """Files to download: the program and a runnable test file in the language's own format, plus a CSV."""
    stem = re.sub(r"\W", "_", stem) or "program"
    files = []
    targets = {t.name: t for t in load_targets(code, language)}
    if language == "java":
        m = re.search(r"\bclass\s+([A-Za-z_]\w*)", code)
        stem = m.group(1) if m else stem
    files.append({"name": f"{stem}{EXT[language]}", "content": code})
    rows = [(n, x["args"], x["expected"]) for n, ts in tests_by_function.items() for x in ts]
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["function", "arguments", "expected"])
    w.writerows(rows)
    files.append({"name": f"tests_{stem}.csv", "content": buf.getvalue()})
    maker = {"python": _pytest_file, "c": _c_file, "cpp": _c_file, "java": _java_file}[language]
    name, content = maker(stem, targets, tests_by_function)
    files.append({"name": name, "content": content})
    return files


def _pytest_file(stem, targets, tests):
    lines = ['"""Generated by the ML testing framework web app. Run:  pytest ' + f'test_{stem}.py"""',
             "import pytest", "", f"from {stem} import " + ", ".join(sorted(tests)), ""]
    for fname, ts in tests.items():
        for i, x in enumerate(ts, 1):
            call_ = f"{fname}({x['args']})"
            lines.append(f"def test_{fname}_{i}():")
            if x["expected"].startswith("error"):
                err = x["expected"].split(":", 1)[1].strip()
                exc = err if err.isidentifier() and err in dir(__builtins__) or err.endswith("Error") else "Exception"
                lines += [f"    with pytest.raises({exc}):", f"        {call_}", ""]
            elif re.fullmatch(r"-?\d+\.\d*(e-?\d+)?|-?\d*\.\d+(e-?\d+)?", x["expected"].strip()):
                lines += [f"    assert {call_} == pytest.approx({x['expected']})", ""]
            else:
                lines += [f"    assert {call_} == {x['expected']}", ""]
    return f"test_{stem}.py", "\n".join(lines)


def _c_literal(p_type: str, v: Any) -> str:
    if p_type == "bool":
        return "true" if v else "false"
    if p_type == "char":
        return "'" + {"'": "\\'", "\\": "\\\\"}.get(v, v) + "'"
    if p_type == "str":
        return json.dumps(v)
    if p_type == "float":
        return repr(float(v))
    return str(v)


def _c_file(stem, targets, tests):
    cpp = any(t.language == "cpp" for t in targets.values())
    ext = ".cpp" if cpp else ".c"
    lines = [f"/* Generated by the ML testing framework web app. Build and run:",
             f"     {'g++' if cpp else 'gcc'} test_{stem}{ext} -o test_{stem} && ./test_{stem}   */",
             "#include <stdio.h>", "#include <string.h>", "#include <math.h>"]
    lines += ["#include <string>", "#include <vector>"] if cpp else ["#include <stdbool.h>"]
    lines += ["#define main program_main", f'#include "{stem}{ext}"', "#undef main", "",
              "static int passed = 0, failed = 0;",
              "static void report(int ok, const char *what) { if (ok) passed++; else { failed++; "
              'printf("FAIL  %s\\n", what); } }', "", "int main(void) {"]
    k = 0
    for fname, ts in tests.items():
        t = targets.get(fname)
        if t is None:
            continue
        f = t.obj
        for x in ts:
            if x["expected"].startswith("error") or "prints" in x["expected"]:
                lines.append(f"    /* {fname}({x['args']}) -> {x['expected']}: not checked here */")
                continue
            try:
                case = t.parse_args(x["args"])
            except Exception:  # noqa: BLE001
                continue
            k += 1
            argv = []
            header = f.source[f.start:f.body_start]
            for i, (p, v) in enumerate(zip(f.params, case)):
                if p.type in ("int[]", "float[]") and cpp and re.search(r"vector\s*<", header):
                    ctype = "int" if p.type == "int[]" else "double"
                    argv.append(f"std::vector<{ctype}>{{{','.join(str(e) for e in v)}}}")
                elif p.type in ("int[]", "float[]"):
                    ctype = "int" if p.type == "int[]" else "double"
                    items = ",".join(str(e) for e in v) if v else "0"
                    lines.append(f"    {ctype} a{k}_{i}[] = {{{items}}};")
                    argv.append(f"a{k}_{i}")
                else:
                    argv.append(_c_literal(p.type, v))
            call_ = f"{fname}({', '.join(argv)})"
            exp = x["expected"]
            what = json.dumps(f"{fname}({x['args']}) == {exp}")
            if f.ret == "float":
                cond = f"fabs({call_} - ({exp})) <= 1e-4 * (1 + fabs({exp}))"
            elif f.ret == "str":
                cond = f"std::string({call_}) == {exp}" if cpp else f"strcmp({call_}, {exp}) == 0"
            elif f.ret == "bool":
                cond = f"({call_}) == {'true' if exp in ('true', 'True', '1') else 'false'}"
            else:
                cond = f"({call_}) == ({exp})"
            lines.append(f"    report({cond}, {what});")
    lines += ['    printf("%d passed, %d failed\\n", passed, failed);', "    return failed != 0;", "}"]
    return f"test_{stem}{ext}", "\n".join(lines) + "\n"


def _java_file(stem, targets, tests):
    lines = [f"// Generated by the ML testing framework web app. Run:  javac {stem}.java Test{stem}.java && "
             f"java Test{stem}", f"public class Test{stem} {{", "    static int passed = 0, failed = 0;",
             "    static void report(boolean ok, String what) { if (ok) passed++; else { failed++; "
             'System.out.println("FAIL  " + what); } }', "    public static void main(String[] args) {"]
    jt = {"int": "int", "float": "double", "bool": "boolean", "char": "char", "str": "String"}
    for fname, ts in tests.items():
        t = targets.get(fname)
        if t is None:
            continue
        f, owner = t.obj, (t.obj.class_name or stem)
        for x in ts:
            if x["expected"].startswith("error") or "prints" in x["expected"]:
                lines.append(f"        // {fname}({x['args']}) -> {x['expected']}: not checked here")
                continue
            try:
                case = t.parse_args(x["args"])
            except Exception:  # noqa: BLE001
                continue
            argv = []
            for p, v in zip(f.params, case):
                if p.type in ("int[]", "float[]"):
                    argv.append(f"new {'int' if p.type == 'int[]' else 'double'}[]{{{','.join(str(e) for e in v)}}}")
                else:
                    argv.append(_c_literal(p.type, v) + ("L" if p.type == "int" and abs(v) > 2**31 else ""))
            call_ = f"{owner}.{fname}({', '.join(argv)})"
            exp = x["expected"]
            what = json.dumps(f"{fname}({x['args']}) == {exp}")
            if f.ret == "float":
                cond = f"Math.abs({call_} - ({exp})) <= 1e-4 * (1 + Math.abs({exp}))"
            elif f.ret == "str":
                cond = f"{exp}.equals({call_})"
            else:
                cond = f"{call_} == {exp}"
            lines.append(f"        report({cond}, {what});")
    lines += ['        System.out.println(passed + " passed, " + failed + " failed");',
              "        if (failed > 0) System.exit(1);", "    }", "}"]
    return f"Test{stem}.java", "\n".join(lines) + "\n"
