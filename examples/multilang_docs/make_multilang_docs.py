"""Test documents with code in several languages, for console_app.py.

    python examples/multilang_docs/make_multilang_docs.py [output folder]

Each language has a deliberate bug that the tool should find:
  Java     average(int[])       divides by zero on an empty array          (ArithmeticException)
  C        percentage(a, b)     divides by zero when maximum is 0
  C++      largest(vector)      reads v[0] of an empty vector
  Prolog   avg(List, A)         divides by zero on an empty list
  Lisp     (defun safe-max ...) Common Lisp, translated to PicoLisp; correct
  Python   first_word(s)        correct (control)
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

JAVA = """public class Marks {
    public static double average(int[] marks) {
        int total = 0;
        for (int m : marks) total += m;
        return total / marks.length;
    }

    public static String grade(int score) {
        if (score > 100 || score < 0) return "invalid";
        if (score >= 90) return "A";
        if (score >= 80) return "B";
        if (score >= 70) return "C";
        return "F";
    }
}"""

C = """#include <stdio.h>

int percentage(int scored, int maximum) {
    return scored * 100 / maximum;
}

int count_even(int values[], int n) {
    int count = 0;
    for (int i = 0; i < n; i++)
        if (values[i] % 2 == 0)
            count++;
    return count;
}"""

CPP = """#include <iostream>
#include <string>
#include <vector>
using namespace std;

int largest(const vector<int>& v) {
    int best = v[0];
    for (size_t i = 1; i < v.size(); i++)
        if (v[i] > best) best = v[i];
    return best;
}

bool is_palindrome(const string& s) {
    int i = 0, j = (int)s.size() - 1;
    while (i < j) {
        if (s[i] != s[j]) return false;
        i++; j--;
    }
    return true;
}"""

PROLOG = """% average of a list, and factorial
avg(L, A) :- sum_list(L, S), length(L, N), A is S / N.

fact(0, 1) :- !.
fact(N, F) :- N > 0, N1 is N - 1, fact(N1, F1), F is N * F1."""

LISP = """(defun safe-max (a b)
  (if (> a b) a b))

(defun sign (x)
  (cond ((> x 0) 1)
        ((< x 0) -1)
        (t 0)))"""

PYTHON = """def first_word(sentence):
    words = sentence.split(" ")
    return words[0].strip()"""

SECTIONS = [("1. Java: marks", JAVA), ("2. C: percentages and counting", C), ("3. C++: largest and palindromes", CPP),
            ("4. Prolog: average and factorial", PROLOG), ("5. Common Lisp: maximum and sign", LISP),
            ("6. Python: first word", PYTHON)]


def write_docx(path: Path) -> None:
    import docx
    from docx.shared import Pt
    d = docx.Document()
    d.add_heading("Programming Lab: Answers in Six Languages", 0)
    d.add_paragraph("Each answer below contains the code exactly as submitted.")
    for title, code in SECTIONS:
        d.add_heading(title, 2)
        d.add_paragraph("The function is described in the lab sheet.")
        for line in code.splitlines():
            p = d.add_paragraph()
            p.paragraph_format.space_after = Pt(0)
            r = p.add_run(line)
            r.font.name, r.font.size = "Courier New", Pt(9)
    d.save(str(path))


def write_pdf(path: Path) -> None:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.platypus import Paragraph, Preformatted, SimpleDocTemplate, Spacer
    styles = getSampleStyleSheet()
    code = ParagraphStyle("code", fontName="Courier", fontSize=8.5, leading=11)
    story = [Paragraph("Programming Lab: Answers in Six Languages", styles["Title"])]
    for title, text in SECTIONS:
        story += [Paragraph(title, styles["Heading2"]), Paragraph("The function is described in the lab sheet.",
                                                                  styles["Normal"]),
                  Spacer(1, 4), Preformatted(text, code), Spacer(1, 8)]
    SimpleDocTemplate(str(path), pagesize=A4, title=path.stem).build(story)


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    write_docx(out / "multilang_lab.docx")
    write_pdf(out / "multilang_lab.pdf")
    src = out / "source_files"
    src.mkdir(exist_ok=True)
    for name, code in (("Marks.java", JAVA), ("calc.c", C), ("vectors.cpp", CPP), ("lists.pl", PROLOG),
                       ("maths.lisp", LISP), ("words.py", PYTHON)):
        (src / name).write_text(code + "\n", encoding="utf-8")
    print("wrote", out)


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE)
