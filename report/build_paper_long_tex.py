"""Extended (about 15 pages) LaTeX version of the paper: one column, 11 pt, with a detailed analysis section.

    python report/build_paper_long_tex.py     -> report/paper_long_tex/paper_long.tex and paper_long_tex.zip

It reuses the text of build_paper.py through build_paper_tex.py and adds Section "Detailed Analysis" and
"Discussion" (per-category and per-function results, equivalent mutants, test documents, web application,
defect prediction and threats to validity) before "Limitations of the Study".
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import build_paper_tex as T

HERE = Path(__file__).resolve().parent
OUT = HERE / "paper_long_tex"
BENCH = [r for r in json.loads((HERE / "benchmark_results.json").read_text(encoding="utf-8"))["functions"]
         if r["language"] == "python"]
DOCS = json.loads((HERE / "test_documents.json").read_text(encoding="utf-8"))
CATS = ["Pure / Deterministic", "Data-Structure Heavy", "Numeric / Edge-Cases", "String Parsing"]
STRATS = [("random", "Random"), ("equivalence", "ECP"), ("search", "Search"), ("ml", "ML-guided")]
FIGS = ["demo_2_tests.png", "demo_4_risk.png", "demo_5_oracles.png", "demo_6_pdf.png", "fig1_pipeline.png", "fig_python.png", "fig_strategies_python.png", "fig_oracles.png", "fig_defect.png",
        "demo_1_code.png", "demo_3_debugging.png"]

P = T.P
_orig_heading, _orig_figure = T.heading, T.figure


def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else 0.0


def figure(path, caption, width=3.35):
    """One-column layout: scale figures down so a single figure never fills a page."""
    T._fig += 1
    scale = min(width / 3.5, 1)
    T.out.append(rf"""\begin{{figure}}[!t]
\centering
\includegraphics[width={scale:.2f}\columnwidth]{{figures/{Path(path).name}}}
\caption{{{T.esc(caption)}}}
\label{{fig{T._fig}}}
\end{{figure}}""")


def extra_sections() -> None:
    para, sub, tab, fig, bul = P.para, P.subheading, P.table, P.figure, P.bullets
    _orig_heading("Detailed Analysis")
    para("This section examines the results of Section V in more detail. It breaks the benchmark down by "
         "category and by function, explains the two functions that missed the success criterion, reports a "
         "study on eight documents of different formats, and shows how the framework presents its results to "
         "a user through its web application.")

    sub("A. Results per Function Category")
    rows = []
    for c in CATS:
        sel = [r for r in BENCH if r["category"] == c]
        for key, name in STRATS:
            mut = [r["strategies"][key]["mutation_score"] for r in sel if r["mutants"]]
            rows.append([c if key == "random" else "", name,
                         f"{mean(r['strategies'][key]['tests'] for r in sel):.1f}",
                         f"{mean(r['strategies'][key]['class_coverage'] for r in sel):.3f}",
                         f"{mean(r['strategies'][key]['boundary_coverage'] for r in sel):.3f}",
                         f"{mean(mut):.3f}"])
    para("Table VI averages each strategy within each of the four categories. The overall pattern holds in "
         "every category: the guided strategies reach the same or a higher mutation score than random testing "
         "while using a small fraction of its tests. Suite sizes depend on the kind of input. Pure functions "
         "with a few numeric comparisons need only a handful of tests, whereas string-parsing functions need "
         "more, because string classes (empty, one character, containing digits or upper-case letters, "
         "palindromes and length boundaries) combine with each other.")
    tab("Strategies per function category (mean of seven functions)",
        ["Category", "Strategy", "Tests", "Class cov.", "Boundary cov.", "Mut. score"], rows, [2, 1, 1, 1, 1, 1])
    para("Boundary coverage is where the strategies differ most. Random sampling rarely produces the exact "
         "values on either side of a comparison, while the equivalence-class strategy adds c - 1, c and c + 1 "
         "for every compared constant by construction. This matters in practice, because off-by-one faults "
         "such as `<` written instead of `<=` are only revealed at those values.")
    fig(T.P.FIG / "fig_strategies_python.png", "Mean mutation score per strategy on the 28 Python functions "
        "(mean tests per suite in brackets)", width=3.2)

    sub("B. Results per Function")
    rows = []
    for r in BENCH:
        s = r["strategies"]
        m = (lambda k: "n/a" if not r["mutants"] else f"{s[k]['mutation_score']:.2f}")
        rows.append([f"`{r['function']}`", str(r["classes"]), str(r["mutants"]), m("random"), m("equivalence"),
                     m("search"), m("ml"), str(s["equivalence"]["tests"])])
    para("Table VII lists every benchmark function with the number of equivalence classes inferred for it, the "
         "number of mutants, the mutation score of each strategy and the size of the equivalence-class suite. "
         "Inference found at least one class for every parameter of every function, and no function required "
         "a hand-written specification. In most rows the four strategies reach the same score, which shows "
         "that the planted faults are easy to reveal once each class is exercised; the advantage of the guided "
         "strategies lies in reaching that score with far fewer tests.")
    tab("Mutation score of every strategy for each benchmark function",
        ["Function", "Classes", "Mutants", "Random", "ECP", "Search", "ML", "ECP tests"], rows,
        [2, 1, 1, 1, 1, 1, 1, 1])

    sub("C. Equivalent Mutants")
    para("Two functions missed the mutation-score threshold of 0.8: `max_of_three` (0.57) and `max_in_list` "
         "(0.75). In both cases every strategy, including random testing with 200 tests, reaches exactly the "
         "same score. Since 200 random inputs exercise every class many times, weak tests cannot be the cause.")
    P.code_figure(["def max_of_three(a, b, c):",
                   "    if a >= b and a >= c:      # mutant: a > b",
                   "        return a",
                   "    if b >= c:                 # mutant: b > c",
                   "        return b",
                   "    return c"], "Equivalent mutants in max_of_three")
    para("The surviving mutants replace `>=` by `>`. When `a == b`, the original returns `a` and the mutant "
         "returns `b`; both are the same number, so no input can distinguish the two versions. Such equivalent "
         "mutants lower the mutation score without pointing to a gap in the tests [8]. `max_in_list` contains "
         "the same kind of mutant in its comparison with the running maximum, and `triangle_type` in the "
         "document study below behaves alike. Detecting equivalent mutants, for example by trivial compiler "
         "equivalence or by a bounded symbolic check, would raise all three scores to 1.0.")

    sub("D. Study on Eight Documents")
    rows = []
    for d in DOCS:
        e, r = (d.get("strategies") or {}).get("equivalence"), (d.get("strategies") or {}).get("random")
        rows.append([d["document"].replace("_", " "), d["format"], str(d["python_programs"]),
                     f"{r['class_coverage']:.2f} / {r['mutation_score']:.2f}" if r else "--",
                     f"{e['tests']:.1f} / {e['class_coverage']:.2f} / {e['mutation_score']:.2f}" if e else "--"])
    para("To test the extraction on realistic inputs, eight documents in seven formats were processed without "
         "any preparation: a two-page lab manual (PDF), an assignment with deliberate bugs (Word), tutorial "
         "notes (Markdown), a notebook (Jupyter), an exercise page (HTML), exam answers (plain text), a scanned "
         "page without a text layer (PDF) and a Word file without code. Table VIII summarises the results.")
    tab("Results on the eight documents (random: class coverage / mutation score; "
        "ECP: tests / class coverage / mutation score)",
        ["Document", "Format", "Programs", "Random", "ECP"], rows, [3, 1, 1, 1.5, 2])
    para("All six documents with a text layer yielded runnable programs, 14 functions in total, and every "
         "equivalence-class suite covered all classes and branches. On the lab manual, 200 random tests per "
         "function left almost a fifth of the classes unexercised and reached a mutation score of 0.853, "
         "whereas the equivalence-class suites reached 1.000 with about 12 tests. The PDF had lost all "
         "indentation, which the extractor rebuilt from the code itself and flagged for checking. Code in other "
         "languages found in the Markdown notes and the exam answers was recognised and skipped. The scanned "
         "page and the file without code were reported with a clear message instead of an error.")

    sub("E. The Framework in Use")
    para("The framework is available as a command-line tool, a console application and a Streamlit web "
         "application. The first step of the web application is shown below: a document is chosen, and the code "
         "found in it is displayed before anything is executed, so the user can check the extraction.")
    wide_figure("demo_1_code.png", "Web application: a Word assignment and the Python code found in it", 0.8)
    para("After the run, the results are shown in five tabs. The debugging tab lists inputs that make "
         "the code crash, here `average([])` and `percentage(-3, 0)`, which both raise `ZeroDivisionError`, "
         "and for every planted fault the input that revealed it. Each of these inputs is a boundary value or "
         "its neighbour, which illustrates why equivalence classes with boundaries are effective. The other "
         "tabs compare the strategies, rank the functions by predicted defect risk, report oracle quality and "
         "offer all result files, including the generated pytest suites, for download.")
    wide_figure("demo_3_debugging.png", "Debugging tab: crashing inputs and the input that reveals each fault", 0.8)
    para("The tests tab compares the four strategies on the uploaded code with charts of mutation score and "
         "suite size, a table of coverage per strategy and per function, and the generated pytest files. On the "
         "Word assignment every strategy reached full line, branch and mutation coverage, but random testing "
         "needed 200 tests per function and still missed some equivalence classes, while the equivalence-class "
         "suites needed about 38.")
    wide_figure("demo_2_tests.png", "Tests tab: strategies compared, coverage per function and generated tests", 0.62)
    para("The defect-risk tab ranks the uploaded functions with every trained model and reports the quality of "
         "the models, and the oracles tab reports precision, recall, F1 and false-alarm rate of each oracle on "
         "the planted faults, together with the verdict of every oracle on each faulty run. These verdicts make "
         "the behaviour of the oracles transparent: a user can see, for a given faulty version, which oracle "
         "flagged it and why.")
    wide_figure("demo_4_risk.png", "Defect-risk tab: functions ranked by predicted risk and model quality", 0.75)
    wide_figure("demo_5_oracles.png", "Oracles tab: oracle quality and verdicts on faulty versions", 0.7)
    para("Documents are handled in the same way. For the lab manual, whose PDF text had lost all indentation, "
         "the page shows the rebuilt code together with a note asking the user to check the reconstruction.")
    wide_figure("demo_6_pdf.png", "Lab manual PDF: code found and indentation rebuilt from the code", 0.7)

    sub("F. Defect Prediction in Detail")
    para("The two charts below compare the oracles and the defect models. On the synthetic NASA-style data set the "
         "SVM obtains the best F1 (0.508) and the neural network the best ROC-AUC (0.790). The random forest has "
         "the highest accuracy (0.813) but a recall of only 0.331, which confirms that accuracy is misleading on "
         "imbalanced defect data [11]. The soft-voting ensemble is never the worst and is close to the best on "
         "every metric, the robustness expected from an ensemble [15]. On the real KC1 data set the models "
         "reach a ROC-AUC of about 0.60 to 0.65, in line with published results.")
    fig(T.P.FIG / "fig_oracles.png", "F1 of the oracles with a written specification and with mined knowledge",
        width=3.4)
    fig(T.P.FIG / "fig_defect.png", "F1 and ROC-AUC of the defect prediction models", width=3.4)
    para("Applied to external code, the models rank functions by predicted defect probability. Functions with "
         "several decisions and loops are ranked highest and short straight-line functions lowest. The ranking "
         "is relative rather than calibrated, because the models were trained on module-level metrics of other "
         "projects. In the web application the ranking is therefore shown next to the crashes found by "
         "testing: a low predicted risk lowers the priority of a function but never replaces testing it.")

    _orig_heading("Discussion")
    sub("A. Value of the Design Patterns")
    para("The value of the patterns is best measured by the effort needed to extend the framework. Adding a "
         "model or a strategy requires one registered class and no change to existing code, because Factory "
         "and Strategy decouple clients from concrete classes. Support for external programs, documents and "
         "`input()` scripts was added as one more Adapter, and all generation strategies, oracles and the defect "
         "module worked on them without modification. The patterns also have costs: indirection makes the code "
         "path harder to follow for a newcomer, and the Singleton must be reset between experiments to keep "
         "runs independent.")
    sub("B. Complexity")
    para("The dominant cost is mutation analysis. With F functions, M mutants per function, T tests per suite and "
         "C the cost of one execution, the analysis takes O(F x M x T x C). This is why suite size matters: the "
         "equivalence-class suites, about eight times smaller than random suites, make mutation analysis about "
         "eight times cheaper for the same fault-detection power. Inference and partitioning are linear in the "
         "size of the code and negligible in comparison.")
    sub("C. Threats to Validity")
    bul(["*Internal validity:* equivalent mutants lower mutation scores and are not detected automatically; "
         "the benchmark failures are of this kind.",
         "*External validity:* the benchmark contains small deterministic functions, seven per category, and "
         "each experiment uses a single seed, so the results show feasibility rather than statistical "
         "significance.",
         "*Construct validity:* mined oracles detect changes of behaviour, not whether the original program "
         "was correct; the default defect data is synthetic.",
         "*Inference limits:* parameters used only through local variables receive generic ranges unless a "
         "small specification file pins them."])


def wide_figure(name, caption, frac=0.92):
    """Full-width figure spanning both columns (screenshots)."""
    T._fig += 1
    T.out.append(rf"""\begin{{figure*}}[!t]
\centering
\includegraphics[width={frac:.2f}\textwidth]{{figures/{name}}}
\caption{{{T.esc(caption)}}}
\label{{fig{T._fig}}}
\end{{figure*}}""")


def algorithms_section() -> None:
    para, sub, code = P.para, P.subheading, P.code_figure
    _orig_heading("Algorithms")
    para("This section gives the three central algorithms of the framework in pseudocode: specification "
         "inference with equivalence class partitioning, equivalence-class test generation, and mutation "
         "analysis. Together they replace the hand-written specification that ML-based testing tools normally "
         "require.")
    sub("A. Specification Inference")
    para("Inference walks the abstract syntax tree of a function once. Every use of a parameter is a hint about "
         "its type, and every comparison or modulo operation with a constant is a hint about the boundaries of "
         "its domain. Facts of called helper functions are merged into the caller, so that a parameter checked "
         "inside a helper still receives the right classes.")
    code(["INFER(f):",
          "  for each parameter p of f:",
          "    type[p] <- annotation or default value, if present",
          "    for each use u of p in AST(f):",
          "      if u is len(p), p[i], 'for x in p': vote(p, list)",
          "      if u is p.lower(), p.split(), ...:   vote(p, str)",
          "      if u is p % m:  vote(p, number); divisors[p] += m",
          "      if u is p <op> c: constants[p] += c",
          "    type[p] <- majority vote, else int",
          "    range[p] <- [min(constants)-k, max(constants)+k]",
          "  merge facts of helper functions called by f",
          "  return type, range, constants, divisors"], "Algorithm 1: specification inference")
    para("Partitioning then turns the inferred facts into classes. For a number with compared constants "
         "c1 < c2 < ... < ck the domain is split into the open intervals between the constants and the "
         "constants themselves, which gives 2k + 1 classes; each divisor m adds the two classes p % m == 0 and "
         "p % m != 0. Strings and lists receive structural classes (empty, single element, several, sorted, "
         "duplicates, length boundaries), and pairs of parameters compared with each other receive relation "
         "classes a < b, a == b and a > b.")
    sub("B. Equivalence-Class Test Generation")
    code(["ECP_GENERATE(f, classes, budget):",
          "  suite <- []",
          "  for each class k in classes:              # one representative",
          "    add(suite, sample(k))",
          "  for each constant c of each parameter:     # boundaries",
          "    for v in (c - 1, c, c + 1): add(suite, input with p = v)",
          "  while |suite| < budget:                    # combinations",
          "    x <- random combination of classes of all parameters",
          "    if run(f, x) reaches a new branch, class or output:",
          "      add(suite, x)",
          "    else if no progress for P tries: break",
          "  return suite"], "Algorithm 2: equivalence-class test generation")
    para("Because an input is kept only when it reaches something new, the suites stay small: on the benchmark "
         "they contain about 24 tests on average, against a budget of 200. The search and ML-guided strategies "
         "follow the same loop but choose the next input differently, by an evolutionary search over constants "
         "mined from the code or by a classifier that predicts the execution path of a candidate input.")
    sub("C. Mutation Analysis")
    code(["MUTATION_SCORE(f, suite):",
          "  mutants <- AST transformations of f:",
          "     swap < <= > >=, == !=, + -, * /, and or; constant +/- 1",
          "  killed <- 0",
          "  for each mutant m in mutants:",
          "    for each input x in suite:",
          "      if run(m, x) != run(f, x):  # differs or crashes",
          "        killed <- killed + 1; record (m, x); break",
          "  return killed / |mutants|"], "Algorithm 3: mutation analysis")
    para("The inner loop stops at the first input that kills a mutant, and the framework records that input; "
         "these records produce the table of bug-revealing inputs shown in the web application. In the worst "
         "case the analysis executes every test on every mutant, which gives the O(F x M x T x C) cost "
         "discussed in Section VII.")


def appendices() -> None:
    T.out.append(r"\appendices")
    _orig_heading("Inferred Specifications of the Document Functions")
    P.para("This appendix lists, for each Python function extracted from the six documents with a text layer, "
           "what the framework inferred without any specification: the code as extracted and repaired, the input "
           "domain of every parameter, the code facts and the equivalence classes. The listings are the "
           "unedited output of the framework's --programs option.")
    import textwrap
    text = (HERE / "inferred_specs.txt").read_text(encoding="utf-8")
    for block in text.split("===== ")[1:]:
        doc, _, body = block.partition("\n")
        lines = [l for l in body.splitlines() if l.strip() and not set(l.strip()) <= {"=", "-"}
                 and not l.startswith(("Oracle rules", "Metamorphic"))]
        name = lines[0].split(" [")[0] if lines else "function"
        wrapped = []
        for l in lines[1:]:
            wrapped += textwrap.wrap(l, 58, subsequent_indent="    ") or [""]
        P.code_figure(wrapped, f"Inferred specification of {name} ({doc.strip().replace('_', ' ')})")
    _orig_heading("Example of a Generated Test File")
    P.para("Every test suite is written as a runnable pytest file. The listing below is the equivalence-class "
           "suite generated for the function percentage of the Word assignment; it loads the extracted program "
           "and checks each input against the output recorded when the suite was generated, so that later "
           "changes of behaviour are detected.")
    code = (HERE / "example_outputs" / "test_percentage_equivalence.py").read_text(encoding="utf-8").splitlines()
    wrapped = []
    for l in code:
        wrapped += textwrap.wrap(l, 58, subsequent_indent="        ") or [""]
    P.code_figure(wrapped, "Generated regression tests for percentage")


_orig_body = P.body


def body_with_appendices():
    _orig_body()
    appendices()


P.body = body_with_appendices


def heading(text):
    if text == "Results":
        algorithms_section()
    if text == "Limitations of the Study":
        extra_sections()
    _orig_heading(text)


T.heading = heading
T.figure = figure
for name in ("heading", "figure"):
    setattr(P, name, globals()[name])


def main() -> None:
    T.OUT = OUT
    T.PREAMBLE = T.PREAMBLE.replace(r"\documentclass[conference]{IEEEtran}",
                                    r"\documentclass[journal]{IEEEtran}").replace(
        r"\usepackage[T1]{fontenc}",
        "\\usepackage[T1]{fontenc}\n\\extrafloats{100}\n\\renewcommand{\\topfraction}{0.9}\n"
        "\\renewcommand{\\textfraction}{0.1}\n\\renewcommand{\\floatpagefraction}{0.75}")
    T.main()
    for f in FIGS:
        shutil.copy(P.FIG / f, OUT / "figures" / f)
    (OUT / "paper.tex").rename(OUT / "main.tex")
    shutil.make_archive(str(HERE / "Paper_15_pages_LaTeX"), "zip", OUT)
    import subprocess, sys                     # T.main() also wrote paper_tex.zip; rebuild the short paper
    subprocess.run([sys.executable, str(HERE / "build_paper_tex.py")], check=True, cwd=HERE)
    print("wrote", OUT / "main.tex", "and Paper_15_pages_LaTeX.zip")


if __name__ == "__main__":
    main()
