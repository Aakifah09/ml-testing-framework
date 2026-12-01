"""POPL assignment checker (BPDC 2026): tests a group's five programs and points at the bug lines.

    python popl_checker.py --ids 2023A7PS0001U 2023A7PS0002U --dir examples\\popl_assignment\\group999
    python popl_checker.py "Group 12 submission.pdf"     # a whole submission document (PDF / DOCX / TXT)
    python popl_checker.py --demo          # runs the correct and the buggy sample groups
    add --metrics to any of these for the planted-bug evaluation and Big-O timing

What it checks
  Q1 C++        coefficients A,B,C,D,X,Y = (sum of ASCII of all ID characters) % 4/7/8/9/10/6 + 1
  Q2 PicoLisp   (de f (N) ...)  f(n) = A n^2 + B n + C for n <= 2, D f(n-1) + X + Y f(n-2) for n > 2
  Q3 SWI-Prolog f(N, Result)    same recurrence
  Q4 Python     topological sort, reads input.txt via <, writes the order via >
  Q5 C++        topological sort, same input
For each one it works out the expected answer itself, runs the program (when the language is available),
compares, says which part is wrong (base case, recursive case, which coefficient, which edge),
and shows the source line(s) to look at, plus the execution time.
"""
from __future__ import annotations

import argparse
import io
import re
import shutil
import subprocess
import sys
import tempfile
import time
from contextlib import redirect_stdout
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TEST_N = [0, 1, 2, 4, 7, 9]
MODS = {"A": 4, "B": 7, "C": 8, "D": 9, "X": 10, "Y": 6}
METRICS = False                     # set by --metrics
OK, BAD, SKIP, READ_OK = "PASS", "FAIL", "NOT RUN", "OK (read)"


# ----------------------------------------------------------------------------- helpers
def heading(text: str) -> None:
    print("\n" + "=" * 78 + f"\n{text}\n" + "=" * 78)


def show_lines(path: Path, numbers: list[int], why: str) -> None:
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    print(f"  Look here ({why}):")
    for n in sorted(set(numbers)):
        if 1 <= n <= len(lines):
            print(f"    {path.name}, line {n}:  {lines[n - 1].strip()}")


def find_lines(path: Path, pattern: str) -> list[int]:
    rx = re.compile(pattern)
    return [i for i, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1)
            if rx.search(line)]


def timed(command: list[str], stdin: str | None = None, cwd: Path | None = None) -> tuple[str, str, float, int]:
    start = time.perf_counter()
    p = subprocess.run(command, input=stdin, capture_output=True, text=True, cwd=cwd, timeout=60)
    return p.stdout, p.stderr, time.perf_counter() - start, p.returncode


def numbers_in(text: str) -> list[int]:
    return [int(v) for v in re.findall(r"-?\d+", text)]


# ----------------------------------------------------------------------------- expected answers
def coefficients(ids: list[str]) -> tuple[int, dict[str, int]]:
    total = sum(ord(ch) for i in ids for ch in i)
    return total, {k: total % m + 1 for k, m in MODS.items()}


def recurrence(c: dict[str, int], n: int, memo: dict | None = None) -> int:
    memo = {} if memo is None else memo
    if n <= 2:
        return c["A"] * n * n + c["B"] * n + c["C"]
    if n not in memo:
        memo[n] = c["D"] * recurrence(c, n - 1, memo) + c["X"] + c["Y"] * recurrence(c, n - 2, memo)
    return memo[n]


def infer_coefficients(f: dict[int, int]) -> dict[str, Fraction] | None:
    """Work backwards from a program's outputs f(0..5) to the A,B,C,D,X,Y it must be using."""
    if not all(k in f for k in range(6)):
        return None
    C = Fraction(f[0])
    # f(1) = A + B + C ; f(2) = 4A + 2B + C
    A = (Fraction(f[2]) - 2 * f[1] + C) / 2
    B = Fraction(f[1]) - A - C
    # f(n) = D f(n-1) + X + Y f(n-2) for n = 3, 4, 5  -> solve 3x3 by Cramer's rule
    rows = [(Fraction(f[n - 1]), Fraction(1), Fraction(f[n - 2]), Fraction(f[n])) for n in (3, 4, 5)]

    def det(m):
        return (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
                + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))
    m = [r[:3] for r in rows]
    d = det(m)
    if d == 0:
        return {"A": A, "B": B, "C": C}
    solved = []
    for col in range(3):
        mc = [list(r[:3]) for r in rows]
        for i, r in enumerate(rows):
            mc[i][col] = r[3]
        solved.append(det(mc) / d)
    return {"A": A, "B": B, "C": C, "D": solved[0], "X": solved[1], "Y": solved[2]}


def fmt(v) -> str:
    return str(v.numerator) if isinstance(v, Fraction) and v.denominator == 1 else str(v)


# ----------------------------------------------------------------------------- Q1 C++ coefficients
def check_q1(path: Path | None, coeffs: dict[str, int]) -> str:
    heading("Q1  C++  coefficients A, B, C, D, X, Y")
    if path is None:
        print("  No C++ coefficients file found.")
        return SKIP
    print(f"  File: {path.name}")
    # static check: each coefficient must use its own modulus and + 1
    found = {int(m) for m in re.findall(r"%\s*(\d+)", path.read_text(encoding="utf-8", errors="replace"))}
    missing = [f"{k} needs % {m}" for k, m in MODS.items() if m not in found]
    extra = sorted(found - set(MODS.values()))
    if missing or extra:
        print("  Reading the code: the moduli are not 4, 7, 8, 9, 10, 6.")
        if missing:
            print("    missing: " + ", ".join(missing))
        if extra:
            print("    unexpected modulus: " + ", ".join(f"% {e}" for e in extra))
            show_lines(path, find_lines(path, r"%\s*(" + "|".join(map(str, extra)) + r")\b"), "wrong modulus")
    bad_plus = [n for n in find_lines(path, r"%\s*\d+") if not re.search(r"%\s*\d+\s*\)?\s*\+\s*1",
                                                                     path.read_text(encoding="utf-8").splitlines()[n - 1])]
    if bad_plus:
        show_lines(path, bad_plus, "modulus without '+ 1'")
    compiler = shutil.which("g++")
    if not compiler:
        print("  g++ is not installed here, so the program was only read, not run (it runs on the Linux server).")
        return BAD if (missing or extra or bad_plus) else READ_OK
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "q1"
        out, err, _, code = timed([compiler, str(path), "-o", str(exe)])
        if code:
            print("  Compile error:\n" + err)
            return BAD
        out, err, secs, code = timed([str(exe)])
    print(f"  Program output: {out.strip()!r}   (execution time {secs * 1000:.1f} ms)")
    got = numbers_in(out)[-6:]
    want = list(coeffs.values())
    if got == want:
        print("  All six coefficients are correct.")
        return OK
    for k, g, w in zip(MODS, got, want):
        if g != w:
            print(f"    {k}: program printed {g}, expected {w}")
    return BAD


# ----------------------------------------------------------------------------- Q2 / Q3 recurrence
def report_recurrence(path: Path, got: dict[int, int | str], coeffs: dict[str, int], call: str,
                      secs: float) -> str:
    expected = {n: recurrence(coeffs, n) for n in got}
    print(f"  {'n':>3}  {'expected':>14}  {'program':>14}")
    for n in sorted(got):
        mark = "" if got[n] == expected[n] else "   <-- wrong"
        print(f"  {n:>3}  {expected[n]:>14}  {str(got[n]):>14}{mark}")
    print(f"  Execution time: {secs * 1000:.1f} ms")
    wrong = [n for n in got if got[n] != expected[n]]
    if not wrong:
        print("  Correct for every test input.")
        return OK
    first = min(wrong)
    text = path.read_text(encoding="utf-8", errors="replace").splitlines()
    rec_lines = find_lines(path, call)
    if first <= 2:
        print(f"  First wrong value is f({first}): the BASE CASE (A n^2 + B n + C, n = 0, 1, 2) is wrong,")
        print("  or the n <= 2 test sends that n to the recursive case.")
        base = [i for i in range(1, len(text) + 1) if re.search(r"[<>]=?|\*", text[i - 1]) and i not in rec_lines
                and not re.match(r"\s*[#%;/]", text[i - 1])]
        show_lines(path, base, "base case / condition")
    else:
        print(f"  f(0), f(1), f(2) are right; first wrong value is f({first}): the RECURSIVE CASE is wrong.")
        show_lines(path, rec_lines, "recursive case")
    ints = {n: v for n, v in got.items() if isinstance(v, int)}
    inferred = infer_coefficients(ints)
    if first > 2 and inferred and all(v.denominator == 1 for v in inferred.values()):
        diffs = [f"{k} = {fmt(v)} (should be {coeffs[k]})" for k, v in inferred.items() if v != coeffs[k]]
        if diffs:
            print("  Working backwards from the outputs, the program behaves as if: " + ", ".join(diffs))
    return BAD


def check_q2(path: Path | None, coeffs: dict[str, int]) -> str:
    heading("Q2  PicoLisp  (de f (N) ...)")
    if path is None:
        print("  No PicoLisp (.l) file found.")
        return SKIP
    print(f"  File: {path.name}   (run with the framework's built-in PicoLisp interpreter)")
    from mltest.programs.picolisp.interpreter import Interpreter
    from mltest.programs.picolisp.reader import read_all
    lisp = Interpreter(max_steps=50_000_000)
    with redirect_stdout(io.StringIO()):
        try:
            lisp.load_text(path.read_text(encoding="utf-8"), on_error=lambda form, exc: None)
        except Exception as exc:
            print(f"  Could not load the file: {exc}")
            return BAD
    got: dict[int, int | str] = {}
    start = time.perf_counter()
    for n in sorted(set(TEST_N) | set(range(6))):
        try:
            with redirect_stdout(io.StringIO()):
                got[n] = lisp.eval(read_all(f"(f {n})")[0])
        except Exception as exc:
            got[n] = f"error: {type(exc).__name__}"
    return report_recurrence(path, got, coeffs, r"\(f\s+\(", time.perf_counter() - start)


def check_q3(path: Path | None, coeffs: dict[str, int]) -> str:
    heading("Q3  SWI-Prolog  f(N, Result)")
    if path is None:
        print("  No Prolog (.pro / .pl) file found.")
        return SKIP
    print(f"  File: {path.name}")
    text = path.read_text(encoding="utf-8", errors="replace")
    static_bug = not re.search(r"N\s*>\s*2|2\s*<\s*N", text)
    if static_bug:
        print("  Reading the code: no 'N > 2' guard found on the recursive clause;")
        print("  without it, f(0..2) can also match the recursive clause and give extra or wrong answers.")
    from popl_fix import prolog_static_issues
    issues = [i for i in prolog_static_issues(text, coeffs) if "guard" not in i]
    for issue in issues:
        print("  Reading the code: " + issue)
    static_bug = static_bug or bool(issues)
    prolog = shutil.which("swipl") or shutil.which("pl")
    if not prolog:
        print("  SWI-Prolog is not installed here, so the program was only read, not run (it runs on the Linux server).")
        show_lines(path, find_lines(path, r"^\s*f\s*\("), "the f/2 clauses")
        return BAD if static_bug else READ_OK
    ns = sorted(set(TEST_N) | set(range(6)))
    goal = f"forall(member(N,{ns}),(catch((f(N,R)->true;R=no),_,R=error),write(R),nl)),halt"
    out, err, secs, _ = timed([prolog, "-q", "-g", goal, str(path)])
    values = out.split()
    got = {n: (int(v) if re.fullmatch(r"-?\d+", v) else v) for n, v in zip(ns, values)}
    return report_recurrence(path, got, coeffs, r"f\s*\(\s*N\d|f\s*\(\s*N1|f\s*\(\s*N2|is\s+N\s*-", secs)


# ----------------------------------------------------------------------------- Q4 / Q5 topological sort
def parse_graph(text: str) -> tuple[list[str], list[tuple[str, str]]]:
    nodes, edges = [], []
    for line in text.splitlines():
        line = re.sub(r"^\s*\d+[.)]\s*", "", line).strip()
        if not line or line.startswith("#"):
            continue
        parts = re.split(r"\s*-+\s*>\s*|\s*->\s*|[\s,]+", line)
        parts = [p for p in parts if p]
        if len(parts) == 2:
            edges.append((parts[0], parts[1]))
        for p in parts[:2] if len(parts) == 2 else (parts if len(parts) == 1 else []):
            if p not in nodes:
                nodes.append(p)
    for u, v in edges:
        for p in (u, v):
            if p not in nodes:
                nodes.append(p)
    return nodes, edges


def parse_order(output: str, nodes: list[str]) -> list[str]:
    arrow_lines = [l for l in output.splitlines() if "->" in l]
    if arrow_lines:
        return [p for p in re.split(r"\s*-+\s*>\s*", arrow_lines[-1].split(":")[-1].strip()) if p]
    known = set(nodes)
    return [t for t in re.findall(r"[A-Za-z_][\w&]*", output) if t in known]


def report_topo(path: Path, output: str, nodes: list[str], edges: list[tuple[str, str]], secs: float) -> str:
    order = parse_order(output, nodes)
    print(f"  Program output order: {' --> '.join(order) if order else '(nothing recognised)'}")
    print(f"  Execution time: {secs * 1000:.1f} ms")
    problems = []
    missing = [n for n in nodes if n not in order]
    dupes = sorted({n for n in order if order.count(n) > 1})
    unknown = [n for n in order if n not in nodes]
    if missing:
        problems.append("missing nodes: " + ", ".join(missing))
    if dupes:
        problems.append("nodes printed twice: " + ", ".join(dupes))
    if unknown:
        problems.append("unknown names: " + ", ".join(unknown))
    pos = {n: i for i, n in enumerate(order)}
    broken = [(u, v) for u, v in edges if u in pos and v in pos and pos[u] > pos[v]]
    for u, v in broken[:5]:
        problems.append(f"edge {u} --> {v} broken: {v} comes before its prerequisite {u}")
    if len(broken) > 5:
        problems.append(f"... and {len(broken) - 5} more broken edges ({len(broken)} of {len(edges)} in total)")
    rpos = {n: i for i, n in enumerate(reversed(order))}
    if broken and all(rpos[u] < rpos[v] for u, v in edges if u in rpos and v in rpos):
        problems.append("the order is exactly BACKWARDS: reversed, it is valid. In DFS, the finishing order "
                        "must be reversed before printing")
    print(f"  Graph: {len(nodes)} nodes, {len(edges)} edges "
          f"({'meets' if len(nodes) >= 10 and len(edges) >= 17 else 'BELOW'} the minimum 10 nodes / 17 edges)")
    if not problems:
        print("  Valid topological order: every prerequisite comes before its course.")
        return OK
    for p in problems:
        print("    - " + p)
    if broken or missing:
        hint = r"indeg|in_deg|indegree|visited|stack|queue|append|push|pop|insert"
        show_lines(path, find_lines(path, hint), "in-degree / queue / visited logic")
    return BAD


def check_q4(path: Path | None, graph_file: Path | None) -> str:
    heading("Q4  Python  topological sort   (python3 prog.py < input.txt > output.txt)")
    if path is None or graph_file is None:
        print("  Need a Python file and input.txt.")
        return SKIP
    print(f"  File: {path.name}   input: {graph_file.name}")
    nodes, edges = parse_graph(graph_file.read_text(encoding="utf-8"))
    out, err, secs, code = timed([sys.executable, str(path)], stdin=graph_file.read_text(encoding="utf-8"))
    if code:
        tb = re.findall(r'File ".*?", line (\d+)', err)
        print("  The program crashed:\n    " + (err.strip().splitlines() or ["?"])[-1])
        if tb:
            show_lines(path, [int(tb[-1])], "crash")
        return BAD
    return report_topo(path, out, nodes, edges, secs)


def check_q5(path: Path | None, graph_file: Path | None) -> str:
    heading("Q5  C++  topological sort   (./prog < input.txt > output.txt)")
    if path is None or graph_file is None:
        print("  Need a C++ topological sort file and input.txt (only for 3-member groups).")
        return SKIP
    print(f"  File: {path.name}")
    compiler = shutil.which("g++")
    if not compiler:
        print("  g++ is not installed here, so the program was only read, not run (it runs on the Linux server).")
        if not find_lines(path, r"indeg|in_deg|indegree|visited"):
            print("  Reading the code: no in-degree (Kahn) or visited (DFS) bookkeeping found.")
            return BAD
        print("  Reading the code: Kahn / DFS bookkeeping present.")
        return READ_OK
    nodes, edges = parse_graph(graph_file.read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / "q5"
        _, err, _, code = timed([compiler, str(path), "-o", str(exe)])
        if code:
            print("  Compile error:\n" + err)
            return BAD
        out, err, secs, _ = timed([str(exe)], stdin=graph_file.read_text(encoding="utf-8"))
    return report_topo(path, out, nodes, edges, secs)


# ----------------------------------------------------------------------------- driver
def pick_files(folder: Path) -> dict[str, Path | None]:
    files = {"q1": None, "q2": None, "q3": None, "q4": None, "q5": None, "input": None}
    for f in sorted(folder.iterdir()):
        if f.stem.endswith("_fixed"):          # corrected copies written by the fixer are not the submission
            continue
        ext, text = f.suffix.lower(), f.read_text(encoding="utf-8", errors="replace") if f.is_file() else ""
        topo = bool(re.search(r"topolog|indeg|in_degree|kahn|adj", text, re.I))
        if ext == ".cpp":
            files["q5" if topo else "q1"] = f
        elif ext == ".l":
            files["q2"] = f
        elif ext in (".pro", ".pl"):
            files["q3"] = f
        elif ext == ".py":
            files["q4"] = f
        elif ext == ".txt" and f.name.lower().startswith("input"):
            files["input"] = f
    return files


def check_group(ids: list[str], folder: Path) -> list[str]:
    from popl_fix import analyse, print_fix
    total, coeffs = coefficients(ids)
    heading(f"Group folder: {folder}")
    print(f"  ID numbers: {', '.join(ids)}")
    print(f"  Sum of ASCII values of all ID characters = {total}")
    for k, m in MODS.items():
        print(f"    {k} = {total} % {m:<2} + 1 = {coeffs[k]}")
    print("  Expected recurrence outputs: " + ", ".join(f"f({n})={recurrence(coeffs, n)}" for n in TEST_N))
    _, results = analyse(ids, folder)
    for r in results:
        print(r.report, end="")
        if r.status == BAD:
            print_fix(r.fix)
    heading("Summary")
    for r in results:
        extra = ("   -> corrected version: " + r.fix.verified) if r.fix else ""
        print(f"  {r.title:<30} {r.status}{extra}")
    print(f"\n  Corrected files are saved next to the originals as *_fixed.*  ({folder})")
    from popl_metrics import complexity, evaluate, oracle_report
    oracle_report(ids, folder, results)
    if METRICS:
        complexity(folder)
        evaluate(ids)
    return [r.status for r in results]


def check_document(doc: Path, ids: list[str] | None) -> list[str]:
    from popl_fix import extract_submission
    folder = ROOT / "results" / "popl" / doc.stem
    sub = extract_submission(doc, folder)
    heading(f"Document: {doc.name}")
    print(f"  Programs found: {', '.join(sorted(sub.files)) or 'none'}")
    for note in sub.notes:
        print("  note: " + note)
    ids = ids or sub.ids
    if not ids:
        print("  No ID numbers found in the document: give them with --ids.")
        return [BAD]
    print(f"  ID numbers {'given' if ids is not sub.ids else 'read from the document'}: {', '.join(ids)}")
    return check_group(ids, folder)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("document", nargs="?", type=Path, help="submission document (.pdf, .docx, .txt, .md)")
    ap.add_argument("--ids", nargs="+", help="ID numbers of all group members (read from the document if omitted)")
    ap.add_argument("--dir", type=Path, help="folder with the group's program files and input.txt")
    ap.add_argument("--metrics", action="store_true",
                    help="also measure the checker on planted bugs and the time complexity of the code")
    ap.add_argument("--demo", action="store_true", help="check the two sample groups")
    a = ap.parse_args(argv)
    global METRICS
    METRICS = a.metrics
    if a.demo:
        base = ROOT / "examples" / "popl_assignment"
        ids = (base / "ids.txt").read_text().split()
        for group in ("group999_correct", "group998_buggy"):
            check_group(ids, base / group)
        return 0
    for given in (a.document, a.dir):
        if given is not None and not given.exists():
            print(f"Not found: {given}\nCheck the path. Tip: drag the file from File Explorer into this window "
                  "to paste its full path, and keep the quotes around it.")
            return 1
    if a.document:
        results = check_document(a.document, a.ids)
        return 1 if BAD in results else 0
    if not a.ids or not a.dir:
        ap.error("give a document, or --ids and --dir, or --demo")
    results = check_group(a.ids, a.dir)
    return 1 if BAD in results else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
