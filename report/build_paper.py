"""Builds the IEEE-style two-column paper: report/Project_Paper.docx (and .pdf through Word).

    python report/build_paper.py
"""
from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

HERE = Path(__file__).resolve().parent
FIG = HERE / "figures"
FONT = "Times New Roman"
MONO = "Consolas"

doc = Document()
_table_no = 0
_fig_no = 0


# --------------------------------------------------------------------------- page setup and styles

def setup() -> None:
    section = doc.sections[0]
    section.page_width, section.page_height = Inches(8.5), Inches(11)
    section.top_margin, section.bottom_margin = Inches(0.75), Inches(1.0)
    section.left_margin = section.right_margin = Inches(0.625)
    normal = doc.styles["Normal"]
    normal.font.name = FONT
    normal.font.size = Pt(10)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    pf = normal.paragraph_format
    pf.space_before = pf.space_after = Pt(0)
    pf.line_spacing = 1.0


def columns(section, count: int, space_in: float = 0.24) -> None:
    sect = section._sectPr
    for old in sect.findall(qn("w:cols")):
        sect.remove(old)
    cols = OxmlElement("w:cols")
    cols.set(qn("w:num"), str(count))
    cols.set(qn("w:space"), str(int(space_in * 1440)))
    sect.append(cols)


def runs(paragraph, text: str, size: float | None = None, bold: bool = False, italic: bool = False,
         color: RGBColor | None = None) -> None:
    """Mini markup: **bold**, *italic*, `code`."""
    for part in re.split(r"(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)", text):
        if not part:
            continue
        r_bold, r_italic, mono = bold, italic, False
        if part.startswith("**"):
            part, r_bold = part[2:-2], True
        elif part.startswith("*") and part.endswith("*") and len(part) > 1:
            part, r_italic = part[1:-1], True
        elif part.startswith("`"):
            part, mono = part[1:-1], True
        run = paragraph.add_run(part)
        run.bold, run.italic = r_bold, r_italic
        if mono:
            run.font.name = "Courier New"
            run.font.size = Pt((size or 10) - 1)
        elif size:
            run.font.size = Pt(size)
        if color is not None:
            run.font.color.rgb = color


def para(text: str, indent: bool = True, align=WD_ALIGN_PARAGRAPH.JUSTIFY, size: float | None = None,
         before: float = 0, after: float = 0, bold: bool = False, italic: bool = False):
    p = doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.first_line_indent = Inches(0.17) if indent else None
    pf.space_before, pf.space_after = Pt(before), Pt(after)
    runs(p, text, size=size, bold=bold, italic=italic)
    return p


ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII"]
_section_no = 0


def heading(text: str) -> None:
    global _section_no
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(10), Pt(5)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(f"{ROMAN[_section_no]}. {text}")
    run.font.small_caps = True
    run.font.size = Pt(10)
    _section_no += 1


def subheading(text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(5), Pt(3)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    run.italic = True


def bullets(items: list[str]) -> None:
    for item in items:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        pf = p.paragraph_format
        pf.left_indent, pf.first_line_indent = Inches(0.28), Inches(-0.14)
        runs(p, "• " + item)


def numbered(items: list[str]) -> None:
    for n, item in enumerate(items, 1):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        pf = p.paragraph_format
        pf.left_indent, pf.first_line_indent = Inches(0.3), Inches(-0.18)
        runs(p, f"{n}) {item}")


def figure(path: Path, caption: str, width: float = 3.35) -> None:
    global _fig_no
    _fig_no += 1
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(path), width=Inches(width))
    c = para(f"Fig. {_fig_no}: {caption}", indent=False, align=WD_ALIGN_PARAGRAPH.CENTER, size=8, after=6)
    c.paragraph_format.space_before = Pt(3)


def _shade(cell, hex_fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tc_pr.append(shd)


def _borders(table, edges: dict[str, str]) -> None:
    tbl_pr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        style = edges.get(edge, "nil")
        el.set(qn("w:val"), style)
        if style != "nil":
            el.set(qn("w:sz"), "6")
            el.set(qn("w:color"), "000000")
        borders.append(el)
    tbl_pr.append(borders)


def code_figure(lines: list[str], caption: str) -> None:
    """Dark code box, like the sample paper's code figures."""
    global _fig_no
    table = doc.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    _borders(table, {})
    cell = table.rows[0].cells[0]
    cell.width = Inches(3.3)
    _shade(cell, "1E1E1E")
    cell.paragraphs[0].text = ""
    keyword = re.compile(r"\b(assert|def|return|import|from|for|if|de|let|cond)\b")
    for k, line in enumerate(lines):
        p = cell.paragraphs[0] if k == 0 else cell.add_paragraph()
        p.paragraph_format.space_before = Pt(2 if k == 0 else 0)
        p.paragraph_format.space_after = Pt(2 if k == len(lines) - 1 else 0)
        pos = 0
        for m in re.finditer(r"'[^']*'|\"[^\"]*\"|" + keyword.pattern, line):
            if m.start() > pos:
                _code_run(p, line[pos:m.start()], "D4D4D4")
            token = m.group(0)
            _code_run(p, token, "CE9178" if token[0] in "'\"" else "569CD6")
            pos = m.end()
        _code_run(p, line[pos:], "D4D4D4")
        p.paragraph_format.keep_with_next = True    # box and caption stay together
    table.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
    _fig_no += 1
    c = para(f"Fig. {_fig_no}: {caption}", indent=False, align=WD_ALIGN_PARAGRAPH.CENTER, size=8, after=6)
    c.paragraph_format.space_before = Pt(4)


def _code_run(p, text: str, color: str) -> None:
    if not text:
        return
    run = p.add_run(text)
    run.font.name = MONO
    run.font.size = Pt(7)
    run.font.color.rgb = RGBColor.from_string(color)


def table(title: str, headers: list[str], rows: list[list[str]], widths: list[float]) -> None:
    global _table_no
    _table_no += 1
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_before = Pt(6)
    cap.paragraph_format.keep_with_next = True
    r = cap.add_run(f"TABLE {ROMAN[_table_no - 1]}")
    r.font.size = Pt(8)
    cap2 = doc.add_paragraph()
    cap2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap2.paragraph_format.space_after = Pt(3)
    cap2.paragraph_format.keep_with_next = True
    r = cap2.add_run(title)
    r.font.size = Pt(8)
    r.font.small_caps = True
    t = doc.add_table(rows=1 + len(rows), cols=len(headers))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    _borders(t, {"top": "single", "bottom": "single", "insideH": "single", "left": "single", "right": "single",
                 "insideV": "single"})
    for row_index, values in enumerate([headers] + rows):
        for col, value in enumerate(values):
            cell = t.rows[row_index].cells[col]
            cell.width = Inches(widths[col])
            p = cell.paragraphs[0]
            text_column = col == 0 or len(headers) == 2   # descriptive columns read better left-aligned
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if text_column else WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.keep_with_next = row_index < len(rows)   # keep the table in one column
            runs(p, value, size=7.5, bold=row_index == 0)
            if row_index == 0:
                _shade(cell, "EDEDED")
        tr_pr = t.rows[row_index]._tr.get_or_add_trPr()
        tr_pr.append(OxmlElement("w:cantSplit"))
    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_after = Pt(4)


# --------------------------------------------------------------------------- content

def title_block() -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(14)
    r = p.add_run("Specification-Free Automated Software Testing with Design Patterns and Machine Learning "
                  "- A Cross-Language Approach")
    r.font.size = Pt(22)
    authors = [
        ("Aakifah Minhaj", "aakifahminhaj05@gmail.com"),
        ("Vijayakumar Balakrishnan", "vijay@dubai.bits-pilani.ac.in"),
    ]
    t = doc.add_table(rows=1, cols=2)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    _borders(t, {})
    for cell, (name, email) in zip(t.rows[0].cells, authors):
        cell.width = Inches(3.6)
        lines = [(name, 11, False), ("Department of Computer Science", 10, True),
                 ("Birla Institute of Technology and Science, Pilani - Dubai", 10, True),
                 ("Dubai, UAE", 10, False), (email, 10, False)]
        for k, (text, size, italic) in enumerate(lines):
            q = cell.paragraphs[0] if k == 0 else cell.add_paragraph()
            q.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = q.add_run(text)
            run.font.size = Pt(size)
            run.italic = italic
    gap = doc.add_paragraph()
    gap.paragraph_format.space_after = Pt(10)


def abstract() -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.first_line_indent = Inches(0.17)
    r = p.add_run("Abstract")
    r.bold, r.italic, r.font.size = True, True, Pt(9)
    runs(p, "— This paper presents a practical framework for automated software testing that works on "
            "programs nobody has written a specification for. Machine-learning testing tools are usually "
            "demonstrated on a fixed set of benchmark programs whose input domains, correctness rules and "
            "metamorphic relations are written by hand. Our framework removes that step: given any external "
            "source file, or a document such as a PDF or Word file that contains code, it extracts the "
            "programs, infers parameter types and input ranges from the code, partitions every input domain "
            "into equivalence classes with boundary values, and then generates tests, predicts defect-proneness "
            "and builds test oracles automatically. Python is supported through its abstract syntax tree, and "
            "PicoLisp through an interpreter written for the framework, so that coverage tracing and mutation "
            "work the same way in both languages. Oracles without a specification are obtained by mining "
            "likely invariants and equivalence-class rules from the program and by inferring metamorphic "
            "relations. Seven design patterns organise the system into one pipeline. On a benchmark of 56 "
            "functions in four categories, suites for 26 of 28 Python and 25 of 28 PicoLisp functions reached "
            "full branch coverage and a mutation score of at least 0.8, and the equivalence-class strategy "
            "matched or exceeded random testing with about one-eighth of the tests.", size=9, bold=True)
    q = doc.add_paragraph()
    q.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    q.paragraph_format.first_line_indent = Inches(0.17)
    q.paragraph_format.space_before = Pt(4)
    r = q.add_run("Index Terms")
    r.bold, r.italic, r.font.size = True, True, Pt(9)
    runs(q, "— Automated Testing, Equivalence Class Partitioning, Mutation Testing, Test Oracle, "
            "Defect Prediction, Design Patterns, PicoLisp", size=9, bold=True)


def body() -> None:
    heading("Introduction")
    para("Automated testing is essential for software that changes frequently, and machine learning (ML) can "
         "support it by learning from code, defect history and execution results [1], [2]. In practice, "
         "however, ML-based testing prototypes are tied to the programs they were built for: the input ranges "
         "of each function, the properties a correct output must satisfy and the relations between related "
         "executions are written by hand for every subject program. Such a tool cannot be pointed at a "
         "student's assignment, a lab manual or a colleague's library without first writing that "
         "specification, which is exactly the manual effort automation was meant to remove.")
    para("This paper presents a framework that is *dynamic* in this sense. It accepts external code in any "
         "program topic, either as source files or embedded in documents (PDF, Word, Markdown, Jupyter "
         "notebooks and HTML), and derives everything else from the code itself. The central technique is "
         "*equivalence class partitioning* (ECP) [1], [16]: the constants a parameter is compared with, and the "
         "divisors it is tested against, split its domain into classes that the program should treat "
         "alike. The classes drive a dedicated test-generation strategy, a coverage metric, ML features and "
         "mined oracle rules.")
    para("Because real teaching and research code is not written in one language only, the framework is "
         "cross-language. Python functions are traced and mutated through their abstract syntax tree; "
         "PicoLisp, a minimal Lisp dialect [20], is executed by an interpreter written for the framework, "
         "which gives the same coverage, boundary and mutation information as for Python. The three testing "
         "activities, test case generation, defect prediction and test oracle construction, share one "
         "pipeline organised by Singleton, Factory, Strategy, Decorator, Observer, Adapter and Ensemble "
         "patterns [4].")
    para("The contributions are: (1) specification inference and automatic equivalence class partitioning "
         "for arbitrary Python and PicoLisp functions; (2) extraction of runnable programs from external "
         "documents; (3) oracles without specifications through mined invariants, equivalence-class rules "
         "and inferred metamorphic relations; and (4) a cross-language evaluation over four function "
         "categories.")

    heading("Related Work")
    para("Design patterns organise software into creational, structural and behavioural roles [4]. Sculley "
         "et al. described the technical debt of ML systems, such as pipeline jungles and glue code [3], and "
         "Washizaki et al. catalogued patterns for ML applications [5]. Our framework applies these ideas to "
         "ML-based testing, where models, data sources and testing strategies must be interchangeable.")
    para("Search-based testing treats input generation as optimisation guided by coverage [6]; EvoSuite "
         "evolves whole suites and seeds constants mined from the code [7]. Mutation testing measures fault "
         "detection by planting small syntactic faults [8], and Dakhel et al. combined pre-trained language "
         "models with mutation testing to improve generated tests [17]. Equivalence partitioning and boundary "
         "value analysis are classic black-box techniques [1], formalised by the category-partition method "
         "of Ostrand and Balcer [16]; we derive the partitions automatically from the code instead of from a "
         "written specification.")
    para("Defect predictors trained on McCabe and Halstead metrics of the NASA datasets are useful in practice "
         "[9], [18], [19]; Lessmann et al. found small differences among classifiers [10], Hall et al. "
         "recommended precision, recall and F-measure for imbalanced data [11], and Shepperd et al. warned "
         "about duplicates in these datasets [12]. The oracle problem, judging an output without its expected "
         "value, is surveyed by Barr et al. [13]. Metamorphic testing checks relations between executions [14], "
         "and Daikon infers likely invariants from executions [21]; we use both ideas to build oracles for "
         "programs that come without a specification. Ensembles combine models to improve robustness [15].")

    heading("System Design")
    para("The framework is a modular pipeline that turns external code into tested, evaluated programs. "
         "Figure 1 gives the overall architecture and data flow. Every testing module runs the same five "
         "stages, Load, Preprocess, Execute, Evaluate and Report, which are created by Factories, wrapped by "
         "logging and timing Decorators and observed by Observers.")
    figure(FIG / "fig1_pipeline.png", "Overall pipeline of the specification-free testing framework", width=3.2)

    subheading("A. Input Parser and Document Extractor")
    para("The input may be source files (`.py`, `.l`), folders, or documents. For Python files, every "
         "top-level function with parameters becomes a program under test; a script that reads `input()` and "
         "prints its results is wrapped into a function with one parameter per `input()` call, typed by its "
         "`int(...)` or `float(...)` wrapper, and its printed text becomes the output. For PicoLisp files, "
         "every `(de name (Args) ...)` definition is a program under test.")
    para("Documents are converted first. PDF text is read together with the position of each line, because "
         "PDF text carries no leading spaces and Python indentation must be rebuilt from where each line "
         "starts on the page. Word files are read paragraph by paragraph and table by table, since code is "
         "often pasted into a one-cell table. Code is separated from prose by its syntax, and the damage "
         "done by the document format is repaired: curly quotes and dashes, page headers, footers and "
         "numbers, printed line numbers and, as a last resort, indentation reconstructed from the code "
         "itself. Programs in C, C++, Java or JavaScript are recognised and reported as skipped, and a "
         "scanned PDF without text is reported as needing OCR.")

    subheading("B. Language Adapters")
    para("Each language is placed behind one Adapter interface: run an input with line, branch and "
         "comparison tracing under an execution-step limit, list the faulty versions (mutants), and report "
         "static facts. Python functions are traced with the interpreter's trace hook, and their mutants are "
         "produced by AST transformations (relational, arithmetic and Boolean operator swaps, and integer "
         "constants changed by one). PicoLisp programs run on an interpreter written in Python that "
         "implements the commonly used language with PicoLisp semantics: dynamic binding, NIL as the only "
         "false value, integer division truncating toward zero, and `for`, `do` and `loop` with conditional "
         "exits. Its mutants swap `<`/`<=`/`>`, `+`/`-`, `and`/`or`, `if`/`ifn`, `=0`/`n0` and similar "
         "operators. The strategies and oracles never know which language they are testing.")

    subheading("C. Specification Inference and Equivalence Class Partitioning")
    para("Parameter types come from annotations and default values when present, and otherwise from usage: "
         "`len(p)`, `p[i]` or `for x in p` indicate a sequence, `p.lower()` or iteration over characters a "
         "string, `p % 4` a number, and `if p:` a flag; in PicoLisp, `(car L)`, `(chop S)` and `(+ N 1)` play "
         "the same role. Input ranges come from the constants each parameter is compared with and the "
         "divisors it is tested against; facts of helper functions are merged into their callers. "
         "Table I lists the classes generated for each kind of parameter.")
    table("Equivalence classes derived from the code",
          ["Parameter", "Classes"],
          [["Number", "< c, = c (boundary), > c for each compared constant c; % m == 0 / != 0 for each divisor m"],
           ["String", "empty, one char, several, == literal, length boundaries, digit, upper case, palindrome"],
           ["List", "empty, one, several, sorted, unsorted, duplicates, negative elements, length boundaries"],
           ["Boolean", "true, false"],
           ["Related pair", "a < b, a == b, a > b for parameters compared in the code"]],
          [0.8, 2.55])
    para("For example, `grade(score)` with the conditions `score < 0 or score > 100`, `score >= 90`, "
         "`>= 75` and `>= 50` receives 11 classes: `score < 0`, `= 0`, `in (0, 50)`, `= 50`, `in (50, 75)`, "
         "`= 75`, `in (75, 90)`, `= 90`, `in (90, 100)`, `= 100` and `> 100`.")

    subheading("D. Test Case Generator")
    para("Four interchangeable Strategies generate inputs within an execution budget: *random* sampling (the "
         "baseline); *equivalence*, which picks one representative per class, adds the boundary values "
         "c - 1, c and c + 1, and then samples combinations of classes, including combined relations such "
         "as a == b and b == c; *search*, a coverage-guided evolutionary search seeded with constants from the "
         "code; and *ML-guided* generation, in which a classifier learns which execution path an input takes "
         "and steers generation toward rare and uncertain paths. Search, ECP and ML keep only inputs that "
         "reach a new branch, line, boundary, equivalence class or output category. Each suite is written as "
         "a runnable pytest file in the format of Fig. 2.")
    code_figure(["CASES = [((4,), 'positive'), ((0,), 'zero'),",
                 "         ((-1,), 'negative')]",
                 "def test_check_sign(args, expected):",
                 "    assert SUBJECT(*args) == expected"],
                "Test case generator format (pytest)")

    subheading("E. Mutation Analysis and Test Oracles")
    para("Mutants serve as faulty versions: an execution is labelled FAIL when its behaviour differs from the "
         "original program, and mutants and inputs are split so that learned oracles are evaluated on faults "
         "they have never seen. Four oracle Strategies judge an output without its expected value. The "
         "*rule* oracle uses written properties when they exist; otherwise it mines likely invariants from "
         "the original version (output type, a closed set of outputs, non-negativity, bounds, divisibility, "
         "sortedness, permutation) and *equivalence-class rules* such as `[score in (0, 50)] -> 'F'` or "
         "`[n < 0] -> raises ValueError`, the latter marking an expected exception. The *metamorphic* oracle "
         "infers relations by testing candidate transformations (swapping or rotating same-typed parameters, "
         "negating or doubling numbers, shifting by a divisor, reversing or sorting lists, re-casing strings) "
         "against candidate output relations. The *ML* oracle is a random forest over input, class-membership "
         "and output features, and the *hybrid* oracle is an Ensemble that votes.")

    subheading("F. Defect Prediction")
    para("Defect models (decision tree, SVM, random forest, neural network and a soft-voting ensemble) are "
         "trained on McCabe and Halstead metrics [18], [19] after deduplication, imputation and scaling. The "
         "same metrics are computed for every external function, Python or PicoLisp, so the trained models "
         "can rank the user's own code by predicted defect risk.")

    subheading("G. Design Patterns and Integration Flow")
    table("Mapping of design patterns to components",
          ["Pattern", "Role in the framework"],
          [["Singleton", "shared configuration, seed and trained-model registry"],
           ["Factory", "creates loaders, models, strategies, oracles and modules by name"],
           ["Strategy", "interchangeable generation, prediction and oracle algorithms"],
           ["Adapter", "one interface for sklearn/PyTorch models and for Python/PicoLisp programs"],
           ["Decorator", "logging and timing around every pipeline stage"],
           ["Observer", "console, report and experiment-tracking listeners"],
           ["Ensemble", "soft/hard voting predictor and the hybrid oracle"]],
          [0.75, 2.6])
    para("The full pipeline operates as follows:", indent=False)
    numbered(["Sources and documents are read, and programs are extracted and saved as source files.",
              "Each function is wrapped by its language adapter.",
              "Parameter types, ranges and equivalence classes are inferred from the code.",
              "Mutants are generated as faulty versions.",
              "Test suites are generated by the four strategies and written as pytest files.",
              "Oracles are trained or mined and judge executions of unseen faults.",
              "Defect models score the external functions, and all metrics are reported."])

    heading("Results")
    para("This section presents the evaluation of the framework. Following the categories of cross-language "
         "test-generation studies, the functions were grouped into four categories: i) Pure / Deterministic, "
         "ii) Data-structure heavy (lists), iii) Numeric / Edge-cases, and iv) String parsing. For each "
         "language (Python and PicoLisp) we wrote 28 functions, 7 per category x 4 categories, with no "
         "specification of any kind. A function counts as a *success* when the framework inferred its "
         "inputs automatically, every generated regression test passes when re-run, and the equivalence-class "
         "suite reaches 100% branch coverage and a mutation score of at least 0.8 (the mutation criterion does "
         "not apply to the few functions whose code has no mutable operator). All runs use a budget of 200 "
         "executions per strategy and seed 42.")

    subheading("A. Python")
    para("*1) Test Case Generation Results:*", indent=False)
    para("Overall: 26/28 functions succeeded. All 28 suites reached 100% branch and line coverage. The two "
         "failures are below the mutation threshold: `max_of_three` (pure/deterministic, mutation score "
         "0.57) and `max_in_list` (data-structure heavy, 0.75). In both, the surviving mutants are equivalent "
         "to the original, for example `a >= b` changed to `a > b` returns the same value when a = b, which "
         "is why all four strategies, including random testing with 200 tests, obtain the identical score. "
         "Fig. 3 shows equivalence-class tests generated for `grade`: the boundary values 50, 75, 90 and "
         "100 and their neighbours appear without being specified anywhere.")
    code_figure(["CASES = [((102,), 'invalid'), ((0,), 'F'),",
                 "         ((-36,), 'invalid'), ((70,), 'C'),",
                 "         ((100,), 'A'), ((75,), 'B'), ((50,), 'C'),",
                 "         ((90,), 'A'), ((-1,), 'invalid'),",
                 "         ((49,), 'F'), ((51,), 'C'), ((74,), 'C'), ...]"],
                "Test cases generated for the Python function grade")
    para("*2) Performance Graph:*", indent=False)
    para("This chart compares successes and failures for each function category in Python.")
    figure(FIG / "fig_python.png", "Performance graph: implementation using Python")

    subheading("B. PicoLisp")
    para("*1) Test Case Generation Results:*", indent=False)
    para("Overall: 25/28 functions succeeded, again with 100% branch coverage for every suite. The failures "
         "are `max-of-three` (0.57) and `max-in-list` (0.75), which have the same equivalent mutants as their "
         "Python counterparts, and `triangle-type` (0.75 with ECP, while the search and ML-guided suites "
         "reach 0.85). Fig. 4 shows tests generated for the PicoLisp function `check-sign`; the generated "
         "pytest file calls the PicoLisp code through the interpreter.")
    code_figure(["SUBJECT = load_callable('pure_deterministic.l',",
                 "                        'check-sign')",
                 "CASES = [((4,), 'positive'), ((-8,), 'negative'),",
                 "         ((0,), 'zero'), ((-1,), 'negative'),",
                 "         ((1,), 'positive')]"],
                "Test cases generated for the PicoLisp function check-sign")
    para("*2) Performance Graph:*", indent=False)
    para("This chart compares successes and failures for each function category in PicoLisp.")
    figure(FIG / "fig_picolisp.png", "Performance graph: implementation using PicoLisp")

    subheading("C. Comparison of Generation Strategies")
    para("Table III averages the 28 functions of each language. All guided strategies cover every class and "
         "branch with about 24 tests, and the equivalence-class strategy obtains the highest mean mutation "
         "score in both languages, slightly above random testing with 200 tests. Random testing leaves about "
         "5% of the equivalence classes unexercised.")
    table("Generation strategies on the benchmark (mean of 28 functions)",
          ["Strategy", "Lang.", "Tests", "Branch", "Class cov.", "Mut. score"],
          [["Random", "Python", "200", "1.000", "0.947", "0.930"],
           ["ECP", "Python", "23.9", "1.000", "1.000", "0.947"],
           ["Search", "Python", "23.8", "1.000", "1.000", "0.944"],
           ["ML", "Python", "24.7", "1.000", "1.000", "0.933"],
           ["Random", "PicoLisp", "200", "1.000", "0.947", "0.927"],
           ["ECP", "PicoLisp", "24.1", "1.000", "1.000", "0.952"],
           ["Search", "PicoLisp", "24.3", "1.000", "1.000", "0.939"],
           ["ML", "PicoLisp", "25.7", "1.000", "1.000", "0.938"]],
          [0.62, 0.62, 0.45, 0.52, 0.6, 0.6])

    subheading("D. Test Oracles without a Specification")
    para("Table IV compares the oracles on unseen faults. With hand-written rules (the four built-in programs) "
         "the rule oracle reaches F1 0.940 without a single false alarm. Without any specification, the mined "
         "rules keep a precision of 0.95-0.97 and a false-positive rate of at most 1%, but detect fewer faults, "
         "because only properties that held on every observed execution are kept. The ML oracle has the "
         "highest recall and F1 on the benchmark, at the cost of more false alarms (6.5-7.6%).")
    table("Oracles on unseen faults (precision / recall / F1 / FPR)",
          ["Oracle", "Written spec", "Python, mined", "PicoLisp, mined"],
          [["Rule", "1.0/.89/.94/.00", ".95/.42/.57/.01", ".97/.43/.58/.01"],
           ["Metamorphic", ".88/.64/.74/.04", ".67/.27/.35/.04", ".80/.22/.34/.02"],
           ["ML", ".75/.69/.72/.09", ".77/.58/.65/.07", ".78/.58/.66/.08"],
           ["Hybrid", ".99/.72/.84/.00", ".99/.32/.46/.00", ".96/.34/.50/.01"]],
          [0.75, 0.87, 0.87, 0.87])

    subheading("E. Documents as Input")
    para("Three documents were used as input without any preparation: a four-page lab manual PDF with page "
         "headers, page numbers, sample output, a C program and PicoLisp code; a Word assignment with code in "
         "paragraphs and in a table, tab indentation and smart quotes; and Markdown notes containing a Java "
         "block. The extractor recovered 12 programs (9 Python, one of them an `input()` script, and 3 "
         "PicoLisp), skipped the C and Java code with a message, and all 2,998 generated regression tests "
         "passed. On these programs the equivalence-class strategy covered every class with 17 tests per "
         "suite against 93.5% for random testing with 200 tests, and raised the mutation score from 0.900 "
         "to 0.921.")

    subheading("F. Built-in Programs and Defect Prediction")
    para("On the four built-in programs (triangle, days_in_month, gcd, insertion_sort), the ML-guided "
         "strategy reached a mutation score of 0.946 with 23 tests, against 0.873 for random testing with 200 "
         "tests; all guided strategies covered every branch. Table V gives the defect models on the "
         "synthetic NASA-style data set (2,000 modules, 20 metrics, 20.1% defective). The SVM obtains the best "
         "F1 and the neural network the best ROC-AUC; the random forest has the highest accuracy but low "
         "recall, which confirms that accuracy is misleading for imbalanced defect data [11]. The trained "
         "models also ranked the 12 functions extracted from the documents by defect risk.")
    table("Defect prediction results",
          ["Model", "Acc.", "Prec.", "Recall", "F1", "ROC-AUC"],
          [["Decision Tree", "0.740", "0.399", "0.570", "0.469", "0.704"],
           ["SVM", "0.735", "0.406", "0.678", "0.508", "0.779"],
           ["Random Forest", "0.813", "0.563", "0.331", "0.417", "0.774"],
           ["Neural Network", "0.808", "0.548", "0.281", "0.372", "0.790"],
           ["Soft-voting Ensemble", "0.798", "0.500", "0.471", "0.485", "0.783"]],
          [1.0, 0.45, 0.45, 0.48, 0.45, 0.55])

    heading("Limitations of the Study")
    para("The benchmark contains small, deterministic functions in four categories, seven per category and "
         "language, and each experiment uses a single seed, so the results show feasibility rather than "
         "statistical significance. Stateful classes, methods and functions with variable arguments were "
         "excluded. Mutation scores are lowered by equivalent mutants, which the framework does not detect. "
         "Rules and relations mined from the program under test detect changes of behaviour, such as "
         "regressions and injected faults, but cannot reveal that the original program was already wrong. "
         "Parameters used only through local variables receive generic ranges unless a small JSON file "
         "specifies them. The PicoLisp interpreter implements the commonly used language, without dotted "
         "pairs, property lists or object-oriented features. Document extraction is heuristic, scanned PDFs "
         "require OCR, and the defect models are trained on synthetic data, so their scores rank functions "
         "rather than estimate defect rates.")

    heading("Conclusion and Future Work")
    para("Our framework demonstrates that ML-based automated testing does not have to be tied to a fixed set "
         "of programs with hand-written specifications. By inferring input domains and equivalence classes "
         "from the code, extracting programs from documents, and mining oracles from program behaviour, it "
         "tests arbitrary Python and PicoLisp functions end to end: on 56 functions, 51 met the strict success "
         "criterion, every suite reached full branch coverage, and the equivalence-class strategy achieved "
         "the best mutation score with about one-eighth of the tests needed by random testing. The design "
         "patterns made the extension possible without changing the existing modules: a new language is one "
         "more Adapter, and a new strategy one more registered class.")
    para("Several directions remain. Detecting equivalent mutants would make mutation scores more "
         "informative. Further languages, such as JavaScript or Java, can be added through the same adapter "
         "interface. Combining the equivalence classes with language models, for example to name classes or "
         "propose expected outputs from function descriptions, could strengthen the mined oracles. "
         "Experiments with several seeds, larger real-world projects and real defect data such as KC1 would "
         "strengthen the evaluation, and a web interface or IDE plug-in would make the tool accessible to "
         "students and teachers.")


REFERENCES = [
    "G. J. Myers, C. Sandler, and T. Badgett, *The Art of Software Testing*, 3rd ed. Hoboken, NJ, USA: Wiley, 2011.",
    "J. M. Zhang, M. Harman, L. Ma, and Y. Liu, “Machine learning testing: Survey, landscapes and horizons,” "
    "*IEEE Trans. Software Engineering*, vol. 48, no. 1, pp. 1–36, 2022.",
    "D. Sculley et al., “Hidden technical debt in machine learning systems,” in *Advances in Neural "
    "Information Processing Systems 28 (NeurIPS)*, 2015, pp. 2503–2511.",
    "E. Gamma, R. Helm, R. Johnson, and J. Vlissides, *Design Patterns: Elements of Reusable Object-Oriented "
    "Software*. Reading, MA, USA: Addison-Wesley, 1994.",
    "H. Washizaki, H. Uchida, F. Khomh, and Y.-G. Guéhéneuc, “Studying software engineering patterns "
    "for designing machine learning systems,” in *Proc. 10th Int. Workshop on Empirical Software Engineering in "
    "Practice (IWESEP)*, 2019, pp. 49–54.",
    "P. McMinn, “Search-based software test data generation: A survey,” *Software Testing, Verification "
    "and Reliability*, vol. 14, no. 2, pp. 105–156, 2004.",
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
    "T. J. McCabe, “A complexity measure,” *IEEE Trans. Software Engineering*, vol. SE-2, no. 4, "
    "pp. 308–320, 1976.",
    "M. H. Halstead, *Elements of Software Science*. New York, NY, USA: Elsevier North-Holland, 1977.",
    "A. Burger, “PicoLisp reference,” Software Lab. [Online]. Available: https://software-lab.de/doc/ref.html",
    "M. D. Ernst et al., “The Daikon system for dynamic detection of likely invariants,” *Science of "
    "Computer Programming*, vol. 69, no. 1–3, pp. 35–45, 2007.",
]


def references() -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(10), Pt(5)
    r = p.add_run("References")
    r.font.small_caps = True
    for n, ref in enumerate(REFERENCES, 1):
        q = doc.add_paragraph()
        q.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pf = q.paragraph_format
        pf.left_indent, pf.first_line_indent = Inches(0.3), Inches(-0.3)
        pf.space_after = Pt(1)
        runs(q, f"[{n}]\t{ref}", size=8)
        pf.tab_stops.add_tab_stop(Inches(0.3))


def main() -> None:
    setup()
    title_block()
    two_columns = doc.add_section(WD_SECTION.CONTINUOUS)
    columns(doc.sections[0], 1)
    columns(two_columns, 2)
    abstract()
    body()
    references()
    out = HERE / "Project_Paper.docx"
    doc.save(str(out))
    print("wrote", out)


if __name__ == "__main__":
    main()
