"""Code extraction from external documents (PDF, Word, Markdown, notebooks, HTML)."""
import importlib.util
import json
from pathlib import Path

import pytest

from mltest.programs.documents import _reconstruct_indent, extract_programs
from mltest.programs.external import load_programs

SAMPLES = Path(__file__).resolve().parent.parent / "examples" / "documents" / "make_samples.py"


@pytest.fixture(scope="module")
def samples(tmp_path_factory):
    """Fresh copies of the sample lab manual (PDF), assignment (DOCX) and notes (MD)."""
    spec = importlib.util.spec_from_file_location("make_samples", SAMPLES)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    folder = tmp_path_factory.mktemp("docs")
    module.make_pdf(folder / "lab_manual.pdf")
    module.make_docx(folder / "assignment.docx")
    module.make_markdown(folder / "notes.md")
    return folder


def names(programs):
    return {p.spec.call_name: p for p in programs}


def test_pdf_code_with_indentation_headers_and_c_skipped(samples, tmp_path):
    report = extract_programs(samples / "lab_manual.pdf", tmp_path)
    languages = [p.language for p in report.programs]
    assert languages.count("python") == 3 and languages.count("picolisp") == 1
    joined = "\n".join(p.code for p in report.programs)
    assert "Lab Manual" not in joined and "Page 1" not in joined       # header/footer removed
    assert "    if n > 0:\n        return \"positive\"" in joined         # indentation rebuilt from x positions
    assert "printf" not in joined
    assert any("C/C++/Java" in s for s in report.skipped)


def test_programs_from_a_pdf_run_correctly(samples, tmp_path, monkeypatch):
    monkeypatch.setattr("mltest.programs.external.extraction_folder", lambda: tmp_path)
    programs = names(load_programs([str(samples / "lab_manual.pdf")]))
    assert {"classify", "larger", "factorial", "is_prime", "gcd", "sum-list"} <= set(programs)
    assert programs["classify"].run((-3,)).output == "negative"
    assert programs["is_prime"].run((13,)).output is True
    assert programs["gcd"].run((12, 18)).output == 6
    assert programs["sum-list"].run(([1, 2, 3],)).output == 6
    script = next(p for p in programs.values() if p.spec.metadata.get("script"))
    assert script.name == "lab_manual_p3_script"
    assert script.run((1000.0, 5.0, 2)).output == "Interest 100.0\n"
    assert "lab_manual.pdf, page 2" in programs["factorial"].spec.description


def test_docx_paragraphs_tables_tabs_and_smart_quotes(samples, tmp_path, monkeypatch):
    monkeypatch.setattr("mltest.programs.external.extraction_folder", lambda: tmp_path)
    programs = names(load_programs([str(samples / "assignment.docx")]))
    assert set(programs) == {"is_palindrome", "count_long_words", "grade"}
    assert programs["is_palindrome"].run(("Level",)).output is True
    assert programs["count_long_words"].run(("a quick brown fox", 3),).output == 2   # code was inside a table
    assert programs["grade"].run((80,)).output == "distinction"                      # tabs + curly quotes


def test_markdown_fences_and_unsupported_languages(samples, tmp_path):
    report = extract_programs(samples / "notes.md", tmp_path)
    assert sorted(p.language for p in report.programs) == ["picolisp", "python"]
    assert any("java" in s for s in report.skipped)


def test_notebook_and_html(tmp_path):
    notebook = {"metadata": {"kernelspec": {"language": "python"}}, "cells": [
        {"cell_type": "markdown", "source": ["# demo"]},
        {"cell_type": "code", "source": ["%matplotlib inline\n", "def square(x):\n", "    return x * x\n"]},
        {"cell_type": "code", "source": ["print(square(3))\n"]}]}
    (tmp_path / "demo.ipynb").write_text(json.dumps(notebook), encoding="utf-8")
    (tmp_path / "page.html").write_text(
        "<html><body><p>Cube:</p><pre>def cube(x):\n    return x ** 3\n</pre></body></html>", encoding="utf-8")
    out = tmp_path / "out"
    assert "def square" in extract_programs(tmp_path / "demo.ipynb", out).programs[0].code
    assert "def cube" in extract_programs(tmp_path / "page.html", out).programs[0].code


def test_text_with_line_numbers_and_prose(tmp_path):
    (tmp_path / "answer.txt").write_text(
        "Question 4. Write a function for the absolute value.\n"
        "Answer:\n"
        "1  def absolute(x):\n"
        "2      if x < 0:\n"
        "3          return -x\n"
        "4      return x\n"
        "The function was tested with negative numbers.\n", encoding="utf-8")
    report = extract_programs(tmp_path / "answer.txt", tmp_path / "out")
    (program,) = report.programs
    assert program.code.startswith("def absolute(x):\n    if x < 0:")
    assert "tested" not in program.code


def test_flat_code_gets_indentation_reconstructed():
    flat = ["def sign(n):", "if n > 0:", "return 1", "elif n < 0:", "return -1", "else:", "return 0"]
    rebuilt = "\n".join(_reconstruct_indent(flat))
    namespace = {}
    exec(rebuilt, namespace)
    assert [namespace["sign"](v) for v in (5, -2, 0)] == [1, -1, 0]


def test_pdf_without_text_is_reported(tmp_path):
    from reportlab.pdfgen import canvas
    c = canvas.Canvas(str(tmp_path / "scan.pdf"))
    c.rect(100, 100, 200, 200, fill=1)   # an "image" only, no text
    c.showPage()
    c.save()
    report = extract_programs(tmp_path / "scan.pdf", tmp_path / "out")
    assert not report.programs and "OCR" in report.skipped[0]
