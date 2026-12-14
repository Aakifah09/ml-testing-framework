"""Finds code in Python, Java, C and C++ inside documents or source files,
and runs the multi-language engine on the Java, C and C++ functions.

Used by console_app.py and the web app. Python code goes to the main framework;
Java, C and C++ go to mltest.programs.polyglot.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from mltest.programs.polyglot import languages as L

DOCS = {".pdf", ".docx", ".txt", ".md", ".html", ".htm", ".ipynb"}
FRAMEWORK = {"python"}
POLYGLOT = {"java", "c", "cpp"}
LANGUAGES = FRAMEWORK | POLYGLOT


# ============================================================================ reading documents
MONO = ("courier", "mono", "consol", "menlo", "source code", "lucida console")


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


START = re.compile(r"^\s*(#include|import\s|from\s+\w+\s+import|def\s|(public\s+)?class\s)")


def _split_plain(texts: list[str]) -> list[list[str]]:
    fences = re.findall(r"```[^\n]*\n(.*?)```", "\n".join(texts), re.S)
    if fences:
        return [f.splitlines() for f in fences]
    blocks, current = [], []
    for t in texts:
        if START.match(t) and current and not START.match(current[-1]) \
                and L.detect("\n".join(current)) != L.detect(t):
            blocks.append(current)
            current = []
        current.append(t)
    if current:
        blocks.append(current)
    return blocks


@dataclass
class Block:
    language: str
    code: str
    origin: str                 # e.g. "page 1" or the file name
    path: Path | None = None    # where the block was saved


def _split_mixed(lines: list[str]) -> list[list[str]]:
    """Split a run of code lines where a new program in a different language starts."""
    start = START
    blocks, cur = [], []
    for line in lines:
        if start.match(line) and cur and L.detect("\n".join(cur)) not in (None, L.detect(line + "\n" + line)):
            if not start.match(cur[-1]):
                blocks.append(cur)
                cur = []
        cur.append(line)
    if cur:
        blocks.append(cur)
    return blocks


def find_code(path: Path) -> list[Block]:
    """Java / C / C++ blocks from this module's scanner; Python from mltest.programs.documents, which also repairs
    PDF indentation, printed line numbers, page headers and curly quotes (and keeps a block only if it parses)."""
    blocks = [b for b in _find_code(path) if b.language in LANGUAGES]
    if path.suffix.lower() not in DOCS:
        return blocks
    import tempfile
    from mltest.programs.documents import extract_programs
    report = extract_programs(path, tempfile.mkdtemp(prefix="mltest_extract_"))
    python = [Block("python", p.code, f"{path.name}, page {p.page}" if p.page else path.name)
              for p in report.programs if p.language == "python"]
    return [b for b in blocks if b.language != "python"] + python


def _find_code(path: Path) -> list[Block]:
    suffix = path.suffix.lower()
    if suffix in L.EXTENSIONS:
        lang = L.EXTENSIONS[suffix]
        return [Block(lang, path.read_text(encoding="utf-8", errors="replace"), path.name, path)]
    if suffix == ".ipynb" or suffix in (".html", ".htm"):
        from mltest.programs.documents import read_document
        _, marked = read_document(path)
        out = []
        for tag, code in marked:
            lang = L.detect(code)
            if lang:
                out.append(Block(lang, code, path.name))
        return out
    lines = _pdf_lines(path) if suffix == ".pdf" else _docx_lines(path) if suffix == ".docx" else _text_lines(path)
    out = []
    for block in _blocks(lines):
        for part in _split_mixed(block):
            while part and not part[0].strip():
                part = part[1:]
            code = "\n".join(part).rstrip() + "\n"
            lang = L.detect(code)
            if lang and len(code.strip().splitlines()) >= 2:
                out.append(Block(lang, code, path.name))
    return _merge_same(out)


def _merge_same(blocks: list[Block]) -> list[Block]:
    """Consecutive blocks of the same language from a document (split by a heading) stay separate programs."""
    return list(blocks)


def save(blocks: list[Block], folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    ext = {"python": ".py", "java": ".java", "c": ".c", "cpp": ".cpp"}
    for k, b in enumerate(blocks, 1):
        code = b.code
        if b.language == "java":
            m = re.search(r"\bclass\s+([A-Za-z_]\w*)", code)
            name = m.group(1) if m else f"Program{k}"
            target = folder / f"{name}.java"
        else:
            target = folder / f"program_{k:02d}{ext[b.language]}"
        target.write_text(code, encoding="utf-8")
        b.path = target
