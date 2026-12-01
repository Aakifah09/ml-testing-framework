"""Oracles and performance metrics for the POPL assignment checker (terminal only).

oracle_report(...)   after checking a submission: which oracle judged each answer and how
                     - specification oracle: expected answer worked out from the IDs (Q1, Q2, Q3)
                     - property oracle:      every prerequisite before its course (Q4, Q5)
                     - metamorphic oracle:   shuffle input.txt, the order must still be valid (Q4)
evaluate(...)        how good the checker itself is: plant many bugs (mutants) in correct reference answers,
                     run the checker and the fixer on each, and measure detection rate, false alarms,
                     precision / recall / F1, fix success and bug-line accuracy
complexity(...)      how fast the student's code is: growth of f(n) time and of the topological sort time
"""
from __future__ import annotations

import io
import random
import re
import subprocess
import sys
import tempfile
import time
from contextlib import redirect_stdout
from dataclasses import dataclass
from pathlib import Path

import popl_checker as pc
import popl_fix as pf

SHUFFLES = 5


# ============================================================================ oracles
def lisp_values(path: Path, ns) -> dict[int, object]:
    from mltest.programs.picolisp.interpreter import Interpreter
    from mltest.programs.picolisp.reader import read_all
    lisp, out = Interpreter(max_steps=5_000_000), {}
    with redirect_stdout(io.StringIO()):
        lisp.load_text(path.read_text(encoding="utf-8"), on_error=lambda f, e: None)
        for n in ns:
            try:
                out[n] = lisp.eval(read_all(f"(f {n})")[0])
            except Exception as exc:
                out[n] = type(exc).__name__
    return out


def topo_valid(path: Path, graph_text: str) -> bool:
    nodes, edges = pc.parse_graph(graph_text)
    try:
        p = subprocess.run([sys.executable, str(path)], input=graph_text, capture_output=True, text=True, timeout=30)
    except subprocess.TimeoutExpired:
        return False
    order = pc.parse_order(p.stdout, nodes)
    pos = {n: i for i, n in enumerate(order)}
    return (p.returncode == 0 and sorted(order) == sorted(nodes)
            and all(pos[u] < pos[v] for u, v in edges))


def metamorphic_q4(path: Path, graph: Path, k: int = SHUFFLES) -> tuple[int, int]:
    """Same graph, edges in a different order: a correct program must still give a valid order."""
    lines = [l for l in graph.read_text(encoding="utf-8").splitlines() if l.strip()]
    rng, passed = random.Random(7), 0
    for _ in range(k):
        rng.shuffle(lines)
        passed += topo_valid(path, "\n".join(lines) + "\n")
    return passed, k


def oracle_report(ids: list[str], folder: Path, results) -> None:
    pc.heading("ORACLES  (who decided PASS / FAIL, and on what evidence)")
    _, coeffs = pc.coefficients(ids)
    files = pc.pick_files(folder)
    status = {r.key: r.status for r in results}
    expected = {n: pc.recurrence(coeffs, n) for n in range(10)}
    print("  Q1  specification oracle: coefficients must be (ASCII sum % 4/7/8/9/10/6) + 1"
          f"  -> {status['q1']}")
    if files["q2"]:
        got = lisp_values(files["q2"], range(10))
        ok = sum(got[n] == expected[n] for n in expected)
        print(f"  Q2  specification oracle: {ok}/{len(expected)} values f(0..9) equal the recurrence worked out "
              f"from the IDs  -> {status['q2']}")
    print(f"  Q3  specification oracle: clauses compared with the recurrence"
          f" ({'run' if pc.shutil.which('swipl') else 'by reading'})  -> {status['q3']}")
    if files["q4"] and files["input"]:
        nodes, edges = pc.parse_graph(files["input"].read_text(encoding="utf-8"))
        p = subprocess.run([sys.executable, str(files["q4"])], input=files["input"].read_text(encoding="utf-8"),
                           capture_output=True, text=True, timeout=30)
        order = pc.parse_order(p.stdout, nodes)
        pos = {n: i for i, n in enumerate(order)}
        kept = sum(1 for u, v in edges if u in pos and v in pos and pos[u] < pos[v])
        print(f"  Q4  property oracle:      {kept}/{len(edges)} prerequisite edges respected "
              "(any valid order is accepted, no single 'right answer' needed)")
        m, k = metamorphic_q4(files["q4"], files["input"])
        print(f"      metamorphic oracle:   {m}/{k} shuffled versions of input.txt still give a valid order")
    print(f"  Q5  property oracle:      same edge check {'(run)' if pc.shutil.which('g++') else '(needs g++)'}"
          f"  -> {status['q5']}")


# ============================================================================ reference answers + mutants
def references(coeffs: dict) -> dict[str, str]:
    sys.path.insert(0, str(pc.ROOT / "examples" / "popl_assignment"))
    import make_test_docs as t
    k = coeffs
    q2 = (f"(de f (N)\n   (if (<= N 2)\n      (+ (* {k['A']} N N) (* {k['B']} N) {k['C']})\n"
          f"      (+ (* {k['D']} (f (- N 1))) {k['X']} (* {k['Y']} (f (- N 2)))) ) )\n")
    q3 = (f"f(N, R) :- N >= 0, N =< 2, R is {k['A']}*N*N + {k['B']}*N + {k['C']}.\n"
          f"f(N, R) :- N > 2, N1 is N - 1, N2 is N - 2,\n    f(N1, R1), f(N2, R2),\n"
          f"    R is {k['D']}*R1 + {k['X']} + {k['Y']}*R2.\n")
    return {"q1": t.Q1 + "\n", "q2": q2, "q3": q3, "q4": t.Q4 + "\n"}


@dataclass
class Mutant:
    key: str
    code: str
    line: int
    what: str


def _replace_on_line(code: str, line_no: int, old: str, new: str) -> str:
    lines = code.splitlines()
    lines[line_no - 1] = lines[line_no - 1].replace(old, new, 1)
    return "\n".join(lines) + "\n"


def mutants(ref: dict[str, str]) -> list[Mutant]:
    out: list[Mutant] = []
    # Q1: wrong modulus (+-1) or missing + 1 on each coefficient line
    for i, line in enumerate(ref["q1"].splitlines(), 1):
        m = re.search(r"%\s*(\d+)\s*\+\s*1", line)
        if m:
            mod = int(m.group(1))
            for new in (f"% {mod + 1} + 1", f"% {mod - 1} + 1", f"% {mod}"):
                out.append(Mutant("q1", _replace_on_line(ref["q1"], i, m.group(0), new), i, f"{m.group(0)} -> {new}"))
    # Q2: every number +-1, and the comparison changed
    for i, line in enumerate(ref["q2"].splitlines(), 1):
        for m in re.finditer(r"(?<=[\s(])\d+(?=[\s)])", line):
            for new in (int(m.group()) + 1, int(m.group()) - 1):
                if new < 0:
                    continue
                code = ref["q2"].splitlines()
                code[i - 1] = line[:m.start()] + str(new) + line[m.end():]
                out.append(Mutant("q2", "\n".join(code) + "\n", i, f"{m.group()} -> {new} on line {i}"))
        if "(<= N 2)" in line:
            for new in ("(< N 2)", "(>= N 2)", "(<= N 1)"):
                out.append(Mutant("q2", _replace_on_line(ref["q2"], i, "(<= N 2)", new), i, f"(<= N 2) -> {new}"))
    # Q3: each coefficient +-1, guard removed, base boundary changed
    for i, line in enumerate(ref["q3"].splitlines(), 1):
        if " is " in line and ("N*N" in line or "R1" in line):
            body = line.split(" is ", 1)
            for m in re.finditer(r"(?<![\w*])\d+(?=\*|\s*\+|\.)", body[1]):
                for new in (int(m.group()) + 1, int(m.group()) - 1):
                    if new < 0:
                        continue
                    nl = body[0] + " is " + body[1][:m.start()] + str(new) + body[1][m.end():]
                    code = ref["q3"].splitlines()
                    code[i - 1] = nl
                    out.append(Mutant("q3", "\n".join(code) + "\n", i, f"coefficient {m.group()} -> {new}"))
        if "N > 2, " in line:
            out.append(Mutant("q3", _replace_on_line(ref["q3"], i, "N > 2, ", ""), i, "N > 2 guard removed"))
        if "N =< 2" in line:
            out.append(Mutant("q3", _replace_on_line(ref["q3"], i, "N =< 2", "N < 2"), i, "N =< 2 -> N < 2"))
    # Q4: classic topological-sort mistakes
    q4_bugs = [("indegree[nxt] -= 1", "indegree[nxt] += 1"), ("if indegree[nxt] == 0:", "if indegree[nxt] <= 1:"),
               ("if indegree[n] == 0)", "if indegree[n] == 1)"), ("queue.popleft()", "queue.pop()"),
               ('" -->".join(order)', '" -->".join(order[::-1])'), ("indegree[v] += 1", "indegree[v] += 0"),
               ("order.append(node)", "order.insert(0, node)"), ("graph[u].append(v)", "graph[v].append(u)"),
               ("if len(parts) != 2:", "if len(parts) != 3:"), ("queue.append(nxt)", "order.append(nxt)")]
    for old, new in q4_bugs:
        for i, line in enumerate(ref["q4"].splitlines(), 1):
            if old in line:
                out.append(Mutant("q4", _replace_on_line(ref["q4"], i, old, new), i, f"{old} -> {new}"))
                break
    return out


# ============================================================================ evaluation
FILE = {"q1": "q1_coefficients.cpp", "q2": "q2_recurrence.l", "q3": "q3_recurrence.pro", "q4": "q4_topological.py"}


def _check(key: str, path: Path, coeffs: dict, graph: Path) -> tuple[str, str, pf.Fix | None]:
    check = {"q1": pc.check_q1, "q2": pc.check_q2, "q3": pc.check_q3, "q4": pc.check_q4}[key]
    args = (graph,) if key == "q4" else (coeffs,)
    buf = io.StringIO()
    with redirect_stdout(buf):
        status = check(path, *args)
        fix = None
        if status == pc.BAD:
            try:
                fix = {"q1": pf.fix_q1, "q2": pf.fix_q2, "q3": pf.fix_q3, "q4": pf.fix_topo_python}[key](path, *args)
            except Exception:
                fix = None
    return status, buf.getvalue(), fix


def _really_buggy(m: Mutant, path: Path, coeffs: dict, graph: Path) -> bool:
    """Ground truth: does the mutant actually behave wrongly? (Some edits change nothing: equivalent mutants.)"""
    if m.key == "q2":
        expected = {n: pc.recurrence(coeffs, n) for n in range(10)}
        got = lisp_values(path, range(10))
        return any(got[n] != expected[n] for n in expected)
    if m.key == "q4":
        text = graph.read_text(encoding="utf-8")
        return not topo_valid(path, text) or metamorphic_q4(path, graph)[0] < SHUFFLES
    return True                                    # Q1 / Q3: any change to the specified formula is a defect


def evaluate(ids: list[str]) -> None:
    pc.heading("PERFORMANCE METRICS: how good is the checker?  (planted-bug evaluation)")
    _, coeffs = pc.coefficients(ids)
    ref = references(coeffs)
    muts = mutants(ref)
    print(f"  Planting {len(muts)} bugs (mutants) in correct reference answers for these IDs, plus the 4 correct "
          "answers themselves.\n  For each one: run the checker (oracle), then the fixer; compare with the truth.\n")
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        graph = folder / "input.txt"
        graph.write_text("\n".join(l.replace(" --> ", " ") for l in _edges()) + "\n", encoding="utf-8")
        cases = [Mutant(k, code, 0, "correct reference") for k, code in ref.items()] + muts
        start = time.perf_counter()
        for n, m in enumerate(cases, 1):
            path = folder / FILE[m.key]
            path.write_text(m.code, encoding="utf-8")
            for old in folder.glob("*_fixed*"):
                old.unlink()
            truth = m.line > 0 and _really_buggy(m, path, coeffs, graph)
            status, report, fix = _check(m.key, path, coeffs, graph)
            flagged = status == pc.BAD
            meta_caught = False
            if m.key == "q4" and not flagged and truth:
                meta_caught = metamorphic_q4(path, graph)[0] < SHUFFLES
            pointed = {int(x) for x in re.findall(r", line (\d+):", report)}
            fix_lines = {c[0] for c in fix.changes} if fix else set()
            fixed_ok = bool(fix) and not fix.verified.startswith(("still", "partly"))
            rows.append(dict(q=m.key, truth=truth, flagged=flagged, meta=meta_caught, fixed=fixed_ok,
                             pointed=m.line in pointed | fix_lines, exact=m.line in fix_lines, what=m.what))
            print(f"\r  checked {n}/{len(cases)}", end="", flush=True)
        secs = time.perf_counter() - start
    print(f"\r  checked {len(cases)} cases in {secs:.1f} s" + " " * 20)
    _table(rows)


def _edges() -> list[str]:
    sys.path.insert(0, str(pc.ROOT / "examples" / "popl_assignment"))
    import make_test_docs as t
    return t.EDGES


def _table(rows: list[dict]) -> None:
    def stats(rs):
        tp = sum(r["truth"] and r["flagged"] for r in rs)
        fp = sum(not r["truth"] and r["flagged"] for r in rs)
        fn = sum(r["truth"] and not r["flagged"] for r in rs)
        tn = sum(not r["truth"] and not r["flagged"] for r in rs)
        meta = sum(r["meta"] for r in rs)
        prec = tp / (tp + fp) if tp + fp else 1.0
        rec = tp / (tp + fn) if tp + fn else 1.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        found = [r for r in rs if r["truth"] and r["flagged"]]
        fixed = sum(r["fixed"] for r in found)
        pointed = sum(r["pointed"] for r in found)
        return dict(bugs=tp + fn, equiv=sum(not r["truth"] for r in rs), tp=tp, fp=fp, fn=fn, tn=tn, meta=meta,
                    prec=prec, rec=rec, f1=f1, fixed=fixed, found=len(found), pointed=pointed)
    names = {"q1": "Q1 C++ coeff.", "q2": "Q2 PicoLisp", "q3": "Q3 Prolog", "q4": "Q4 Python topo"}
    print(f"\n  {'question':<15}{'real bugs':>10}{'found':>7}{'missed':>8}{'false alarms':>14}"
          f"{'precision':>11}{'recall':>8}{'F1':>6}{'fixed':>8}{'bug line':>10}")
    for key in names:
        s = stats([r for r in rows if r["q"] == key])
        print(f"  {names[key]:<15}{s['bugs']:>10}{s['tp']:>7}{s['fn']:>8}{s['fp']:>14}{s['prec']:>11.2f}"
              f"{s['rec']:>8.2f}{s['f1']:>6.2f}{s['fixed']:>5}/{s['found']:<3}{s['pointed']:>6}/{s['found']:<3}")
    s = stats(rows)
    print(f"  {'ALL':<15}{s['bugs']:>10}{s['tp']:>7}{s['fn']:>8}{s['fp']:>14}{s['prec']:>11.2f}"
          f"{s['rec']:>8.2f}{s['f1']:>6.2f}{s['fixed']:>5}/{s['found']:<3}{s['pointed']:>6}/{s['found']:<3}")
    print(f"\n  Detection rate (recall) ...... {s['rec'] * 100:.0f}%  ({s['tp']} of {s['bugs']} real bugs found)")
    print(f"  False alarms ................. {s['fp']} (correct or harmless code marked FAIL)")
    print(f"  Precision / F1 ............... {s['prec']:.2f} / {s['f1']:.2f}")
    print(f"  Fix success .................. {s['fixed'] / max(s['found'], 1) * 100:.0f}%  "
          f"({s['fixed']} of {s['found']} found bugs corrected and re-checked)")
    print(f"  Bug line pointed to .......... {s['pointed'] / max(s['found'], 1) * 100:.0f}%  "
          "(the planted line is in 'Look here' or in the correction)")
    print(f"  Equivalent mutants ........... {s['equiv'] - 4} (edits that change nothing, e.g. queue.pop instead of "
          "popleft still gives a valid order; not counted as bugs)")
    if s["meta"]:
        print(f"  Metamorphic oracle ........... caught {s['meta']} extra bug(s) the single-input check missed")
    missed = [r for r in rows if r["truth"] and not r["flagged"]]
    if missed:
        print("  Missed bugs: " + "; ".join(f"{r['q']}: {r['what']}" for r in missed[:6]))


# ============================================================================ complexity of the student's code
def complexity(folder: Path) -> None:
    pc.heading("PERFORMANCE METRICS: the student's code  (execution time and growth = Big-O)")
    files = pc.pick_files(folder)
    if files["q2"]:
        from mltest.programs.picolisp.interpreter import Interpreter
        from mltest.programs.picolisp.reader import read_all
        lisp = Interpreter(max_steps=10 ** 9)
        with redirect_stdout(io.StringIO()):
            lisp.load_text(files["q2"].read_text(encoding="utf-8"), on_error=lambda f, e: None)
        times = {}
        for n in (10, 12, 14, 16, 18):
            t = time.perf_counter()
            try:
                with redirect_stdout(io.StringIO()):
                    lisp.eval(read_all(f"(f {n})")[0])
            except Exception:
                break
            times[n] = time.perf_counter() - t
        if len(times) >= 3:
            ns = sorted(times)
            ratios = [times[b] / times[a] for a, b in zip(ns, ns[1:]) if times[a] > 0]
            avg = sum(ratios) / len(ratios)
            print("  Q2 PicoLisp f(n):  " + "  ".join(f"n={n}: {times[n] * 1000:.1f} ms" for n in ns))
            verdict = ("EXPONENTIAL, about O(1.6^n): each f(n) calls f(n-1) and f(n-2) again (no memoisation)"
                       if avg > 1.8 else "about LINEAR, O(n): values are reused (memoised / iterative)")
            print(f"      time grows x{avg:.1f} for every +2 in n  ->  {verdict}")
    if files["q4"]:
        print("  Q4 Python topological sort on random DAGs (V nodes, about 2V edges), start-up time removed:")

        def run(text: str) -> float:
            best = None
            for _ in range(2):                      # best of 2 runs, less noise
                t = time.perf_counter()
                subprocess.run([sys.executable, str(files["q4"])], input=text, capture_output=True, text=True,
                               timeout=300)
                best = min(best or 1e9, time.perf_counter() - t)
            return best
        startup = run("")
        rng, rows = random.Random(1), []
        for v in (10_000, 40_000, 160_000):
            edges = {(rng.randrange(i), i) for i in range(1, v) for _ in range(2)}
            text = "\n".join(f"N{a} N{b}" for a, b in edges) + "\n"
            rows.append((v, len(edges), max(run(text) - startup, 1e-6)))
        for v, e, t in rows:
            print(f"      V={v:<7} E={e:<7} work time {t * 1000:8.1f} ms")
        growth = rows[-1][2] / rows[-2][2]
        print(f"      4x more nodes and edges -> {growth:.1f}x more time  ->  "
              + ("about LINEAR, O(V + E), as expected for Kahn / DFS (quadratic would be ~16x)" if growth < 9 else
                 "faster than linear: look for list searches inside the loop (O(V^2))"))
    if not files["q2"] and not files["q4"]:
        print("  No PicoLisp or Python answer to time.")
