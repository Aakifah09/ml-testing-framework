"""Extract program code from external documents: PDF, Word, text/Markdown, Jupyter notebooks, HTML.

Lab manuals, assignments and reports often hold the code as part of a
document. This module finds the Python and PicoLisp programs in such a
document, repairs what the document format damaged, and saves each program as
an ordinary ``.py`` / ``.l`` file. Those files then go through the normal
pipeline (spec inference, equivalence classes, mutants, oracles).

Repairs applied:

* curly quotes, long dashes, the minus sign, non-breaking spaces, ligatures (``ﬁ``) -> plain ASCII
* page headers/footers repeated on many pages, and page numbers (``3``, ``Page 3 of 9``, ``- 3 -``)
* line numbers printed in front of code (``1  def f(x):``)
* PDF indentation, rebuilt from the x position of each line (PDF text has no leading spaces).
  If the code still does not parse, indentation is normalised to multiples of 4 and, as a
  last resort, reconstructed from the code itself (``:`` opens a block, ``return`` closes it)

Code in other languages (C, C++, Java) is recognised and reported as skipped.
Scanned PDFs (images without text) cannot be read: they need OCR first.
"""
from __future__ import annotations

import ast
import hashlib
import html.parser
import json
import logging
import re
import statistics
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

log = logging.getLogger("mltest.documents")

DOCUMENT_SUFFIXES = (".pdf", ".docx", ".txt", ".md", ".markdown", ".rst", ".ipynb", ".html", ".htm")

_REPLACEMENTS = {
    "“": '"', "”": '"', "„": '"', "″": '"', "‘": "'", "’": "'", "‚": "'",
    "′": "'", "´": "'", "`": "`", "–": "-", "—": "-", "−": "-", "‐": "-",
    "‑": "-", " ": " ", " ": " ", "​": "", "﻿": "", "ﬁ": "fi", "ﬂ": "fl",
    "ﬀ": "ff", "ﬃ": "ffi", "ﬄ": "ffl", "…": "...", "×": "*", "≤": "<=",
    "≥": ">=", "≠": "!=", "→": "->", "\t": "    ",
}
_PAGE_NUMBER = re.compile(r"^\s*(page\s*)?[-–(]?\s*\d{1,4}\s*[-–)]?\s*(of\s*\d+)?\s*$", re.I)
_PY_START = re.compile(r"^\s*(def\s+\w+\s*\(|class\s+\w+|import\s+\w|from\s+[\w.]+\s+import\s|@\w)")
_PY_CODE = re.compile(
    r"^\s*(def |class |import |from |if |elif |else\s*:|for |while |return\b|try\s*:|except\b|finally\s*:|with |"
    r"print\s*\(|pass\b|break\b|continue\b|raise\b|yield\b|global |nonlocal |assert |lambda\b|@|#|\w+\s*\(.*\)\s*$|"
    r"[\w.\[\], ]+\s*([+\-*/%]|//|\*\*)?=(?!=)|[\])}]+\s*$)")
_OTHER_LANGUAGE = re.compile(r"#include\s*<|public\s+static\s+void|System\.out\.print|int\s+main\s*\(|printf\s*\(|"
                             r"cout\s*<<|scanf\s*\(|std::|console\.log\(|function\s+\w+\s*\(")
_BLOCK_OPENERS = ("def ", "class ", "if ", "elif ", "else", "for ", "while ", "try", "except", "finally", "with ")


@dataclass
class Line:
    text: str
    page: int = 1
    x0: float | None = None       # PDF: horizontal position of the first character
    char_width: float | None = None


@dataclass
class ExtractedProgram:
    language: str                 # "python" or "picolisp"
    code: str
    page: int
    path: Path | None = None
    notes: list[str] = field(default_factory=list)


@dataclass
class ExtractionReport:
    document: Path
    programs: list[ExtractedProgram] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)

    def summary(self) -> str:
        parts = [f"{self.document.name}: {len(self.programs)} program(s) extracted"]
        parts += [f"  - {p.language} from page {p.page} -> {p.path}" + (f" ({'; '.join(p.notes)})" if p.notes else "")
                  for p in self.programs]
        parts += [f"  ! {s}" for s in self.skipped]
        return "\n".join(parts)


def clean(text: str) -> str:
    for bad, good in _REPLACEMENTS.items():
        text = text.replace(bad, good)
    return text.rstrip()


# --------------------------------------------------------------------------- readers

def _read_pdf(path: Path) -> list[Line]:
    lines: list[Line] = []
    try:
        import pdfplumber
    except ImportError:
        pdfplumber = None
    if pdfplumber is not None:
        with pdfplumber.open(path) as pdf:
            for number, page in enumerate(pdf.pages, 1):
                chars = [c for c in page.chars if c.get("text", "").strip()]
                width = statistics.median([c["x1"] - c["x0"] for c in chars]) if chars else None
                for row in page.extract_text_lines(layout=False, strip=False, return_chars=True):
                    lines.append(Line(clean(row["text"]), number, row.get("x0"), width))
        return lines
    try:  # fallback: plain text without positions
        from pypdf import PdfReader
    except ImportError:
        raise ImportError("reading PDFs needs pdfplumber or pypdf: pip install pdfplumber") from None
    for number, page in enumerate(PdfReader(str(path)).pages, 1):
        for text in (page.extract_text(extraction_mode="layout") or "").splitlines():
            lines.append(Line(clean(text), number))
    return lines


def _read_docx(path: Path) -> list[Line]:
    try:
        import docx
    except ImportError:
        raise ImportError("reading .docx files needs python-docx: pip install python-docx") from None
    document = docx.Document(str(path))
    lines: list[Line] = []
    page = 1

    def add_paragraph(paragraph) -> None:
        nonlocal page
        indent = paragraph.paragraph_format.left_indent
        extra = " " * int(round(indent.pt / 9)) if indent is not None and indent.pt and indent.pt > 0 else ""
        text = paragraph.text
        w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        if any(br.get(w + "type") == "page" for br in paragraph._p.iter(w + "br")):
            page += 1
        for part in text.split("\n"):
            lines.append(Line(clean(extra + part), page))

    body = document.element.body
    for child in body.iterchildren():
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            add_paragraph(docx.text.paragraph.Paragraph(child, document))
        elif tag == "tbl":  # code is often pasted into a one-cell table
            table = docx.table.Table(child, document)
            for row in table.rows:
                for cell in row.cells:
                    for paragraph in cell.paragraphs:
                        add_paragraph(paragraph)
                    lines.append(Line("", page))
    return lines


def _read_text(path: Path) -> list[Line]:
    text = path.read_text(encoding="utf-8", errors="replace")
    return [Line(clean(t), 1) for t in text.splitlines()]


class _HTMLCode(html.parser.HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.depth = 0
        self.blocks: list[str] = []
        self.text: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag == "pre":
            self.depth += 1
            self.blocks.append("")
        elif tag in ("br", "p", "div", "li"):
            self.text.append("\n")

    def handle_endtag(self, tag):
        if tag == "pre" and self.depth:
            self.depth -= 1

    def handle_data(self, data):
        if self.depth:
            self.blocks[-1] += data
        self.text.append(data)


# --------------------------------------------------------------------------- cleanup

def _drop_page_furniture(lines: list[Line]) -> list[Line]:
    """Remove page numbers and headers/footers repeated on many pages."""
    pages = {line.page for line in lines}
    repeated: set[str] = set()
    if len(pages) >= 3:
        seen = Counter()
        for page in pages:
            for key in {re.sub(r"\d+", "#", line.text.strip()) for line in lines if line.page == page}:
                seen[key] += 1
        repeated = {key for key, count in seen.items() if key and count >= max(3, len(pages) // 2)}
    kept = []
    for line in lines:
        stripped = line.text.strip()
        if stripped and (_PAGE_NUMBER.match(stripped) or re.sub(r"\d+", "#", stripped) in repeated):
            continue
        kept.append(line)
    return kept


_NUMBERED = re.compile(r"^(\s*)(\d{1,4})[.:)]?(?=\s|$)")


def _strip_numbered_runs(lines: list[Line]) -> list[Line]:
    """Remove printed line numbers from runs of >= 3 consecutively numbered lines, anywhere in the document."""
    out = list(lines)
    i = 0
    while i < len(out):
        run, expected, j = [], None, i
        while j < len(out):
            m = _NUMBERED.match(out[j].text)
            if m and (expected is None or int(m.group(2)) == expected):
                run.append(j)
                expected = int(m.group(2)) + 1
                j += 1
            elif not out[j].text.strip() and run:
                j += 1
            else:
                break
        if len(run) >= 3:
            for k in run:
                line = out[k]
                m = _NUMBERED.match(line.text)
                rest = line.text[m.end():]
                rest = rest[1:] if rest.startswith(" ") else rest  # the separator after the number
                # in a PDF the x position was the number's, so the code's own indentation is unknown
                out[k] = Line(rest, line.page, None, line.char_width)
            i = j
        else:
            i += 1
    return out


def _strip_line_numbers(block: list[Line]) -> list[Line]:
    """``1 def f(x):`` / ``2.     return x`` -> code without the printed line numbers."""
    numbered = [re.match(r"^(\s*)(\d{1,4})[.:)]?(\s|$)", line.text) for line in block if line.text.strip()]
    if not numbered or sum(m is not None for m in numbered) < 0.8 * len(numbered):
        return block
    values = [int(m.group(2)) for m in numbered if m]
    if sum(b > a for a, b in zip(values, values[1:])) < 0.8 * (len(values) - 1):
        return block
    out = []
    for line in block:
        m = re.match(r"^(\s*)(\d{1,4})[.:)]?( ?)", line.text)
        text = line.text[m.end():] if m else line.text
        # keep the indentation after the number when it is real text (docx/txt)
        out.append(Line(text, line.page, None if m else line.x0, line.char_width))
    return out


# --------------------------------------------------------------------------- Python

def _looks_like_python(text: str) -> bool:
    s = text.strip()
    if not s:
        return True
    if _PY_CODE.match(text):
        # "Enter the number: 5" or "Output = 25 units." are prose, not code
        if re.match(r"^[A-Z][a-z]+( [a-z]+){3,}", s) and not re.search(r"[()\[\]=:]\s*$", s):
            return False
        return True
    if text[:1].isspace() and re.search(r"[=():\[\]]|^\s+\w+$", text):
        return True
    return False


def _indent_from_pdf(block: list[Line]) -> list[str]:
    positions = [line.x0 for line in block if line.text.strip() and line.x0 is not None]
    if not positions:
        return [line.text for line in block]
    width = next((line.char_width for line in block if line.char_width), None) or 5.0
    left = min(positions)
    out = []
    for line in block:
        if line.x0 is None or not line.text.strip():
            out.append(line.text)
        else:
            columns = int(round((line.x0 - left) / width))
            out.append(" " * columns + line.text.lstrip())
    return out


def _parses(code: str) -> bool:
    try:
        ast.parse(code)
        return True
    except (SyntaxError, ValueError):
        return False


def _normalise_indent(lines: list[str]) -> list[str]:
    """Map the distinct indentation widths to 0, 4, 8, ... in increasing order."""
    widths = sorted({len(l) - len(l.lstrip()) for l in lines if l.strip()})
    level = {w: i for i, w in enumerate(widths)}
    return [("    " * level[len(l) - len(l.lstrip())] + l.lstrip()) if l.strip() else "" for l in lines]


def _reconstruct_indent(lines: list[str]) -> list[str]:
    """Last resort: rebuild indentation from the code (':' opens a block, return/break/pass close one)."""
    out: list[str] = []
    stack: list[tuple[str, int]] = []   # (opening keyword, its level)
    level = 0
    for raw in lines:
        s = raw.strip()
        if not s:
            out.append("")
            continue
        word = re.match(r"\w+", s).group(0) if re.match(r"\w+", s) else ""
        if word in ("elif", "else", "except", "finally"):
            partners = {"elif": ("if", "elif"), "else": ("if", "elif", "for", "while", "try", "except"),
                        "except": ("try", "except"), "finally": ("try", "except", "else")}[word]
            while stack and stack[-1][0] not in partners:
                stack.pop()
            level = stack.pop()[1] if stack else 0
        elif word in ("def", "class") or s.startswith("@"):
            while stack and stack[-1][0] != "class":
                stack.pop()
            level = stack[-1][1] + 1 if stack else 0
            if word == "def" and not stack:
                level = 0
        out.append("    " * level + s)
        if s.endswith(":") and not s.startswith("#"):
            stack.append((word, level))
            level += 1
        elif word in ("return", "break", "continue", "pass", "raise") and stack:
            level = max(0, level - 1)  # the block ends; its opener stays on the stack for a later elif/else
    return out


def _space_definitions(code: str) -> str:
    """A blank line before each top-level def/class (PDF text loses empty lines)."""
    out: list[str] = []
    for line in code.splitlines():
        if re.match(r"(def|class|@)\b", line) and out and out[-1].strip() and not out[-1].startswith("@"):
            out += ["", ""]
        out.append(line)
    return "\n".join(out) + "\n"


def _repair_python(block: list[Line]) -> tuple[str | None, list[str]]:
    block = _strip_line_numbers(block)
    has_positions = any(line.x0 is not None for line in block)
    candidates = []
    base = _indent_from_pdf(block) if has_positions else [line.text for line in block]
    candidates.append(("", base))
    candidates.append(("indentation normalised", _normalise_indent(base)))
    candidates.append(("indentation reconstructed from the code - please check", _reconstruct_indent(base)))
    for note, lines in candidates:
        lines = _trim(lines)
        code = "\n".join(lines).strip("\n") + "\n"
        # drop trailing lines one by one if the block swallowed a bit of prose
        for cut in range(0, min(4, len(lines))):
            attempt = "\n".join(lines[: len(lines) - cut]).strip("\n") + "\n"
            if attempt.strip() and _parses(attempt):
                attempt = _space_definitions(attempt)
                notes = [note] if note else []
                if cut:
                    notes.append(f"dropped {cut} trailing non-code line(s)")
                return attempt, notes
        del code
    return None, []


def _trim(lines: list[str]) -> list[str]:
    while lines and not lines[0].strip():
        lines = lines[1:]
    while lines and not lines[-1].strip():
        lines = lines[:-1]
    if lines:  # the first line must not be indented
        first = len(lines[0]) - len(lines[0].lstrip())
        if first:
            lines = [l[first:] if l[:first].isspace() else l.lstrip() for l in lines]
    return lines


def _python_blocks(lines: list[Line]) -> list[list[Line]]:
    """Maximal runs of code-like lines that contain at least one statement typical of a program."""
    blocks: list[list[Line]] = []
    current: list[Line] = []
    blank_run = 0
    for line in lines:
        if _looks_like_python(line.text) and not _OTHER_LANGUAGE.search(line.text):
            if not line.text.strip():
                blank_run += 1
                if blank_run > 3 and current:
                    blocks.append(current)
                    current = []
                elif current:
                    current.append(line)
                continue
            blank_run = 0
            current.append(line)
        else:
            if current:
                blocks.append(current)
            current, blank_run = [], 0
    if current:
        blocks.append(current)
    keep = []
    for block in blocks:
        code_lines = [l.text for l in block if l.text.strip()]
        program_like = any(_PY_START.match(t) for t in code_lines) or (
            len(code_lines) >= 2 and any(re.search(r"\binput\s*\(|\bprint\s*\(", t) for t in code_lines)
            and any(re.search(r"=|:\s*$", t) for t in code_lines))
        if program_like:
            keep.append(block)
    return keep


# --------------------------------------------------------------------------- PicoLisp

def _lisp_forms(text: str) -> list[tuple[str, int, int]]:
    """Balanced ``(de ...)`` / ``(setq ...)`` forms with their first and last line (1-based)."""
    forms = []
    for match in re.finditer(r"(?m)^[ \t]*\((de|setq|default)\s", text):
        start = match.start(0) + match.group(0).index("(")
        depth, i, in_string = 0, start, False
        while i < len(text):
            c = text[i]
            if in_string:
                if c == "\\":
                    i += 1
                elif c == '"':
                    in_string = False
            elif c == '"':
                in_string = True
            elif c == "#" and (i == 0 or text[i - 1] in " \t\n("):
                end = text.find("\n", i)
                i = len(text) if end < 0 else end
                continue
            elif c in "([":
                depth += 1
            elif c in ")]":
                depth -= 1
                if depth == 0:
                    first = text.count("\n", 0, start) + 1
                    forms.append((text[start:i + 1], first, first + text.count("\n", start, i)))
                    break
            i += 1
    return forms


# --------------------------------------------------------------------------- driver

def _fenced_blocks(text: str) -> list[tuple[str, str]]:
    """Markdown ```lang ... ``` blocks as (language tag, code)."""
    return [(m.group(1).lower(), m.group(2)) for m in re.finditer(r"```[ \t]*([\w+-]*)[^\n]*\n(.*?)```", text, re.S)]


def _language_of(tag: str, code: str) -> str | None:
    if tag in ("python", "py", "python3", "ipython"):
        return "python"
    if tag in ("lisp", "picolisp", "l", "pil", "scheme", "clojure"):
        return "picolisp"
    if tag:
        return None if tag not in ("", "text", "code") else _guess_language(code)
    return _guess_language(code)


def _guess_language(code: str) -> str | None:
    if _OTHER_LANGUAGE.search(code):
        return None
    if re.search(r"(?m)^\s*\((de|setq)\s", code):
        return "picolisp"
    if re.search(r"(?m)^\s*(def |import |from \w+ import|print\(|\w+\s*=)", code):
        return "python"
    return None


def read_document(path: Path) -> tuple[list[Line], list[tuple[str, str]]]:
    """Lines of text plus explicitly marked code blocks (notebook cells, fences, <pre>)."""
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return _read_pdf(path), []
    if suffix == ".docx":
        return _read_docx(path), []
    if suffix == ".ipynb":
        notebook = json.loads(path.read_text(encoding="utf-8"))
        language = notebook.get("metadata", {}).get("kernelspec", {}).get("language", "python")
        cells = []
        for cell in notebook.get("cells", []):
            if cell.get("cell_type") == "code":
                source = "".join(cell.get("source", []))
                source = "\n".join(l for l in source.splitlines() if not l.lstrip().startswith(("%", "!")))
                cells.append((language, clean(source)))
        return [], cells
    if suffix in (".html", ".htm"):
        parser = _HTMLCode()
        parser.feed(path.read_text(encoding="utf-8", errors="replace"))
        import html as html_module
        blocks = [("", clean(html_module.unescape(b))) for b in parser.blocks]
        text = html_module.unescape("".join(parser.text))
        return ([] if blocks else [Line(clean(t)) for t in text.splitlines()]), blocks
    lines = _read_text(path)
    fences = _fenced_blocks("\n".join(l.text for l in lines))
    return ([] if fences else lines), fences


def extract_programs(path: str | Path, out_dir: str | Path) -> ExtractionReport:
    """Find the programs in a document and write each one to ``out_dir`` as a .py / .l file."""
    path = Path(path)
    report = ExtractionReport(path)
    lines, marked = read_document(path)
    if path.suffix.lower() == ".pdf" and not any(line.text.strip() for line in lines):
        report.skipped.append("no text in the PDF (scanned image?) - run OCR first")
        return report

    python_parts: list[tuple[str, int, list[str]]] = []
    lisp_parts: list[tuple[str, int]] = []

    if marked:
        notebook_cells = [code for tag, code in marked if path.suffix.lower() == ".ipynb"]
        if notebook_cells:  # one module, cells in order, like running the notebook
            python_parts.append(("\n\n".join(notebook_cells) + "\n", 1, []))
            if not _parses(python_parts[-1][0]):
                python_parts.pop()
                for k, code in enumerate(notebook_cells, 1):
                    if _parses(code):
                        python_parts.append((code + "\n", k, []))
                    else:
                        report.skipped.append(f"cell {k}: not valid Python")
        else:
            for k, (tag, code) in enumerate(marked, 1):
                language = _language_of(tag, code)
                if language == "python":
                    repaired, notes = _repair_python([Line(t) for t in code.splitlines()])
                    if repaired:
                        python_parts.append((repaired, k, notes))
                    else:
                        report.skipped.append(f"code block {k}: Python that does not parse")
                elif language == "picolisp":
                    lisp_parts += [(form, k) for form, _, _ in _lisp_forms(code)]
                elif code.strip():
                    report.skipped.append(f"code block {k}: language not supported ({tag or 'unknown'})")
    else:
        lines = _strip_numbered_runs(_drop_page_furniture(lines))
        text = "\n".join(line.text for line in lines)
        # PicoLisp forms keep their layout: rebuild PDF indentation from x positions, page by page
        lisp_text = "\n".join(text for page in dict.fromkeys(l.page for l in lines)
                               for text in _indent_from_pdf([l for l in lines if l.page == page]))
        pages = [line.page for line in lines]
        lisp_lines: set[int] = set()
        import textwrap
        layout = lisp_text.splitlines()
        for form, first, last in _lisp_forms(lisp_text):
            prefix = layout[first - 1][: len(layout[first - 1]) - len(layout[first - 1].lstrip())]
            lisp_parts.append((textwrap.dedent(prefix + form), pages[min(first, len(pages)) - 1] if pages else 1))
            lisp_lines.update(range(first - 1, last))  # 0-based indexes into lines
        python_lines = [line if i not in lisp_lines else Line("", line.page) for i, line in enumerate(lines)]
        for block in _python_blocks(python_lines):
            if _OTHER_LANGUAGE.search("\n".join(l.text for l in block)):
                continue
            repaired, notes = _repair_python(block)
            if repaired:
                python_parts.append((repaired, block[0].page, notes))
            else:
                first = next((l.text.strip() for l in block if l.text.strip()), "")
                report.skipped.append(f"page {block[0].page}: code starting '{first[:40]}' does not parse as Python")
        others = sum(1 for line in lines if _OTHER_LANGUAGE.search(line.text))
        if others:
            report.skipped.append(f"{others} line(s) of C/C++/Java/JavaScript code ignored (only Python and PicoLisp)")

    folder = Path(out_dir) / _safe_stem(path)
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("*"):
        if old.suffix in (".py", ".l") and old.is_file():
            old.unlink()
    seen: set[str] = set()
    for k, (code, page, notes) in enumerate(python_parts, 1):
        if code in seen:
            continue
        seen.add(code)
        file = folder / f"program_{k:02d}_p{page}.py"
        header = f"# Extracted by mltest from {path.name}, page {page}\n"
        file.write_text(header + code, encoding="utf-8")
        report.programs.append(ExtractedProgram("python", code, page, file, notes))
    if lisp_parts:
        file = folder / "programs.l"
        file.write_text(f"# Extracted by mltest from {path.name}\n\n"
                        + "\n\n".join(form for form, _ in lisp_parts) + "\n", encoding="utf-8")
        report.programs.append(ExtractedProgram("picolisp", "\n\n".join(f for f, _ in lisp_parts),
                                                lisp_parts[0][1], file))
    if not report.programs and not report.skipped:
        report.skipped.append("no Python or PicoLisp code found")
    return report


def _safe_stem(path: Path) -> str:
    stem = re.sub(r"[^\w.-]+", "_", path.stem).strip("_") or "document"
    digest = hashlib.md5(str(path.resolve()).encode()).hexdigest()[:6]
    return f"{stem}_{digest}"


def is_document(path: str | Path) -> bool:
    return Path(path).suffix.lower() in DOCUMENT_SUFFIXES


def iter_documents(paths: Iterable[str | Path]) -> Iterable[Path]:
    for p in map(Path, paths):
        if p.is_dir():
            yield from (f for f in sorted(p.rglob("*")) if f.is_file() and is_document(f))
        elif is_document(p):
            yield p
