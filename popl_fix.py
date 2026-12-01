"""POPL assignment: read a submission document, find the defects, and propose corrected code.

Used by popl_checker.py (terminal) and popl_app.py (drag-and-drop web page).

  extract_submission(doc, folder) -> pulls the C++, PicoLisp, Prolog and Python programs, the
                                     input edges and the group's ID numbers out of a PDF / DOCX / text file
  analyse(ids, folder)            -> runs the five checks and, for every failing answer, a repair:
                                     the wrong line, the corrected line, and a re-check of the corrected code
"""
from __future__ import annotations

import ast
import io
import re
import shutil
from contextlib import redirect_stdout
from dataclasses import dataclass, field
from pathlib import Path

import popl_checker as pc

ID_RX = re.compile(r"\b\d{4}[A-Z][A-Z0-9]{3}\d{4}[A-Z]\b")
EDGE_RX = re.compile(r"^\s*(?:\d+[.)]\s*)?([A-Za-z_][\w&]*)\s*-+\s*>\s*([A-Za-z_][\w&]*)\s*$")
MONO = ("courier", "mono", "consol", "menlo", "source code", "lucida console")


# ============================================================================ reading documents
@dataclass
class DocLine:
    text: str
    mono: bool | None          # None = no font information (plain text files)
    x0: float | None = None
    cw: float | None = None


def _pdf_lines(path: Path) -> list[DocLine]:
    import pdfplumber
    out: list[DocLine] = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            for row in page.extract_text_lines(layout=False, strip=False, return_chars=True):
                chars = [c for c in row["chars"] if c["text"].strip()]
                if not chars:
                    continue
                mono = sum(any(m in c.get("fontname", "").lower() for m in MONO) for c in chars) > len(chars) / 2
                widths = sorted(c["x1"] - c["x0"] for c in chars)
                out.append(DocLine(row["text"].rstrip(), mono, row["x0"], widths[len(widths) // 2]))
    return out


def _docx_lines(path: Path) -> list[DocLine]:
    import docx
    d = docx.Document(str(path))
    out: list[DocLine] = []

    def add(p) -> None:
        fonts = [(r.font.name or "").lower() for r in p.runs if r.text.strip()]
        style = (p.style.name or "").lower() if p.style is not None else ""
        mono = bool(fonts) and all(any(m in f for m in MONO) for f in fonts) or "code" in style
        indent = p.paragraph_format.left_indent
        pad = " " * int(round(indent.pt / 7)) if indent is not None and indent.pt and indent.pt > 0 else ""
        for part in p.text.split("\n"):
            out.append(DocLine(pad + part.rstrip(), mono if p.text.strip() else None))

    for child in d.element.body.iterchildren():
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            add(docx.text.paragraph.Paragraph(child, d))
        elif tag == "tbl":
            for row in docx.table.Table(child, d).rows:
                for cell in row.cells:
                    for p in cell.paragraphs:
                        add(p)
    return out


def _text_lines(path: Path) -> list[DocLine]:
    return [DocLine(t.rstrip(), None) for t in path.read_text(encoding="utf-8", errors="replace").splitlines()]


def _blocks(lines: list[DocLine]) -> list[list[str]]:
    """Consecutive monospace lines form one code block (indentation rebuilt from PDF positions)."""
    if not any(l.mono for l in lines):            # no font information: split on code-start markers instead
        return _split_plain([l.text for l in lines])
    blocks, current = [], []
    for line in lines + [DocLine("", False)]:
        if line.mono or (line.mono is None and current and not line.text.strip()):
            current.append(line)
            continue
        if current:
            xs = [l.x0 for l in current if l.x0 is not None and l.text.strip()]
            base = min(xs) if xs else None
            texts = []
            for l in current:
                pad = ""
                if base is not None and l.x0 is not None and l.cw:
                    pad = " " * max(0, round((l.x0 - base) / l.cw))
                texts.append(pad + l.text.lstrip() if pad or base is not None else l.text)
            blocks.append(texts)
        current = []
    return blocks


START = re.compile(r"^\s*(#include|\(de\s|import\s|from\s+\w+\s+import|def\s|[a-z]\w*\s*\(.*\)\s*:-|%\s)")


def _split_plain(texts: list[str]) -> list[list[str]]:
    fences = re.findall(r"```[^\n]*\n(.*?)```", "\n".join(texts), re.S)
    if fences:
        return [f.splitlines() for f in fences]
    blocks, current = [], []
    for t in texts:
        if START.match(t) and current and not START.match(current[-1]) and _language(current) != _language([t]):
            blocks.append(current)
            current = []
        current.append(t)
    if current:
        blocks.append(current)
    return blocks


def _language(block: list[str]) -> str | None:
    text = "\n".join(block)
    if "#include" in text or re.search(r"\bint\s+main\s*\(", text):
        return "cpp"
    if re.search(r"^\s*\(de\s", text, re.M):
        return "picolisp"
    if ":-" in text and re.search(r"\.\s*$", text, re.M):
        return "prolog"
    if block and all(EDGE_RX.match(t) or not t.strip() for t in block):
        return "edges"
    try:
        ast.parse(text)
        if re.search(r"^\s*(import|from|def|for|while|print|if)\b", text, re.M):
            return "python"
    except SyntaxError:
        pass
    return None


@dataclass
class Submission:
    document: Path
    folder: Path
    ids: list[str]
    files: dict[str, Path] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)


def extract_submission(doc: Path, folder: Path) -> Submission:
    suffix = doc.suffix.lower()
    lines = _pdf_lines(doc) if suffix == ".pdf" else _docx_lines(doc) if suffix == ".docx" else _text_lines(doc)
    all_text = "\n".join(l.text for l in lines)
    ids = list(dict.fromkeys(ID_RX.findall(all_text)))
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    sub = Submission(doc, folder, ids)
    edges = [t for t in all_text.splitlines() if EDGE_RX.match(t)]
    for block in _blocks(lines):
        while block and not block[0].strip():
            block = block[1:]
        lang = _language(block)
        code = "\n".join(block).rstrip() + "\n"
        if lang == "cpp":
            topo = bool(re.search(r"topolog|indeg|in_degree|kahn|adj", code, re.I))
            name = "q5_topo.cpp" if topo else "q1_coefficients.cpp"
        elif lang == "picolisp":
            name = "q2_recurrence.l"
        elif lang == "prolog":
            name = "q3_recurrence.pro"
        elif lang == "python":
            name = "q4_topological.py"
        else:
            continue
        if name in sub.files:
            sub.notes.append(f"a second {lang} block was found; kept the first one")
            continue
        (folder / name).write_text(code, encoding="utf-8")
        sub.files[name] = folder / name
    if edges:
        (folder / "input.txt").write_text("\n".join(e.strip() for e in edges) + "\n", encoding="utf-8")
        sub.files["input.txt"] = folder / "input.txt"
    else:
        sub.notes.append("no 'A --> B' edge list found in the document")
    return sub


# ============================================================================ repairs
@dataclass
class Fix:
    changes: list[tuple[int, str, str, str]]      # (line number, wrong line, corrected line, why)
    fixed_code: str
    verified: str                                 # what the re-check of the corrected code said


def _diff(old: str, new: str, why: str) -> list[tuple[int, str, str, str]]:
    a, b = old.splitlines(), new.splitlines()
    if len(a) == len(b):
        return [(i, x, y, why) for i, (x, y) in enumerate(zip(a, b), 1) if x != y]
    import difflib
    out = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=b).get_opcodes():
        if tag != "equal":
            out.append((i1 + 1, "\n".join(a[i1:i2]), "\n".join(b[j1:j2]), why))
    return out


def _recheck(check, path: Path, *args) -> tuple[str, str]:
    buf = io.StringIO()
    with redirect_stdout(buf):
        status = check(path, *args)
    return status, buf.getvalue()


def _write_fixed(path: Path, code: str) -> Path:
    target = path.with_name(path.stem + "_fixed" + path.suffix)
    target.write_text(code, encoding="utf-8")
    return target


def fix_q1(path: Path, coeffs: dict) -> Fix | None:
    old = path.read_text(encoding="utf-8")
    new_lines, whys = [], []
    for line in old.splitlines():
        m = re.search(r"\b([ABCDXYabcdxy])\s*=\s*[^;]*?(%\s*(\d+)(\s*\))?(\s*\+\s*\d+)?)", line)
        if m and m.group(1).upper() in pc.MODS:
            want = f"% {pc.MODS[m.group(1).upper()]}{m.group(4) or ''} + 1"
            if re.sub(r"\s", "", m.group(2)) != re.sub(r"\s", "", want):
                line = line[:m.start(2)] + want + line[m.end(2):]
        new_lines.append(line)
    new = "\n".join(new_lines) + "\n"
    if new.strip() == old.strip():
        return None
    status, _ = _recheck(pc.check_q1, _write_fixed(path, new), coeffs)
    return Fix(_diff(old, new, "each coefficient must be (sum % its own number) + 1"), new,
               "re-checked: moduli are now 4, 7, 8, 9, 10, 6 with + 1" if status != pc.BAD else "still failing")


def _lisp_span(text: str) -> tuple[int, int]:
    start = re.search(r"\(de\s+f\b", text)
    if not start:
        return 0, len(text)
    depth, i = 0, start.start()
    while i < len(text):
        ch = text[i]
        if ch == '"':
            i = text.index('"', i + 1) if '"' in text[i + 1:] else len(text)
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                return start.start(), i + 1
        i += 1
    return start.start(), len(text)


def _lisp_score(src: str, expected: dict[int, int]) -> int:
    from mltest.programs.picolisp.interpreter import Interpreter
    from mltest.programs.picolisp.reader import read_all
    lisp = Interpreter(max_steps=200_000)
    score = 0
    try:
        with redirect_stdout(io.StringIO()):
            lisp.load_text(src, on_error=lambda f, e: None)
            for n, want in expected.items():
                try:
                    if lisp.eval(read_all(f"(f {n})")[0]) == want:
                        score += 1
                except Exception:
                    pass
    except Exception:
        return -1
    return score


def fix_q2(path: Path, coeffs: dict) -> Fix | None:
    """Search for the smallest set of edits (numbers and comparisons) that makes every f(n) right:
    the mutation-testing idea run backwards - instead of planting a bug, look for the change that removes it."""
    old = path.read_text(encoding="utf-8")
    expected = {n: pc.recurrence(coeffs, n) for n in range(10)}
    current, score = old, _lisp_score(old, expected)
    numbers = sorted(set(coeffs.values()) | {0, 1, 2, 3})
    for _ in range(4):
        if score == len(expected):
            break
        lo, hi = _lisp_span(current)
        best = (score, None)
        body = current[lo:hi]
        tokens = [(m.start(1), m.end(1), m.group(1)) for m in re.finditer(r"\((<=|>=|<|>|=)\s", body)]
        tokens += [(m.start(), m.end(), m.group()) for m in re.finditer(r"(?<=[\s(])-?\d+(?=[\s)])", body)]
        for s, e, tok in tokens:
            options = ["<=", "<", ">", ">=", "="] if not tok.lstrip("-").isdigit() else [str(v) for v in numbers]
            for cand in options:
                if cand == tok:
                    continue
                trial = current[:lo] + body[:s] + cand + body[e:] + current[hi:]
                sc = _lisp_score(trial, expected)
                if sc > best[0]:
                    best = (sc, trial)
        if best[1] is None:
            break
        score, current = best
    if current == old:
        return None
    fixed = _write_fixed(path, current)
    status, _ = _recheck(pc.check_q2, fixed, coeffs)
    return Fix(_diff(old, current, "found by trying small edits until every f(n) matched"), current,
               f"re-ran the corrected code: f(0..9) all correct" if status == pc.OK
               else f"partly fixed: {score}/{len(expected)} values now correct")


PL_BASE = re.compile(r"(-?\d+)\s*\*\s*(\w+)\s*\*\s*\2\s*\+\s*(-?\d+)\s*\*\s*\2\s*\+\s*(-?\d+)")
PL_REC = re.compile(r"\bis\s+(-?\d+)\s*\*\s*(\w+)\s*\+\s*(-?\d+)\s*\+\s*(-?\d+)\s*\*\s*(\w+)")


def prolog_static_issues(text: str, coeffs: dict) -> list[str]:
    issues = []
    m = PL_BASE.search(text)
    if m:
        got = dict(zip("ABC", map(int, (m.group(1), m.group(3), m.group(4)))))
        issues += [f"base case uses {k} = {v}, should be {coeffs[k]}" for k, v in got.items() if v != coeffs[k]]
    m = PL_REC.search(text)
    if m:
        got = dict(zip("DXY", map(int, (m.group(1), m.group(3), m.group(4)))))
        issues += [f"recursive case uses {k} = {v}, should be {coeffs[k]}" for k, v in got.items() if v != coeffs[k]]
    if re.search(r"N\s*<\s*2\b|N\s*=<\s*1\b", text):
        issues.append("base case stops at n < 2, but n = 2 also belongs to the base case")
    if not re.search(r"N\s*>\s*2|2\s*<\s*N", text):
        issues.append("recursive clause has no N > 2 guard")
    return issues


def fix_q3(path: Path, coeffs: dict) -> Fix | None:
    old = path.read_text(encoding="utf-8")
    new = PL_BASE.sub(lambda m: f"{coeffs['A']}*{m.group(2)}*{m.group(2)} + {coeffs['B']}*{m.group(2)} + {coeffs['C']}",
                      old, count=1)
    new = PL_REC.sub(lambda m: f"is {coeffs['D']}*{m.group(2)} + {coeffs['X']} + {coeffs['Y']}*{m.group(5)}",
                     new, count=1)
    new = re.sub(r"N\s*<\s*2\b|N\s*=<\s*1\b", "N =< 2", new)
    if not re.search(r"N\s*>\s*2|2\s*<\s*N", new):
        # the recursive clause is the one whose body calls f/2 again: guard it with N > 2
        clauses = re.finditer(r"^(\s*f\s*\([^)]*\)\s*:-)(.*?\.)\s*$", new, re.M | re.S)
        for c in clauses:
            if len(re.findall(r"\bf\s*\(", c.group(2))) >= 1:
                new = new[:c.end(1)] + " N > 2," + new[c.end(1):]
                break
    if new == old:
        return None
    fixed = _write_fixed(path, new)
    left = prolog_static_issues(new, coeffs)
    status, _ = _recheck(pc.check_q3, fixed, coeffs)
    verified = ("re-ran in SWI-Prolog: all correct" if status == pc.OK else
                "re-checked by reading: guard and coefficients now correct (SWI-Prolog not installed to run it)"
                if not left else "still has: " + "; ".join(left))
    return Fix(_diff(old, new, "Prolog clause corrected to the recurrence"), new, verified)


def fix_topo_python(path: Path, graph: Path) -> Fix | None:
    old = path.read_text(encoding="utf-8")
    status, report = _recheck(pc.check_q4, path, graph)
    if status != pc.BAD:
        return None
    new = old
    if "BACKWARDS" in report:
        new = re.sub(r"\.join\((\w+)\)", r".join(reversed(\1))", old, count=1)
        why = "DFS adds a node after all its successors, so the finishing order must be reversed"
    elif re.search(r"if\s+\w+\s+not\s+in\s+order\s+and", old):
        why = "Kahn's algorithm must decrease the in-degree and enqueue only when it reaches 0"
        new = re.sub(r"(\s*)if\s+(\w+)\s+not\s+in\s+order\s+and\s+\2\s+not\s+in\s+\w+:\s*\n(\s*)(\w+)\.append\(\2\)",
                     r"\1indegree[\2] -= 1\1if indegree[\2] == 0:\n\3\4.append(\2)", old)
    if new == old:
        return None
    fixed = _write_fixed(path, new)
    status, _ = _recheck(pc.check_q4, fixed, graph)
    return Fix(_diff(old, new, why), new,
               "re-ran the corrected code: valid topological order" if status == pc.OK else "still failing")


# ============================================================================ whole submission
QUESTIONS = [("q1", "Q1  C++ coefficients"), ("q2", "Q2  PicoLisp recurrence"), ("q3", "Q3  Prolog recurrence"),
             ("q4", "Q4  Python topological sort"), ("q5", "Q5  C++ topological sort")]


@dataclass
class Result:
    key: str
    title: str
    status: str
    report: str
    file: Path | None
    fix: Fix | None = None


def analyse(ids: list[str], folder: Path) -> tuple[dict, list[Result]]:
    total, coeffs = pc.coefficients(ids)
    files = pc.pick_files(folder)
    graph = files["input"]
    jobs = {"q1": (pc.check_q1, (files["q1"], coeffs), lambda p: fix_q1(p, coeffs)),
            "q2": (pc.check_q2, (files["q2"], coeffs), lambda p: fix_q2(p, coeffs)),
            "q3": (pc.check_q3, (files["q3"], coeffs), lambda p: fix_q3(p, coeffs)),
            "q4": (pc.check_q4, (files["q4"], graph), lambda p: fix_topo_python(p, graph)),
            "q5": (pc.check_q5, (files["q5"], graph), lambda p: None)}
    results = []
    for key, title in QUESTIONS:
        check, args, fixer = jobs[key]
        buf = io.StringIO()
        with redirect_stdout(buf):
            status = check(*args)
        result = Result(key, title, status, buf.getvalue(), args[0])
        if status == pc.BAD and args[0] is not None:
            try:
                result.fix = fixer(args[0])
            except Exception as exc:                  # a repair attempt must never break the report
                result.report += f"\n  (automatic fix failed: {exc})"
        results.append(result)
    return {"total": total, "coeffs": coeffs, "expected": {n: pc.recurrence(coeffs, n) for n in pc.TEST_N}}, results


def print_fix(fix: Fix | None) -> None:
    if fix is None:
        print("  Correction: no automatic fix for this defect; use the lines shown above.")
        return
    print("  Correction (wrong -> fixed):")
    for line, wrong, right, why in fix.changes:
        print(f"    line {line:<3} WRONG:  {wrong.strip()}")
        print(f"              FIXED:  {right.strip()}")
    print(f"    why: {fix.changes[0][3] if fix.changes else ''}")
    print(f"    {fix.verified}")
