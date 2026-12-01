"""Static code metrics (NASA MDP / PROMISE style) for any Python function or PicoLisp definition.

The defect-prediction models are trained on datasets whose columns are McCabe
and Halstead metrics (``loc``, ``v(g)``, ``ev(g)``, ``iv(g)``, ``n``, ``v``, ``l``,
``d``, ``i``, ``e``, ``b``, ``t``, ``lOCode``, ``lOComment``, ``lOBlank``,
``locCodeAndComment``, ``uniq_Op``, ``uniq_Opnd``, ``total_Op``, ``total_Opnd``,
``branchCount``). Computing the same columns for external code lets the trained
models rank the user's own functions by defect risk.

``ev(g)`` (essential complexity) and ``iv(g)`` (design complexity) are
approximations: early exits (``return``/``break``/``continue`` inside branches),
and decisions that call other functions.
"""
from __future__ import annotations

import ast
import io
import keyword
import math
import tokenize
from typing import Any

_PY_DECISIONS = (ast.If, ast.While, ast.For, ast.AsyncFor, ast.IfExp, ast.ExceptHandler, ast.Assert, ast.With)


def _halstead(n1: int, n2: int, N1: int, N2: int) -> dict[str, float]:
    n1, n2 = max(n1, 1), max(n2, 1)
    vocabulary = n1 + n2
    length = N1 + N2
    volume = length * math.log2(max(vocabulary, 2))
    difficulty = (n1 / 2) * (max(N2, 1) / n2)
    effort = difficulty * volume
    return {"n": float(length), "v": round(volume, 2), "l": round(1 / difficulty, 4) if difficulty else 0.0,
            "d": round(difficulty, 2), "i": round(volume / difficulty, 2) if difficulty else 0.0,
            "e": round(effort, 2), "b": round(volume / 3000, 4), "t": round(effort / 18, 2)}


def _line_counts(source: str, comment_prefix: str) -> dict[str, float]:
    code = comment = blank = both = 0
    for line in source.splitlines():
        stripped = line.strip()
        if not stripped:
            blank += 1
        elif stripped.startswith(comment_prefix):
            comment += 1
        else:
            code += 1
            if comment_prefix in stripped:
                both += 1
    return {"loc": float(code + comment + blank), "lOCode": float(code), "lOComment": float(comment),
            "lOBlank": float(blank), "locCodeAndComment": float(both)}


def python_metrics(source: str) -> dict[str, float]:
    """Metrics of one Python function given its source code."""
    import textwrap

    source = textwrap.dedent(source)
    tree = ast.parse(source)
    decisions = sum(isinstance(n, _PY_DECISIONS) for n in ast.walk(tree))
    decisions += sum(len(n.values) - 1 for n in ast.walk(tree) if isinstance(n, ast.BoolOp))
    decisions += sum(len(n.ifs) for n in ast.walk(tree) if isinstance(n, ast.comprehension))
    v_g = 1 + decisions
    early_exits = 0
    for node in ast.walk(tree):
        if isinstance(node, (ast.If, ast.While, ast.For)):
            early_exits += sum(isinstance(n, (ast.Return, ast.Break, ast.Continue)) for n in ast.walk(node))
    calls_in_decisions = sum(
        1 for node in ast.walk(tree) if isinstance(node, (ast.If, ast.While))
        for n in ast.walk(node.test) if isinstance(n, ast.Call))

    operators: list[str] = []
    operands: list[str] = []
    try:
        for token in tokenize.generate_tokens(io.StringIO(source).readline):
            if token.type == tokenize.OP:
                operators.append(token.string)
            elif token.type == tokenize.NAME:
                (operators if keyword.iskeyword(token.string) else operands).append(token.string)
            elif token.type in (tokenize.NUMBER, tokenize.STRING):
                operands.append(token.string)
    except (tokenize.TokenError, IndentationError):
        pass
    metrics = _line_counts(source, "#")
    metrics.update({
        "v(g)": float(v_g), "ev(g)": float(1 + min(v_g - 1, early_exits)), "iv(g)": float(min(v_g, 1 + calls_in_decisions)),
        "uniq_Op": float(len(set(operators))), "uniq_Opnd": float(len(set(operands))),
        "total_Op": float(len(operators)), "total_Opnd": float(len(operands)), "branchCount": float(2 * v_g - 1),
    })
    metrics.update(_halstead(len(set(operators)), len(set(operands)), len(operators), len(operands)))
    return metrics


def lisp_metrics(definition: Any, source: str) -> dict[str, float]:
    """Metrics of one PicoLisp ``(de ...)`` definition."""
    from mltest.programs.picolisp.analysis import code_map
    from mltest.programs.picolisp.reader import Quote, Symbol

    code = code_map(definition)
    boolean = sum(max(0, len(f) - 2) for f in code.forms if f[0].name in ("and", "or"))
    v_g = 1 + len(code.decisions) + boolean
    early_exits = sum(1 for d in code.decisions if isinstance(d, list) and d and d[0] in (None, True))
    calls_in_decisions = sum(1 for d in code.decisions if isinstance(d, list) and len(d) > 1
                             and isinstance(d[1], list))

    operators: list[str] = []
    operands: list[str] = []

    def walk(x: Any, head: bool = False) -> None:
        if isinstance(x, Quote):
            operators.append("'")
            walk(x.value)
        elif isinstance(x, list):
            operators.append("()")
            for k, item in enumerate(x):
                walk(item, head=(k == 0))
        elif isinstance(x, Symbol):
            (operators if head else operands).append(x.name)
        else:
            operands.append(repr(x))

    for item in definition[3:]:
        walk(item)
    metrics = _line_counts(source, "#")
    metrics.update({
        "v(g)": float(v_g), "ev(g)": float(1 + min(v_g - 1, early_exits)), "iv(g)": float(min(v_g, 1 + calls_in_decisions)),
        "uniq_Op": float(len(set(operators))), "uniq_Opnd": float(len(set(operands))),
        "total_Op": float(len(operators)), "total_Opnd": float(len(operands)), "branchCount": float(2 * v_g - 1),
    })
    metrics.update(_halstead(len(set(operators)), len(set(operands)), len(operators), len(operands)))
    return metrics


def program_metrics(program: Any) -> dict[str, float]:
    """Metrics of a loaded program under test (any adapter)."""
    if program.language == "picolisp":
        return lisp_metrics(program.definition, program.source_code())
    return python_metrics(program.source_code())
