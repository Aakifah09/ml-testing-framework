"""Builds the documents used to test the upload page (streamlit_app.py) and the --source option.

One document per supported format, each made to exercise something specific:
page furniture and printed line numbers in a PDF, curly quotes and code in a table in Word,
fenced blocks in Markdown, notebook cells, <pre> blocks in HTML, plain text, functions that
crash on some inputs (for the Debugging tab), a scanned PDF with no text, and a file with no code.

    python examples/test_documents/make_test_documents.py

See README.md in this folder for what each document should produce.
"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent

# ------------------------------------------------------------------ 01 PDF lab manual
LAB = [
    ("Experiment 5: Shopping discount", [
        ("p", "Aim: Return the price after a percentage discount. Invalid percentages are rejected."),
        ("numbered", '''def discount(price, percent):
    if percent < 0 or percent > 100:
        raise ValueError("percent must be 0-100")
    if price <= 0:
        return 0
    return price - price * percent / 100'''),
        ("p", "Output: discount(200, 10) gives 180.0"),
    ]),
    ("Experiment 6: Body mass index", [
        ("p", "Aim: Classify a BMI value into the WHO categories."),
        ("numbered", '''def bmi_category(bmi):
    if bmi < 18.5:
        return "underweight"
    elif bmi < 25:
        return "normal"
    elif bmi < 30:
        return "overweight"
    return "obese"'''),
        ("p", "Aim: Decide whether a year is a leap year."),
        ("numbered", '''def leap_year(year):
    if year % 400 == 0:
        return True
    if year % 100 == 0:
        return False
    return year % 4 == 0'''),
        ("p", "Result: All test cases passed."),
    ]),
]


def make_lab_pdf(path: Path) -> None:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    c = canvas.Canvas(str(path), pagesize=A4)
    width, height = A4
    for number, (title, items) in enumerate(LAB, 1):
        c.setFont("Helvetica", 9)
        c.drawString(72, height - 40, "Programming Lab Record - Semester 3")      # repeated page header
        c.drawCentredString(width / 2, 30, f"- {number} -")                       # page number footer
        y = height - 80
        c.setFont("Helvetica-Bold", 13)
        c.drawString(72, y, title)
        y -= 26
        for kind, text in items:
            if kind == "p":
                c.setFont("Helvetica", 11)
                c.drawString(72, y, text)
                y -= 21
                continue
            c.setFont("Courier", 10)
            for i, line in enumerate(text.splitlines(), 1):
                indent = len(line) - len(line.lstrip())
                c.drawString(72, y, f"{i:>2}")                                    # printed line numbers
                c.drawString(100 + indent * 6.0, y, line.lstrip())                # indentation = x position only
                y -= 13
            y -= 12
        c.showPage()
    c.save()


# ------------------------------------------------------------------ 02 Word assignment with bugs
def make_buggy_docx(path: Path) -> None:
    import docx
    from docx.shared import Pt

    d = docx.Document()
    d.add_heading("Assignment 3 - Marks and text (student submission)", level=1)
    d.add_paragraph("Q1. Return the average of a list of marks.")
    for line in ["def average(marks):", "    total = 0", "    for m in marks:", "        total += m",
                 "    return total / len(marks)"]:
        run = d.add_paragraph().add_run(line)
        run.font.name, run.font.size = "Consolas", Pt(10)
    d.add_paragraph("Q2. Return the first word of a sentence. (Word changed the quotes into “smart quotes”.)")
    table = d.add_table(rows=1, cols=1)
    cell = table.rows[0].cells[0]
    code = ["def first_word(sentence):", "    words = sentence.split(“ ”)", "    return words[0].strip()"]
    cell.paragraphs[0].text = code[0]
    for line in code[1:]:
        cell.add_paragraph(line)
    d.add_paragraph("Q3. Divide a by b, returning a message when b is zero.")
    for line in ["def safe_divide(a, b):", "\tif b == 0:", "\t\treturn ‘undefined’", "\treturn a / b"]:
        d.add_paragraph(line)
    d.add_paragraph("Q4. Return the percentage of marks scored out of a maximum.")
    for line in ["def percentage(scored, maximum):", "    return round(scored * 100 / maximum, 2)"]:
        d.add_paragraph(line)
    d.add_paragraph("Declaration: this is my own work.")
    d.save(str(path))


# ------------------------------------------------------------------ 03 Markdown tutorial
MARKDOWN = '''# Tutorial 4: Strings

Count the vowels in a string:

```python
def count_vowels(text):
    count = 0
    for ch in text.lower():
        if ch in "aeiou":
            count += 1
    return count
```

Shift every letter by k places (Caesar cipher):

```python
def caesar(text, k):
    out = ""
    for ch in text:
        if ch.isalpha():
            out += chr((ord(ch.lower()) - 97 + k) % 26 + 97)
        else:
            out += ch
    return out
```

The largest number in a list, in PicoLisp:

```lisp
(de max-list (Lst)
   (let M (car Lst)
      (for X (cdr Lst)
         (when (> X M)
            (setq M X) ) )
      M ) )
```

The same idea in C (not tested by mltest, it is skipped):

```c
int max(int a, int b) { return a > b ? a : b; }
```
'''


# ------------------------------------------------------------------ 04 Jupyter notebook
def make_notebook(path: Path) -> None:
    def md(text):
        return {"cell_type": "markdown", "metadata": {}, "source": text}

    def code(text):
        return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": text}

    cells = [
        md("# Week 6: number puzzles\nTwo functions from the lab, with a quick check."),
        code("def fibonacci(n):\n    if n < 0:\n        raise ValueError(\"n must be non-negative\")\n"
             "    a, b = 0, 1\n    for _ in range(n):\n        a, b = b, a + b\n    return a"),
        md("An Armstrong number equals the sum of its digits, each raised to the number of digits."),
        code("def is_armstrong(n):\n    if n < 0:\n        return False\n    digits = str(n)\n"
             "    power = len(digits)\n    total = 0\n    for d in digits:\n        total += int(d) ** power\n"
             "    return total == n"),
        code("print(fibonacci(10), is_armstrong(153))"),
    ]
    notebook = {"cells": cells, "metadata": {"language_info": {"name": "python"}}, "nbformat": 4,
                "nbformat_minor": 5}
    path.write_text(json.dumps(notebook, indent=1), encoding="utf-8")


# ------------------------------------------------------------------ 05 HTML page
HTML = '''<!DOCTYPE html>
<html><head><title>List exercises</title></head>
<body>
<h1>List exercises</h1>
<p>Remove duplicates while keeping the original order:</p>
<pre><code>def remove_duplicates(items):
    seen = []
    for x in items:
        if x not in seen:
            seen.append(x)
    return seen
</code></pre>
<p>Return the second largest value. (This version has a bug: try a list with one value.)</p>
<pre><code>def second_largest(numbers):
    unique = sorted(set(numbers))
    return unique[-2]
</code></pre>
<p>Rotate a list left by k places:</p>
<pre><code>def rotate_left(items, k):
    if not items:
        return items
    k = k % len(items)
    return items[k:] + items[:k]
</code></pre>
</body></html>
'''

# ------------------------------------------------------------------ 06 plain text exam answers
TEXT = '''EXAM ANSWERS - Programming Fundamentals

Answer 1 (Python): classify a triangle from its three sides.

def triangle_type(a, b, c):
    if a <= 0 or b <= 0 or c <= 0:
        return "invalid"
    if a + b <= c or a + c <= b or b + c <= a:
        return "not a triangle"
    if a == b == c:
        return "equilateral"
    if a == b or b == c or a == c:
        return "isosceles"
    return "scalene"

Answer 2 (PicoLisp): factorial and the absolute difference of two numbers.

(de fact (N)
   (if (> N 1)
      (* N (fact (dec N)))
      1 ) )

(de abs-diff (A B)
   (if (> A B)
      (- A B)
      (- B A) ) )

End of answers.
'''


# ------------------------------------------------------------------ 07 scanned PDF (image only)
def make_scanned_pdf(path: Path) -> None:
    from PIL import Image, ImageDraw
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas

    image = Image.new("RGB", (1200, 500), "white")
    draw = ImageDraw.Draw(image)
    for i, line in enumerate(["def square(x):", "    return x * x", "", "print(square(4))"]):
        draw.text((60, 60 + i * 60), line, fill="black")
    c = canvas.Canvas(str(path), pagesize=A4)
    c.drawImage(ImageReader(image), 50, 450, width=500, height=210)   # a picture of code: no text layer
    c.showPage()
    c.save()


# ------------------------------------------------------------------ 08 Word file with no code
def make_no_code_docx(path: Path) -> None:
    import docx

    d = docx.Document()
    d.add_heading("Meeting notes", level=1)
    d.add_paragraph("We discussed the project timeline and agreed to finish testing by Friday.")
    d.add_paragraph("Action items: update the report, prepare the slides, book the lab.")
    d.save(str(path))


if __name__ == "__main__":
    make_lab_pdf(HERE / "01_lab_manual.pdf")
    make_buggy_docx(HERE / "02_assignment_with_bugs.docx")
    (HERE / "03_tutorial_strings.md").write_text(MARKDOWN, encoding="utf-8")
    make_notebook(HERE / "04_notebook_numbers.ipynb")
    (HERE / "05_list_exercises.html").write_text(HTML, encoding="utf-8")
    (HERE / "06_exam_answers.txt").write_text(TEXT, encoding="utf-8")
    make_scanned_pdf(HERE / "07_scanned_page.pdf")
    make_no_code_docx(HERE / "08_no_code.docx")
    print("wrote 8 test documents to", HERE)
