"""Builds the 30-page project report (BITS Pilani, Dubai Campus format).

    python experiments/make_report_figures.py      # figures used below
    python report/build_report.py                  # -> report/Project_Report_30_pages.docx (+ .pdf via Word)

The .docx contains Word fields (table of contents, lists of tables/figures, page numbers). When Microsoft
Word is available (Windows, pywin32) the script opens the file in Word, updates the fields and exports
the PDF; otherwise update the fields in Word yourself (Ctrl+A, F9).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

HERE = Path(__file__).resolve().parent
FIG = HERE / "figures"
OUT = HERE / "Project_Report_30_pages.docx"
FONT = "Times New Roman"
MONO = "Consolas"

TITLE = "Implementation of Software Design Patterns for Machine Learning Applications in Automated Software Testing"
SUBTITLE = "Specification-Free Test Case Generation, Defect Prediction and Test Oracle Creation for Python and PicoLisp"
STUDENT = "Aakifah Minhaj"
SUPERVISOR = "Vijayakumar Balakrishnan"
SUPERVISOR_DEPT = "Department of Computer Science"
MONTH = "November 2026"

doc = Document()
_chapter = 0
_fig = 0
_tab = 0
_appendix = ""


# =========================================================================== low-level helpers

def _field(paragraph, instr: str, placeholder: str = "") -> None:
    """Insert a Word field (TOC, PAGE, ...) into a paragraph."""
    def fld(kind: str):
        el = OxmlElement("w:fldChar")
        el.set(qn("w:fldCharType"), kind)
        if kind == "begin":
            el.set(qn("w:dirty"), "true")
        return el
    run = paragraph.add_run()
    run._r.append(fld("begin"))
    run = paragraph.add_run()
    text = OxmlElement("w:instrText")
    text.set(qn("xml:space"), "preserve")
    text.text = f" {instr} "
    run._r.append(text)
    run = paragraph.add_run()
    run._r.append(fld("separate"))
    paragraph.add_run(placeholder)
    run = paragraph.add_run()
    run._r.append(fld("end"))


def _shade(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def _borders(table, style: str = "single") -> None:
    tbl_pr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), style)
        if style != "nil":
            el.set(qn("w:sz"), "4")
            el.set(qn("w:color"), "000000")
        borders.append(el)
    tbl_pr.append(borders)


def _cell_margins(table, top=40, bottom=40, left=80, right=80) -> None:
    tbl_pr = table._tbl.tblPr
    mar = OxmlElement("w:tblCellMar")
    for edge, value in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:w"), str(value))
        el.set(qn("w:type"), "dxa")
        mar.append(el)
    tbl_pr.append(mar)


def runs(paragraph, text: str, size: float | None = None, bold: bool = False, italic: bool = False) -> None:
    """Mini markup: **bold**, *italic*, `code`."""
    for part in re.split(r"(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)", text):
        if not part:
            continue
        b, i, mono = bold, italic, False
        if part.startswith("**"):
            part, b = part[2:-2], True
        elif part.startswith("*") and part.endswith("*") and len(part) > 1:
            part, i = part[1:-1], True
        elif part.startswith("`"):
            part, mono = part[1:-1], True
        run = paragraph.add_run(part)
        run.bold, run.italic = b, i
        if mono:
            run.font.name = MONO
            run.font.size = Pt((size or 12) - 1.5)
        elif size:
            run.font.size = Pt(size)


# =========================================================================== styles and sections

def setup() -> None:
    s = doc.sections[0]
    s.page_width, s.page_height = Cm(21.0), Cm(29.7)
    s.top_margin = s.bottom_margin = Cm(2.54)
    s.left_margin, s.right_margin = Cm(3.0), Cm(2.54)
    s.footer_distance = Cm(1.25)
    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = FONT
    normal.font.size = Pt(12)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    pf = normal.paragraph_format
    pf.space_before, pf.space_after = Pt(0), Pt(6)
    pf.line_spacing = 1.35
    for name, size, before, after in (("Heading 1", 16, 0, 12), ("Heading 2", 13, 10, 4), ("Heading 3", 12, 8, 2)):
        st = styles[name]
        st.font.name, st.font.size, st.font.bold = FONT, Pt(size), True
        st.font.italic = False
        st.font.color.rgb = RGBColor(0, 0, 0)
        rpr = st.element.get_or_add_rPr()
        fonts = rpr.find(qn("w:rFonts"))
        if fonts is None:
            fonts = OxmlElement("w:rFonts")
            rpr.append(fonts)
        for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
            fonts.set(qn(attr), FONT)
        for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
            if fonts.get(qn(attr)) is not None:
                del fonts.attrib[qn(attr)]
        st.paragraph_format.space_before, st.paragraph_format.space_after = Pt(before), Pt(after)
        st.paragraph_format.line_spacing = 1.15
        st.paragraph_format.keep_with_next = True
    for name in ("Front Heading", "Table Caption", "Figure Caption"):
        st = styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        st.base_style = normal
        st.font.name = FONT
    fh = styles["Front Heading"]
    fh.font.size, fh.font.bold = Pt(16), True
    fh.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fh.paragraph_format.space_after = Pt(12)
    for name in ("Table Caption", "Figure Caption"):
        st = styles[name]
        st.font.size = Pt(11)
        st.font.bold = True
        st.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
        st.paragraph_format.line_spacing = 1.15
        st.paragraph_format.space_before, st.paragraph_format.space_after = Pt(4), Pt(10)


def _page_number_footer(section, fmt: str | None, start: int | None) -> None:
    sect = section._sectPr
    for old in sect.findall(qn("w:pgNumType")):
        sect.remove(old)
    if fmt:
        pg = OxmlElement("w:pgNumType")
        pg.set(qn("w:fmt"), fmt)
        if start is not None:
            pg.set(qn("w:start"), str(start))
        sect.append(pg)
    footer = section.footer
    footer.is_linked_to_previous = False
    p = footer.paragraphs[0]
    p.text = ""
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if fmt:
        _field(p, "PAGE", "1")


def new_section(fmt: str | None, start: int | None):
    section = doc.add_section(WD_SECTION.NEW_PAGE)
    _page_number_footer(section, fmt, start)
    return section


def page_break() -> None:
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


# =========================================================================== content helpers

def para(text: str, align=WD_ALIGN_PARAGRAPH.JUSTIFY, size: float | None = None, bold=False, italic=False,
         before: float | None = None, after: float | None = None, spacing: float | None = None, keep=False):
    p = doc.add_paragraph()
    p.alignment = align
    if before is not None:
        p.paragraph_format.space_before = Pt(before)
    if after is not None:
        p.paragraph_format.space_after = Pt(after)
    if spacing is not None:
        p.paragraph_format.line_spacing = spacing
    if keep:
        p.paragraph_format.keep_with_next = True
    runs(p, text, size=size, bold=bold, italic=italic)
    return p


def chapter(title: str, new_page: bool = True) -> None:
    global _chapter, _fig, _tab
    _chapter += 1
    _fig = _tab = 0
    p = doc.add_paragraph(style="Heading 1")
    p.paragraph_format.page_break_before = _chapter > 1 and new_page
    if not new_page:
        p.paragraph_format.space_before = Pt(18)
    p.add_run(f"Chapter {_chapter}: {title}")


def appendix(letter: str, title: str) -> None:
    global _appendix, _fig, _tab
    _appendix = letter
    _fig = _tab = 0
    p = doc.add_paragraph(style="Heading 1")
    p.paragraph_format.page_break_before = True
    p.add_run(f"Appendix {letter}: {title}")


def section(number: str, title: str) -> None:
    p = doc.add_paragraph(style="Heading 2")
    p.add_run(f"{number} {title}")


def subsection(title: str) -> None:
    p = doc.add_paragraph(style="Heading 3")
    p.add_run(title)


def front_heading(title: str, in_toc: bool = True, page_break: bool = False) -> None:
    p = doc.add_paragraph(style="Front Heading" if in_toc else "Normal")
    p.paragraph_format.page_break_before = page_break
    if not in_toc:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(12)
        r = p.add_run(title)
        r.bold, r.font.size = True, Pt(16)
    else:
        p.add_run(title)


def bullets(items: list[str]) -> None:
    for item in items:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        pf = p.paragraph_format
        pf.left_indent, pf.first_line_indent = Cm(1.0), Cm(-0.5)
        pf.space_after = Pt(3)
        runs(p, "•\t" + item)
        pf.tab_stops.add_tab_stop(Cm(1.0))


def numbered(items: list[str]) -> None:
    for n, item in enumerate(items, 1):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        pf = p.paragraph_format
        pf.left_indent, pf.first_line_indent = Cm(1.0), Cm(-0.6)
        pf.space_after = Pt(3)
        runs(p, f"{n}.\t" + item)
        pf.tab_stops.add_tab_stop(Cm(1.0))


def _label() -> str:
    return _appendix if _appendix else str(_chapter)


def figure(path: Path, caption: str, width_cm: float = 15.0) -> str:
    global _fig
    _fig += 1
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.line_spacing = 1.0
    p.add_run().add_picture(str(path), width=Cm(width_cm))
    number = f"{_label()}.{_fig}"
    doc.add_paragraph(f"Figure {number}: {caption}", style="Figure Caption")
    return number


def figure_pair(left: Path, left_caption: str, right: Path, right_caption: str, width_cm: float = 7.6) -> None:
    """Two figures side by side in a borderless table, each with its own caption."""
    global _fig
    t = doc.add_table(rows=1, cols=2)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    _borders(t, "nil")
    for cell, (path, caption) in zip(t.rows[0].cells, ((left, left_caption), (right, right_caption))):
        _fig += 1
        cell.width = Cm(width_cm + 0.2)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.space_after = Pt(0)
        p.add_run().add_picture(str(path), width=Cm(width_cm))
        cell.add_paragraph(f"Figure {_label()}.{_fig}: {caption}", style="Figure Caption")
    t.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))


def code_figure(lines: list[str], caption: str) -> str:
    global _fig
    _fig += 1
    t = doc.add_table(rows=1, cols=1)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    _borders(t)
    _cell_margins(t, 80, 80, 140, 140)
    cell = t.rows[0].cells[0]
    cell.width = Cm(15.0)
    _shade(cell, "F3F3F1")
    for k, line in enumerate(lines):
        p = cell.paragraphs[0] if k == 0 else cell.add_paragraph()
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(line if line else " ")
        r.font.name = MONO
        r.font.size = Pt(9)
    t.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
    number = f"{_label()}.{_fig}"
    doc.add_paragraph(f"Figure {number}: {caption}", style="Figure Caption")
    return number


def table(caption: str, headers: list[str], rows: list[list[str]], widths: list[float],
          size: float = 10, center_from: int = 1, compact: bool = False) -> str:
    """Caption above, header row shaded and repeated on every page."""
    global _tab
    _tab += 1
    number = f"{_label()}.{_tab}"
    cap = doc.add_paragraph(f"Table {number}: {caption}", style="Table Caption")
    cap.paragraph_format.space_before, cap.paragraph_format.space_after = Pt(8), Pt(4)
    cap.paragraph_format.keep_with_next = True
    t = doc.add_table(rows=1 + len(rows), cols=len(headers))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    _borders(t)
    if compact:
        _cell_margins(t, 0, 0, 60, 60)
    else:
        _cell_margins(t)
    for r_index, values in enumerate([headers] + rows):
        row = t.rows[r_index]
        for c, value in enumerate(values):
            cell = row.cells[c]
            cell.width = Cm(widths[c])
            p = cell.paragraphs[0]
            p.paragraph_format.line_spacing = 1.0
            p.paragraph_format.space_after = Pt(0)
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if c >= center_from and r_index > 0 or r_index == 0 \
                else WD_ALIGN_PARAGRAPH.LEFT
            if len(rows) < 18:
                p.paragraph_format.keep_with_next = r_index < len(rows)
            runs(p, value, size=size, bold=r_index == 0)
            if r_index == 0:
                _shade(cell, "E7E6E1")
        tr_pr = row._tr.get_or_add_trPr()
        tr_pr.append(OxmlElement("w:cantSplit"))
        if r_index == 0:
            tr_pr.append(OxmlElement("w:tblHeader"))
    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_after = Pt(2)
    spacer.paragraph_format.line_spacing = 1.0
    return number


# =========================================================================== front matter

def cover_and_title() -> None:
    def centred(text, size, bold=False, italic=False, before=0, after=6):
        return para(text, align=WD_ALIGN_PARAGRAPH.CENTER, size=size, bold=bold, italic=italic,
                    before=before, after=after, spacing=1.15)

    # cover
    centred("BIRLA INSTITUTE OF TECHNOLOGY AND SCIENCE, PILANI", 15, bold=True, before=24, after=2)
    centred("DUBAI CAMPUS", 15, bold=True, after=70)
    centred(TITLE, 20, bold=True, after=14)
    centred(SUBTITLE, 13, italic=True, after=70)
    centred("A PROJECT REPORT", 14, bold=True, after=8)
    centred("[Course No.]: [Course Title]", 12, after=50)
    centred("By", 12, after=6)
    centred(STUDENT, 14, bold=True, after=4)
    centred("ID No.: [ID Number]", 12, after=110)
    centred(MONTH, 12, bold=True)
    page_break()
    # title page
    centred(TITLE, 18, bold=True, before=24, after=10)
    centred(SUBTITLE, 12, italic=True, after=36)
    centred("A PROJECT REPORT", 14, bold=True, after=6)
    centred("submitted in partial fulfilment of the requirements of the course", 12, italic=True, after=4)
    centred("[Course No.]: [Course Title]", 12, after=36)
    centred("By", 12, after=6)
    centred(STUDENT, 14, bold=True, after=4)
    centred("ID No.: [ID Number]", 12, after=36)
    centred("Under the supervision of", 12, italic=True, after=6)
    centred(SUPERVISOR, 13, bold=True, after=2)
    centred(SUPERVISOR_DEPT, 12, after=70)
    centred("BIRLA INSTITUTE OF TECHNOLOGY AND SCIENCE, PILANI", 13, bold=True, after=2)
    centred("DUBAI CAMPUS", 13, bold=True, after=2)
    centred("Dubai International Academic City, Dubai, U.A.E.", 12, after=24)
    centred(MONTH, 12, bold=True)


ABSTRACT = (
    "Machine learning (ML) can automate software testing, but ML-based testing tools are usually built around "
    "a fixed set of benchmark programs whose input domains, correctness rules and metamorphic relations are "
    "written by hand, and their ML components introduce architectural problems of their own. This project "
    "designs, implements and evaluates *mltest*, a modular Python framework in which seven software design "
    "patterns (Singleton, Factory, Strategy, Decorator, Observer, Adapter and Ensemble) organise three testing "
    "activities in one Load, Preprocess, Execute, Evaluate and Report pipeline: test case generation, defect "
    "prediction and test oracle creation. The framework is specification-free: given any Python or PicoLisp "
    "source file, or a PDF, Word, Markdown, notebook or HTML document that contains code, it extracts the "
    "programs, infers parameter types and ranges from the code, partitions each input domain into "
    "equivalence classes with boundary values, generates mutants, and builds oracles from mined invariants "
    "and inferred metamorphic relations. PicoLisp is executed by an interpreter written for the framework, so "
    "coverage tracing and mutation work identically in both languages. On a benchmark of 56 functions in four "
    "categories, 26 of 28 Python and 25 of 28 PicoLisp functions met a strict success criterion (100% branch "
    "coverage and a mutation score of at least 0.8 with no specification written), and the equivalence-class "
    "strategy achieved the highest mean mutation score (0.947 and 0.952) with about one-eighth of the tests "
    "used by random testing. On the built-in programs, ML-guided generation reached a mutation score of 0.946 "
    "with 23 tests against 0.873 for 200 random tests, and the rule oracle reached an F1 of 0.940 without a "
    "false alarm.")


def abstract_sheet() -> None:
    front_heading("Abstract Sheet")
    para("BIRLA INSTITUTE OF TECHNOLOGY AND SCIENCE, PILANI, DUBAI CAMPUS", align=WD_ALIGN_PARAGRAPH.CENTER,
         size=11, bold=True, after=6, spacing=1.0)
    rows = [("Semester", "[Semester, Academic Year]"),
            ("Course Code and Title", "[Course No.]: [Course Title]"),
            ("Duration", "[Start date] to [End date]"),
            ("Date of Submission", "[Date of submission]"),
            ("Title of the Project", TITLE),
            ("ID No. / Name of the Student", f"[ID Number] / {STUDENT}"),
            ("Discipline", "[Discipline]"),
            ("Name of the Supervisor", f"{SUPERVISOR}, {SUPERVISOR_DEPT}"),
            ("Key Words", "Software design patterns; Machine learning; Automated software testing; Equivalence "
                          "class partitioning; Mutation testing; Defect prediction; Test oracle; PicoLisp"),
            ("Project Area", "Software Engineering: Software Testing and Machine Learning")]
    t = doc.add_table(rows=len(rows), cols=2)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    _borders(t)
    _cell_margins(t)
    for (k, v), row in zip(rows, t.rows):
        for c, (text, width) in enumerate(((k, 4.6), (v, 10.8))):
            cell = row.cells[c]
            cell.width = Cm(width)
            p = cell.paragraphs[0]
            p.paragraph_format.line_spacing = 1.0
            p.paragraph_format.space_after = Pt(0)
            runs(p, text, size=10.5, bold=c == 0)
    para("Abstract", align=WD_ALIGN_PARAGRAPH.LEFT, bold=True, before=10, after=2, spacing=1.0)
    para(ABSTRACT, size=10.5, spacing=1.0, after=10)
    t = doc.add_table(rows=1, cols=2)
    _borders(t, "nil")
    for cell, text in zip(t.rows[0].cells, ("Signature of the Student", "Signature of the Supervisor")):
        cell.width = Cm(7.7)
        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(16)
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        runs(p, text, size=11)


def acknowledgements() -> None:
    page_break()
    front_heading("Acknowledgements")
    para(f"The successful completion of this project has been made possible through the guidance and support of "
         f"many people. Sincere gratitude is expressed to {SUPERVISOR}, {SUPERVISOR_DEPT}, for the supervision, "
         "continuous encouragement and valuable suggestions provided at every stage of the work, and in "
         "particular for the suggestion to evaluate the framework across languages and function categories.")
    para("Thanks are extended to the Director and the faculty members of BITS Pilani, Dubai Campus, for "
         "providing the academic environment, laboratory resources and opportunities that made this work "
         "possible.")
    para("Appreciation is also expressed to the developers of the open-source tools used in this project, "
         "including Python, scikit-learn, PyTorch, pandas, NumPy, pytest, pdfplumber, python-docx and "
         "matplotlib, to the author of PicoLisp, whose reference documentation made an interpreter possible, "
         "and to the maintainers of the PROMISE and OpenML repositories for making software engineering "
         "datasets publicly available.")
    para("Finally, heartfelt thanks are expressed to family and friends for their constant encouragement and "
         "support throughout the course of this project.")
    para(STUDENT, align=WD_ALIGN_PARAGRAPH.RIGHT, bold=True, before=24)


def contents() -> None:
    page_break()
    front_heading("Table of Contents", in_toc=False)
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 1.0
    _field(p, 'TOC \\o "1-2" \\h \\z \\t "Front Heading,1"', "Right-click and choose Update Field.")
    front_heading("List of Tables", page_break=True)
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 1.0
    _field(p, 'TOC \\h \\z \\t "Table Caption,1"', "Right-click and choose Update Field.")
    front_heading("List of Figures")
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 1.0
    _field(p, 'TOC \\h \\z \\t "Figure Caption,1"', "Right-click and choose Update Field.")


def abbreviations() -> None:
    page_break()
    front_heading("List of Symbols, Abbreviations and Nomenclature")
    items = [("AST", "Abstract Syntax Tree"), ("AUC", "Area Under the (ROC) Curve"),
             ("CLI", "Command-Line Interface"), ("ECP", "Equivalence Class Partitioning"),
             ("F1", "Harmonic mean of precision and recall"), ("FNR / FPR", "False-Negative / False-Positive Rate"),
             ("GoF", "Gang of Four (Gamma, Helm, Johnson and Vlissides)"), ("LOC", "Lines of Code"),
             ("ML", "Machine Learning"), ("MLP", "Multi-Layer Perceptron"), ("MR", "Metamorphic Relation"),
             ("NASA MDP", "NASA Metrics Data Program defect datasets"),
             ("OCR", "Optical Character Recognition"), ("PUT", "Program Under Test"),
             ("ROC", "Receiver Operating Characteristic"), ("SVM", "Support Vector Machine"),
             ("v(g), ev(g), iv(g)", "McCabe cyclomatic, essential and design complexity"),
             ("n, V, D, E", "Halstead length, volume, difficulty and effort"),
             ("Mutant", "A copy of the program with one small, deliberate syntactic fault"),
             ("Mutation score", "Killed mutants divided by all mutants"),
             ("Equivalence class", "A subset of inputs that the program is expected to treat alike"),
             ("Oracle", "A mechanism that decides whether an execution passed or failed")]
    t = doc.add_table(rows=len(items), cols=2)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    _borders(t, "nil")
    for (k, v), row in zip(items, t.rows):
        for c, (text, width) in enumerate(((k, 4.4), (v, 11.0))):
            row.cells[c].width = Cm(width)
            p = row.cells[c].paragraphs[0]
            p.paragraph_format.line_spacing = 1.15
            p.paragraph_format.space_after = Pt(3)
            runs(p, text, size=11.5, bold=c == 0)


# =========================================================================== chapters

def ch1_introduction() -> None:
    chapter("Introduction")
    section("1.1", "Background")
    para("Software testing consumes a large share of development effort, and much of it, such as choosing "
         "inputs, deciding whether outputs are correct and deciding where to look for faults, is repetitive "
         "enough to automate [1]. Machine learning has been applied to all three tasks: classifiers learn which "
         "inputs exercise which paths, defect predictors learn from code metrics which modules are likely to "
         "be faulty, and learned oracles judge outputs without a hand-written expected value [2]. ML components, "
         "however, bring architectural problems with them: models must be interchangeable, experiments "
         "reproducible, and glue code tends to grow without structure [3].")
    para("Software design patterns are reusable solutions to recurring design problems [4]. They have been "
         "studied for ML applications [5], but there are few complete, working examples of how patterns "
         "organise an ML-based *testing* tool end to end. This project provides one, and goes a step further "
         "by making the tool independent of the programs it tests.")
    section("1.2", "Motivation")
    para("ML testing prototypes are usually demonstrated on a handful of programs, for each of which the "
         "authors write the input ranges, the properties a correct output must satisfy and the relations "
         "between related executions. Such a tool cannot be pointed at a student's assignment, a lab manual or "
         "a colleague's library without writing that specification first, which is exactly the manual effort "
         "the automation was meant to remove. Teaching material adds a second obstacle: code often lives inside "
         "PDF and Word documents, with curly quotes, page headers and lost indentation, and it is not always "
         "written in Python. A tool that extracts code from documents, infers what it needs from the code and "
         "works across languages would make automated testing usable where it is needed most.")
    section("1.3", "Problem Statement")
    para("The problem addressed is to develop a modular, ML-based automated testing framework in which reusable "
         "design patterns organise the models and workflows of three testing scenarios, namely test case "
         "generation, defect prediction and test oracle creation, and which can test arbitrary external "
         "programs, supplied as source files or embedded in documents, in Python and in PicoLisp, without "
         "any hand-written specification.")
    section("1.4", "Objectives")
    numbered(["Design a pipeline architecture in which Singleton, Factory, Strategy, Decorator, Observer, "
              "Adapter and Ensemble patterns separate configuration, object creation, algorithms, cross-cutting "
              "concerns, monitoring, framework interoperability and model combination.",
              "Implement four interchangeable test-generation strategies (random, equivalence-class, "
              "search-based and ML-guided) and evaluate them by coverage and mutation score.",
              "Implement defect prediction with several classifiers and an ensemble on McCabe and Halstead "
              "metrics, and apply the trained models to the user's own functions.",
              "Implement rule, metamorphic, ML and hybrid oracles, with rules and relations mined automatically "
              "when no specification exists.",
              "Infer parameter types, ranges and equivalence classes from code, extract programs from documents, "
              "and support PicoLisp through an interpreter that provides tracing and mutation.",
              "Evaluate the framework on built-in programs and on a cross-language benchmark of 56 functions."])
    section("1.5", "Scope of the Project")
    para("The framework tests deterministic, top-level functions and `input()`-driven scripts written in Python "
         "or PicoLisp. Classes, methods, functions with variable arguments and programs with external side "
         "effects are out of scope. Defect prediction uses a synthetic NASA-style data set by default and can "
         "load real PROMISE data through OpenML or a CSV file. The result is a research prototype, evaluated "
         "for feasibility rather than for industrial deployment.")
    section("1.6", "Resources Required")
    table("Hardware and software resources",
          ["Resource", "Specification"],
          [["Hardware", "Standard laptop (Windows 11, 8 GB RAM or more); no GPU required"],
           ["Language", "Python 3.10 or later"],
           ["ML libraries", "scikit-learn, NumPy, pandas; PyTorch (optional, for the MLP adapter)"],
           ["Testing", "pytest (framework tests and generated regression suites)"],
           ["Documents", "pdfplumber (PDF), python-docx (Word)"],
           ["Data", "Synthetic NASA-MDP-style data; OpenML PROMISE sets (KC1, PC1, CM1, JM1)"]],
          [3.6, 11.8], center_from=9)
    section("1.7", "Organisation of the Report")
    para("Chapters 2 to 5 cover related work, design, implementation and results; Chapters 6 to 8 discuss "
         "applications, conclusions and future work; the appendices give instructions, per-function results "
         "and a worked example.")


def ch2_literature() -> None:
    chapter("Literature Review")
    section("2.1", "Design Patterns and Machine Learning Systems")
    para("Gamma et al. catalogued 23 object-oriented patterns in creational, structural and behavioural groups "
         "[4]. Sculley et al. showed that ML systems accumulate technical debt through glue code, pipeline "
         "jungles and configuration sprawl [3], and Washizaki et al. surveyed patterns for ML applications, "
         "noting that guidance is still emerging [5].")
    section("2.2", "Automated Test Case Generation")
    para("Search-based testing treats input generation as optimisation guided by coverage [6]; EvoSuite evolves "
         "whole suites seeded with constants from the code [7]. Equivalence partitioning and boundary value "
         "analysis [1] were formalised in the category-partition method [16]; both normally require a written "
         "specification; here they are derived from the code. "
         "Language models have been combined with mutation testing [17].")
    section("2.3", "Mutation Testing")
    para("Mutation testing plants small syntactic faults and measures the proportion a suite detects [8]; it is "
         "stronger than coverage, but equivalent mutants can never be killed.")
    section("2.4", "Software Defect Prediction")
    para("Menzies et al. showed that static code attributes, namely McCabe complexity [18] and Halstead "
         "measures [19], are useful predictors on the NASA data sets [9]. Lessmann et al. found only small "
         "differences among many classifiers [10], Hall et al. recommended precision, recall and F-measure for "
         "imbalanced data [11], and Shepperd et al. warned about duplicate records [12].")
    section("2.5", "Test Oracles")
    para("The oracle problem, judging an output without its expected value, is surveyed by Barr et al. [13]. "
         "Metamorphic testing checks relations between several executions, such "
         "as gcd(2a, 2b) = 2 gcd(a, b), instead of individual outputs [14]. Daikon infers likely invariants "
         "from observed executions [21], and ensembles combine predictors to improve robustness [15].")
    section("2.6", "Summary and Positioning")
    table("Related work and the position of this project",
          ["Area", "Representative work", "Gap addressed in this project"],
          [["Patterns for ML systems", "[3], [4], [5]", "a complete pattern-based ML testing framework"],
           ["Search-based generation", "[6], [7]", "combined with ECP and ML-guided strategies"],
           ["Equivalence partitioning", "[1], [16]", "classes inferred from code, not from a spec"],
           ["Mutation testing", "[8], [17]", "mutants for Python (AST) and PicoLisp alike"],
           ["Defect prediction", "[9]-[12]", "models applied to the user's own functions"],
           ["Oracles", "[13], [14], [21]", "rules and relations mined when no spec exists"]],
          [4.0, 3.2, 8.2], size=9, center_from=9, compact=True)


def ch3_design() -> None:
    chapter("System Design")
    section("3.1", "System Architecture")
    para("The framework is a modular pipeline that turns external code into tested and evaluated programs. "
         "Figure 3.1 shows the architecture and the flow of data. Inputs are source files or documents; the "
         "document extractor recovers runnable programs; language adapters make Python and PicoLisp functions "
         "look identical to the rest of the system; specification inference and equivalence class partitioning "
         "derive input domains; and the three testing modules run through the same five-stage pipeline before "
         "mutation analysis evaluates the results.")
    figure(FIG / "fig1_pipeline.png", "Overall architecture and data flow of the framework", 8.0)
    section("3.2", "Design Patterns and Their Roles")
    para("Figure 3.2 shows how the seven patterns are connected, and Table 3.1 maps each pattern to the "
         "components that implement it. The client, `TestingFramework` in `app.py`, reads the configuration "
         "from the Singleton, asks the factories for the configured module, decorators and observers, and runs "
         "the pipeline. Modules delegate their algorithms to Strategies, which use models and programs only "
         "through Adapters.")
    figure(FIG / "fig_patterns.png", "Structure of the design patterns in the framework", 12.5)
    table("Mapping of design patterns to components",
          ["Pattern", "Category", "Implementation", "Role"],
          [["Singleton", "Creational", "`AppConfig`, `ModelManager`", "one shared configuration, seed and trained-model registry"],
           ["Factory", "Creational", "8 registry factories", "objects created by name; clients never import concrete classes"],
           ["Strategy", "Behavioural", "`modules/*/strategies.py`", "interchangeable generation, prediction and oracle algorithms"],
           ["Decorator", "Structural", "`LoggingDecorator`, `TimingDecorator`", "logging and timing around any stage without changing it"],
           ["Observer", "Behavioural", "`Console`, `Report`, `MLflow` observers", "pipeline publishes events; listeners print, log or track"],
           ["Adapter", "Structural", "`SklearnAdapter`, `PyTorchAdapter`, `ProgramAdapter`, `PicoLispAdapter`", "one interface for ML frameworks and for programs in two languages"],
           ["Ensemble", "Structural*", "`EnsemblePredictor`, `HybridOracle`", "soft, hard or weighted voting over members"]],
          [2.2, 2.2, 5.3, 5.7], size=9.5, center_from=9)
    para("*Ensemble is not one of the 23 GoF patterns; it is used here as a composite: an `EnsemblePredictor` is a "
         "`ModelAdapter` and contains `ModelAdapter`s, so it can be used wherever a single model is expected.",
         size=10, spacing=1.15)
    section("3.3", "Pipeline and Execution Flow")
    para("Every module implements the same five stages. The pipeline passes one shared context from stage to "
         "stage and notifies observers before and after each stage; each stage is wrapped by the decorators "
         "named in the configuration. A complete run proceeds as follows:")
    numbered(["Programs are extracted from sources and documents and wrapped by their language adapter.",
              "Parameter types, ranges and equivalence classes are inferred, and mutants are generated.",
              "The four generation strategies build test suites, which are executed, measured and written as "
              "runnable pytest files.",
              "Defect models rank the functions by risk; oracles judge executions of unseen mutants.",
              "Observers write `summary.md`, `events.json`, `run.log` and per-module CSV and JSON files."])
    section("3.4", "Data and Output Design")
    para("Table 3.2 summarises the data the framework consumes and produces. Every run is reproducible: the "
         "exact configuration used is saved next to the results, and all random choices derive from one seed "
         "held by the Singleton.")
    table("Principal inputs and outputs",
          ["Item", "Format", "Content"],
          [["Source / document", ".py, .l, .pdf, .docx, .md, .ipynb, .html", "programs under test"],
           ["Spec file (optional)", "JSON", "parameter types and ranges where the code gives no hint"],
           ["Defect data", "synthetic, OpenML or CSV", "McCabe and Halstead metrics with a defect label"],
           ["Test suites", "CSV, JSON, pytest files", "inputs, outputs, covered branches, killed mutants"],
           ["Equivalence classes", "CSV", "classes of each parameter and whether each suite hit them"],
           ["Defect report", "CSV", "metrics per model; per-function risk for external code"],
           ["Oracle results", "CSV", "PASS/FAIL verdict of every oracle for every execution"],
           ["Run log", "Markdown, JSON, text", "summary tables, all observer events, stage timings"]],
          [3.6, 5.2, 6.6], size=10, center_from=9)
    section("3.5", "Configuration and User Interface")
    para("The framework is driven by `config/default.json`, overridable by a user file and by command-line "
         "options, the main user interface: `--source` selects code to test, `--module`, `--models` and "
         "`--oracles` select what runs, and `--seed` fixes all random choices (see Appendix A).")


def ch4_implementation() -> None:
    chapter("Implementation")
    section("4.1", "Technology Stack and Project Structure")
    para("The framework is written in Python and consists of about 7,700 lines of code in the `mltest` package "
         "and 600 lines of framework tests. Table 4.1 lists the packages; the `programs` package, which holds "
         "the language adapters, inference, partitioning, mutation, document extraction and the PicoLisp "
         "interpreter, is the largest because it carries the specification-free features.")
    table("Packages of the framework",
          ["Package", "LOC", "Responsibility"],
          [["`mltest/core`", "637", "Singleton, Factory, Pipeline, Decorator and Observer infrastructure"],
           ["`mltest/models`", "317", "model adapters, model catalogue and the ensemble"],
           ["`mltest/data`", "200", "synthetic, OpenML and CSV data loaders"],
           ["`mltest/modules`", "1,307", "the three testing modules and their strategies"],
           ["`mltest/programs`", "3,197", "adapters, inference, partitioning, mutation, oracles, documents, metrics"],
           ["`mltest/programs/picolisp`", "2,064", "PicoLisp reader, interpreter, analysis, mutation and adapter"],
           ["`tests`", "616", "75 framework tests (pytest)"]],
          [5.2, 1.6, 8.6], size=10)
    section("4.2", "Document Extraction")
    para("Documents are converted before testing (`programs/documents.py`). PDF text is read with the position "
         "of each character, because PDF text carries no leading spaces and Python indentation must be rebuilt "
         "from where each line starts on the page. Word files are read paragraph by paragraph and table by "
         "table, since code is often pasted into a one-cell table. Markdown fenced blocks, notebook code cells "
         "and HTML `<pre>` blocks are taken directly. Code is separated from prose such as \"Aim:\" or sample "
         "output by its syntax: Python by `def`, `import`, `input()`, `print()` and indentation, and PicoLisp "
         "by balanced `(de ...)` forms.")
    para("The extractor then repairs the damage done by the document format: curly quotes, long dashes, the "
         "minus sign and ligatures become ASCII; headers and footers repeated on several pages and page "
         "numbers are removed; printed line numbers are stripped; and, if the code still does not parse, "
         "indentation is normalised or, as a last resort, rebuilt from the code itself, in which case the "
         "program is flagged for checking. C, C++, Java and JavaScript blocks are recognised and reported as "
         "skipped, and a PDF without a text layer is reported as needing OCR.")
    section("4.3", "Language Adapters and the PicoLisp Interpreter")
    para("All programs implement one interface, `ProgramBase`: `run` executes an input with line, branch and "
         "comparison tracing under an execution-step limit, `mutants` returns the faulty versions, and `facts` "
         "returns the static facts used for inference. Python functions are traced with the interpreter's trace "
         "hook; every comparison is instrumented through the AST to record the distance between its operands, "
         "which gives boundary coverage. A script that reads `input()` is wrapped into a function with one "
         "parameter per `input()` call, typed by its `int(...)` or `float(...)` wrapper, and judged on what it "
         "prints.")
    para("PicoLisp does not run natively on Windows and offers no tracing hooks, so an interpreter was written "
         "for the framework (about 2,000 lines). It implements the commonly used language with PicoLisp "
         "semantics, namely dynamic binding, `NIL` as the only false value and integer division truncating toward "
         "zero, together with `de`, `let`, `cond`, `case`, `while`, the three forms of `for`, `loop` with "
         "conditional exits, `make`/`link`, `catch`/`throw` and about 120 built-in functions. Because the "
         "framework owns the interpreter, it can record lines, branches and comparison distances exactly as for "
         "Python.")
    table("Mutation operators",
          ["Operator class", "Python (AST)", "PicoLisp"],
          [["Relational", "`<` ↔ `<=` / `>`, `==` ↔ `!=`, `in` ↔ `not in`", "`<`, `<=`, `>`, `>=`, `=`, `<>` swaps"],
           ["Arithmetic", "`+` ↔ `-`, `*` → `+`, `/` → `*`, `//` ↔ `%`", "`+` ↔ `-`, `inc` ↔ `dec`"],
           ["Logical", "`and` ↔ `or`", "`and` ↔ `or`, `if` ↔ `ifn`, `when` ↔ `unless`"],
           ["Constants", "integer constant ± 1", "integer constant + 1, `=0` ↔ `n0`"]],
          [3.0, 6.4, 6.0], size=10, center_from=9)
    section("4.4", "Specification Inference and Equivalence Class Partitioning")
    para("Parameter types come from annotations and default values when present and otherwise from usage: "
         "`len(p)`, `p[i]` or `for x in p` indicate a sequence, `p.lower()` a string, `p % 4` a number and "
         "`if p:` a flag; in PicoLisp, `(car L)`, `(chop S)` and `(+ N 1)` play the same role. Input ranges come "
         "from the constants each parameter is compared with and the divisors it is tested against; facts of "
         "helper functions are merged into their callers. `programs/partition.py` then splits each domain into "
         "the classes of Table 4.3.")
    table("Equivalence classes derived from the code",
          ["Parameter", "Classes"],
          [["Number", "`< c`, `= c` (boundary), `> c` for each compared constant c (and 0); `% m == 0` and `% m != 0` for each divisor m"],
           ["String", "empty, one character, several, `== literal`, length boundaries, has digit, has upper case, palindrome"],
           ["List", "empty, one, several, sorted, unsorted, duplicates, negative elements, length boundaries, contains a searched constant"],
           ["Boolean", "true, false"],
           ["Related pair", "`a < b`, `a == b`, `a > b` for parameters compared with each other in the code"]],
          [3.0, 12.4], size=10, center_from=9)
    para("For example, `grade(score)` with the conditions `score < 0 or score > 100`, `score >= 90`, `>= 75` and "
         "`>= 50` receives eleven classes: `score < 0`, `= 0`, `in (0, 50)`, `= 50`, `in (50, 75)`, `= 75`, "
         "`in (75, 90)`, `= 90`, `in (90, 100)`, `= 100` and `> 100`. The classes are used four times: by the "
         "equivalence-class generation strategy, by the class-coverage metric, as features of the ML generator "
         "and ML oracle, and as the premises of mined oracle rules.")
    section("4.5", "Test Case Generation Module")
    para("Four Strategies generate inputs within a budget of executions per program:")
    bullets(["**Random** samples uniformly from the inferred domain; it is the baseline.",
             "**Equivalence (ECP)** takes one representative per class, adds the boundary values c - 1, c and "
             "c + 1, and then samples class combinations, including combined relations such as a == b == c.",
             "**Search** is a coverage-guided evolutionary search seeded with constants mined from the code; its "
             "objectives are new branches, lines, output categories and boundary distances.",
             "**ML-guided** generation trains a classifier (from `ModelFactory`) to predict the execution path "
             "of an input and steers generation toward rare or uncertain paths, a form of active learning."])
    para("Search, ECP and ML keep only inputs that reach something new, so their suites are small. Every suite "
         "is executed against all mutants and written as a runnable pytest file (Figure 4.1), which loads the "
         "subject through `load_callable` so that it works for external Python and PicoLisp code alike.")
    code_figure(["from mltest.programs.external import load_callable",
                 "import pytest",
                 "",
                 "SUBJECT = load_callable('pure_deterministic.py', 'grade')",
                 "CASES = [((102,), 'invalid'), ((0,), 'F'), ((-36,), 'invalid'),",
                 "         ((70,), 'C'), ((100,), 'A'), ((75,), 'B'), ((50,), 'C'),",
                 "         ((90,), 'A'), ((-1,), 'invalid'), ((49,), 'F'), ...]",
                 "",
                 "@pytest.mark.parametrize('args, expected', CASES)",
                 "def test_grade(args, expected):",
                 "    assert SUBJECT(*args) == expected"],
                "Generated regression test file for the function grade (ECP strategy)")
    section("4.6", "Defect Prediction Module")
    para("The defect module loads data through `DataLoaderFactory`, deduplicates it, coerces values to numbers, "
         "imputes missing values with the median, drops constant columns, performs a stratified train/test split "
         "and standardises the features. Models are created by name through `ModelFactory` and always wrapped in "
         "a `ModelAdapter` (Table 4.4). The same McCabe and Halstead metrics are computed for every external "
         "function (`programs/metrics.py`), so the trained models can rank the user's own code by predicted "
         "defect risk.")
    table("Defect prediction models available through ModelFactory",
          ["Key", "Model", "Adapter"],
          [["`decision_tree`", "CART decision tree", "SklearnAdapter"],
           ["`svm`", "support vector machine (RBF, probability outputs)", "SklearnAdapter"],
           ["`random_forest`", "random forest", "SklearnAdapter"],
           ["`neural_network`", "multi-layer perceptron (scikit-learn)", "SklearnAdapter"],
           ["`logistic_regression`, `naive_bayes`, `knn`", "linear, Bayesian and instance-based baselines", "SklearnAdapter"],
           ["`torch_mlp`", "MLP with dropout written in PyTorch", "PyTorchAdapter"],
           ["`ensemble_soft` / `_hard`", "voting over any of the above", "EnsemblePredictor"]],
          [5.4, 6.4, 3.6], size=10, center_from=2)
    section("4.7", "Test Oracle Module")
    para("Mutants act as faulty versions: an execution is labelled FAIL when its behaviour differs from that of "
         "the original program. Mutants *and* inputs are split into training and test parts, so learned oracles "
         "are always evaluated on faults they have never seen. Four oracle Strategies are provided:")
    bullets(["**Rule** checks properties of each output. Built-in programs have written rules; for external "
             "code, likely invariants are mined from the original version in the style of Daikon (output type, "
             "closed output set, non-negativity, bounds, divisibility, sortedness, permutation), together with "
             "equivalence-class rules such as `[score in (0, 50)] -> 'F'` and `[n < 0] -> raises ValueError`.",
             "**Metamorphic** checks relations between a source and a follow-up execution. Candidate input "
             "transformations (swap or rotate same-typed parameters, negate or double numbers, shift by a "
             "divisor, reverse or sort lists, re-case strings) are paired with output relations, and a pair is "
             "kept if it held on every sampled input.",
             "**ML** is a random forest over input, class-membership and output features.",
             "**Hybrid** is an Ensemble that combines the other three by majority vote."])
    section("4.8", "Verification of the Framework")
    para("The framework itself is verified by 75 pytest tests in six files, covering the core patterns (11 test "
         "functions), models and adapters (5), programs and mutation (5), the three modules (5), external code "
         "and inference (14) and document extraction (8), several of them parametrised. All 75 tests pass in "
         "about 90 seconds. In addition, every generated regression suite is re-run against the original "
         "program as part of the benchmark.")


def ch5_results(bench: dict, docs_stats: dict) -> None:
    rows = bench["functions"]
    chapter("Results and Performance Analysis")
    section("5.1", "Experimental Setup and Evaluation Metrics")
    para("All experiments use seed 42 and a budget of 200 executions per program and strategy. Three groups of "
         "subjects were used: the four built-in programs (`triangle`, `days_in_month`, `gcd`, `insertion_sort`), "
         "which have hand-written rules and metamorphic relations; a cross-language benchmark of 56 functions "
         "written for this project with *no* specification of any kind; and three documents containing code. "
         "Table 5.1 defines the metrics.")
    table("Evaluation metrics",
          ["Metric", "Definition"],
          [["Line / branch coverage", "executed lines / branches divided by all lines / branches"],
           ["Boundary coverage", "covered (comparison, distance class) pairs, distance clamped to [-2, 2]"],
           ["Class coverage", "equivalence classes hit by at least one test"],
           ["Mutation score", "killed mutants / all mutants"],
           ["Precision, recall, F1", "for defect models: on defective modules; for oracles: on FAIL verdicts"],
           ["ROC-AUC", "area under the ROC curve of the predicted defect probabilities"],
           ["FPR / FNR", "correct executions judged FAIL / faulty executions judged PASS"]],
          [4.4, 11.0], size=10, center_from=9)
    section("5.2", "Test Case Generation on the Built-in Programs")
    para("Table 5.2 and Figure 5.1 compare the strategies on the four built-in programs. All three guided "
         "strategies reached 100% line, branch and class coverage with 22 to 26 tests per program, while 200 "
         "random tests missed a branch of `triangle` (an equilateral case that random sampling rarely produces). "
         "ML-guided generation obtained the highest mutation score, 0.946, and the highest boundary coverage, "
         "because its active-learning loop concentrates on inputs near decision boundaries.")
    table("Test generation on the built-in programs (mean of 4 programs)",
          ["Strategy", "Tests", "Line", "Branch", "Boundary", "Class", "Mut. score"],
          [["Random", "200.0", "0.972", "0.969", "0.761", "0.988", "0.873"],
           ["ECP", "26.3", "1.000", "1.000", "0.764", "1.000", "0.887"],
           ["Search", "21.8", "1.000", "1.000", "0.786", "1.000", "0.924"],
           ["ML-guided", "23.0", "1.000", "1.000", "0.804", "1.000", "0.946"]],
          [2.8, 1.8, 1.8, 1.8, 2.2, 1.8, 2.4])
    figure(FIG / "fig_builtin_strategies.png", "Suite size and mutation score per strategy on the built-in programs", 15.0)
    para("Per program, `days_in_month` shows the effect most clearly: ML-guided generation killed all 33 mutants "
         "with 20 tests, against 27 for random testing with 200 tests. On `triangle`, search and ML killed 23 of "
         "27 mutants; the remaining four are equivalent mutants. `gcd` and `insertion_sort` reached the same "
         "score with every strategy, because their few surviving mutants cannot be distinguished by any input.")
    section("5.3", "Cross-Language Benchmark")
    para("The benchmark follows the categories used in cross-language test-generation studies: (i) pure / "
         "deterministic, (ii) data-structure heavy, (iii) numeric / edge cases and (iv) string parsing. Seven "
         "functions were written per category and language, giving 28 Python and 28 PicoLisp functions. A "
         "function counts as a *success* when its inputs were inferred automatically, every generated regression "
         "test passes when re-run, and the ECP suite reaches 100% branch coverage and a mutation score of at "
         "least 0.8 (not applicable to the few functions without a mutable operator).")
    cats = ["Pure / Deterministic", "Data-Structure Heavy", "Numeric / Edge-Cases", "String Parsing"]
    trows = []
    for c in cats:
        cells = [c]
        for lang in ("python", "picolisp"):
            sel = [r for r in rows if r["language"] == lang and r["category"] == c]
            cells.append(f"{sum(r['success'] for r in sel)}/{len(sel)}")
        trows.append(cells)
    trows.append(["**Total**", f"**{sum(r['success'] for r in rows if r['language'] == 'python')}/28**",
                  f"**{sum(r['success'] for r in rows if r['language'] == 'picolisp')}/28**"])
    table("Successful functions per category and language", ["Category", "Python", "PicoLisp"], trows,
          [6.0, 3.0, 3.0])
    para("Overall, 26 of 28 Python and 25 of 28 PicoLisp functions succeeded, and *every* suite in both languages "
         "reached 100% branch and line coverage. Figures 5.2 and 5.3 show the results per category. The failures "
         "are explained by equivalent mutants rather than by weak tests: in `max_of_three` (mutation score 0.57) "
         "and `max_in_list` (0.75), mutating `a >= b` to `a > b` returns the same value when a = b, which is why "
         "all four strategies, including random testing with 200 tests, reach the identical score. The PicoLisp "
         "`triangle-type` reached 0.75 with ECP, while search and ML-guided suites reached 0.85.")
    figure_pair(FIG / "fig_python.png", "Benchmark results per category: Python",
                FIG / "fig_picolisp.png", "Benchmark results per category: PicoLisp")
    para("Table 5.4 and Figure 5.4 average the strategies over the benchmark. All guided strategies covered every "
         "class and branch with about 24 tests, and the ECP strategy obtained the highest mean mutation score in "
         "both languages, slightly above random testing with 200 tests, which left about 5% of the equivalence "
         "classes unexercised. The two languages behave almost identically, which indicates that the adapter "
         "abstraction does not distort the results.")
    table("Generation strategies on the benchmark (mean of 28 functions per language)",
          ["Strategy", "Language", "Tests", "Branch", "Class cov.", "Mut. score"],
          [["Random", "Python", "200", "1.000", "0.947", "0.930"],
           ["ECP", "Python", "23.9", "1.000", "1.000", "0.947"],
           ["Search", "Python", "23.8", "1.000", "1.000", "0.944"],
           ["ML-guided", "Python", "24.7", "1.000", "1.000", "0.933"],
           ["Random", "PicoLisp", "200", "1.000", "0.947", "0.927"],
           ["ECP", "PicoLisp", "24.1", "1.000", "1.000", "0.952"],
           ["Search", "PicoLisp", "24.3", "1.000", "1.000", "0.939"],
           ["ML-guided", "PicoLisp", "25.7", "1.000", "1.000", "0.938"]],
          [2.8, 2.6, 1.8, 2.0, 2.4, 2.4])
    figure(FIG / "fig_benchmark_strategies.png", "Mean mutation score per strategy and language on the benchmark", 13.5)
    section("5.4", "Test Oracles")
    para("Table 5.5 and Figure 5.5 compare the oracles on unseen faults. With hand-written rules (built-in "
         "programs), the rule oracle reaches an F1 of 0.940 without a single false alarm, and the hybrid oracle "
         "combines a precision of 0.993 with a recall of 0.724. Without any specification, the mined rules keep a "
         "precision of 0.95 to 0.97 and a false-positive rate of about 1%, but detect fewer faults, because only "
         "properties that held on every observed execution are kept. The ML oracle has the highest F1 on the "
         "benchmark (0.65 to 0.66) at the cost of more false alarms (7 to 8%).")
    table("Oracles on unseen faults (precision / recall / F1 / FPR)",
          ["Oracle", "Built-in, written spec", "Python, mined", "PicoLisp, mined"],
          [["Rule", "1.00 / .89 / .94 / .00", ".95 / .42 / .57 / .01", ".97 / .43 / .58 / .01"],
           ["Metamorphic", ".88 / .64 / .74 / .04", ".67 / .27 / .35 / .04", ".80 / .22 / .34 / .02"],
           ["ML", ".75 / .69 / .72 / .09", ".77 / .58 / .65 / .07", ".78 / .58 / .66 / .08"],
           ["Hybrid", ".99 / .72 / .84 / .00", ".99 / .32 / .46 / .00", ".96 / .34 / .50 / .01"]],
          [2.8, 4.2, 4.2, 4.2])
    figure(FIG / "fig_oracles.png", "F1 of the oracles with a written specification and with mined knowledge", 15.0)
    para("The metamorphic oracle can report a false positive whose own output is correct, because the "
         "*follow-up* execution exposed the fault; such verdicts still point to a faulty version. Mined rules "
         "and relations detect changes of behaviour, which makes them well suited to regression testing.")
    section("5.5", "Documents as Input")
    para(f"Three documents were used as input without any preparation: a four-page lab manual PDF with page "
         f"headers, page numbers, sample output, a C program and PicoLisp code; a Word assignment with code in "
         f"paragraphs and in a table, tab indentation and smart quotes; and Markdown notes containing a Java "
         f"block. The extractor recovered {docs_stats['programs']} programs ({docs_stats['python']} Python, one of "
         f"them an `input()` script, and {docs_stats['picolisp']} PicoLisp), skipped the C and Java code with a "
         f"message, and all {docs_stats['tests']} generated regression tests passed. On these programs the ECP "
         f"strategy covered every equivalence class with about {docs_stats['ecp_tests']} tests per suite, against "
         f"{docs_stats['random_class']} class coverage for random testing with 200 tests, and raised the mutation "
         f"score from {docs_stats['random_mut']} to {docs_stats['ecp_mut']}.")
    para("A further 26 example functions (10 Python, including an `input()` script, and 16 PicoLisp, in "
         "`examples/python` and `examples/picolisp`) were tested in one run, again without specifications. The "
         "ECP strategy reached 100% class coverage with 16 tests per suite against 93.0% for 200 random tests, "
         "with practically the same branch coverage (0.995) and mutation score (0.870 against 0.873). The mined "
         "rule oracle reached a precision of 0.954 with a false-positive rate of 0.7%.")
    section("5.6", "Defect Prediction")
    para("Table 5.6 and Figure 5.6 give the defect models on the synthetic NASA-style data set (2,000 modules, "
         "20 metrics, 20.1% defective, 30% held out). The SVM obtains the best F1 and the neural network the best "
         "ROC-AUC; the random forest has the highest accuracy but the lowest recall but one, which confirms that "
         "accuracy is misleading on imbalanced defect data [11]. The soft-voting ensemble is never the worst and "
         "is close to the best on every metric, which is the robustness expected from an ensemble [15]. On the "
         "real KC1 data set, models reach a ROC-AUC of about 0.60 to 0.65, in line with the literature.")
    table("Defect prediction results (synthetic data, seed 42)",
          ["Model", "Accuracy", "Precision", "Recall", "F1", "ROC-AUC", "Train (s)"],
          [["Decision Tree", "0.740", "0.399", "0.570", "0.469", "0.704", "0.02"],
           ["SVM", "0.735", "0.406", "0.678", "**0.508**", "0.779", "0.11"],
           ["Random Forest", "**0.813**", "**0.563**", "0.331", "0.417", "0.774", "1.99"],
           ["Neural Network", "0.808", "0.548", "0.281", "0.372", "**0.790**", "0.30"],
           ["Soft-voting Ensemble", "0.798", "0.500", "0.471", "0.485", "0.783", "3.04"]],
          [3.8, 1.9, 1.9, 1.7, 1.7, 2.0, 1.9])
    figure(FIG / "fig_defect.png", "F1 and ROC-AUC of the defect prediction models", 15.0)
    para("Applied to external code, the trained models rank functions by predicted defect probability. Among the "
         "26 example functions, the soft-voting ensemble ranked the PicoLisp `fizzbuzz` (0.35), `binary_search` "
         "(0.27) and `electricity_bill` (0.25) highest, all with several decisions and loops, and short "
         "functions such as `leap-year?` (0.10) lowest. This is a relative risk ranking, not a calibrated defect "
         "rate, because the models were trained on module-level metrics of other projects.")
    section("5.7", "Evaluation of the Design Patterns")
    para("The value of the patterns is best measured by the effort needed to extend the framework (Table 5.7). "
         "Adding a model or a strategy requires one registered class and no change to existing code, because "
         "Factory and Strategy decouple clients from concrete classes. The strongest evidence is the PicoLisp "
         "support: a complete second language was added as one more Adapter, and all four generation strategies, "
         "all four oracles and the defect module worked on PicoLisp programs without modification.")
    table("Effort required to extend the framework",
          ["Extension", "Pattern(s) used", "Existing code changed"],
          [["New ML model (e.g. gradient boosting)", "Factory, Adapter", "none (one registered builder)"],
           ["New generation strategy (e.g. LLM-based)", "Factory, Strategy", "none (one registered class)"],
           ["New oracle", "Factory, Strategy, Ensemble", "none; hybrid oracle can include it"],
           ["New observer (e.g. MLflow)", "Observer, Factory", "none"],
           ["New cross-cutting concern", "Decorator", "none"],
           ["New programming language (PicoLisp)", "Adapter", "none in strategies, oracles or modules"],
           ["New program under test", "inference, Adapter", "none: `--source file`"]],
          [6.2, 4.4, 4.8], size=10, center_from=9)
    para("Patterns also have costs: indirection makes the code path harder to follow for a newcomer, and the "
         "Singleton must be reset between experiments (`reset_instance`) to keep runs independent. These costs "
         "were small compared with the benefits in modularity, reusability and extensibility.")
    section("5.8", "Threats to Validity")
    bullets(["**Internal validity.** Equivalent mutants lower mutation scores and are not detected automatically; "
             "the benchmark failures are of this kind.",
             "**External validity.** The benchmark contains small deterministic functions, seven per category and "
             "language, and each experiment uses a single seed, so the results show feasibility rather than "
             "statistical significance.",
             "**Construct validity.** Mined oracles detect changes of behaviour; they cannot reveal that the "
             "original program was already wrong. The default defect data is synthetic.",
             "**Inference limits.** Parameters used only through local variables receive generic ranges unless "
             "a spec file pins them; the PicoLisp interpreter omits dotted pairs, property lists and classes."])


def ch6_to_8() -> None:
    chapter("Potential Applications and Usefulness", new_page=False)
    para("Because the framework needs no specification, it can be used wherever code exists but test effort is "
         "scarce:")
    bullets(["**Education.** Teachers can test lab manuals and student assignments directly from PDF or Word "
             "files, obtain boundary tests and catch regressions between submissions.",
             "**Regression testing.** Generated pytest files and mined oracles capture the current behaviour of a "
             "library, so later changes that alter behaviour are detected automatically.",
             "**Test prioritisation.** Defect-risk rankings direct manual review to the most complex functions.",
             "**Research.** The Factory and Strategy structure makes the framework a test bed for comparing new "
             "generation strategies, models and oracles under identical conditions.",
             "**Less common languages.** The PicoLisp adapter shows how languages without mature testing tools can "
             "be supported by adding one adapter."])
    chapter("Conclusion", new_page=False)
    para("This project designed, implemented and evaluated a modular framework in which seven design patterns "
         "organise ML-based test case generation, defect prediction and test oracle creation in one pipeline. "
         "Beyond the original objectives, the framework was made specification-free: it extracts programs from "
         "documents, infers input domains and equivalence classes from code, and mines oracles from program "
         "behaviour, for Python and for PicoLisp.")
    para("The evaluation shows that this works end to end. On 56 functions written without any specification, "
         "51 met the strict success criterion and every suite reached full branch coverage; the failures were "
         "caused by equivalent mutants. Guided strategies matched or exceeded random testing with about one-eighth "
         "of the tests, with ECP best on the benchmark and ML-guided generation best on the built-in programs. "
         "Mined oracles were highly precise, the ML oracle offered the best recall without a specification, and "
         "the defect models and ensemble behaved as reported in the literature. Most importantly for the design "
         "goal, a second language, new strategies and new oracles were added without changing the existing "
         "modules, which demonstrates the modularity, reusability and extensibility that the patterns provide.")
    chapter("Directions for Future Work", new_page=False)
    bullets(["Detect equivalent mutants (for example, by trivial compiler equivalence or symbolic checks) to make "
             "mutation scores more informative.",
             "Support further languages such as JavaScript and Java through the same `ProgramBase` interface.",
             "Combine equivalence classes with large language models to name classes and to propose expected "
             "outputs from function descriptions, strengthening mined oracles.",
             "Support classes, methods and stateful programs through sequence-based test generation.",
             "Evaluate with several seeds, on larger real-world projects and on real defect data such as KC1 and "
             "PC1 with cross-project validation.",
             "Provide a web interface or IDE plug-in so that students and teachers can use the tool without the "
             "command line."])


REFERENCES = [
    "G. J. Myers, C. Sandler, and T. Badgett, *The Art of Software Testing*, 3rd ed. Hoboken, NJ, USA: Wiley, 2011.",
    "J. M. Zhang, M. Harman, L. Ma, and Y. Liu, “Machine learning testing: Survey, landscapes and horizons,” "
    "*IEEE Trans. Software Engineering*, vol. 48, no. 1, pp. 1–36, 2022.",
    "D. Sculley et al., “Hidden technical debt in machine learning systems,” in *Advances in Neural "
    "Information Processing Systems 28 (NeurIPS)*, 2015, pp. 2503–2511.",
    "E. Gamma, R. Helm, R. Johnson, and J. Vlissides, *Design Patterns: Elements of Reusable Object-Oriented "
    "Software*. Reading, MA, USA: Addison-Wesley, 1994.",
    "H. Washizaki, H. Uchida, F. Khomh, and Y.-G. Guéhéneuc, “Studying software engineering patterns for "
    "designing machine learning systems,” in *Proc. 10th Int. Workshop on Empirical Software Engineering in "
    "Practice (IWESEP)*, 2019, pp. 49–54.",
    "P. McMinn, “Search-based software test data generation: A survey,” *Software Testing, Verification and "
    "Reliability*, vol. 14, no. 2, pp. 105–156, 2004.",
    "G. Fraser and A. Arcuri, “EvoSuite: Automatic test suite generation for object-oriented software,” in "
    "*Proc. ESEC/FSE*, 2011, pp. 416–419.",
    "Y. Jia and M. Harman, “An analysis and survey of the development of mutation testing,” *IEEE Trans. "
    "Software Engineering*, vol. 37, no. 5, pp. 649–678, 2011.",
    "T. Menzies, J. Greenwald, and A. Frank, “Data mining static code attributes to learn defect predictors,” "
    "*IEEE Trans. Software Engineering*, vol. 33, no. 1, pp. 2–13, 2007.",
    "S. Lessmann, B. Baesens, C. Mues, and S. Pietsch, “Benchmarking classification models for software defect "
    "prediction: A proposed framework and novel findings,” *IEEE Trans. Software Engineering*, vol. 34, no. 4, "
    "pp. 485–496, 2008.",
    "T. Hall, S. Beecham, D. Bowes, D. Gray, and S. Counsell, “A systematic literature review on fault "
    "prediction performance in software engineering,” *IEEE Trans. Software Engineering*, vol. 38, no. 6, "
    "pp. 1276–1304, 2012.",
    "M. Shepperd, Q. Song, Z. Sun, and C. Mair, “Data quality: Some comments on the NASA software defect "
    "datasets,” *IEEE Trans. Software Engineering*, vol. 39, no. 9, pp. 1208–1215, 2013.",
    "E. T. Barr, M. Harman, P. McMinn, M. Shahbaz, and S. Yoo, “The oracle problem in software testing: A "
    "survey,” *IEEE Trans. Software Engineering*, vol. 41, no. 5, pp. 507–525, 2015.",
    "T. Y. Chen, S. C. Cheung, and S. M. Yiu, “Metamorphic testing: A new approach for generating next test "
    "cases,” Hong Kong Univ. of Science and Technology, Tech. Rep. HKUST-CS98-01, 1998.",
    "T. G. Dietterich, “Ensemble methods in machine learning,” in *Multiple Classifier Systems (MCS 2000)*, "
    "LNCS, vol. 1857. Berlin, Germany: Springer, 2000, pp. 1–15.",
    "T. J. Ostrand and M. J. Balcer, “The category-partition method for specifying and generating functional "
    "tests,” *Communications of the ACM*, vol. 31, no. 6, pp. 676–686, 1988.",
    "A. M. Dakhel, A. Nikanjam, V. Majdinasab, F. Khomh, and M. C. Desmarais, “Effective test generation using "
    "pre-trained large language models and mutation testing,” *Information and Software Technology*, vol. 171, "
    "art. 107468, 2024.",
    "T. J. McCabe, “A complexity measure,” *IEEE Trans. Software Engineering*, vol. SE-2, no. 4, pp. 308–320, 1976.",
    "M. H. Halstead, *Elements of Software Science*. New York, NY, USA: Elsevier North-Holland, 1977.",
    "A. Burger, “PicoLisp reference,” Software Lab. [Online]. Available: https://software-lab.de/doc/ref.html",
    "M. D. Ernst et al., “The Daikon system for dynamic detection of likely invariants,” *Science of Computer "
    "Programming*, vol. 69, no. 1–3, pp. 35–45, 2007.",
]


def references() -> None:
    p = doc.add_paragraph(style="Heading 1")
    p.paragraph_format.page_break_before = True
    p.add_run("References")
    for n, ref in enumerate(REFERENCES, 1):
        q = doc.add_paragraph()
        q.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pf = q.paragraph_format
        pf.left_indent, pf.first_line_indent = Cm(1.0), Cm(-1.0)
        pf.line_spacing, pf.space_after = 1.0, Pt(4)
        pf.tab_stops.add_tab_stop(Cm(1.0))
        runs(q, f"[{n}]\t{ref}", size=10.5)


def appendices(bench: dict) -> None:
    appendix("A", "Operating Instructions")
    para("Install the dependencies with `pip install -r requirements.txt` (Python 3.10 or later). Each run writes "
         "its results to `results/run_<timestamp>/`. Table A.1 lists the most common commands.")
    table("Common commands",
          ["Command", "Effect"],
          [["`python -m mltest`", "run all three modules on the built-in programs (about 20 s)"],
           ["`python -m mltest --list`", "list everything the factories can create"],
           ["`python -m mltest -s examples`", "test every function in a folder of .py / .l files"],
           ["`python -m mltest -s prog.l`", "test a PicoLisp file"],
           ["`python -m mltest -s lab_manual.pdf`", "test the code inside a PDF (also .docx, .md, .ipynb, .html)"],
           ["`python -m mltest --extract -s notes.docx`", "only show the code found in a document"],
           ["`python -m mltest --programs -s prog.l`", "show inferred inputs, classes, mutants, rules and relations"],
           ["`python -m mltest -s lib.py --spec ranges.json`", "pin parameter types and ranges"],
           ["`python -m mltest -m defect_prediction --openml kc1`", "defect prediction on real NASA data"],
           ["`python -m mltest -m test_oracle --oracles rule,hybrid`", "evaluate selected oracles"],
           ["`python -m pytest`", "run the 75 framework tests"],
           ["`python experiments/run_benchmark.py`", "reproduce the cross-language benchmark"]],
          [8.6, 6.8], size=9.5, center_from=9)
    para("A new component is added by registering it with a factory; no existing code changes (Figure A.1).",
         keep=True)
    code_figure(["from mltest.core.factory import ModelFactory",
                 "from mltest.models.adapters import SklearnAdapter",
                 "",
                 "@ModelFactory.register(\"gradient_boosting\")",
                 "def _gb(seed=42, **params):",
                 "    from sklearn.ensemble import GradientBoostingClassifier",
                 "    return SklearnAdapter(GradientBoostingClassifier(random_state=seed, **params),",
                 "                          name=\"GradientBoosting\")"],
                "Registering a new defect prediction model")
    appendix("B", "Per-Function Benchmark Results")
    para("Table B.1 lists every benchmark function with its inferred input domain size (number of equivalence "
         "classes), the number of mutants, and the size, branch coverage and mutation score of the ECP suite. "
         "\"n/a\" marks functions without a mutable operator.", spacing=1.15)
    short = {"Pure / Deterministic": "Pure", "Data-Structure Heavy": "Data", "Numeric / Edge-Cases": "Numeric",
             "String Parsing": "String"}
    trows = []
    for r in bench["functions"]:
        s = r["strategies"]["equivalence"]
        mut = "n/a" if not r["mutants"] else f"{s['mutation_score']:.2f}"
        trows.append(["Python" if r["language"] == "python" else "PicoLisp", short[r["category"]],
                      f"`{r['function']}`", str(r["classes"]), str(r["mutants"]), str(s["tests"]),
                      f"{s['branch_coverage']:.2f}", mut, "yes" if r["success"] else "**no**"])
    table("ECP results for each benchmark function (seed 42, budget 200)",
          ["Lang.", "Category", "Function", "Classes", "Mutants", "Tests", "Branch", "Mut.", "Success"],
          trows, [1.7, 1.6, 4.2, 1.5, 1.5, 1.3, 1.4, 1.2, 1.5], size=8, center_from=3, compact=True)

    appendix("C", "Sample Output for One Function")
    para("This appendix follows one function, `grade` from `examples/python/grading.py`, through the framework "
         "without any specification. Figure C.1 shows what `--programs` reports after inference.", spacing=1.15)
    code_figure(["$ python -m mltest --programs -s examples/python/grading.py -f grade",
                 "grade [python]: grade() from grading.py",
                 "Inputs:       score: int in [-50, 150]",
                 "Code facts:   11 lines, 5 decisions, 19 mutants (planted bugs)",
                 "Equivalence:  13 classes: score < 0, score = 0, score in (0, 60), score = 60,",
                 "              score in (60, 70), score = 70, score in (70, 80), score = 80,",
                 "              score in (80, 90), score = 90, score in (90, 100), score = 100,",
                 "              score > 100",
                 "Oracle rules: none written (mined at run time)",
                 "Metamorphic:  none written (inferred at run time)"],
                "Inferred input domain and equivalence classes of grade")
    para("Table C.1 lists mutants killed by the ECP suite and the input that exposed each one; every killing "
         "input is a boundary value or its neighbour. Table C.2 shows oracle verdicts for a faulty version of "
         "the PicoLisp `grade` in the same run.", spacing=1.15)
    table("Mutants of grade killed by the ECP suite (excerpt of caught_bugs.csv)",
          ["Mutation", "Input", "Correct", "Mutant"],
          [["`score < 0` to `score < 1`", "0", "'F'", "'invalid'"],
           ["`score < 0` to `score <= 0`", "0", "'F'", "'invalid'"],
           ["`score > 100` to `score > 101`", "101", "'invalid'", "'A'"],
           ["`score > 100` to `score >= 100`", "100", "'A'", "'invalid'"],
           ["`or` to `and` in the validity check", "-18", "'invalid'", "'F'"],
           ["`score >= 90` to `score >= 91`", "90", "'A'", "'B'"]],
          [7.4, 2.2, 2.6, 2.6], size=10, compact=True)
    table("Oracle verdicts for the PicoLisp mutant (>= Score 90) to (<= Score 90)",
          ["Input", "Output", "Correct", "Rule", "ML", "Hybrid"],
          [["134", "'A'", "'invalid'", "FAIL: [score > 100] -> 'invalid'", "FAIL (0.97)", "FAIL"],
           ["71", "'invalid'", "'C'", "PASS", "PASS (0.89)", "PASS"],
           ["0", "'invalid'", "'F'", "PASS", "PASS (0.86)", "PASS"]],
          [1.4, 1.8, 1.9, 5.2, 2.4, 1.8], size=9.5, compact=True)
    para("The mined equivalence-class rule catches the fault for inputs above 100, while the other two "
         "failures go undetected: they return `'invalid'`, which is a legitimate output elsewhere in the domain. "
         "This illustrates the high precision and lower recall of mined oracles reported in Section 5.4.",
         spacing=1.15)


# =========================================================================== Word automation

def update_and_export(docx_path: Path) -> Path | None:
    try:
        import win32com.client  # type: ignore
    except ImportError:
        print("pywin32 not available: open the .docx in Word and update fields (Ctrl+A, F9)")
        return None
    word = win32com.client.DispatchEx("Word.Application")
    word.Visible = False
    word.DisplayAlerts = 0
    pdf = docx_path.with_suffix(".pdf")
    try:
        d = word.Documents.Open(str(docx_path))
        for style_id in (-20, -21):           # wdStyleTOC1, wdStyleTOC2: compact contents lists
            fmt = d.Styles(style_id).ParagraphFormat
            fmt.LineSpacingRule = 0           # single
            fmt.SpaceBefore, fmt.SpaceAfter = (1, 0) if style_id == -20 else (0, 0)
            d.Styles(style_id).Font.Size = 10
        for _ in range(2):                     # second pass: page numbers settle after the lists are filled
            d.Fields.Update()
            for k in range(1, d.TablesOfContents.Count + 1):
                d.TablesOfContents(k).Update()
        d.Save()
        d.ExportAsFixedFormat(str(pdf), 17)    # wdExportFormatPDF
        pages = d.ComputeStatistics(2)         # wdStatisticPages
        d.Close(False)
        print(f"wrote {pdf} ({pages} pages)")
    finally:
        word.Quit()
    return pdf


def main() -> None:
    bench = json.loads((HERE / "benchmark_results.json").read_text())
    docs_stats = {"programs": 12, "python": 9, "picolisp": 3, "tests": "2,998", "ecp_tests": 17,
                  "random_class": "93.5%", "random_mut": "0.900", "ecp_mut": "0.921"}
    stats_file = HERE / "documents_stats.json"
    if stats_file.exists():
        docs_stats.update(json.loads(stats_file.read_text()))
    setup()
    _page_number_footer(doc.sections[0], None, None)
    cover_and_title()
    new_section("lowerRoman", 1)
    abstract_sheet()
    acknowledgements()
    contents()
    abbreviations()
    new_section("decimal", 1)
    ch1_introduction()
    ch2_literature()
    ch3_design()
    ch4_implementation()
    ch5_results(bench, docs_stats)
    ch6_to_8()
    references()
    appendices(bench)
    doc.save(str(OUT))
    print("wrote", OUT)
    if "--no-pdf" not in sys.argv:
        update_and_export(OUT)


if __name__ == "__main__":
    main()
