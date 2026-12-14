"""Extends the 30-page report to about 60 pages WITHOUT changing any of its content.

    python report/build_report_60.py          # -> report/Project_Report_60_pages.docx (+ .pdf via Word)

The 30-page .docx is opened as it is; new Chapters 9-15 are inserted between Chapter 8 and the References,
and new Appendices D-F are added after Appendix C. Word then refreshes the table of contents and the lists
of tables and figures so that the new parts appear in them.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from docx import Document

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_report as br  # noqa: E402

SRC = HERE / "Project_Report_30_pages.docx"
OUT = HERE / "Project_Report_60_pages.docx"
FIG = HERE / "figures"

P, S, SS, B, N = br.para, br.section, br.subsection, br.bullets, br.numbered
T, F, C = br.table, br.figure, br.code_figure


def pct(a, b) -> str:
    return f"{a / b * 100:.0f}%" if b else "n/a"


# =========================================================================== Chapter 9
def ch9_overview() -> None:
    br.chapter("Extensions: Overview and Motivation")
    P("Chapters 1 to 8 describe the framework as it was first designed, implemented and evaluated. After that "
      "work was reviewed, the project supervisor asked for one further capability: the tool should accept external "
      "documents that contain Python code, read them, understand what the code is doing, and find the bugs in it, "
      "using equivalence classes as the basis of the understanding. Chapters 9 to 13 describe the work done to "
      "meet this request. None of the earlier chapters has been changed; the new chapters add to them.")
    P("The extensions keep the same principle as the original framework: the core pipeline, the seven design "
      "patterns and the three modules are reused, and each new capability is added at the edge of the system, as a "
      "new front end, rather than by changing the core.")
    S("9.1", "Requirements Added After the First Review")
    P("The request was turned into the following requirements. Each one is traced to the chapter that meets it.")
    T("Requirements added after the first review", ["No.", "Requirement", "Met in"], [
        ["R1", "Accept an external document (PDF, Word, text) and find the Python code in it", "Ch. 10"],
        ["R2", "Explain what each function does, using equivalence classes, before testing", "Ch. 10"],
        ["R3", "Find bugs and show the exact source line of each one", "Ch. 10"],
        ["R4", "Present results in plain language for students, with a technical mode for examiners", "Ch. 10"],
        ["R5", "Offer a console-only interface and a web interface", "Ch. 10, 11"],
        ["R6", "Provide test documents in several formats", "Ch. 12"],
    ], [1.3, 10.7, 3.0], center_from=2)
    S("9.2", "New Components")
    P("Table 9.2 lists the new files. They import the framework as a library; the framework itself was not "
      "changed. All 75 existing unit tests still pass after the extensions.")
    T("New components added by the extensions", ["File", "Role", "Lines"], [
        ["`console_app.py`", "Terminal application: code found, understanding, testing, plain results", "~330"],
        ["`streamlit_app.py`", "Web page for uploading any document to the full framework", "~390"],
        ["`examples/test_documents/`", "Eight general test documents in seven formats", "data"],
    ], [5.2, 8.3, 1.5], center_from=2)
    S("9.3", "Position of the Extensions in the Architecture")
    P("The original architecture (Figure 3.1) has a configuration layer, a pipeline of five stages, three modules "
      "and a reporting layer. The extensions sit around it as a ring of front ends: the console application and the "
      "web page call the unchanged pipeline as a subprocess and add steps before it (code discovery and "
      "understanding) and after it (localisation and plain-language explanation).")
    S("9.4", "Design Patterns in the Extensions")
    P("The extensions use the same patterns as the core rather than introducing new mechanisms:")
    B(["**Observer.** The console application listens to the framework's event stream (the `pipeline started` and "
       "`pipeline finished` events of Chapter 3) and turns them into the three progress steps shown to the user.",
       "**Facade.** `console_app.py` and the web page are facades: each hides the framework and the extraction "
       "behind one command or one upload box.",
       "**Template Method.** Both front ends run the same steps for every file (find, understand, test, explain), "
       "just as `TestingModule.run()` does for the modules."])
    S("9.5", "Reading Guide")
    P("Chapter 10 describes the console application, including the understanding step, bug-line localisation and "
      "the plain-language report, and discusses the difference between defect prediction and bug detection. "
      "Chapter 11 describes the web interface. Chapter 12 gives an extended evaluation and a user guide, and Chapter 13 reports the validation on test documents, the "
      "limitations and the updated future work. Appendices D and E give the command reference and a glossary.")


# =========================================================================== Chapter 10
def ch10_console() -> None:
    br.chapter("The Console Application", new_page=False)
    P("The command-line interface of Chapter 3 (`python -m mltest`) is designed for experiments: it prints a "
      "detailed event log and writes many CSV files. During the review it became clear that a student or a "
      "teacher needs something simpler: give the tool one file and read, in plain words, what the code does and "
      "what is wrong with it. The console application, `console_app.py`, provides this. It needs only a terminal, "
      "which also makes it suitable for the Linux server used in the course.")
    S("10.1", "Execution Flow")
    P("Figure 10.1 shows the six steps. The first four run inside the console application; the fifth runs the "
      "unchanged framework as a subprocess; the sixth reads the framework's output files and explains them.")
    F(FIG / "ext_console_flow.png", "Execution flow of the console application", 13)
    T("Ways of starting the console application", ["Command", "Effect"], [
        ["`python console_app.py`", "asks for a path, or a number 1-8 for a test document"],
        ["`python console_app.py <file>`", "tests the file at once (PDF, DOCX, MD, TXT, IPYNB, HTML, .py)"],
        ["`python console_app.py --samples`", "lists the eight test documents and asks for a choice"],
        ["`... --details`", "adds the full event log and the raw result tables"],
    ], [6.0, 9.0], center_from=2)
    S("10.2", "Step 1: Finding the Code")
    P("For a source file the code is shown as it is. For a document, `extract_programs()` (Section 4.2) separates "
      "the code from the prose, repairs typographic damage, and saves each program as its own file under "
      "`results/extracted_code/<document>/`, named after its position (for example `program_01_p1.py` is the first "
      "program, found on page 1). The console prints the extraction summary and the code itself, so the user can "
      "confirm that the right code was found before anything is run. If no code is found, for example in a scanned "
      "page without a text layer, the application says so and stops.")
    S("10.3", "Step 2: Understanding the Code")
    P("This step answers the supervisor's request to understand what the code is doing before looking for bugs. "
      "It uses the specification inference of Section 4.4 but presents its result to a person instead of only "
      "feeding it to the test generators. For every function the application prints three things.")
    N(["**Inputs.** The inferred type and domain of each parameter, for example `marks: list of 0-8 x (int in "
       "[-20, 20])`. Nobody declares these; they are inferred from how the parameter is used in the code.",
       "**What it is.** A one-line description of the kind of function, derived from the outputs it actually "
       "produces (Table 10.2).",
       "**Behaviour per equivalence class.** One input is generated from every equivalence class and the function "
       "is run on it. Each line shows the class, the example input and the output, or `CRASH` with the exception."])
    T("Rules that describe the kind of function from its outputs", ["Outputs observed", "Description printed"], [
        ["all `None`", "returns nothing (it only prints or changes something)"],
        ["all `True`/`False`", "a yes/no check: it answers True or False"],
        ["text, few distinct values", "sorts its input into categories: 'A', 'B', ..."],
        ["all numbers", "a calculation: it works out a number"],
        ["all lists or tuples", "builds and returns a list"],
        ["text, many distinct values", "builds and returns text"],
        ["mixed kinds", "returns different kinds of values"],
    ], [5.0, 10.0], center_from=2)
    P("The categories rule needs care: a function that returns text is a classifier only if it returns few distinct "
      "values. The application treats the outputs as categories when the number of distinct values is at most "
      "max(2, half the number of runs); otherwise the function is described as building text. With this rule "
      "`grade` is described as sorting scores into the categories 'A' to 'F' and 'invalid', while `first_word` "
      "is described as building text.")
    P("Running one input per class is cheap (a few milliseconds) and gives the reader the same information that a "
      "hand-written specification table would give. Table 10.3 reproduces the result for the function `average` "
      "from the test document `02_assignment_with_bugs.docx`.")
    T("Understanding step for average(marks)", ["Equivalence class", "Example input", "Output"], [
        ["marks is empty", "[]", "CRASH ZeroDivisionError"],
        ["marks has one element", "[14]", "14.0"],
        ["marks has several elements", "[-18, -19, -15, -7, -6]", "-13.0"],
        ["marks is sorted ascending", "[-20, -10, -3, -3, 1, 7]", "-4.67"],
        ["marks is not sorted", "[4, 2, -14, -15]", "-5.75"],
        ["marks contains a duplicate", "[4, 4]", "4.0"],
        ["marks contains a negative number", "[-2, -16]", "-9.0"],
        ["only non-negative numbers", "[20, 3, 10, 3, 2, 7, 3, 16]", "8.0"],
    ], [5.5, 5.5, 4.0], center_from=1)
    P("The table already contains the most important finding of the whole run: the class `marks is empty` makes "
      "the function divide by zero. For `safe_divide` the class `b = 0 (boundary)` returns `'undefined'`, which "
      "shows that its author handled division by zero; for `percentage` the class `maximum = 0 (boundary)` "
      "crashes, which shows that its author did not. A reader can therefore see, before any test suite has been "
      "generated, which functions behave sensibly at their boundaries and which do not.")
    S("10.4", "Bug-Line Localisation")
    P("A crash report is far more useful when it names the line. The framework's `ProgramAdapter.run()` records the "
      "exception type and message but, for speed, not the traceback. The console application therefore localises "
      "each crash itself (Figure 10.2): it calls the original, uninstrumented Python function again with the "
      "crashing input, catches the exception, walks the traceback, keeps only the frames that belong to the "
      "function's own source file, and reports the last of them, which is the line where the exception was raised. "
      "The line text is taken from the traceback or, if that is empty, from `inspect.getsourcelines`.")
    C(["def bug_line(program, inputs):",
       "    func = program.spec.func                      # original Python function",
       "    try:",
       "        func(*copy.deepcopy(tuple(inputs)))       # re-run the crashing input",
       "    except Exception as exc:",
       "        frames = [f for f in traceback.extract_tb(exc.__traceback__)",
       "                  if f.filename == func.__code__.co_filename]",
       "        frame = frames[-1]                        # where the exception was raised",
       "        return f\"{Path(frame.filename).name}, line {frame.lineno}:  {frame.line.strip()}\"",
       "    return None                                   # did not crash again"],
      "Localising the source line of a crash (simplified from console_app.py)")
    P("Filtering by file matters: without it, a crash inside a library call (for example inside `round`) would be "
      "reported at a line of the Python standard library instead of the student's line. The deep copy matters too: "
      "a function that changes its argument must see the same input as in the original run. Localisation is "
      "applied twice: in the understanding step, under every crashing class, and in the results, for every distinct "
      "(function, exception type) pair found by the generated tests.")
    S("10.5", "Step 3: Testing with Plain Progress Messages")
    P("The framework writes a detailed event log (Appendix C). In the console application this log is hidden by "
      "default. The application reads the subprocess output line by line, recognises the `pipeline started` and "
      "`pipeline finished in N s` events of the three modules, and prints one friendly line for each, so the user "
      "sees three steps with timings instead of more than a hundred log lines. Library warnings are switched off in "
      "the subprocess with `PYTHONWARNINGS=ignore`; before this change, scikit-learn printed thirty identical "
      "warnings during ML-guided generation of string inputs, which hid the useful output. The option `--details` "
      "restores the full log.")
    S("10.6", "Step 4: Results in Plain Language")
    P("The results are grouped into five sections, A to E, each answering one question a user would ask. Technical "
      "terms are replaced by their meaning; Table 10.4 lists the translations, and the original terms remain "
      "available with `--details`.")
    T("Technical terms and their plain-language form", ["Technical term", "Shown as"], [
        ["mutation score", "caught X% of the planted bugs"],
        ["mutant, surviving mutant", "planted bug; planted bug that no test noticed (weak spot)"],
        ["test strategy random / ecp / search / ml", "Random inputs / One test per input group / "
         "Searching for edge cases / ML-guided (smart)"],
        ["recall of an oracle", "catches X of 100 wrong answers"],
        ["false-positive rate", "false alarm on Y of 100 right ones"],
        ["P(defect) of the ensemble", "HIGH (50%+), MEDIUM (25-50%) or LOW (under 25%) risk"],
        ["LOC, v(g)", "short / medium / long, N lines, N paths"],
        ["ZeroDivisionError, IndexError, ...", "it divides by zero; it reads past the end of a list; ..."],
    ], [6.0, 9.0], center_from=2)
    T("Exception types and how they are classified", ["Exception", "Explanation", "Verdict"], [
        ["ZeroDivisionError", "it divides by zero", "real bug"],
        ["IndexError", "it reads past the end of a list", "real bug"],
        ["TypeError", "it uses the wrong kind of value", "real bug"],
        ["KeyError", "it looks up a missing key", "real bug"],
        ["RecursionError", "it keeps calling itself and never stops", "real bug"],
        ["StepLimitExceeded", "it runs forever (infinite loop)", "real bug"],
        ["ValueError", "it refuses the input (often done on purpose)", "probably intended"],
    ], [4.0, 7.5, 3.5], center_from=2)
    P("The distinction in the last column is important for students. A `ValueError` with a clear message, such as "
      "`n must be non-negative`, is how a careful programmer rejects invalid input, so reporting it as a bug would be "
      "a false alarm. The other exceptions are almost always mistakes. The section on bugs therefore prints "
      "`REAL BUG, fix it` or `Probably on purpose (bad input is rejected)` next to each crash, followed by the "
      "localised line. Figure 10.3 shows sections A to C for the test document with bugs.")
    C(["A. HOW GOOD ARE THE TESTS?  (we planted small bugs in 4 functions to check)",
       "   Random inputs                200 tests  ->  caught 100% of the planted bugs",
       "   One test per input group      38 tests  ->  caught 100% of the planted bugs",
       "   Searching for edge cases      40 tests  ->  caught 100% of the planted bugs",
       "   ML-guided (smart)             46 tests  ->  caught 100% of the planted bugs",
       "   Best: One test per input group, it catches the most bugs with the fewest tests.",
       "",
       "B. BUGS FOUND  (inputs that make the code crash)",
       "   1. average([]) crashes: it divides by zero  (ZeroDivisionError)",
       "      REAL BUG, fix it   ->  program_01_p1.py, line 6:  return total / len(marks)",
       "   2. percentage(-3, 0) crashes: it divides by zero  (ZeroDivisionError)",
       "      REAL BUG, fix it   ->  program_04_p1.py, line 3:  return round(scored * 100 / maximum, 2)",
       "",
       "C. WEAK SPOTS  (planted bugs that NO test noticed)",
       "   None. Every planted bug was caught."], "Results sections A to C for 02_assignment_with_bugs.docx")
    P("The rule that chooses the best strategy sorts by mutation score (descending) and then by number of tests "
      "(ascending). Without the second key, a tie at 100% was reported as a win for random testing with 200 tests, "
      "which contradicts the purpose of the comparison. On the small functions of this document all four strategies "
      "reach 100%, so the cheapest one is named; on the built-in programs of Chapter 5, where the functions are "
      "harder, ML-guided generation reached 0.946 with 23 tests against 0.873 for random testing with 200.")
    C(["D. WHICH FUNCTION TO CHECK FIRST  (the ML model's guess from code size and branches)",
       "   1. average            LOW     risk  (short, 5 lines, 2 paths)  <- also crashed in the tests",
       "   2. safe_divide        LOW     risk  (short, 4 lines, 2 paths)",
       "   3. percentage         LOW     risk  (short, 2 lines, 1 path)  <- also crashed in the tests",
       "   4. first_word         LOW     risk  (short, 3 lines, 1 path)",
       "",
       "E. THE JUDGES  (oracles: decide if an answer is right WITHOUT knowing the correct answer)",
       "   Metamorphic judge  catches  69 of 100 wrong answers, false alarm on 6 of 100 right ones",
       "   Rule judge         catches  44 of 100 wrong answers, false alarm on 6 of 100 right ones",
       "   Hybrid (vote)      catches  42 of 100 wrong answers, false alarm on 6 of 100 right ones",
       "   ML judge           catches  19 of 100 wrong answers, false alarm on 13 of 100 right ones",
       "   Best: Metamorphic judge."], "Results sections D and E for 02_assignment_with_bugs.docx")
    P("The oracle results agree with Section 5.4: mined metamorphic relations are the most effective judge when "
      "no specification exists. For `average` the oracle learned that reversing, rotating, sorting or duplicating "
      "the list must not change the result, and the planted bug `total = 0 -> total = 1` violates the duplication "
      "relation. The ML oracle is weakest here because four tiny functions give it little training data, which is "
      "the expected behaviour of a learned model on a small sample.")
    S("10.7", "Defect Prediction Compared with Bug Detection")
    P("Section D of the results is produced by the defect prediction module of Section 4.6, and it is easy to "
      "confuse with the bug detection of sections A to C. The two answer different questions, and the console "
      "output was designed to make the difference visible.")
    T("Defect prediction and bug detection", ["", "Defect prediction (module 2)", "Bug detection (testing)"], [
        ["Runs the code?", "No", "Yes"],
        ["Answer", "this code is likely to be defective", "this input fails at this line"],
        ["Evidence", "LOC, McCabe v(g), Halstead counts", "executions, crashes, planted bugs, oracles"],
        ["Certainty", "a probability; can be wrong", "a crash is proof"],
        ["Cost", "milliseconds per function", "seconds per function"],
        ["Best use", "deciding where to test first in large code", "finding and proving the actual bugs"],
    ], [3.0, 6.0, 6.0], center_from=1)
    P("Prediction is a screening test. A classifier trained on 2,000 historical modules has learned that long code "
      "with many decision paths is more often defective; it applies that experience to new functions without "
      "running them. Detection is the diagnostic test that follows. In a project with thousands of functions the "
      "two are used in sequence: prediction ranks the functions, and testing effort goes first to the riskiest.")
    P("The run in Figure 10.4 shows why both are needed. All four functions are short and have at most two paths, so "
      "the model rates them LOW, which is correct as a statement about their size. Testing nevertheless proves that "
      "two of them crash. The application marks this with `<- also crashed in the tests`, placing the guess and the "
      "proof side by side. The lesson for the user is that a low predicted risk lowers the priority of a function "
      "but never replaces testing it.")


# =========================================================================== Chapter 11
def ch11_web() -> None:
    br.chapter("Web Interface", new_page=False)
    P("Chapter 8 listed a web interface as future work, so that students and teachers could use the tool without "
      "the command line. A web page has now been built with Streamlit that uploads any document or Python file to the "
      "full framework. It runs locally (`streamlit run`), needs no server configuration, and reuses the same "
      "Python code as the terminal tools, so its results are identical to the terminal results.")
    S("11.1", "General Upload Page")
    P("`streamlit_app.py` turns the framework into a single page. Its processing chain is: the uploaded file is "
      "saved to a working folder; `extract_programs()` finds the code (cached with `st.cache_data`, keyed on the file "
      "contents, so re-running the page does not re-extract); the code is displayed; the user may choose strategies, "
      "the number of tests and the seed; the framework is started with `subprocess.Popen` and its log is streamed "
      "into an `st.status` box; the run folder is parsed from the line `Results written to ...`; and the results "
      "are read back from the CSV files and shown in five tabs.")
    T("Tabs of the general upload page", ["Tab", "Content"], [
        ["Tests", "strategy comparison, per-function scores, generated tests"],
        ["Debugging", "crashes grouped by function and exception, surviving planted bugs"],
        ["Defect risk", "risk ranking of the uploaded functions"],
        ["Oracles", "precision, recall, F1 and false alarms of the four oracles"],
        ["Files", "all output files and a zip download"],
    ], [3.5, 11.5], center_from=2)
    P("Three implementation details proved necessary. Results are kept in `st.session_state`, because Streamlit "
      "re-executes the script on every interaction and would otherwise lose them when the user changes tab. "
      "Empty CSV files (for example `surviving_mutants.csv` when every planted bug is caught) raise "
      "`EmptyDataError` in pandas and are treated as an empty result. The best strategy is chosen with the same "
      "tie-breaking rule as the console application.")
    S("11.2", "Launching Without the Terminal")
    P("For the demonstration the page is started with `python -m streamlit run streamlit_app.py`, and Streamlit "
      "opens the browser automatically. Sample documents are built into the page, so the whole run can be shown "
      "by choosing a sample or dragging in a file. The code extraction is cached per file, so choosing the same "
      "document again shows the code immediately.")


# =========================================================================== Chapter 12 (extended evaluation)
BENCH = [r for r in json.loads((HERE / "benchmark_results.json").read_text(encoding="utf-8"))["functions"]
         if r["language"] == "python"]
DOCS = json.loads((HERE / "test_documents.json").read_text(encoding="utf-8"))
STRATS = [("random", "Random"), ("equivalence", "ECP"), ("search", "Search"), ("ml", "ML-guided")]
CATS = ["Pure / Deterministic", "Data-Structure Heavy", "Numeric / Edge-Cases", "String Parsing"]


def _mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else 0.0


def ch12_extended() -> None:
    br.chapter("Extended Evaluation and User Guide", new_page=False)
    P("Chapter 5 reported the benchmark results as averages over all 28 Python functions. This chapter looks "
      "at the same results in more detail, by category and by function, reports what the framework did with "
      "each of the eight test documents, describes the framework's own test suite, and ends with a step-by-step "
      "guide to the web application. All numbers come from the stored result files of the runs (seed 42, budget "
      "200 executions per strategy), so they can be reproduced with the commands of Appendix D.")

    S("12.1", "Results per Function Category")
    P("Table 12.1 averages each strategy within each of the four categories. The pattern seen in Chapter 5 "
      "holds in every category: the guided strategies reach the same or a higher mutation score than random "
      "testing while using a small fraction of its tests. The size of the guided suites depends on the category. "
      "Pure functions with a few numeric comparisons need only a handful of tests, while string-parsing "
      "functions need more, because the classes for strings (empty, one character, digits, upper case, "
      "palindromes and length boundaries) combine with each other.")
    rows = []
    for c in CATS:
        sel = [r for r in BENCH if r["category"] == c]
        for key, name in STRATS:
            mut = [r["strategies"][key]["mutation_score"] for r in sel if r["mutants"]]
            rows.append([c if key == "random" else "", name,
                         f"{_mean(r['strategies'][key]['tests'] for r in sel):.1f}",
                         f"{_mean(r['strategies'][key]['class_coverage'] for r in sel):.3f}",
                         f"{_mean(r['strategies'][key]['boundary_coverage'] for r in sel):.3f}",
                         f"{_mean(mut):.3f}"])
    T("Strategies per function category (mean of 7 functions)",
      ["Category", "Strategy", "Tests", "Class cov.", "Boundary cov.", "Mut. score"], rows,
      [4.4, 2.4, 1.8, 2.2, 2.4, 2.2], size=9, center_from=2, compact=True)
    P("Two further observations follow from the table. First, boundary coverage is where the strategies differ "
      "most: random testing rarely produces the exact values on either side of a comparison, while the ECP "
      "strategy adds c - 1, c and c + 1 for every compared constant by construction. Second, the remaining gap "
      "to a mutation score of 1.0 is not caused by weak suites. It comes from equivalent mutants, which no input "
      "can distinguish from the original, as Section 12.3 shows.")

    S("12.2", "Results per Function")
    P("Table 12.2 lists every benchmark function with its number of inferred equivalence classes, the number of "
      "planted bugs (mutants), the mutation score reached by each strategy and the size of the ECP suite. The "
      "table shows that the inference step found at least one class for every parameter of every function, and "
      "that no function needed a hand-written specification.")
    rows = []
    for r in BENCH:
        s = r["strategies"]
        mut = lambda k: "n/a" if not r["mutants"] else f"{s[k]['mutation_score']:.2f}"  # noqa: E731
        rows.append([f"`{r['function']}`", str(r["classes"]), str(r["mutants"]), mut("random"), mut("equivalence"),
                     mut("search"), mut("ml"), str(s["equivalence"]["tests"])])
    T("Mutation score of every strategy for each benchmark function",
      ["Function", "Classes", "Mutants", "Random", "ECP", "Search", "ML", "ECP tests"], rows,
      [4.4, 1.6, 1.6, 1.6, 1.5, 1.6, 1.4, 1.8], size=8.5, center_from=1, compact=True)
    P("The functions with the largest ECP suites are those with string or list parameters, such as the "
      "palindrome check and the word counter. The smallest suites belong to functions with one numeric "
      "comparison, such as `check_sign`, where five tests (one per class and its boundaries) already kill every "
      "mutant. In most rows the four strategies reach the same score. This means that the planted bugs in these "
      "functions are easy to reveal once each class is exercised, and that the advantage of the guided "
      "strategies lies in reaching that score with far fewer tests.")

    S("12.3", "The Two Functions Below the Target")
    P("Two of the 28 functions did not reach the mutation score of 0.8 required for success: `max_of_three` "
      "(0.57) and `max_in_list` (0.75). In both cases all four strategies, including random testing with 200 "
      "tests, reach exactly the same score. This rules out weak tests as the cause, since 200 random inputs cover "
      "every class many times over.")
    C(["def max_of_three(a, b, c):",
       "    if a >= b and a >= c:      # mutant: a > b",
       "        return a",
       "    if b >= c:                 # mutant: b > c",
       "        return b",
       "    return c"], "Equivalent mutants in max_of_three")
    P("The surviving mutants change `>=` to `>`. When `a == b`, the original returns `a` and the mutant goes on "
      "and returns `b`. Since `a == b`, both outputs are the same number, so no test can tell the two versions "
      "apart. Such *equivalent mutants* lower the mutation score without pointing to a gap in the tests. "
      "`max_in_list` has the same kind of mutant in its comparison with the current maximum. Detecting "
      "equivalent mutants automatically, which Chapter 8 lists as future work, would raise both scores to 1.0.")

    S("12.4", "Results on the Eight Test Documents")
    P("The eight test documents of Section 13.1 were processed by the full framework in one batch "
      "(`experiments/run_test_documents.py`). For each document the Python programs were extracted, all three "
      "modules were run, and the results were collected. Table 12.3 summarises the extraction and Table 12.4 the "
      "test generation.")
    rows = []
    for d in DOCS:
        skipped = [x.replace("Python or PicoLisp", "Python") for x in d["skipped"]]
        note = "; ".join(skipped + (["non-Python code ignored"] if d["other_languages"] else [])
                         + d["repairs"]) or "none"
        rows.append([d["document"], d["format"], str(d["python_programs"]),
                     ", ".join(f"`{f}`" for f in d.get("functions") or []) or "-", note])
    T("Code extracted from the test documents",
      ["Document", "Format", "Programs", "Functions found", "Notes"], rows,
      [3.8, 1.5, 1.7, 4.4, 4.2], size=8.5, center_from=9, compact=True)
    rows = []
    for d in DOCS:
        if not d.get("strategies"):
            continue
        r, e = d["strategies"]["random"], d["strategies"]["equivalence"]
        rows.append([d["document"], f"{r['tests']:.0f}", f"{r['class_coverage']:.3f}", f"{r['mutation_score']:.3f}",
                     f"{e['tests']:.1f}", f"{e['class_coverage']:.3f}", f"{e['mutation_score']:.3f}"])
    T("Random testing compared with ECP on the test documents (mean per function)",
      ["Document", "Rand. tests", "Rand. class", "Rand. mut.", "ECP tests", "ECP class", "ECP mut."], rows,
      [4.4, 1.7, 1.7, 1.7, 1.7, 1.7, 1.7], size=8.5, center_from=1, compact=True)
    P("Every document with a text layer produced runnable programs, and every ECP suite covered all of its "
      "equivalence classes and every branch. On the lab manual, random testing with 200 tests per function left "
      "almost a fifth of the classes unexercised and reached a mutation score of 0.853, while the ECP suites "
      "reached 1.000 with about 12 tests. The exam answer reached 0.885 with every strategy: `triangle_type` "
      "contains equivalent mutants of the same kind as `max_of_three`. The scanned page and the Word file without "
      "code were reported with a clear message instead of an error.")
    F(FIG / "demo_6_pdf.png", "Lab manual PDF: code found and indentation rebuilt from the code", 13.5)
    P("Figure 12.1 shows the lab manual in the web application. PDF text carries no leading spaces, so the "
      "extractor rebuilt the indentation from the code itself and marked the program with a note asking the "
      "user to check it. Figures 12.2 and 12.3 show the two documents without usable code.")
    F(FIG / "demo_7_scanned.png", "Scanned PDF: no text layer, reported as needing OCR", 12.0)
    F(FIG / "demo_8_nocode.png", "Word document without code: reported, nothing is run", 12.0)

    S("12.5", "Oracle Results on the Test Documents")
    P("Table 12.5 gives the F1 score of each oracle on the planted bugs of each document. No specification was "
      "written for any of these programs, so every rule and metamorphic relation was mined from the code and its "
      "executions.")
    rows = []
    for d in DOCS:
        o = d.get("oracles") or {}
        if not o:
            continue
        rows.append([d["document"]] + [f"{o[k]['f1']:.2f}" if k in o else "-" for k in ("rule", "metamorphic", "ml", "hybrid")])
    T("F1 of the oracles on the test documents (mined, no specification)",
      ["Document", "Rule", "Metamorphic", "ML", "Hybrid"], rows, [5.4, 2.2, 2.6, 2.2, 2.2], size=9, center_from=1)
    P("The results vary more than on the benchmark, because each document contains only one to four functions "
      "and therefore few planted bugs. The notebook is the hardest case: its functions (`fibonacci` and "
      "`is_armstrong`) have outputs with no simple relation between related inputs, so few rules and relations "
      "could be mined. Documents whose functions have clear categories, such as the assignment and the "
      "tutorial, give precise rule and hybrid oracles. This matches the conclusion of Chapter 5: mined oracles "
      "are precise but find only part of the bugs, which is why the generated tests and the mutation analysis "
      "remain the main evidence.")

    S("12.6", "Testing the Framework Itself")
    P("A testing framework must itself be tested. The project contains 83 automated tests written with pytest "
      "(Table 12.6). They were run after every change described in this report, and all of them pass.")
    T("Automated tests of the framework", ["Test file", "Tests", "What is checked"], [
        ["`tests/test_core_patterns.py`", "11", "Singleton, Factory registries, Pipeline stages, Decorator and Observer"],
        ["`tests/test_models.py`", "13", "model adapters, model factory, ensemble voting and probabilities"],
        ["`tests/test_modules.py`", "5", "the three testing modules end to end on the built-in programs"],
        ["`tests/test_programs.py`", "8", "tracing, coverage, mutants that change behaviour and can be killed"],
        ["`tests/test_external.py`", "30", "loading external code, type inference, classes, input() scripts"],
        ["`tests/test_documents.py`", "8", "extraction from PDF, Word, Markdown, notebooks, HTML and repairs"],
        ["`tests/test_polyglot.py`", "8", "internal helpers of the program engine"],
    ], [5.2, 1.4, 8.4], size=9.5, center_from=2)
    P("The tests are fast (about one minute in total) and use fixed seeds, so a failure always points to a real "
      "change of behaviour. They are an example of the regression testing that the framework itself supports: "
      "the same idea, applied to the framework's own code.")

    S("12.7", "Step-by-Step Guide to the Web Application")
    P("The web application is the easiest way to use the framework. The steps below assume that Python 3 and the "
      "packages of `requirements.txt` are installed.")
    N(["Open a terminal in the project folder and run `python -m streamlit run streamlit_app.py`. The browser "
       "opens the page automatically.",
       "In *1. Choose the code*, either upload a file (PDF, Word, Markdown, text, notebook, HTML or a `.py` file) "
       "or choose *Use a sample* and pick one of the eight test documents.",
       "Check *2. Code found*. Each Python program is shown with its page number; open a program to read its code "
       "and any repair notes. If nothing is found, the page says why (for example, a scanned PDF).",
       "Optionally change the settings in the sidebar: the modules to run, the test strategies, the oracles, the "
       "number of runs per function, the random seed, or a list of functions to test.",
       "Press *Run tests*. The progress of the five pipeline stages is shown while the framework runs, usually in "
       "under a minute.",
       "Read the results in the five tabs: Tests (Figure 5.7), Debugging (Figure 5.9), Defect risk (Figure 5.10), "
       "Oracles (Figure 5.11) and Files (Figure 12.4).",
       "In the Files tab, open `summary.md` for a short report, or download all result files as one zip file. The "
       "generated pytest files can be run later with `python -m pytest` to check that the code still behaves the "
       "same."])
    F(FIG / "demo_9_files.png", "Files tab: run summary and download of all results (notebook sample)", 13.5)
    P("The same steps work for any Python code. Because the framework infers the inputs and builds the oracles "
      "itself, the user never has to write a specification, which was the central goal of this project.")


# =========================================================================== Chapter 13
def ch13_validation() -> None:
    br.chapter("Validation, Limitations and Updated Future Work", new_page=False)
    S("13.1", "Test Documents")
    P("Eight test documents in seven formats were prepared so that every feature can be demonstrated and "
      "re-checked: a lab manual PDF, a Word assignment with planted bugs, Markdown tutorial notes, a Jupyter "
      "notebook, an HTML exercise page, a plain-text exam answer, a scanned PDF page without a text layer, and a "
      "Word file without any code.")
    S("13.2", "Results on the Test Documents")
    P("The documents gave the expected results: Python code was found in all six documents with a text layer, "
      "code in other languages was reported as skipped, and the scanned page and the document without code each "
      "produced a clear message instead of an error. The planted bugs in the Word assignment were reported as "
      "crashes with the input that causes them and the exact source line.")
    S("13.3", "Regression Testing of the Framework")
    P("The extensions must not break the framework. The 75 existing unit tests, covering the core patterns, the "
      "modules, document extraction and external programs, were run after every change and all pass. The "
      "extensions are separate files that import the framework, so the framework code was not changed.")
    S("13.4", "Limitations of the Extensions")
    B(["**Only Python is tested.** Code in other languages found in a document is reported as skipped.",
       "**Code must be in a monospace font.** Documents that set code in a proportional font are harder to "
       "separate from prose; uploading the `.py` file directly always works.",
       "**The understanding step describes, it does not name.** It states what a function returns for each class "
       "of inputs, but it does not recognise that a function computes, for example, a grade or a factorial.",
       "**Scanned documents need OCR.** A PDF without a text layer is reported, not read."])
    S("13.5", "Updated Directions for Future Work")
    P("The web interface proposed in Chapter 8 has been implemented (Chapter 11). The remaining items of Chapter 8 "
      "still apply, and the extensions suggest the following further work.")
    B(["Statement-level fault localisation, for example by spectrum-based techniques that compare the lines "
       "executed by passing and failing tests.",
       "Automatic repair of simple defects by searching small edits (reverse mutation) and keeping the generated "
       "tests as the acceptance check.",
       "Using a large language model to name what a function does and to explain a defect in natural language, "
       "while the oracles continue to decide whether an output is right.",
       "OCR for scanned documents, so that photographed or scanned code can also be tested.",
       "Evaluating the tool on real, anonymised student submissions and comparing its findings with manual "
       "marking."])
    S("13.6", "Conclusion of the Extensions")
    P("The extensions meet the supervisor's request in full. External documents in seven formats are read; the "
      "Python code in them is explained through equivalence classes before any test is generated; crashes are "
      "reported with the input that causes them and the exact source line; and the results are written in plain "
      "language, with the technical detail one option away. All of this was added without changing the core of "
      "the framework, which is the strongest evidence for the design-pattern architecture that is the subject of "
      "this project.")


# =========================================================================== Appendices
def appendices() -> None:
    br.appendix("D", "Command Reference for the Extensions")
    P("All commands are run in PowerShell or a Linux shell from the project folder. Paths with spaces must be "
      "quoted; dragging a file from the file manager into the terminal inserts its full path.")
    T("Console application", ["Command", "Purpose"], [
        ["`python console_app.py`", "ask for a file, or choose test document 1-8"],
        ["`python console_app.py <file>`", "find, explain and test the code in a file"],
        ["`python console_app.py --samples`", "choose one of the eight test documents"],
        ["`python console_app.py <file> --details`", "also show the full log and the raw tables"],
    ], [7.0, 8.0], center_from=2, size=9.5)
    T("Web page and helpers", ["Command", "Purpose"], [
        ["`python -m streamlit run streamlit_app.py`", "upload page for the full framework"],
        ["`Get-Content input.txt | python prog.py`", "PowerShell form of python prog.py < input.txt"],
        ["`python -m pytest -q`", "run the 75 unit tests"],
    ], [8.0, 7.0], center_from=2, size=9.5)

    br.appendix("E", "Glossary in Plain Language")
    P("The examiners of this project may include readers who are not specialists in software testing. The glossary "
      "explains the terms used in Chapters 9 to 13 in plain language.")
    T("Glossary", ["Term", "Plain meaning"], [
        ["Equivalence class", "a group of inputs that the code treats the same way; one test per group is enough"],
        ["Boundary", "the edge between two groups, such as 0 between negative and positive; bugs often hide there"],
        ["Mutant / planted bug", "a copy of the code with one small deliberate change, used to test the tests"],
        ["Mutation score", "the share of planted bugs that the tests notice"],
        ["Equivalent mutant", "a change that makes no difference to the behaviour, so no test can notice it"],
        ["Oracle / judge", "whatever decides whether an output is right or wrong"],
        ["Metamorphic oracle", "a judge that changes the input in a known way and checks the output changes as expected"],
        ["Defect prediction", "an ML guess, from code size and branches, of how likely a function is to be buggy"],
        ["LOC", "lines of code"],
        ["McCabe v(g)", "the number of paths through the code: one plus one per decision"],
        ["Precision", "of the answers flagged wrong, the share that really were wrong"],
        ["Recall / detection rate", "of the wrong answers, the share that were flagged"],
        ["F1", "one number that balances precision and recall"],
        ["False alarm", "a correct answer wrongly flagged as wrong"],
        ["Traceback", "Python's record of where an error happened, including the line"],
        ["Seed", "a starting number for the random generator, so a run can be repeated exactly"],
    ], [4.2, 10.8], center_from=2, size=9.5)


# =========================================================================== build
def appendix_specs() -> None:
    import textwrap
    br.appendix("F", "Inferred Inputs and Equivalence Classes of the Document Functions")
    P("This appendix lists, for every Python function extracted from the six test documents with a text layer, "
      "what the framework inferred without any specification: the code as extracted and repaired, the input "
      "domain of each parameter, the code facts (lines, decisions and planted bugs) and the equivalence classes. "
      "The listings are the unedited output of `python -m mltest --programs -s <file>`.")
    text = (HERE / "inferred_specs.txt").read_text(encoding="utf-8")
    for block in text.split("===== ")[1:]:
        doc, _, body = block.partition("\n")
        lines = [l for l in body.splitlines() if l.strip() and not set(l.strip()) <= {"=", "-"}]
        name = lines[0].split(" [")[0] if lines else "function"
        wrapped = []
        for l in lines:
            wrapped += textwrap.wrap(l, 92, subsequent_indent=" " * 17) or [""]
        C(wrapped, f"Inferred specification of {name} ({doc.strip()})")


def appendix_outputs() -> None:
    br.appendix("G", "Example Output Files")
    P("This appendix reproduces two of the files written by one run of the framework on the test document "
      "`02_assignment_with_bugs.docx` (Section 12.4). The first is `summary.md`, the short report written at the "
      "end of every run; its tables are shown as they appear in the file, with numbers rounded to three decimals. "
      "The second is one of the generated pytest files.")
    br.subsection("G.1 Run Summary (summary.md)")
    lines = (HERE / "example_outputs" / "summary_02_assignment.md").read_text(encoding="utf-8").splitlines()
    table, n = [], 0

    def flush():
        nonlocal table, n
        if table:
            n += 1
            head, rows = table[0], table[1:]
            keep = [i for i, h in enumerate(head) if h not in ("generation_time", "train_time", "predict_time")]
            head = [head[i].replace("_", " ") for i in keep]
            rows = [[r[i] for i in keep] for r in rows]
            T(f"summary.md, table {n}", head, rows, [15.4 / len(head)] * len(head), size=8, center_from=1,
              compact=True)
        table = []

    for l in lines:
        s = l.strip()
        if s.startswith("|"):
            cells = [c.strip() for c in s.strip("|").split("|")]
            if not set("".join(cells)) <= set("-: "):
                table.append(cells)
            continue
        flush()
        if not s or s.startswith("Output folder") or s.startswith("# mltest"):
            continue
        P(f"**{s.lstrip('#').strip()}**" if s.startswith("#") else s, spacing=1.15)
    flush()
    br.subsection("G.2 Generated pytest File")
    code = (HERE / "example_outputs" / "test_percentage_equivalence.py").read_text(encoding="utf-8").splitlines()
    C(code, "Generated regression tests for percentage (equivalence-class strategy)")


def main() -> None:
    br.doc = Document(str(SRC))
    body = br.doc.element.body
    refs = next(p for p in br.doc.paragraphs if p.style.name == "Heading 1" and p.text.strip() == "References")
    before = len(body)
    br._chapter, br._appendix = 8, ""
    ch9_overview()
    ch10_console()
    ch11_web()
    ch12_extended()
    ch13_validation()
    children = list(body)
    new = children[before - 1:len(children) - 1]      # everything appended before the final sectPr
    for el in new:
        refs._p.addprevious(el)
    appendices()
    appendix_specs()
    appendix_outputs()                                       # appended at the end, after Appendix C
    br.doc.save(str(OUT))
    print("wrote", OUT)
    if "--no-pdf" not in sys.argv:
        br.update_and_export(OUT)


if __name__ == "__main__":
    main()
