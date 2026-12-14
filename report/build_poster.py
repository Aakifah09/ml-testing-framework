"""A1 portrait poster (594 x 841 mm) for the lab project, in the layout of the department template.

    python report/build_poster.py        -> report/Poster_A1.pdf (vector text, print-ready)

Font sizes follow the guidelines: title 80 pt, authors 50 pt, body 28 pt, figure/table text 24 pt, references 20 pt.
"""
from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import Frame, Image, KeepTogether, Paragraph, Spacer, Table, TableStyle

HERE = Path(__file__).resolve().parent
FIG = HERE / "figures"
OUT = HERE / "Poster_A1.pdf"

W, H = 594 * mm, 841 * mm
NAVY = colors.HexColor("#2E3192")
RED = colors.HexColor("#E8343A")
YELLOW = colors.HexColor("#F7B500")
LIGHT = colors.HexColor("#EEF0FA")

MARGIN = 45
GAP = 50
COL_W = (W - 2 * MARGIN - GAP) / 2
TOP = H - 370            # body starts below the header
BOTTOM = 45

body = ParagraphStyle("body", fontName="Helvetica", fontSize=28, leading=34, alignment=TA_JUSTIFY, spaceAfter=8)
bullet = ParagraphStyle("bullet", parent=body, alignment=0, leftIndent=34, bulletIndent=6, spaceAfter=6,
                        bulletFontSize=28)
sub = ParagraphStyle("sub", parent=body, fontName="Helvetica-Bold", alignment=0, spaceBefore=4, spaceAfter=4)
cap = ParagraphStyle("cap", fontName="Helvetica-Oblique", fontSize=24, leading=28, alignment=TA_CENTER,
                     spaceBefore=4, spaceAfter=14)
cell = ParagraphStyle("cell", fontName="Helvetica", fontSize=24, leading=28)
cellb = ParagraphStyle("cellb", parent=cell, fontName="Helvetica-Bold", textColor=colors.white)
ref = ParagraphStyle("ref", fontName="Helvetica", fontSize=20, leading=24, leftIndent=40, firstLineIndent=-40,
                     spaceAfter=5)
head = ParagraphStyle("head", fontName="Helvetica-Bold", fontSize=34, leading=40, textColor=colors.white,
                      alignment=TA_CENTER)


def heading(text: str) -> Table:
    t = Table([[Paragraph(text.upper(), head)]], colWidths=[COL_W * 0.80], rowHeights=[58])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), NAVY), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    t.hAlign = "CENTER"
    return t


def section(title: str, *flow) -> list:
    return [Spacer(1, 14), heading(title), Spacer(1, 14), *flow]


def bullets(*items: str) -> list:
    return [Paragraph(i, bullet, bulletText="•") for i in items]


def figure(name: str, width: float, caption: str) -> list:
    from PIL import Image as PIL
    w, h = PIL.open(FIG / name).size
    img = Image(str(FIG / name), width=width, height=width * h / w)
    return [img, Paragraph(caption, cap)]


def table(rows: list[list[str]], widths: list[float]) -> Table:
    data = [[Paragraph(c, cellb if r == 0 else cell) for c in row] for r, row in enumerate(rows)]
    t = Table(data, colWidths=widths)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
        ("GRID", (0, 0), (-1, -1), 0.8, colors.HexColor("#9AA0C8")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    return t


LEFT = [
    *section("Abstract", Paragraph(
        "Hand-written tests are slow to write and miss edge cases. This project builds a machine-learning "
        "testing framework structured with design patterns. It extracts code from files or documents, "
        "generates tests with four strategies, predicts defect-prone functions from code metrics and judges "
        "outputs with four test oracles, for any Python code. On 28 Python functions, equivalence-class "
        "tests match random testing's mutation score with about one-eighth of the tests.", body)),
    *section("Introduction", *bullets(
        "Testing must answer: <b>what to test</b>, <b>where bugs are likely</b>, and <b>is an answer "
        "wrong</b> when no answer key exists (the oracle problem).",
        "ML helps with all three; design patterns keep the ML parts modular and replaceable.")),
    *section("Objectives", *bullets(
        "Modular framework using Factory, Strategy, Decorator, Observer and Singleton.",
        "Automatic test generation and defect prediction.",
        "Compare rule, metamorphic, ML and hybrid oracles.",
        "Test any Python code, also from documents.")),
    *section("Methods", *bullets(
        "<b>Test generation:</b> random, equivalence classes, search and ML-guided (active learning).",
        "<b>Defect prediction:</b> LOC, McCabe v(g), Halstead metrics into a soft-voting ensemble.",
        "<b>Oracles:</b> mined rules, metamorphic relations, ML anomaly model, hybrid.",
        "<b>Mutation analysis:</b> planted bugs measure test strength.")),
    *section("Flowchart", *figure("fig1_pipeline.png", COL_W * 0.46,
                                  "Fig. 1. Framework pipeline from input to reports.")),
]

RIGHT = [
    *section("Experimental Setup", *bullets(
        "Python 3, scikit-learn, Streamlit web app and a console app.",
        "Benchmark: 28 Python functions in 4 categories (7 each), with no specification.",
        "Defect models trained on NASA-style metric data with a held-out test split.",
        "Metrics: line, branch, boundary and class coverage, mutation score, precision, recall, F1, ROC-AUC.")),
    *section("Results and Analysis",
             *figure("fig_strategies_python.png", COL_W * 0.72,
                    "Fig. 2. Mutation score per strategy (28 Python functions)."),
             table([["Measure", "Result"],
                    ["Python functions passing", "26 / 28"],
                    ["Branch coverage (all strategies)", "100%"],
                    ["Tests, random vs. ECP", "200 vs. 24"],
                    ["Best defect model ROC-AUC", "0.78 (soft ensemble)"],
                    ["Best oracle F1 (unseen bugs)", "0.94 (rule, written spec)"]],
                   [COL_W * 0.58, COL_W * 0.42]),
             Spacer(1, 16),
             Paragraph("<b>Big O</b> of mutation analysis is O(F × M × T × C): F functions, "
                       "M mutants, T tests, C cost of one run.", body)),
    *section("Conclusion and Contribution", *bullets(
        "Built a design-pattern ML testing framework for any Python code, also from documents.",
        "Class-based tests give the same quality with about 8× fewer tests.",
        "Oracles are mined from the code itself, so no specification is needed.",
        "Defect prediction ranks risky code (ROC-AUC 0.78); testing then confirms real bugs.")),
    *section("References",
             Paragraph("[1] J. Wang et al., “Software testing with "
                       "large language models: Survey, landscape, and vision,” <i>IEEE Trans. Softw. Eng.</i>, "
                       "vol. 50, no. 4, pp. 911–936, 2024.", ref),
             Paragraph("[2] J. M. Zhang et al., “Machine learning testing: Survey, "
                       "landscapes and horizons,” <i>IEEE Trans. Softw. Eng.</i>, vol. 48, no. 1, pp. 1–36, "
                       "2022.", ref),
             Paragraph("[3] H. Washizaki et al., “Software-engineering design patterns for machine learning applications,” "
                       "<i>Computer</i>, vol. 55, no. 3, pp. 30–39, 2022.", ref),
             Paragraph("[4] M. Papadakis et al., “Mutation "
                       "testing advances: An analysis and survey,” <i>Advances in Computers</i>, vol. 112, "
                       "pp. 275–378, 2019.", ref),
             Paragraph("[5] S. Hosseini et al., “A systematic literature review and "
                       "meta-analysis on cross project defect prediction,” <i>IEEE Trans. Softw. Eng.</i>, "
                       "vol. 45, no. 2, pp. 111–147, 2019.", ref)),
]


def header(c: canvas.Canvas) -> None:
    # coloured corner bands, as in the template
    c.setFillColor(YELLOW)
    c.rect(0, H - 22, W, 22, fill=1, stroke=0)
    c.setFillColor(RED)
    p = c.beginPath(); p.moveTo(0, H); p.lineTo(260, H); p.lineTo(0, H - 260); p.close(); c.drawPath(p, fill=1, stroke=0)
    p = c.beginPath(); p.moveTo(W, 0); p.lineTo(W - 150, 0); p.lineTo(W, 150); p.close(); c.drawPath(p, fill=1, stroke=0)
    c.setFillColor(YELLOW)
    c.rect(0, 0, W, 14, fill=1, stroke=0)
    # institute block (place the BITS logo above this text when printing)
    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 40)
    c.drawString(MARGIN + 20, H - 300, "BITS Pilani")
    c.setFont("Helvetica", 28)
    c.drawString(MARGIN + 20, H - 335, "Dubai Campus")
    # title 80 pt, authors 50 pt
    cx = W / 2 + 120
    c.setFont("Helvetica-Bold", 80)
    c.drawCentredString(cx, H - 120, "Design Patterns for ML-Based")
    c.drawCentredString(cx, H - 210, "Automated Software Testing")
    c.setFont("Helvetica", 50)
    c.drawCentredString(cx, H - 285, "Aakifah Minhaj & Prof. Vijayakumar Balakrishnan")
    c.drawCentredString(cx, H - 345, "Department of Computer Science")


def build() -> None:
    c = canvas.Canvas(str(OUT), pagesize=(W, H))
    c.setTitle("Design Patterns for ML-Based Automated Software Testing - A1 Poster")
    c.setAuthor("Aakifah Minhaj")
    header(c)
    for x, flow in ((MARGIN, LEFT), (MARGIN + COL_W + GAP, RIGHT)):
        f = Frame(x, BOTTOM, COL_W, TOP - BOTTOM, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
        rest = list(flow)
        f.addFromList(rest, c)
        if rest:
            raise SystemExit(f"column at x={x:.0f} overflows by {len(rest)} items")
        print(f"column at x={x:.0f}: {f._y - BOTTOM:.0f} pt free")
    c.showPage()
    c.save()
    print("wrote", OUT)


if __name__ == "__main__":
    build()
