"""Builds the sample documents in this folder: a lab-manual PDF, a Word assignment and a Markdown note.

They imitate how code usually arrives: mixed with prose, sample output,
page headers and numbers, code in a table, curly quotes from Word, and
programs in languages mltest does not test (C), which it reports and skips.

    python examples/documents/make_samples.py
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent

LAB_PAGES = [
    ("Experiment 1: Number classification", [
        ("p", "Aim: Write a Python function that classifies a number as positive, negative or zero, "
              "and a function that returns the larger of two numbers."),
        ("p", "Program:"),
        ("code", '''def classify(n):
    if n > 0:
        return "positive"
    elif n < 0:
        return "negative"
    else:
        return "zero"


def larger(a, b):
    if a >= b:
        return a
    return b'''),
        ("p", "Output:"),
        ("p", "classify(5) gives positive and larger(3, 9) gives 9."),
        ("p", "Result: The program was executed successfully."),
    ]),
    ("Experiment 2: Factorial and prime check", [
        ("p", "Aim: Write functions to compute the factorial of n and to test whether n is prime."),
        ("code", '''def factorial(n):
    if n < 0:
        raise ValueError("negative")
    result = 1
    for i in range(2, n + 1):
        result *= i
    return result

def is_prime(n):
    if n < 2:
        return False
    i = 2
    while i * i <= n:
        if n % i == 0:
            return False
        i += 1
    return True'''),
        ("p", "Result: Verified for several inputs."),
    ]),
    ("Experiment 3: Simple interest (script)", [
        ("p", "Aim: Read principal, rate and time from the user and print the simple interest."),
        ("code", '''p = float(input("Principal: "))
r = float(input("Rate: "))
t = int(input("Years: "))
si = p * r * t / 100
if si > 1000:
    print("High interest", si)
else:
    print("Interest", si)'''),
        ("p", "Sample run: Principal: 1000  Rate: 5  Years: 2  gives Interest 100.0"),
    ]),
    ("Experiment 4: The same in C and PicoLisp", [
        ("p", "The C version below is for comparison only."),
        ("code", '''#include <stdio.h>
int main() {
    int n = 5;
    printf("%d", n * n);
    return 0;
}'''),
        ("p", "PicoLisp versions of the gcd and the sum of a list:"),
        ("code", '''(de gcd (A B)
   (if (=0 B)
      (abs A)
      (gcd B (% A B)) ) )

(de sum-list (Lst)
   (let S 0
      (for X Lst
         (inc 'S X) )
      S ) )'''),
    ]),
]


def make_pdf(path: Path) -> None:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    c = canvas.Canvas(str(path), pagesize=A4)
    width, height = A4
    for number, (title, items) in enumerate(LAB_PAGES, 1):
        c.setFont("Helvetica", 9)
        c.drawString(72, height - 40, "Software Testing Lab Manual - Department of CSE")   # header on every page
        c.drawCentredString(width / 2, 30, f"Page {number} of {len(LAB_PAGES)}")           # footer page number
        y = height - 80
        c.setFont("Helvetica-Bold", 13)
        c.drawString(72, y, title)
        y -= 26
        for kind, text in items:
            if kind == "p":
                c.setFont("Helvetica", 11)
                for chunk in [text[i:i + 90] for i in range(0, len(text), 90)]:
                    c.drawString(72, y, chunk)
                    y -= 15
                y -= 6
            else:
                c.setFont("Courier", 10)
                for line in text.splitlines():
                    indent = len(line) - len(line.lstrip())
                    # PDF text has no leading spaces: indentation is only the x position
                    c.drawString(90 + indent * 6.0, y, line.lstrip())
                    y -= 13
                y -= 10
        c.showPage()
    c.save()


def make_docx(path: Path) -> None:
    import docx
    from docx.shared import Pt

    d = docx.Document()
    d.add_heading("Assignment 2 - String and list programs", level=1)
    d.add_paragraph("Q1. Write a function that checks whether a word is a palindrome (ignoring case).")
    for line in ['def is_palindrome(word):',
                 '    w = word.lower()',
                 '    return w == w[::-1]']:
        p = d.add_paragraph(line)
        p.runs[0].font.name = "Consolas"
        p.runs[0].font.size = Pt(10)
    d.add_paragraph("Q2. Count the words longer than k characters. "
                    "(Word turned the quotes below into “smart quotes”.)")
    table = d.add_table(rows=1, cols=1)
    cell = table.rows[0].cells[0]
    cell.text = ""
    code = ['def count_long_words(sentence, k):',
            '    count = 0',
            '    for w in sentence.split(“ ”):',
            '        if len(w) > k:',
            '            count += 1',
            '    return count']
    cell.paragraphs[0].text = code[0]
    for line in code[1:]:
        cell.add_paragraph(line)
    d.add_paragraph("Q3. Return the grade for a mark out of 100.")
    for line in ['def grade(mark):', '\tif mark >= 75:', '\t\treturn ‘distinction’',
                 '\telif mark >= 40:', '\t\treturn ‘pass’', '\treturn ‘fail’']:
        d.add_paragraph(line)
    d.add_paragraph("All programs were tested with sample inputs.")
    d.save(str(path))


def make_markdown(path: Path) -> None:
    path.write_text("""# Notes: list utilities

Two helper functions from the tutorial.

```python
def running_total(xs):
    out, total = [], 0
    for x in xs:
        total += x
        out.append(total)
    return out
```

And one in PicoLisp:

```lisp
(de count-even (Lst)
   (cnt '((X) (=0 (% X 2))) Lst) )
```

```java
public static void main(String[] args) { System.out.println("ignored"); }
```
""", encoding="utf-8")


if __name__ == "__main__":
    make_pdf(HERE / "lab_manual.pdf")
    make_docx(HERE / "assignment.docx")
    make_markdown(HERE / "notes.md")
    print("wrote lab_manual.pdf, assignment.docx and notes.md")
