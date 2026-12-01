"""External programs: spec inference, equivalence classes, mined oracles, PicoLisp, metrics."""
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
from mltest.programs.picolisp.interpreter import Interpreter
from mltest.programs.picolisp.reader import read_all, to_text

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def by_name(programs):
    return {p.spec.call_name: p for p in programs}


def lisp(code: str, expr: str, max_steps: int = 10_000):
    interpreter = Interpreter(max_steps=max_steps)
    interpreter.load_text(code)
    return to_text(interpreter.eval(read_all(expr)[0]))


# --------------------------------------------------------------------------- PicoLisp interpreter

@pytest.mark.parametrize("expr, expected", [
    ("(/ -7 2)", "-3"), ("(% -7 2)", "-1"), ("(+ 1 NIL)", "NIL"), ("(if 0 'yes 'no)", "yes"),
    ("(member 6 (4 6 9 11))", "(6 9 11)"), ("(mapcar '((X) (* X X)) (1 2 3))", "(1 4 9)"),
    ("(let (A 1 B (+ A 1)) (list A B))", "(1 2)"), ("(make (for (I 1 (<= I 3) (inc I)) (link I)))", "(1 2 3)"),
    ("(let S 0 (for X (1 2 3) (inc 'S X)) S)", "6"), ("(let S 0 (for N 4 (inc 'S N)) S)", "10"),
    ("(let N 0 (loop (inc 'N) (T (> N 4) N)))", "5"), ("(case 3 (1 'one) ((2 3) 'few) (T 'many))", "few"),
    ("(pack (reverse (chop \"abc\")))", '"cba"'), ("(sort (3 1 2))", "(1 2 3)"), ("(= (1 2) (1 2))", "T"),
    ("(cnt '((X) (gt0 X)) (-1 2 3))", "2"), ("(catch 'done (throw 'done 42))", "42"),
])
def test_picolisp_semantics(expr, expected):
    assert lisp("", expr) == expected


def test_picolisp_recursion_and_step_limit():
    code = "(de fib (N) (if (< N 2) N (+ (fib (- N 1)) (fib (- N 2)))))  (de spin (N) (loop (inc 'N)))"
    assert lisp(code, "(fib 10)") == "55"
    from mltest.programs.picolisp.interpreter import StepLimitExceeded
    with pytest.raises(StepLimitExceeded):
        lisp(code, "(spin 0)", max_steps=500)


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


def test_picolisp_programs_load_with_facts_and_interprocedural_merge():
    programs = by_name(load_programs([str(EXAMPLES / "picolisp")]))
    days = programs["days-in-month"]
    year, month = days.params
    assert {1, 2, 4, 6, 9, 11, 12} <= days.facts.param("Month").boundaries
    assert days.facts.param("Year").moduli == {4, 100, 400}  # from the helper leap-year?
    assert isinstance(programs["palindrome?"].params[0], StrParam)
    assert isinstance(programs["isort"].params[0], ListParam)
    assert days.run((2000, 2)).output == 29 and days.run((1900, 2)).output == 28
    assert programs["grade"].run((95,)).output == "A"


def test_picolisp_coverage_and_mutation():
    program = by_name(load_programs([str(EXAMPLES / "picolisp" / "classify.l")]))["triangle"]
    suite = [program.run(x) for x in [(0, 1, 1), (1, 1, 5), (3, 3, 3), (3, 3, 4), (3, 4, 5)]]
    assert [r.output for r in suite] == ["invalid", "invalid", "equilateral", "isosceles", "scalene"]
    assert program.line_coverage(suite) == 1.0
    assert program.branch_coverage(suite) == 1.0
    assert program.branch_coverage(suite[:1]) < 1.0
    assert 0 < program.boundary_coverage(suite) < 1.0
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
    gcd = by_name(load_programs([str(EXAMPLES / "picolisp" / "math.l")]))["gcd"]
    rng = random.Random(0)
    relations = {r.name for r in infer_relations(gcd, [gcd.spec.sample_inputs(rng) for _ in range(40)])}
    assert "swap_A_B -> same output" in relations
    assert "negate_A -> same output" in relations


# --------------------------------------------------------------------------- generated tests and metrics

def test_load_callable_matches_adapter_output():
    assert load_callable(str(EXAMPLES / "picolisp" / "math.l"), "fizzbuzz")(15) == "FizzBuzz"
    assert load_callable(str(EXAMPLES / "python" / "grading.py"), "grade")(85) == "B"


def test_code_metrics_for_both_languages():
    for path in (EXAMPLES / "python" / "grading.py", EXAMPLES / "picolisp" / "classify.l"):
        for program in load_programs([str(path)]):
            metrics = program_metrics(program)
            assert metrics["v(g)"] >= 1 and metrics["loc"] >= 1 and metrics["total_Op"] > 0


# --------------------------------------------------------------------------- end to end

def test_pipeline_on_external_sources(config):
    sources = [str(EXAMPLES / "picolisp" / "classify.l"), str(EXAMPLES / "python" / "text_and_lists.py")]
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
