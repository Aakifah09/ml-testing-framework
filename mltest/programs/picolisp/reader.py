"""PicoLisp reader: source text -> forms that remember their source line.

Data model (shared with the interpreter):

* ``NIL`` -> ``None``, ``T`` -> ``True``
* numbers -> ``int`` (or ``float`` for ``1.5``)
* transient symbols ``"abc"`` -> ``str``
* internal symbols -> ``Symbol`` (interned, so ``is`` comparison works)
* lists -> ``Form`` (a ``list`` with ``line``, ``end_line`` and a unique ``fid``);
  the empty list ``()`` is ``NIL``
* ``'x`` -> ``Quote(x)``
"""
from __future__ import annotations

import itertools
import re
from typing import Any

_INT = re.compile(r"^[+-]?\d+$")
_FLOAT = re.compile(r"^[+-]?\d+\.\d*$|^[+-]?\.\d+$")
_DELIMITERS = set("()[]'\"` \t\r\n")
_ids = itertools.count(1)


class LispSyntaxError(ValueError):
    pass


class Symbol:
    __slots__ = ("name",)
    _table: dict[str, "Symbol"] = {}

    def __new__(cls, name: str) -> "Symbol":
        symbol = cls._table.get(name)
        if symbol is None:
            symbol = super().__new__(cls)
            symbol.name = name
            cls._table[name] = symbol
        return symbol

    def __repr__(self) -> str:
        return self.name

    def __reduce__(self):  # keep symbols interned through deepcopy/pickle
        return (Symbol, (self.name,))

    def __deepcopy__(self, memo: dict) -> "Symbol":
        return self

    def __copy__(self) -> "Symbol":
        return self


class Form(list):
    """A list read from source code."""

    def __init__(self, items=(), line: int = 0, end_line: int = 0, tail: Any = None) -> None:
        super().__init__(items)
        self.line = line
        self.end_line = end_line or line
        self.tail = tail          # value after " . " in a dotted list, e.g. (I . X)
        self.fid = next(_ids)


class Quote:
    __slots__ = ("value", "line")

    def __init__(self, value: Any, line: int = 0) -> None:
        self.value = value
        self.line = line

    def __deepcopy__(self, memo: dict) -> "Quote":
        import copy
        return Quote(copy.deepcopy(self.value, memo), self.line)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Quote) and other.value == self.value

    def __hash__(self) -> int:
        return hash(("quote", repr(self.value)))


_DOT = object()


def _tokens(text: str):
    i, n, line = 0, len(text), 1
    while i < n:
        c = text[i]
        if c == "\n":
            line += 1
            i += 1
        elif c in " \t\r":
            i += 1
        elif c == "#" and text.startswith("#{", i):
            end = text.find("}#", i)
            end = n if end < 0 else end + 2
            line += text.count("\n", i, end)
            i = end
        elif c == "#":
            while i < n and text[i] != "\n":
                i += 1
        elif c in "()[]'`":
            yield c, line
            i += 1
        elif c == '"':
            j, chars = i + 1, []
            while j < n and text[j] != '"':
                ch = text[j]
                if ch == "\\" and j + 1 < n:
                    j += 1
                    ch = text[j]
                elif ch == "^" and j + 1 < n:
                    j += 1
                    ch = {"J": "\n", "M": "\r", "I": "\t", "[": "\x1b"}.get(text[j], text[j])
                if ch == "\n":
                    line += 1
                chars.append(ch)
                j += 1
            if j >= n:
                raise LispSyntaxError(f"line {line}: unterminated string")
            yield ("str", "".join(chars)), line
            i = j + 1
        else:
            j = i
            while j < n and text[j] not in _DELIMITERS:
                if text[j] == "\\" and j + 1 < n:
                    j += 1
                j += 1
            yield ("atom", text[i:j].replace("\\", "")), line
            i = j


def _atom(token: str) -> Any:
    if token == "NIL":
        return None
    if token == "T":
        return True
    if token == ".":
        return _DOT
    if _INT.match(token):
        return int(token)
    if _FLOAT.match(token):
        return float(token)
    return Symbol(token)


def read_all(text: str) -> list[Any]:
    """Parse every top-level expression in ``text``."""
    tokens = list(_tokens(text))
    pos = 0

    def read() -> Any:
        nonlocal pos
        if pos >= len(tokens):
            raise LispSyntaxError("unexpected end of input")
        token, line = tokens[pos]
        pos += 1
        if token in ("(", "["):
            items, tail = [], None
            while True:
                if pos >= len(tokens):
                    raise LispSyntaxError(f"line {line}: missing ')'")
                if tokens[pos][0] in (")", "]"):
                    end_line = tokens[pos][1]
                    pos += 1
                    break
                item = read()
                if item is _DOT:
                    tail = read()
                    continue
                items.append(item)
            if not items and tail is None:
                return None  # () is NIL
            return Form(items, line, end_line, tail)
        if token in (")", "]"):
            raise LispSyntaxError(f"line {line}: unexpected ')'")
        if token == "'":
            return Quote(read(), line)
        if token == "`":
            return read()  # read-time evaluation is not supported; keep the expression
        kind, value = token
        return value if kind == "str" else _atom(value)

    forms = []
    while pos < len(tokens):
        forms.append(read())
    return forms


def to_text(x: Any, readable: bool = True) -> str:
    """PicoLisp printed representation (``print`` style if readable, ``prin`` style otherwise)."""
    if x is None:
        return "NIL"
    if x is True:
        return "T"
    if isinstance(x, Symbol):
        return x.name
    if isinstance(x, str):
        return '"' + x.replace("\\", "\\\\").replace('"', '\\"') + '"' if readable else x
    if isinstance(x, Quote):
        return "'" + to_text(x.value, readable)
    if isinstance(x, list):
        body = " ".join(to_text(e, readable) for e in x)
        tail = getattr(x, "tail", None)
        return f"({body} . {to_text(tail, readable)})" if tail is not None else f"({body})"
    if isinstance(x, float):
        return repr(x)
    if callable(x):
        return f"$builtin:{getattr(x, '__name__', 'fn')}"
    if hasattr(x, "params"):
        return f"(de {getattr(x, 'name', '?')} ...)"
    return str(x)
