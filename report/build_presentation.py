"""Seminar presentation in the BITS Pilani Dubai template (Presentation template _project.pptx).

    python report/build_presentation.py    -> report/Project_Presentation.pptx

Every content slide uses the template's own "Title and Content" layout, so the logo strip, the coloured
bars and the footer come from the template unchanged.
"""
from __future__ import annotations

import copy
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Emu, Inches, Pt

HERE = Path(__file__).resolve().parent
FIG = HERE / "figures"
TEMPLATE = Path.home() / "Downloads" / "Presentation  template _project (1).pptx"
OUT = HERE / "Project_Presentation_16_slides.pptx"

TITLE = "Software Design Patterns for ML Applications in Automated Software Testing"
SHORT = "Design Patterns for ML-Based Testing"
NAVY = RGBColor(0x1F, 0x1F, 0x5C)

prs = Presentation(str(TEMPLATE))
LAYOUT = prs.slides[2].slide_layout                         # "Title and Content"
FOOTER_SPS = [copy.deepcopy(sh._element) for sh in prs.slides[2].shapes
              if sh.is_placeholder and sh.placeholder_format.idx in (2, 3, 4)]
_n = 4                                                      # slides already in the template


def _set(tf, text: str) -> None:
    """Replace the text of a frame, keeping the formatting of its first run."""
    p = tf.paragraphs[0]
    for extra in tf.paragraphs[1:]:
        extra._p.getparent().remove(extra._p)
    if p.runs:
        p.runs[0].text = text
        for r in p.runs[1:]:
            r._r.getparent().remove(r._r)
    else:
        p.text = text


def footer(slide, number: int) -> None:
    tree = slide.shapes._spTree
    for el in FOOTER_SPS:
        tree.append(copy.deepcopy(el))
    for sh in slide.shapes:
        if sh.is_placeholder and sh.placeholder_format.idx == 3:
            _set(sh.text_frame, SHORT)


def bullets(tf, items, size=18) -> None:
    tf.clear()
    tf.word_wrap = True
    first = True
    for item in items:
        level = 0
        if isinstance(item, tuple):
            level, item = item
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.level = level
        parts = item.split("**")
        for k, part in enumerate(parts):
            if not part:
                continue
            r = p.add_run()
            r.text = part
            r.font.size = Pt(size - 2 * level)
            r.font.bold = k % 2 == 1
        p.space_after = Pt(4)


def picture(slide, name: str, left, top, max_w, max_h):
    w, h = Image.open(FIG / name).size
    scale = min(max_w / w, max_h / h)
    pw, ph = int(w * scale), int(h * scale)
    pic = slide.shapes.add_picture(str(FIG / name), int(left + (max_w - pw) / 2), int(top), pw, ph)
    pic.name = name
    return pic


def table(slide, rows, left, top, width, col_w=None, size=12, row_h=0.32):
    shape = slide.shapes.add_table(len(rows), len(rows[0]), Inches(left), Inches(top), Inches(width),
                                   Inches(row_h * len(rows)))
    t = shape.table
    widths = col_w or [width / len(rows[0])] * len(rows[0])
    for j, w in enumerate(widths):
        t.columns[j].width = Inches(w)
    for i, row in enumerate(rows):
        for j, text in enumerate(row):
            cell = t.cell(i, j)
            cell.text = str(text)
            for p in cell.text_frame.paragraphs:
                for r in p.runs:
                    r.font.size = Pt(size)
                    r.font.bold = i == 0
                    if i == 0:
                        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
            cell.margin_top = cell.margin_bottom = Inches(0.03)
            if i == 0:
                cell.fill.solid()
                cell.fill.fore_color.rgb = NAVY
    return shape


def slide(title: str, items=None, notes: str = "", body_w: float = 9.0, size: int = 18):
    global _n
    _n += 1
    s = prs.slides.add_slide(LAYOUT)
    for sh in s.placeholders:
        idx = sh.placeholder_format.idx
        if idx == 10:
            sh.text_frame.text = title
            for r in sh.text_frame.paragraphs[0].runs:
                r.font.size = Pt(30 if len(title) <= 34 else 24)
        elif idx == 1:
            if items:
                sh.left, sh.top, sh.width, sh.height = Inches(0.33), Inches(1.55), Inches(body_w), Inches(5.4)
                bullets(sh.text_frame, items, size)
            else:
                sh._element.getparent().remove(sh._element)
    footer(s, _n)
    if notes:
        s.notes_slide.notes_text_frame.text = notes
    return s


IN = Inches(1)

# ------------------------------------------------------------------------------------------- slides 1-3
s1, s2, s3, s_ref = prs.slides[0], prs.slides[1], prs.slides[2], prs.slides[3]
title_ph = next(sh for sh in s1.placeholders if sh.placeholder_format.idx == 0)
lines = [f"Project: {TITLE}",
         "Course No & Name: [Course No.] [Course Name]",
         "Student ID & Name: 2023A7PS0222U, Aakifah Minhaj",
         "Project Supervisor: Prof. Vijayakumar Balakrishnan",
         "Date of Seminar: [Date]",
         "Examiner(s): [Examiner names]"]
tf = title_ph.text_frame
paras = tf.paragraphs
for p, text in zip(paras, lines[1:]):
    pass
tf.clear()
for k, text in enumerate(lines):
    p = tf.paragraphs[0] if k == 0 else tf.add_paragraph()
    r = p.add_run()
    r.text = text
    r.font.size = Pt(20 if k == 0 else 16)
    r.font.bold = True
for sh in s1.placeholders:
    if sh.placeholder_format.idx == 3:
        _set(sh.text_frame, SHORT)
s1.notes_slide.notes_text_frame.text = (
    "Good morning. My name is Aakifah Minhaj, and my project is on software design patterns for machine "
    "learning applications in automated software testing, supervised by Prof. Vijayakumar Balakrishnan.")

body = next(sh for sh in s2.placeholders if sh.placeholder_format.idx == 10)
tf = body.text_frame
texts = ["I SEMESTER 2026-27", "Project Area: Software Engineering (Software Testing and Machine Learning)",
         f"Project Title: {TITLE}"]
non_empty = [p for p in tf.paragraphs if p.text.strip()]
for p, text in zip(non_empty, texts):
    if p.runs:
        p.runs[0].text = text
        for r in p.runs[1:]:
            r.text = ""
for p in non_empty[1:]:
    for r in p.runs:
        r.font.size = Pt(18)

outline = next(sh for sh in s3.placeholders if sh.placeholder_format.idx == 1)
bullets(outline.text_frame, [
    "1. Introduction and motivation",
    "2. Objectives",
    "3. Problem description",
    "4. Literature review    5. Research gaps",
    "6. Resources and data collection",
    "7. Experimental setup and architecture",
    "8. Algorithm and data structure design",
    "9. User interface and test scenario",
    "10. Performance analysis",
    "11. Usefulness, conclusion and further work",
    "12. Demonstration and journal plan",
    "References"], 18)
for sh in s3.placeholders:
    if sh.placeholder_format.idx == 3:
        _set(sh.text_frame, SHORT)

# ------------------------------------------------------------------------------------------- content
slide("1. Introduction and Motivation", [
    "ML can help testing with three tasks: **test case generation**, **defect prediction** and "
    "**test oracles** (is an output correct?).",
    "ML testing tools are tied to fixed programs: input ranges and correctness rules are written by hand.",
    "Teaching code lives in PDF and Word files, with broken quotes and lost indentation.",
    "ML systems become 'glue code' that is hard to extend or compare [3].",
    "This project builds **mltest**: a Python framework where **seven design patterns** organise all three "
    "tasks, and which is **specification-free**: point it at any Python file or document and it tests it."],
    size=17)

slide("2. Objectives", [
    "Pipeline organised by Singleton, Factory, Strategy, Decorator, Observer, Adapter and Ensemble patterns.",
    "Four test-generation strategies: random, equivalence class (ECP), search-based, ML-guided.",
    "Defect prediction with several classifiers and an ensemble on McCabe and Halstead metrics.",
    "Rule, metamorphic, ML and hybrid oracles, mined automatically when no specification exists.",
    "Infer input types, ranges and equivalence classes from code; extract programs from documents.",
    "Evaluate on a 28-function benchmark and real documents; provide a web interface."], size=17)

slide("3. Problem Description", [
    "**Problem:** build a modular ML testing framework that tests **any external Python program**, from "
    "files or documents, **without a hand-written specification**.",
    "**What to test?** a small input set that exercises every behaviour → equivalence classes, search, ML.",
    "**Where are bugs likely?** → defect prediction from code metrics.",
    "**Is this output wrong?** the oracle problem [13] → mined rules, metamorphic relations, ML, hybrid.",
    "**How good are the tests?** plant small bugs (mutants) and count how many are caught [8].",
    "**Inputs:** .py, PDF, DOCX, MD, TXT, IPYNB, HTML. **Outputs:** pytest files, reports, risk ranking.",
    "**Scope:** deterministic Python functions and input() scripts."], size=16)

slide("4. Literature Review", [
    "**Design patterns and ML systems:** Gamma et al. [4]; Sculley et al. [3] (technical debt in ML); "
    "Washizaki et al. [5] (patterns for ML); Zhang et al. [2] (ML testing survey).",
    "**Test generation:** equivalence partitioning [1], [16]; search-based testing, EvoSuite [6], [7]; "
    "LLM-based generation [17].",
    "**Mutation testing:** Jia and Harman [8]: planted faults measure test strength.",
    "**Defect prediction:** Menzies et al. [9], Lessmann et al. [10]; Hall et al. [11]: use F1 and "
    "ROC-AUC, not accuracy.",
    "**Oracles:** Barr et al. [13] (oracle problem); metamorphic testing [14]; Daikon invariants [21]."],
    size=16)

s = slide("5. Research Gaps Addressed")
table(s, [["Gap in existing work", "How this project addresses it"],
          ["No complete pattern-based framework for ML testing", "7 patterns organise generation, prediction "
           "and oracles in one pipeline"],
          ["Equivalence classes written by hand from a specification", "classes inferred automatically from "
           "the code"],
          ["Oracles need a written specification", "rules and metamorphic relations mined from executions"],
          ["Defect models only evaluated on datasets", "models applied to the user's own functions"],
          ["Tools work on clean source files only", "code extracted and repaired from PDF, Word, notebooks"],
          ["ML components hard to compare fairly", "Factory + Strategy: swap models, strategies, oracles"]],
      0.4, 1.6, 9.2, [4.3, 4.9], size=13, row_h=0.62)

slide("6. Resources and Data Collection", [
    "**Hardware:** standard laptop (Windows 11) and the university Ubuntu machine; no GPU needed.",
    "**Software:** Python 3, scikit-learn, PyTorch, pandas, NumPy, pytest, pdfplumber, python-docx, "
    "Streamlit, matplotlib, Git.",
    "**Benchmark:** 28 Python functions, 7 in each of 4 categories, with no specification.",
    "**Built-in programs:** triangle, days_in_month, gcd, insertion_sort (with written rules).",
    "**Defect data:** NASA-style data (2,000 modules, 20 metrics); real KC1 via OpenML.",
    "**Test documents:** 8 files in 7 formats; **mutants** generated automatically from the code."],
    size=16)

s = slide("7. Experimental Setup and Architecture", [
    "Seed 42; 200 executions per function and strategy.",
    "Success: inputs inferred, tests pass on re-run, 100% branch coverage, mutation score ≥ 0.8.",
    "Metrics: coverage, mutation score, precision, recall, F1, ROC-AUC.",
    "Pipeline: Load → Preprocess → Execute → Evaluate → Report.",
    "Patterns: Singleton (config), Factory (creation), Strategy (algorithms), Decorator (logging), "
    "Observer (events), Adapter (models, programs), Ensemble (voting)."], body_w=5.0, size=14)
picture(s, "fig1_pipeline.png", Inches(5.4), Inches(1.45), Inches(4.3), Inches(5.6))

slide("8. Algorithm and Data Structure Design", [
    "**Inference:** len(p) → list, p.lower() → string, p % 4 → number; ranges from compared constants.",
    "**Classes:** < c, = c, > c; % m == 0 / != 0; empty / one / many; sorted, duplicates ...",
    (1, "grade(score) → 11 classes: < 0, = 0, (0, 50), = 50, ..., = 100, > 100"),
    "**ECP:** one input per class + boundaries c - 1, c, c + 1; **ML-guided:** classifier steers inputs "
    "to rare paths.",
    "**Data structures:** ProgramBase (run, mutants, facts); test case (input, output, branches, killed "
    "mutants); mutant (line, change); oracle verdict (PASS / FAIL, reason).",
    "**Outputs:** CSV + JSON per module, pytest files, summary.md."], size=15)

s = slide("9. User Interface and Test Scenario")
picture(s, "demo_1_code.png", Inches(0.25), Inches(1.5), Inches(4.7), Inches(3.9))
picture(s, "demo_3_debugging.png", Inches(5.05), Inches(1.5), Inches(4.7), Inches(3.9))
tb = s.shapes.add_textbox(Inches(0.4), Inches(5.5), Inches(9.2), Inches(1.4)).text_frame
bullets(tb, ["Streamlit app: choose a file → see the code found → run tests → 5 result tabs.",
             "Scenario: Word assignment with 4 functions; found average([]) and percentage(-3, 0) raise "
             "ZeroDivisionError; every planted bug caught by a boundary input."], 13)

s = slide("10. Performance Analysis")
picture(s, "fig_strategies_python.png", Inches(0.2), Inches(1.45), Inches(4.7), Inches(3.0))
picture(s, "fig_oracles.png", Inches(5.0), Inches(1.6), Inches(4.8), Inches(2.6))
tb = s.shapes.add_textbox(Inches(0.4), Inches(4.65), Inches(9.2), Inches(2.3)).text_frame
bullets(tb, ["26 of 28 benchmark functions passed; ECP: 0.947 with 24 tests vs random: 0.930 with 200 (8× fewer).",
             "The 2 failures are equivalent mutants, not weak tests.",
             "Oracles: written rules F1 0.94, no false alarms; mined rules precision 0.95.",
             "Defect models: SVM best F1 (0.51), neural network best ROC-AUC (0.79).",
             "Mutation analysis cost: O(F × M × T × C)."], 14)

slide("11. Usefulness, Conclusion and Further Work", [
    "**Usefulness:** test lab manuals and assignments from PDF/Word; regression tests; risk-based review; "
    "a test bed for comparing strategies, models and oracles.",
    "**Conclusion:** a specification-free ML testing framework organised by seven design patterns; "
    "26/28 functions passed with full branch coverage; new parts added without changing existing modules.",
    "**Further work:**",
    (1, "detect equivalent mutants automatically"),
    (1, "more languages (C, Java) through new Adapters"),
    (1, "language models to explain bugs; classes and stateful programs; OCR for scans"),
    (1, "multi-seed experiments and real defect data")], size=16)

s = slide("12. Demonstration and Journal Plan")
picture(s, "demo_2_tests.png", Inches(0.3), Inches(1.45), Inches(4.3), Inches(5.5))
tb = s.shapes.add_textbox(Inches(4.8), Inches(1.6), Inches(4.9), Inches(5.3)).text_frame
bullets(tb, ["**Live demo:** streamlit run streamlit_app.py",
             (1, "sample 02 → code found → Run tests"),
             (1, "Tests, Debugging, Defect risk, Oracles tabs"),
             "**Journal paper** (IEEE format, ready):",
             (1, "Software Testing, Verification and Reliability (Wiley)"),
             (1, "Software Quality Journal (Springer)"),
             (1, "Journal of Systems and Software (Elsevier)"),
             (1, "IEEE Access"),
             "Next: multi-seed experiments, choose journal with supervisor, submit."], 14)

# ------------------------------------------------------------------------------------------- references
refs = next(sh for sh in s_ref.placeholders if sh.placeholder_format.idx == 1)
bullets(refs.text_frame, [
    "[1] G. J. Myers, C. Sandler, T. Badgett, The Art of Software Testing, 3rd ed. Wiley, 2011.",
    "[2] J. M. Zhang, M. Harman, L. Ma, Y. Liu, “Machine learning testing: Survey, landscapes and "
    "horizons,” IEEE TSE, vol. 48, no. 1, 2022.",
    "[3] D. Sculley et al., “Hidden technical debt in machine learning systems,” NeurIPS, 2015.",
    "[4] E. Gamma, R. Helm, R. Johnson, J. Vlissides, Design Patterns. Addison-Wesley, 1994.",
    "[8] Y. Jia, M. Harman, “An analysis and survey of the development of mutation testing,” "
    "IEEE TSE, vol. 37, no. 5, 2011.",
    "[9] T. Menzies, J. Greenwald, A. Frank, “Data mining static code attributes to learn defect "
    "predictors,” IEEE TSE, vol. 33, no. 1, 2007.",
    "[13] E. T. Barr et al., “The oracle problem in software testing: A survey,” IEEE TSE, vol. 41, "
    "no. 5, 2015.",
    "Full list of 21 references in the project report.",
    "ACKNOWLEDGEMENTS: Prof. Vijayakumar Balakrishnan and BITS Pilani, Dubai Campus.",
    "**THANK YOU**"], 12)
for sh in s_ref.placeholders:
    if sh.placeholder_format.idx == 3:
        _set(sh.text_frame, SHORT)

# move the references slide to the end
ids = prs.slides._sldIdLst
ref_id = ids[3]
ids.remove(ref_id)
ids.append(ref_id)

prs.save(str(OUT))
print("wrote", OUT, len(prs.slides), "slides")
