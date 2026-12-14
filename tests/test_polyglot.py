"""Tests for the multi-language support (language detection, signatures, mutants, classes)."""
import pytest

from mltest.programs.polyglot import engine, languages as L

def test_detect_languages():
    assert L.detect("public class A { static int f(int x) { return x; } }") == "java"
    assert L.detect("#include <stdio.h>\nint f(int x) { return x; }") == "c"
    assert L.detect("#include <vector>\nint f(const std::vector<int>& v) { return v[0]; }") == "cpp"
    assert L.detect("(de sq (X) (* X X))") is None          # Lisp and Prolog are not supported
    assert L.detect("f(X, Y) :- Y is X + 1.") is None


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


def test_c_classes_have_boundaries():
    src = "int grade(int s) {\n  if (s >= 90) return 1;\n  if (s >= 50) return 2;\n  return 3;\n}\n"
    (f,) = L.parse(src, "c")
    descriptions = [c.description for c in engine.classes(f)]
    assert any("90" in d and "boundary" in d for d in descriptions)


def test_detect_python():
    assert L.detect("def f(x):\n    return x\n") == "python"


def test_cpp_vector_signature():
    src = ("#include <vector>\nint largest(const std::vector<int>& v) {\n  int m = v[0];\n"
           "  for (int x : v) if (x > m) m = x;\n  return m;\n}\n")
    (f,) = L.parse(src, "cpp")
    assert f.skipped is None and f.signature() == "largest(v: int[]) -> int"


def test_java_string_parameter_classes():
    src = ("public class S {\n  public static int count(String s) {\n    int n = 0;\n"
           "    for (char c : s.toCharArray()) if (c == 'a') n++;\n    return n;\n  }\n}\n")
    (f,) = L.parse(src, "java")
    descriptions = [c.description for c in engine.classes(f)]
    assert "s is empty" in descriptions and "s is a palindrome" in descriptions


def test_cyclomatic_complexity_of_cpp_code():
    src = ("#include <vector>\nint largest(const std::vector<int>& v) {\n  int m = v[0];\n"
           "  for (int x : v) if (x > m) m = x;\n  return m;\n}\n")
    (f,) = L.parse(src, "cpp")
    assert engine.code_metrics(f)["v(g)"] == 3.0          # one loop + one if
