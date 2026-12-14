"""External programs: spec inference, equivalence classes, mined oracles, metrics."""
import random
from pathlib import Path

import pytest

from mltest.app import TestingFramework
from mltest.core.factory import TestStrategyFactory
from mltest.core.observer import ReportObserver
from mltest.programs.adapter import ProgramAdapter
from mltest.programs.catalog import DAYS_IN_MONTH, BoolParam, FloatParam, IntParam, ListParam, StrParam
from mltest.programs.external import load_callable, load_programs
from mltest.programs.invariants import ClassRule, Raised, infer_relations, mine_rules
from mltest.programs.metrics import program_metrics

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def by_name(programs):
    return {p.spec.call_name: p for p in programs}


# --------------------------------------------------------------------------- loading and inference

def test_python_inference_of_types_and_boundaries():
    programs = by_name(load_programs([str(EXAMPLES / "python")]))
    assert isinstance(programs["grade"].params[0], IntParam)
    assert isinstance(programs["count_vowels"].params[0], StrParam)
    assert isinstance(programs["password_strength"].params[0], StrParam)
    xs, target = programs["binary_search"].params
    assert isinstance(xs, ListParam) and isinstance(xs.element, IntParam) and isinstance(target, IntParam)
    assert {90, 80, 70, 60, 0, 100} <= programs["grade"].facts.params[0].boundaries
    assert programs["is_leap"].facts.params[0].moduli == {4, 100, 400}
    # the sidecar grading.spec.json pins realistic ranges for bmi_category
    weight, height = programs["bmi_category"].params
    assert isinstance(height, FloatParam) and (height.low, height.high) == (1.2, 2.1)


def test_annotations_and_defaults_win(tmp_path):
    source = tmp_path / "typed.py"
    source.write_text("def f(a: float, flag=True, names: list[str] = None, k=3):\n"
                      "    return a if flag else len(names or []) + k\n")
    (program,) = load_programs([str(source)])
    a, flag, names, k = program.params
    assert isinstance(a, FloatParam) and isinstance(flag, BoolParam) and isinstance(k, IntParam)
    assert isinstance(names, ListParam) and isinstance(names.element, StrParam)


def test_script_is_wrapped_into_a_function():
    (program,) = load_programs([str(EXAMPLES / "python" / "fizzbuzz_script.py")])
    assert program.spec.metadata["script"] and isinstance(program.params[0], IntParam)
    assert program.run((5,)).output == "1\n2\nFizz\n4\nBuzz\n"
    assert program.run((0,)).output is None  # printed nothing, returned nothing


def test_python_coverage_and_mutation():
    program = by_name(load_programs([str(EXAMPLES / "python" / "grading.py")]))["grade"]
    suite = [program.run((x,)) for x in (-5, 0, 59, 60, 69, 70, 79, 80, 90, 100, 101)]
    assert program.line_coverage(suite) == 1.0
    assert program.branch_coverage(suite) == 1.0
    assert program.branch_coverage(suite[:1]) < 1.0
    mutants = program.mutants()
    assert len(mutants) > 10
    killed = sum(any(m.run(r.inputs).signature() != r.signature() for r in suite) for _, m in mutants)
    assert killed / len(mutants) > 0.5


# --------------------------------------------------------------------------- equivalence classes

def test_equivalence_classes_come_from_the_code():
    program = ProgramAdapter(DAYS_IN_MONTH)
    ids = {c.id for c in program.partition.classes}
    assert {"month < 0", "month = 1", "month = 2", "month = 12", "month > 12", "year % 400 == 0"} <= ids
    rng = random.Random(0)
    planned = program.partition.each_choice(rng)
    assert program.partition.coverage(planned) > 0.9


def test_equivalence_strategy_covers_classes_better_than_random():
    program = by_name(load_programs([str(EXAMPLES / "python" / "grading.py")]))["grade"]
    eq = TestStrategyFactory.create("equivalence", seed=1).generate(program, 40)
    rnd = TestStrategyFactory.create("random", seed=1).generate(program, 40)
    eq_cov = program.equivalence_coverage([program.run(x) for x in eq])
    rnd_cov = program.equivalence_coverage([program.run(x) for x in rnd])
    assert eq_cov == 1.0 and eq_cov > rnd_cov


# --------------------------------------------------------------------------- mined oracles

def test_mined_rules_hold_on_the_reference_and_include_class_rules():
    program = by_name(load_programs([str(EXAMPLES / "python" / "grading.py")]))["electricity_bill"]
    rng = random.Random(0)
    runs = [program.run(program.partition.random_combination(rng)) for _ in range(150)]
    samples = [(r.inputs, Raised(r.error) if r.error else r.output) for r in runs]
    rules = mine_rules(program, samples)
    assert rules
    assert all(rule.check(i, o) for rule in rules for i, o in samples if not isinstance(o, Raised))
    assert any(isinstance(r, ClassRule) and r.expected == "raises ValueError" for r in rules)


def test_inferred_metamorphic_relations():
    gcd = by_name(load_programs([str(EXAMPLES / "benchmark" / "python" / "numeric_edge_cases.py")]))["gcd"]
    rng = random.Random(0)
    relations = {r.name for r in infer_relations(gcd, [gcd.spec.sample_inputs(rng) for _ in range(40)])}
    assert "swap_a_b -> same output" in relations
    assert "negate_a -> same output" in relations


# --------------------------------------------------------------------------- generated tests and metrics

def test_load_callable_matches_adapter_output():
    assert load_callable(str(EXAMPLES / "python" / "grading.py"), "grade")(85) == "B"


def test_code_metrics():
    for path in (EXAMPLES / "python" / "grading.py", EXAMPLES / "python" / "text_and_lists.py"):
        for program in load_programs([str(path)]):
            metrics = program_metrics(program)
            assert metrics["v(g)"] >= 1 and metrics["loc"] >= 1 and metrics["total_Op"] > 0


# --------------------------------------------------------------------------- end to end

def test_pipeline_on_external_sources(config):
    sources = [str(EXAMPLES / "python" / "grading.py"), str(EXAMPLES / "python" / "text_and_lists.py")]
    config.update({
        "test_generation": {"programs": sources, "functions": ["grade", "is_palindrome"], "budget": 40},
        "test_oracle": {"programs": sources, "functions": ["grade", "is_palindrome"], "n_inputs": 30},
        "defect_prediction": {"score_sources": sources},
    })
    results = TestingFramework(config, observers=[ReportObserver()]).run(
        ["test_generation", "test_oracle", "defect_prediction"])
    generation = results["test_generation"]["metrics"]
    assert {r["program"] for r in generation} == {"grade", "is_palindrome"}
    assert all(0 <= r["class_coverage"] <= 1 for r in generation)
    oracle = {r["oracle"]: r for r in results["test_oracle"]["metrics"]}
    assert oracle["rule"]["f1"] > 0.3
    assert len(results["defect_prediction"]["external_scores"]) >= 8
    tests_dir = config.run_dir / "test_generation" / "generated_tests"
    assert (tests_dir / "test_grade_equivalence.py").exists()
    assert (config.run_dir / "defect_prediction" / "external_code_predictions.csv").exists()


# --------------------------------------------------------------------------- benchmark and type coverage

@pytest.mark.parametrize("category", ["pure_deterministic", "data_structures", "numeric_edge_cases", "string_parsing"])
def test_benchmark_category_loads_without_a_spec(category):
    programs = load_programs([str(EXAMPLES / "benchmark" / "python" / f"{category}.py")])
    assert len(programs) == 7
    for program in programs:
        assert program.params and program.partition.classes          # every function gets a domain and classes
        assert program.run(program.spec.sample_inputs(random.Random(0))) is not None


@pytest.mark.parametrize("score, expected", [
    (-1, "invalid"), (0, "F"), (59, "F"), (60, "D"), (70, "C"), (80, "B"), (90, "A"), (101, "invalid"),
])
def test_load_callable_on_every_grade_boundary(score, expected):
    assert load_callable(str(EXAMPLES / "python" / "grading.py"), "grade")(score) == expected


@pytest.mark.parametrize("source, kind, expected_class", [
    ("def f(n):\n    if n > 10:\n        return 1\n    return 0\n", IntParam, "n = 10"),
    ("def f(s):\n    return s.lower()\n", StrParam, "s: empty"),
    ("def f(xs):\n    return len(xs)\n", ListParam, "xs: empty"),
    ("def f(flag):\n    if flag:\n        return 1\n    return 0\n", BoolParam, None),
])
def test_type_and_classes_inferred_from_usage(tmp_path, source, kind, expected_class):
    file = tmp_path / "subject.py"
    file.write_text(source)
    (program,) = load_programs([str(file)])
    assert isinstance(program.params[0], kind)
    ids = {c.id for c in program.partition.classes}
    assert len(ids) >= 2
    if expected_class:
        assert expected_class in ids


def test_defect_metrics_rank_branchy_code_above_straight_code():
    programs = by_name(load_programs([str(EXAMPLES / "python" / "grading.py"),
                                      str(EXAMPLES / "python" / "text_and_lists.py")]))
    assert program_metrics(programs["grade"])["v(g)"] > program_metrics(programs["is_palindrome"])["v(g)"]


def test_every_python_mutant_is_a_distinct_change():
    program = by_name(load_programs([str(EXAMPLES / "python" / "grading.py")]))["grade"]
    changes = [change for change, _ in program.mutants()]
    assert len(changes) > 10 and len(set(changes)) == len(changes)


def test_spec_file_overrides_inferred_range(tmp_path):
    file = tmp_path / "calc.py"
    file.write_text("def half(n):\n    return n // 2\n")
    (tmp_path / "calc.spec.json").write_text('{"half": {"params": {"n": {"type": "int", "low": 5, "high": 9}}}}')
    (program,) = load_programs([str(file)])
    assert (program.params[0].low, program.params[0].high) == (5, 9)
