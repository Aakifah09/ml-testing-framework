"""Adapter pattern: a PicoLisp function behind the same interface as a Python ProgramAdapter.

The strategies, oracles and mutation analysis never know which language they
are testing: they call ``run``, ``mutants``, the coverage methods and read ``params``.
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path
from typing import Any, Iterable

from mltest.programs.adapter import ExecutionResult, ProgramBase, StaticInfo, combine_output
from mltest.programs.catalog import ProgramSpec
from mltest.programs.inference import CodeFacts
from mltest.programs.picolisp.analysis import (CodeMap, analyse_definition, apply_mutation, code_map,
                                               find_mutations)
from mltest.programs.picolisp.interpreter import (Interpreter, Lambda, LispError, StepLimitExceeded, _Throw,
                                                  from_python, to_python)
from mltest.programs.picolisp.reader import Form, Symbol

sys.setrecursionlimit(max(sys.getrecursionlimit(), 6000))


class LispModule:
    """A loaded PicoLisp source file: its global environment and its function definitions."""

    def __init__(self, path: str | Path, text: str | None = None) -> None:
        self.path = Path(path)
        self.text = text if text is not None else self.path.read_text(encoding="utf-8")
        self.warnings: list[str] = []
        interpreter = Interpreter(max_steps=500_000)
        self.forms = interpreter.load_text(self.text, on_error=self._warn)
        self.env = interpreter.env
        self.definitions: dict[str, Form] = {
            f[1].name: f for f in self.forms
            if isinstance(f, Form) and len(f) >= 3 and f[0] is Symbol("de") and isinstance(f[1], Symbol)
        }

    def _warn(self, form: Any, exc: Exception) -> None:
        self.warnings.append(f"line {getattr(form, 'line', '?')}: {type(exc).__name__}: {exc}")

    def source_of(self, definition: Form) -> str:
        lines = self.text.splitlines()
        return "\n".join(lines[definition.line - 1: definition.end_line])


def lisp_mutant(id: str, description: str, definition: Form):
    from mltest.programs.mutation import Mutant
    return Mutant(id, description, definition)


class PicoLispAdapter(ProgramBase):
    def __init__(self, spec: ProgramSpec, module: LispModule, definition: Form, version: str = "original",
                 max_steps: int = 5_000, shared: dict | None = None) -> None:
        self.spec = spec
        self.module = module
        self.definition = definition
        self.version = version
        self.max_steps = max_steps
        self._shared = shared if shared is not None else {}
        self.symbol = definition[1]
        self.function = Lambda(definition[2], definition[3:], self.symbol.name)

    # -- static facts (always from the original definition) -----------------------
    @property
    def code(self) -> CodeMap:
        if "code" not in self._shared:
            self._shared["code"] = code_map(self.definition)
            self._shared["decision_sites"] = {getattr(d, "fid", None): i
                                              for i, d in enumerate(self._shared["code"].decisions)}
            self._shared["compare_sites"] = {f.fid: i for i, f in enumerate(self._shared["code"].comparisons)}
        return self._shared["code"]

    def _compute_facts(self) -> CodeFacts:
        return analyse_definition(self.definition)

    @property
    def static(self) -> StaticInfo:
        if "static" not in self._shared:
            code = self.code
            ints = tuple(sorted({c[i] for c, i in code.int_slots}))
            self._shared["static"] = StaticInfo(code.executable_lines, frozenset(range(len(code.decisions))), ints)
        return self._shared["static"]

    @property
    def decision_lines(self) -> frozenset[int]:
        return self.static.decision_lines

    @property
    def constants(self) -> tuple[int, ...]:
        return self.static.constants

    @property
    def comparison_sites(self) -> int:
        return len(self.code.comparisons)

    def source_code(self) -> str:
        return self.module.source_of(self.definition)

    # -- versions ---------------------------------------------------------------
    def with_definition(self, definition: Form, version: str) -> "PicoLispAdapter":
        return PicoLispAdapter(self.spec, self.module, definition, version, self.max_steps, self._shared)

    def mutants(self) -> list:
        pairs = []
        for index, mutation in enumerate(find_mutations(self.definition)):
            mutated = apply_mutation(self.definition, mutation)
            mutant_id = f"{self.spec.call_name}_m{index:03d}"
            pairs.append((lisp_mutant(mutant_id, mutation.description, mutated),
                          self.with_definition(mutated, mutant_id)))
        return pairs

    # -- execution ----------------------------------------------------------------
    def run(self, inputs: tuple) -> ExecutionResult:
        code = self.code  # makes sure the site tables exist
        interpreter = Interpreter(env=dict(self.module.env), max_steps=self.max_steps, max_depth=250)
        interpreter.env[self.symbol] = self.function   # recursive calls reach this version
        lines: set[int] = set()
        arcs: set[tuple[int, int]] = set()
        boundaries: set[tuple[int, int]] = set()
        interpreter.lines, interpreter.arcs = lines, arcs
        interpreter.decision_sites = self._shared["decision_sites"]
        interpreter.compare_sites = self._shared["compare_sites"]
        interpreter.boundaries = boundaries if self.version == "original" else None
        output, error = None, None
        try:
            value = interpreter.call_lambda(self.function, [from_python(x) for x in copy.deepcopy(tuple(inputs))])
            output = combine_output(to_python(value), interpreter.out.getvalue())
        except StepLimitExceeded:
            error = "StepLimitExceeded"
        except LispError as exc:
            error = f"LispError: {exc}"
        except _Throw:
            error = "LispError: uncaught throw"
        except RecursionError:
            error = "LispError: Stack overflow"
        except Exception as exc:  # a crash is a legitimate test outcome
            error = f"{type(exc).__name__}: {exc}"
        del code
        return ExecutionResult(tuple(inputs), output, error, frozenset(lines), frozenset(arcs), interpreter.steps,
                               frozenset(boundaries))

    def call(self, *args: Any) -> Any:
        """Plain function call (used by generated pytest files): raises if the program fails."""
        result = self.run(tuple(args))
        if not result.ok:
            raise RuntimeError(result.error)
        return result.output

    # -- coverage -----------------------------------------------------------------
    def covered_branches(self, results: Iterable[ExecutionResult]) -> set[tuple[int, int]]:
        return {arc for r in results for arc in r.arcs}

    def line_coverage(self, results: Iterable[ExecutionResult]) -> float:
        executable = self.static.executable_lines
        if not executable:
            return 1.0
        covered = set().union(*(r.lines for r in results)) & executable
        return len(covered) / len(executable)

    def branch_coverage(self, results: Iterable[ExecutionResult]) -> float:
        total = 2 * len(self.code.decisions)
        return len(self.covered_branches(results)) / total if total else 1.0

    def boundary_coverage(self, results: Iterable[ExecutionResult]) -> float:
        sites = self.comparison_sites
        seen = {b for r in results for b in r.boundaries}
        return len(seen) / (5 * sites) if sites else 1.0
