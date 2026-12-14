"""Language detection and function signatures for Java, C and C++ (Python is handled by the main
framework).

A Func describes one testable function: its parameters with simple types, its return type, where it is
in the source, and (for C arrays) which parameter carries the array length.
Supported parameter types: int, float, bool, char, str, int[] and float[].
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

LANG_NAMES = {"python": "Python", "java": "Java", "c": "C", "cpp": "C++"}
EXTENSIONS = {".py": "python", ".java": "java", ".c": "c", ".h": "c", ".cpp": "cpp", ".cc": "cpp", ".cxx": "cpp",
              ".hpp": "cpp"}


@dataclass
class Param:
    name: str
    type: str                     # int, float, bool, char, str, int[], float[]


@dataclass
class Func:
    language: str
    name: str
    params: list[Param]
    ret: str                      # a param type, or void / any
    source: str                   # the whole source text the function lives in
    start: int                    # offset of the header
    body_start: int               # offset of the opening brace (C-like) or first statement
    end: int                      # offset after the closing brace
    line: int                     # 1-based line of the header
    class_name: str | None = None
    size_params: dict[str, str] = field(default_factory=dict)    # array param -> length param (C)
    skipped: str | None = None    # reason when the function cannot be tested

    @property
    def text(self) -> str:
        return self.source[self.start:self.end]

    @property
    def body(self) -> str:
        return self.source[self.body_start:self.end]

    def signature(self) -> str:
        shown = [f"{p.name}: {p.type}" for p in self.params if p.name not in self.size_params.values()]
        return f"{self.name}({', '.join(shown)}) -> {self.ret}"


# ============================================================================ detection
def detect(code: str) -> str | None:
    if re.search(r"\bclass\s+\w+", code) and re.search(r"System\.out|public\s+static|String\[\]|\bstatic\s+\w+", code) \
            and "#include" not in code:
        return "java"
    if re.search(r"#include\s*<(iostream|vector|string|algorithm|map|set|cmath|bits/stdc\+\+\.h)>|std::|\bcout\b|"
                 r"using\s+namespace\s+std", code):
        return "cpp"
    if "#include" in code or re.search(r"^\s*(int|void|double|float|char|long)\s+\w+\s*\([^;]*\)\s*\{", code, re.M):
        if not re.search(r"^\s*(def|import)\s", code, re.M):
            return "c"
    try:
        import ast
        ast.parse(code)
        if re.search(r"^\s*(def|import|from|class|for|while|print)\b", code, re.M):
            return "python"
    except SyntaxError:
        pass
    return None


# ============================================================================ helpers
def match_brace(text: str, open_pos: int) -> int:
    """Offset just after the brace that closes text[open_pos] == '{', skipping strings and comments."""
    depth, i, n = 0, open_pos, len(text)
    while i < n:
        c = text[i]
        if text.startswith("//", i):
            i = text.find("\n", i)
            i = n if i < 0 else i
            continue
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        if c in "\"'":
            j = i + 1
            while j < n and text[j] != c:
                j += 2 if text[j] == "\\" else 1
            i = j + 1
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return n


def brace_depth(text: str, pos: int) -> int:
    depth, i = 0, 0
    while i < pos:
        if text.startswith("//", i):
            j = text.find("\n", i)
            i = pos if j < 0 else j
            continue
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = pos if j < 0 else j + 2
            continue
        c = text[i]
        if c in "\"'":
            j = i + 1
            while j < pos and text[j] != c:
                j += 2 if text[j] == "\\" else 1
            i = j + 1
            continue
        depth += c == "{"
        depth -= c == "}"
        i += 1
    return depth


def line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


# ============================================================================ type mapping
def c_type(raw: str, language: str) -> str | None:
    t = re.sub(r"\b(const|static|inline|signed|register|volatile|std::)\b|std::", " ", raw)
    t = re.sub(r"\s+", " ", t).strip().replace(" *", "*").replace(" &", "&")
    t = t.replace("&", "")
    if t in ("void",):
        return "void"
    if t in ("int", "long", "short", "long long", "unsigned", "unsigned int", "unsigned long", "size_t",
             "long int", "unsigned long long"):
        return "int"
    if t in ("double", "float", "long double"):
        return "float"
    if t in ("bool", "_Bool"):
        return "bool"
    if t in ("char", "unsigned char"):
        return "char"
    if t in ("char*", "string") or (language == "cpp" and t == "string"):
        return "str"
    if re.fullmatch(r"vector<\s*(int|long|long long|short)\s*>", t):
        return "int[]"
    if re.fullmatch(r"vector<\s*(double|float)\s*>", t):
        return "float[]"
    if t in ("int*", "long*", "short*"):
        return "int*"
    if t in ("double*", "float*"):
        return "float*"
    return None


def java_type(raw: str) -> str | None:
    t = raw.replace(" ", "")
    return {"int": "int", "long": "int", "short": "int", "byte": "int", "Integer": "int", "Long": "int",
            "double": "float", "float": "float", "Double": "float", "boolean": "bool", "Boolean": "bool",
            "char": "char", "Character": "char", "String": "str", "int[]": "int[]", "long[]": "int[]",
            "double[]": "float[]", "void": "void"}.get(t)


def _split_params(text: str) -> list[str]:
    parts, depth, cur = [], 0, ""
    for ch in text:
        if ch in "<([":
            depth += 1
        elif ch in ">)]":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    if cur.strip():
        parts.append(cur)
    return [p.strip() for p in parts if p.strip() and p.strip() != "void"]


# ============================================================================ C and C++
C_HEADER = re.compile(r"^[ \t]*((?:(?:static|inline|const|unsigned|signed|long|extern)\s+)*"
                      r"[A-Za-z_][\w:<>,\s]*?[\s\*&]+)([A-Za-z_]\w*)\s*\(([^;{}()]*)\)\s*(?:const\s*)?\{", re.M)
KEYWORDS = {"if", "for", "while", "switch", "return", "else", "do", "sizeof", "catch"}


def parse_c(source: str, language: str) -> list[Func]:
    funcs = []
    for m in C_HEADER.finditer(source):
        name = m.group(2)
        if name in KEYWORDS or name == "main" or brace_depth(source, m.start()) != 0:
            continue
        ret_raw = m.group(1).strip()
        ret = c_type(ret_raw, language)
        brace = source.index("{", m.end() - 1)
        end = match_brace(source, brace)
        f = Func(language, name, [], ret or "any", source, m.start(), brace, end, line_of(source, m.start()))
        raw_params = _split_params(m.group(3))
        parsed = []
        for raw in raw_params:
            pm = re.match(r"(.*?)([A-Za-z_]\w*)\s*(\[\s*\d*\s*\])?$", raw.strip())
            if not pm:
                f.skipped = f"cannot read parameter '{raw}'"
                break
            typ = c_type(pm.group(1), language)
            if pm.group(3):
                typ = {"int": "int*", "float": "float*"}.get(typ or "", None)
            parsed.append((pm.group(2), typ, raw))
        for k, (pname, typ, raw) in enumerate(parsed):
            if typ in ("int*", "float*"):
                nxt = parsed[k + 1] if k + 1 < len(parsed) else None
                if nxt and nxt[1] == "int":
                    f.size_params[pname] = nxt[0]
                    typ = typ[:-1] + "[]"
                else:
                    f.skipped = f"pointer parameter '{pname}' without a length parameter"
            if typ is None and not f.skipped:
                f.skipped = f"unsupported parameter type in '{raw}'"
            f.params.append(Param(pname, typ or "?"))
        if ret is None and not f.skipped:
            f.skipped = f"unsupported return type '{ret_raw}'"
        if ret in ("int*", "float*") and not f.skipped:
            f.skipped = "returns a pointer"
        funcs.append(f)
    return funcs


# ============================================================================ Java
J_HEADER = re.compile(r"^[ \t]*(?:(?:public|private|protected|final|synchronized)\s+)*static\s+(?:final\s+)?"
                      r"([\w\[\]<>]+(?:\s*\[\s*\])?)\s+([A-Za-z_]\w*)\s*\(([^)]*)\)\s*(?:throws\s+[\w.,\s]+)?\{", re.M)


def parse_java(source: str) -> list[Func]:
    funcs = []
    for m in J_HEADER.finditer(source):
        name = m.group(2)
        if name == "main":
            continue
        classes = [c for c in re.finditer(r"\bclass\s+([A-Za-z_]\w*)", source) if c.start() < m.start()]
        cls = classes[-1].group(1) if classes else None
        brace = source.index("{", m.end() - 1)
        end = match_brace(source, brace)
        ret = java_type(m.group(1))
        f = Func("java", name, [], ret or "any", source, m.start(), brace, end, line_of(source, m.start()), cls)
        for raw in _split_params(m.group(3)):
            raw = re.sub(r"\bfinal\s+", "", raw)
            pm = re.match(r"([\w\[\]<>]+(?:\s*\[\s*\])?)\s+([A-Za-z_]\w*)(\s*\[\s*\])?$", raw)
            typ = java_type((pm.group(1) + ("[]" if pm.group(3) else ""))) if pm else None
            if typ is None or typ == "void":
                f.skipped = f"unsupported parameter type in '{raw}'"
            f.params.append(Param(pm.group(2) if pm else raw, typ or "?"))
        if ret is None and not f.skipped:
            f.skipped = f"unsupported return type '{m.group(1)}'"
        funcs.append(f)
    return funcs


def parse(source: str, language: str) -> list[Func]:
    if language in ("c", "cpp"):
        return parse_c(source, language)
    if language == "java":
        return parse_java(source)
    return []
