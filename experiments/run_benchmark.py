"""Cross-language benchmark used in the report: 4 categories x 7 functions, in Python and in PicoLisp.

A function counts as a SUCCESS when, with no specification written:
  1. it was loaded and its input domain inferred automatically,
  2. every generated regression test passes when re-run against the original function,
  3. the equivalence-class suite reaches 100% branch coverage, and
  4. that suite kills at least 80% of the mutants (mutation score >= 0.8); a function whose code
     has no mutable operator (0 mutants) has no mutation score, so this criterion does not apply.

    python experiments/run_benchmark.py            -> report/benchmark_results.json
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mltest.app import TestingFramework  # noqa: E402
from mltest.core.config import AppConfig, ModelManager  # noqa: E402
from mltest.core.observer import ReportObserver  # noqa: E402
from mltest.programs.external import load_callable  # noqa: E402

CATEGORIES = {
    "pure_deterministic": "Pure / Deterministic",
    "data_structures": "Data-Structure Heavy",
    "numeric_edge_cases": "Numeric / Edge-Cases",
    "string_parsing": "String Parsing",
}
LANGUAGES = {"python": ".py", "picolisp": ".l"}
HELPERS = {"insert-sorted"}          # helper functions, not benchmark subjects
SUCCESS_STRATEGY = "equivalence"


def regression_tests_pass(program, results) -> bool:
    spec = program.spec
    source = spec.metadata.get("generated") or spec.metadata["path"]
    func = load_callable(source, spec.call_name)
    try:
        return all(func(*r.inputs) == r.output for r in results if r.ok)
    except Exception:
        return False


def main(seed: int = 42, out: Path = ROOT / "report" / "benchmark_results.json") -> None:
    rows = []
    oracle_rows = []
    for language, suffix in LANGUAGES.items():
        for category, label in CATEGORIES.items():
            source = ROOT / "examples" / "benchmark" / language / f"{category}{suffix}"
            AppConfig.reset_instance()
            ModelManager.reset_instance()
            config = AppConfig()
            config.update({
                "seed": seed, "output_dir": str(ROOT / "results" / "benchmark"), "observers": ["report"],
                "test_generation": {"programs": [str(source)], "budget": 200, "write_pytest_files": True},
                "test_oracle": {"programs": [str(source)], "n_inputs": 60},
            })
            results = TestingFramework(config, observers=[ReportObserver()]).run(["test_generation", "test_oracle"])
            generation = results["test_generation"]
            programs = {p.name: p for p in generation["programs"]}
            suites = {(s["program"].name, s["strategy"]): s for s in generation["suites"]}
            by_program = defaultdict(dict)
            for record in generation["metrics"]:
                by_program[record["program"]][record["strategy"]] = record
            for name, strategies in by_program.items():
                if programs[name].spec.call_name in HELPERS:
                    continue
                main_record = strategies[SUCCESS_STRATEGY]
                passes = regression_tests_pass(programs[name], suites[(name, SUCCESS_STRATEGY)]["results"])
                reasons = []
                if not passes:
                    reasons.append("generated tests do not re-run")
                if main_record["branch_coverage"] < 1.0:
                    reasons.append(f"branch coverage {main_record['branch_coverage']:.2f}")
                if main_record["mutants"] and main_record["mutation_score"] < 0.8:
                    reasons.append(f"mutation score {main_record['mutation_score']:.2f}")
                rows.append({
                    "language": language, "category": label, "function": programs[name].spec.call_name,
                    "inputs": "; ".join(p.describe() for p in programs[name].params),
                    "classes": len(programs[name].partition), "mutants": main_record["mutants"],
                    "success": not reasons, "reasons": reasons, "tests_rerun_ok": passes,
                    "strategies": {s: {k: r[k] for k in ("tests", "line_coverage", "branch_coverage",
                                                          "boundary_coverage", "class_coverage", "mutation_score")}
                                   for s, r in strategies.items()},
                })
            for record in results["test_oracle"]["metrics"]:
                oracle_rows.append({"language": language, "category": label,
                                    **{k: record[k] for k in ("oracle", "precision", "recall", "f1",
                                                              "false_positive_rate", "faults_detected")}})
            print(f"{language:<9} {label:<22} done", flush=True)
    out.write_text(json.dumps({"seed": seed, "functions": rows, "oracles": oracle_rows}, indent=2), encoding="utf-8")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
