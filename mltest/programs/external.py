"""Load programs under test from external source files: any Python or PicoLisp code.

Nobody has to write a ProgramSpec. For every function found, the input
domain is inferred from the code (``inference.py``), equivalence classes
are derived from it (``partition.py``), and the oracles mine rules and
metamorphic relations from the program's own behaviour.

Supported inputs:

* ``*.py``: every top-level function with parameters. A script that reads
  ``input()`` and ``print``s is wrapped into a function too: one parameter per
  ``input()`` call, typed by its ``int(...)`` / ``float(...)`` wrapper.
* ``*.l`` / ``*.lisp`` / ``*.lsp`` / ``*.pil``: every ``(de name (Args) ...)``,
  run on the built-in PicoLisp interpreter.
* documents: ``*.pdf``, ``*.docx``, ``*.txt``, ``*.md``, ``*.ipynb``, ``*.html``. The Python and
  PicoLisp programs inside are extracted first (``documents.py``) into
  ``<output_dir>/extracted_code/<document>/``.
* a folder: all such files in it (recursively).
* ``file.py::name`` selects one function.

An optional ``<file>.spec.json`` next to the source (or ``--spec FILE``) can
pin parameter types and ranges, e.g.
``{"triangle": {"params": {"a": {"type": "int", "low": 0, "high": 50}}}}``.
"""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import logging
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable, Iterable, Sequence

from mltest.programs.adapter import ProgramAdapter, ProgramBase
from mltest.programs.documents import DOCUMENT_SUFFIXES, extract_programs
from mltest.programs.catalog import ProgramSpec
from mltest.programs.inference import analyse_python, build_params, propagate_call_facts, python_calls

log = logging.getLogger("mltest.programs")

PYTHON_SUFFIXES = (".py",)
LISP_SUFFIXES = (".l", ".lisp", ".lsp", ".pil")
SOURCE_SUFFIXES = PYTHON_SUFFIXES + LISP_SUFFIXES


def is_source_reference(name: str) -> bool:
    path = name.split("::", 1)[0]
    return path.lower().endswith(SOURCE_SUFFIXES + DOCUMENT_SUFFIXES) or Path(path).exists()


def extraction_folder() -> Path:
    """Where code extracted from documents is saved: <output_dir>/extracted_code."""
    try:
        from mltest.core.config import AppConfig
        base = Path(AppConfig().get("output_dir") or "results")
    except Exception:
        base = Path("results")
    return base / "extracted_code"


def _spec_overrides(path: Path, spec_file: str | Path | None) -> dict[str, Any]:
    overrides: dict[str, Any] = {}
    for candidate in (path.with_suffix(".spec.json"), Path(spec_file) if spec_file else None):
        if candidate is not None and candidate.is_file():
            overrides.update(json.loads(candidate.read_text(encoding="utf-8")))
    return overrides


def _unique(name: str, taken: set[str], stem: str) -> str:
    candidate = name if name not in taken else f"{stem}.{name}"
    n = 2
    while candidate in taken:
        candidate = f"{stem}.{name}{n}"
        n += 1
    taken.add(candidate)
    return candidate


def _summary(doc: str | None) -> str:
    return (doc or "").strip().splitlines()[0] if (doc or "").strip() else ""


# --------------------------------------------------------------------------- Python

def _import_file(path: Path, module_name: str | None = None):
    digest = hashlib.md5(str(path.resolve()).encode()).hexdigest()[:8]
    module_name = module_name or f"mltest_ext_{path.stem}_{digest}"
    if module_name in sys.modules:
        return sys.modules[module_name]
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    import contextlib
    import io

    old_stdin = sys.stdin
    sys.stdin = io.StringIO("")  # top-level input() calls must not block
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(module_name, None)
        raise
    finally:
        sys.stdin = old_stdin
    return module


def _calls_input(node: ast.AST) -> bool:
    return any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "input"
               for n in ast.walk(node))


def _testable(node: ast.FunctionDef) -> str | None:
    """Reason a function cannot be tested automatically, or None."""
    args = node.args
    if node.name.startswith("_"):
        return "private"
    if node.decorator_list:
        return "decorated"
    if args.vararg or args.kwarg or (args.kwonlyargs and len(args.kw_defaults) != sum(
            d is not None for d in args.kw_defaults)):
        return "*args/**kwargs"
    if not [a for a in [*args.posonlyargs, *args.args] if a.arg not in ("self", "cls")]:
        return "no parameters"
    if _calls_input(node):
        return "reads input()"
    return None


class _InputReplacer(ast.NodeTransformer):
    """Turns each ``input()`` call (with its int/float/split wrapper) into a parameter."""

    def __init__(self) -> None:
        self.params: list[tuple[str, str]] = []  # (name, type)

    def _new(self, kind: str, node: ast.AST) -> ast.Name:
        name = f"input{len(self.params) + 1}"
        self.params.append((name, kind))
        return ast.copy_location(ast.Name(name, ast.Load()), node)

    @staticmethod
    def _is_input(node: ast.AST) -> bool:
        return isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "input"

    def _is_split_input(self, node: ast.AST) -> bool:
        return (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "split"
                and self._is_input(node.func.value))

    def visit_Call(self, node: ast.Call) -> ast.AST:
        func = node.func
        name = func.id if isinstance(func, ast.Name) else None
        if name in ("int", "float") and len(node.args) == 1 and self._is_input(node.args[0]):
            return self._new(name, node)
        if name == "list" and len(node.args) == 1:  # list(map(int, input().split()))
            inner = node.args[0]
            if (isinstance(inner, ast.Call) and isinstance(inner.func, ast.Name) and inner.func.id == "map"
                    and len(inner.args) == 2 and self._is_split_input(inner.args[1])):
                kind = inner.args[0].id if isinstance(inner.args[0], ast.Name) else "str"
                return self._new(f"list[{kind if kind in ('int', 'float') else 'str'}]", node)
        if name == "map" and len(node.args) == 2 and self._is_split_input(node.args[1]):
            kind = node.args[0].id if isinstance(node.args[0], ast.Name) else "str"
            return self._new(f"list[{kind if kind in ('int', 'float') else 'str'}]", node)
        if self._is_split_input(node):
            return self._new("list[str]", node)
        if self._is_input(node):
            return self._new("str", node)
        self.generic_visit(node)
        return node

    def visit_If(self, node: ast.If) -> Any:
        test = node.test
        if (isinstance(test, ast.Compare) and isinstance(test.left, ast.Name) and test.left.id == "__name__"
                and len(test.comparators) == 1 and isinstance(test.comparators[0], ast.Constant)
                and test.comparators[0].value == "__main__"):
            return [self.visit(statement) for statement in node.body]
        self.generic_visit(node)
        return node


def _script_function(path: Path, tree: ast.Module) -> tuple[str, list[tuple[str, str]]] | None:
    """Source of ``def <stem>(input1, ...)`` wrapping a script's top-level code, and its parameters."""
    top_level = [s for s in tree.body if not isinstance(s, (ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef))]
    if not any(_calls_input(s) for s in top_level):
        return None
    replacer = _InputReplacer()
    body: list[ast.stmt] = []
    for statement in tree.body:
        new = replacer.visit(statement)
        body.extend(new if isinstance(new, list) else [new])
    name = "".join(c if c.isalnum() else "_" for c in path.stem) or "script"
    if name[0].isdigit():
        name = f"script_{name}"
    func = ast.FunctionDef(
        name=name, args=ast.arguments(posonlyargs=[], args=[ast.arg(p) for p, _ in replacer.params], vararg=None,
                                      kwonlyargs=[], kw_defaults=[], kwarg=None, defaults=[]),
        body=body or [ast.Pass()], decorator_list=[], returns=None)
    if "type_params" in ast.FunctionDef._fields:  # Python 3.12+
        func.type_params = []
    module = ast.Module(body=[func], type_ignores=[])
    ast.fix_missing_locations(module)
    header = f'"""Generated by mltest from the script {path.name}: one parameter per input() call."""\n'
    return header + ast.unparse(module) + "\n", replacer.params


def load_python_file(path: Path, functions: Sequence[str] | None = None, spec_file: str | Path | None = None,
                     taken: set[str] | None = None, max_steps: int = 5_000) -> list[ProgramBase]:
    taken = taken if taken is not None else set()
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(path))
    overrides = _spec_overrides(path, spec_file)
    programs: list[ProgramBase] = []
    module = None
    defs = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    all_facts = {name: analyse_python(node=n) for name, n in defs.items()}
    propagate_call_facts(all_facts, {name: python_calls(n, defs) for name, n in defs.items()})
    for node in tree.body:
        if not isinstance(node, ast.FunctionDef) or (functions and node.name not in functions):
            continue
        reason = _testable(node)
        if reason:
            log.info("skipping %s:%s (%s)", path.name, node.name, reason)
            continue
        if module is None:
            try:
                module = _import_file(path)
            except BaseException as exc:
                log.warning("cannot import %s: %s: %s", path, type(exc).__name__, exc)
                return []
        func = getattr(module, node.name, None)
        if not callable(func) or getattr(func, "__code__", None) is None:
            continue
        settings = overrides.get(node.name, {})
        facts = all_facts[node.name]
        params = build_params(facts, settings.get("params"))
        spec = ProgramSpec(
            name=_unique(node.name, taken, path.stem), func=func, params=params,
            description=settings.get("description") or _summary(ast.get_docstring(node)) or f"{node.name}() from {path.name}",
            metadata={"path": str(path.resolve()), "func_name": node.name, "facts": facts}, language="python")
        programs.append(ProgramAdapter(spec, max_steps=max_steps))

    script = _script_function(path, tree)
    if script and (not functions or path.stem in functions):
        text, typed = script
        cache = Path(tempfile.gettempdir()) / "mltest_scripts"
        cache.mkdir(exist_ok=True)
        digest = hashlib.md5(text.encode()).hexdigest()[:8]
        generated = cache / f"{path.stem}_{digest}.py"
        generated.write_text(text, encoding="utf-8")
        try:
            wrapper_module = _import_file(generated)
            func_name = ast.parse(text).body[-1].name
            func = getattr(wrapper_module, func_name)
            node = next(n for n in ast.parse(text).body if isinstance(n, ast.FunctionDef))
            facts = analyse_python(node=node)
            for (name, kind), pf in zip(typed, facts.params):
                pf.declared = kind
            settings = overrides.get(func_name, {})
            spec = ProgramSpec(
                name=_unique(func_name, taken, path.stem), func=func, params=build_params(facts, settings.get("params")),
                description=f"script {path.name} (inputs -> printed output)",
                metadata={"path": str(path.resolve()), "func_name": func_name, "facts": facts, "script": True,
                          "generated": str(generated)}, language="python")
            programs.append(ProgramAdapter(spec, max_steps=max(max_steps, 20_000)))
        except Exception as exc:
            log.warning("cannot wrap script %s: %s", path, exc)
    return programs


# --------------------------------------------------------------------------- PicoLisp

def load_lisp_file(path: Path, functions: Sequence[str] | None = None, spec_file: str | Path | None = None,
                   taken: set[str] | None = None, max_steps: int = 5_000) -> list[ProgramBase]:
    from mltest.programs.picolisp.adapter import LispModule, PicoLispAdapter
    from mltest.programs.picolisp.analysis import analyse_definition, lisp_calls

    taken = taken if taken is not None else set()
    module = LispModule(path)
    for warning in module.warnings:
        log.warning("%s: %s", path.name, warning)
    overrides = _spec_overrides(path, spec_file)
    programs: list[ProgramBase] = []
    all_facts = {name: analyse_definition(d) for name, d in module.definitions.items()}
    names = set(module.definitions)
    propagate_call_facts(all_facts, {name: lisp_calls(d, names) for name, d in module.definitions.items()})
    for name, definition in module.definitions.items():
        if functions and name not in functions:
            continue
        params = definition[2]
        if not isinstance(params, list) or not params:
            log.info("skipping %s:%s (no parameter list)", path.name, name)
            continue
        facts = all_facts[name]
        settings = overrides.get(name, {})
        func = _lisp_callable_placeholder(name)
        spec = ProgramSpec(
            name=_unique(name, taken, path.stem), func=func, params=build_params(facts, settings.get("params")),
            description=settings.get("description") or f"PicoLisp function {name} from {path.name}",
            metadata={"path": str(path.resolve()), "func_name": name, "facts": facts}, language="picolisp")
        programs.append(PicoLispAdapter(spec, module, definition, max_steps=max_steps))
    return programs


def _lisp_callable_placeholder(name: str) -> Callable[..., Any]:
    def call(*args: Any) -> Any:
        raise RuntimeError("use the PicoLisp adapter to run this function")
    call.__name__ = name
    return call


# --------------------------------------------------------------------------- entry points

def iter_source_files(path: Path) -> Iterable[Path]:
    if path.is_dir():
        for file in sorted(path.rglob("*")):
            if (file.suffix.lower() in SOURCE_SUFFIXES + DOCUMENT_SUFFIXES and file.is_file()
                    and "__pycache__" not in file.parts and "extracted_code" not in file.parts
                    and not file.name.startswith(("test_", "__init__", "make_samples"))
                    and not file.name.endswith("_test.py") and file.name.lower() != "readme.md"):
                yield file
    elif path.is_file():
        yield path
    else:
        raise FileNotFoundError(f"source not found: {path}")


def load_programs(sources: Iterable[str], functions: Sequence[str] | None = None,
                  spec_file: str | Path | None = None, max_steps: int = 5_000,
                  taken: set[str] | None = None) -> list[ProgramBase]:
    """Every testable function in the given files/folders (``file::name`` picks one function)."""
    taken = taken if taken is not None else set()
    programs: list[ProgramBase] = []
    for source in sources:
        path_text, _, selected = str(source).partition("::")
        wanted = [selected] if selected else (list(functions) if functions else None)
        for file in iter_source_files(Path(path_text)):
            if file.suffix.lower() in DOCUMENT_SUFFIXES:
                programs.extend(load_document(file, wanted, spec_file, taken, max_steps))
                continue
            loader = load_lisp_file if file.suffix.lower() in LISP_SUFFIXES else load_python_file
            found = loader(file, wanted, spec_file, taken, max_steps)
            if not found:
                log.warning("no testable functions found in %s", file)
            programs.extend(found)
    return programs


def load_document(document: Path, functions: Sequence[str] | None = None, spec_file: str | Path | None = None,
                  taken: set[str] | None = None, max_steps: int = 5_000) -> list[ProgramBase]:
    """Extract the programs in a PDF/Word/... document and load them like source files."""
    import dataclasses

    report = extract_programs(document, extraction_folder())
    log.info("%s", report.summary())
    for problem in report.skipped:
        log.warning("%s: %s", document.name, problem)
    programs: list[ProgramBase] = []
    stem = document.stem
    for extracted in report.programs:
        loader = load_lisp_file if extracted.language == "picolisp" else load_python_file
        local_taken = taken if taken is not None else set()
        for program in loader(extracted.path, functions, spec_file or document.with_suffix(".spec.json"),
                              local_taken, max_steps):
            spec = program.spec
            name = spec.name
            if spec.metadata.get("script"):  # a script has no function name: name it after the document
                local_taken.discard(name)
                name = _unique(f"{stem}_p{extracted.page}_script", local_taken, stem)
            elif "." in name and name.split(".", 1)[0] == extracted.path.stem:  # program_01_p2.f -> lab.f
                local_taken.discard(name)
                name = _unique(spec.call_name, local_taken, stem)
            where = f"{document.name}, page {extracted.page}"
            spec.metadata.update({"document": str(document.resolve()), "page": extracted.page,
                                  "extraction_notes": extracted.notes})
            program.spec = dataclasses.replace(spec, name=name, description=f"{spec.description} [from {where}]")
            programs.append(program)
    if not programs:
        log.warning("no testable programs found in %s", document)
    return programs


def load_callable(path: str, name: str) -> Callable[..., Any]:
    """A plain callable for ``name`` in ``path``: used by the generated pytest files."""
    file = Path(path)
    if file.suffix.lower() in LISP_SUFFIXES:
        programs = load_lisp_file(file, [name])
        if not programs:
            raise LookupError(f"{name} not found in {path}")
        return programs[0].call
    func = getattr(_import_file(file), name)

    def call(*args: Any) -> Any:
        """Same observable output as during generation: printed text counts as output."""
        import contextlib
        import io

        from mltest.programs.adapter import combine_output

        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            value = func(*args)
        return combine_output(value, printed.getvalue())

    call.__name__ = name
    return call
