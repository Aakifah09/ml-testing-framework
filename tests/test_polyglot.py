"""Tests for the multi-language support (Prolog interpreter, language detection, signatures, mutants)."""
import pytest

from mltest.programs.polyglot import engine, languages as L
from mltest.programs.polyglot.prolog import Prolog, PrologError

PROLOG = """
f(N, R) :- N >= 0, N =< 2, R is 1*N*N + 3*N + 1.
f(N, R) :- N > 2, N1 is N - 1, N2 is N - 2, f(N1, R1), f(N2, R2), R is 9*R1 + 3 + 3*R2.
avg(L, A) :- sum_list(L, S), length(L, N), A is S / N.
grade(S, G) :- S >= 90, !, G = a.
grade(_, b).
"""


def test_prolog_recurrence_values():
    p = Prolog()
    p.consult(PROLOG)
    assert [p.call("f", [n])[0] for n in (0, 1, 2, 4)] == [1, 5, 11, 1089]


def test_prolog_cut_and_lists():
    p = Prolog()
    p.consult(PROLOG)
    assert p.call("grade", [95])[0] == "a"
    assert p.call("grade", [10])[0] == "b"
    assert p.call("avg", [[1, 2, 3, 4]])[0] == 2.5


def test_prolog_error_has_line():
    p = Prolog()
    p.consult(PROLOG)
    with pytest.raises(PrologError) as info:
        p.call("avg", [[]])
    assert info.value.kind == "ZeroDivisionError" and info.value.line == 4


def test_detect_languages():
    assert L.detect("public class A { static int f(int x) { return x; } }") == "java"
    assert L.detect("#include <stdio.h>\nint f(int x) { return x; }") == "c"
    assert L.detect("#include <vector>\nint f(const std::vector<int>& v) { return v[0]; }") == "cpp"
    assert L.detect("f(X, Y) :- Y is X + 1.") == "prolog"
    assert L.detect("(defun sq (x) (* x x))") == "commonlisp"
    assert L.detect("(de sq (X) (* X X))") == "picolisp"


def test_c_signature_with_array_length():
    src = "int avg(int marks[], int n) {\n  int s = 0;\n  for (int i = 0; i < n; i++) s += marks[i];\n  return s / n;\n}\n"
    (f,) = L.parse(src, "c")
    assert f.skipped is None and f.size_params == {"marks": "n"} and f.params[0].type == "int[]"


def test_java_signature_and_mutants():
    src = "public class G {\n  public static String grade(int s) {\n    if (s >= 90) return \"A\";\n    return \"B\";\n  }\n}\n"
    (f,) = L.parse(src, "java")
    assert f.class_name == "G" and f.ret == "str" and f.params[0].type == "int"
    muts = engine.mutants(f)
    assert any(">" in m.change and "90" in m.change for m in muts)
    assert any("91" in m.change for m in muts)


def test_prolog_params_use_variable_names_and_boundaries():
    (f, avg) = [x for x in L.parse(PROLOG, "prolog") if x.name in ("f", "avg")]
    assert f.params[0].name == "N" and f.params[0].type == "int"
    assert avg.params[0].type == "int[]"
    descriptions = [c.description for c in engine.classes(f)]
    assert "N = 2 (boundary)" in descriptions


def test_commonlisp_translation():
    out = L.commonlisp_to_picolisp("(defun sign (x) (cond ((> x 0) 1) (t 0)))")
    assert out.startswith("(de sign") and "(T 0)" in out
