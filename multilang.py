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
LANGUAGES = FRAMEWORK | POLYGLOT          # PicoLisp, Common Lisp and Prolog are not supported


@dataclass
class Block:
    language: str
    code: str
    origin: str                 # e.g. "page 1" or the file name
    path: Path | None = None    # where the block was saved


def _split_mixed(lines: list[str]) -> list[list[str]]:
    """Split a run of code lines where a new program in a different language starts."""
    start = re.compile(r"^\s*(#include|\(de\s|\(defun\s|import\s|from\s+\w+\s+import|def\s|"
                       r"(public\s+)?class\s|[a-z]\w*\s*\(.*\)\s*:-|%\s)")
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
    from popl_fix import _blocks, _docx_lines, _pdf_lines, _text_lines
    lines = _pdf_lines(path) if suffix == ".pdf" else _docx_lines(path) if suffix == ".docx" else _text_lines(path)
    out = []
    for block in _blocks(lines):
        for part in _split_mixed(block):
            while part and not part[0].strip():
                part = part[1:]
            code = "\n".join(part).rstrip() + "\n"
            lang = L.detect(code)
            if lang and len(code.strip().splitlines()) >= 2 or (lang and re.search(r"\(de\s|:-", code)):
                out.append(Block(lang, code, path.name))
    return _merge_same(out)


def _merge_same(blocks: list[Block]) -> list[Block]:
    """Consecutive blocks of the same language from a document (split by a heading) stay separate programs,
    except Prolog clauses, which belong to one program."""
    merged: list[Block] = []
    for b in blocks:
        if merged and b.language == merged[-1].language == "prolog":
            merged[-1].code += b.code
        else:
            merged.append(b)
    return merged


def save(blocks: list[Block], folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    ext = {"python": ".py", "picolisp": ".l", "commonlisp": ".l", "java": ".java", "c": ".c", "cpp": ".cpp",
           "prolog": ".pl"}
    for k, b in enumerate(blocks, 1):
        code = L.commonlisp_to_picolisp(b.code) if b.language == "commonlisp" else b.code
        if b.language == "java":
            m = re.search(r"\bclass\s+([A-Za-z_]\w*)", code)
            name = m.group(1) if m else f"Program{k}"
            target = folder / f"{name}.java"
        else:
            target = folder / f"program_{k:02d}{ext[b.language]}"
        target.write_text(code, encoding="utf-8")
        b.path = target
