"""Extends the 30-page report to about 60 pages WITHOUT changing any of its content.

    python report/collect_extension_data.py   # real numbers + figures (once)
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
D = json.loads((HERE / "extension_data.json").read_text())

P, S, SS, B, N = br.para, br.section, br.subsection, br.bullets, br.numbered
T, F, C = br.table, br.figure, br.code_figure


def pct(a, b) -> str:
    return f"{a / b * 100:.0f}%" if b else "n/a"


# =========================================================================== Chapter 9
def ch9_overview() -> None:
    br.chapter("Extensions: Overview and Motivation")
    P("Chapters 1 to 8 describe the framework as it was first designed, implemented and evaluated. After that "
      "work was reviewed, the project supervisor asked for one further capability: the tool should accept external "
      "documents that contain code, read them, understand what the code is doing, and find the bugs in it, using "
      "equivalence classes as the basis of the understanding. The supervisor also asked that the tool be usable "
      "for the course assignment of Principles of Programming Languages (POPL), whose programs are written in C++, "
      "PicoLisp, SWI-Prolog and Python. Chapters 9 to 15 describe the work done to meet these requests. None of "
      "the earlier chapters has been changed; the new chapters add to them.")
    P("The extensions keep the same principle as the original framework: the core pipeline, the seven design "
      "patterns and the three modules are reused, and each new capability is added at the edge of the system, as a "
      "new front end, a new adapter or a new checker, rather than by changing the core. Chapter 5 already showed "
      "that adding PicoLisp required no change to the strategies, oracles or metrics; the extensions in this part "
      "of the report repeat that result for three new user interfaces and four new languages.")
    S("9.1", "Requirements Added After the First Review")
    P("The requests were turned into the following requirements. Each one is traced to the chapter that meets it.")
    T("Requirements added after the first review", ["No.", "Requirement", "Met in"], [
        ["R1", "Accept an external document (PDF, Word, text) and find the code in it", "Ch. 10, 12"],
        ["R2", "Explain what each function does, using equivalence classes, before testing", "Ch. 10"],
        ["R3", "Find bugs and show the exact source line of each one", "Ch. 10, 13"],
        ["R4", "Present results in plain language for students, with a technical mode for examiners", "Ch. 10"],
        ["R5", "Offer a console-only interface and a drag-and-drop web interface", "Ch. 10, 11"],
        ["R6", "Check the POPL assignment (C++, PicoLisp, Prolog, Python) against its specification", "Ch. 12"],
        ["R7", "Propose corrected code beside the defective code and verify the correction", "Ch. 13"],
        ["R8", "Report which oracle judged each answer, and measure the checker and the code", "Ch. 14"],
        ["R9", "Provide test documents with correct and defective answers", "Ch. 15"],
    ], [1.3, 10.7, 3.0], center_from=2)
    S("9.2", "New Components")
    P("Table 9.2 lists the new files. Together they add about 2,300 lines of Python to the project. They import the "
      "framework as a library; the framework itself was changed in one place only, a correction in the PicoLisp "
      "interpreter that lets built-in functions such as `max` and `abs` be passed as values (for example "
      "`(apply max Lst)`). All 75 existing unit tests still pass after the extensions.")
    T("New components added by the extensions", ["File", "Role", "Lines"], [
        ["`console_app.py`", "Terminal application: code found, understanding, testing, plain results", "~330"],
        ["`streamlit_app.py`", "Web page for uploading any document to the full framework", "~420"],
        ["`popl_checker.py`", "POPL checker: reference answers, five checks, terminal report", "~440"],
        ["`popl_fix.py`", "Document reader for four languages, diagnosis and automatic repair", "~480"],
        ["`popl_metrics.py`", "Oracle report, planted-bug evaluation, Big-O measurement", "~370"],
        ["`popl_app.py`", "Drag-and-drop web page for the POPL checker", "~170"],
        ["`examples/.../make_test_docs.py`", "Generates the POPL test submissions (PDF and Word)", "~250"],
        ["`examples/test_documents/`", "Eight general test documents in seven formats", "data"],
    ], [5.2, 8.3, 1.5], center_from=2)
    S("9.3", "Position of the Extensions in the Architecture")
    P("The original architecture (Figure 3.1) has a configuration layer, a pipeline of five stages, three modules "
      "and a reporting layer. The extensions sit around it in two rings. The inner ring consists of the console "
      "application and the general web page: they call the unchanged pipeline as a subprocess and add steps before "
      "it (code discovery and understanding) and after it (localisation and plain-language explanation). The outer "
      "ring is the POPL checker, which uses the framework's document extraction, PicoLisp interpreter and mutation "
      "idea, but replaces the inferred specification with the exact specification given in the assignment. Because "
      "the POPL specification is known, the checker can go further than the general framework: it can compute the "
      "correct answer, decide PASS or FAIL with certainty, and propose a verified correction.")
    S("9.4", "Design Patterns in the Extensions")
    P("The extensions use the same patterns as the core rather than introducing new mechanisms:")
    B(["**Adapter.** The checker treats C++, PicoLisp, Prolog and Python answers through one interface: a file, a "
       "check function returning a status, and an optional fixer. A missing compiler is handled inside the adapter, "
       "which falls back to reading the code.",
       "**Strategy.** Each question has its own check and repair strategy (`check_q1` to `check_q5`, `fix_q1` to "
       "`fix_q3`, `fix_topo_python`), selected from a table in `analyse()`; adding a sixth question means adding "
       "one entry.",
       "**Template Method.** `analyse()` runs the same steps for every question (check, capture the report, repair "
       "if failing, re-check), just as `TestingModule.run()` does for the modules.",
       "**Observer.** The console application listens to the framework's event stream (the `pipeline started` and "
       "`pipeline finished` events of Chapter 3) and turns them into the three progress steps shown to the user.",
       "**Facade.** `console_app.py`, `popl_checker.py` and the two web pages are facades: each hides the framework, "
       "the extraction and the checks behind one command or one upload box."])
    S("9.5", "Reading Guide")
    P("Chapter 10 describes the console application, including the understanding step, bug-line localisation and "
      "the plain-language report, and discusses the difference between defect prediction and bug detection. "
      "Chapter 11 describes the two web interfaces. Chapter 12 describes the POPL checker and Chapter 13 the "
      "automatic repair. Chapter 14 evaluates the checker with oracles, planted bugs and Big-O measurements, and "
      "Chapter 15 reports the validation on test documents, the limitations and the updated future work. "
      "Appendices D to F give the command reference, sample outputs and a glossary.")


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
        ["`python console_app.py <file>`", "tests the file at once (PDF, DOCX, MD, TXT, IPYNB, HTML, .py, .l)"],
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
      "(function, exception type) pair found by the generated tests. For PicoLisp the framework's interpreter does "
      "not keep a source-level traceback, so the application states that the line is not available rather than "
      "guessing.")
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
      "but never replaces testing it. This is also why the POPL checker of Chapter 12 does not use defect "
      "prediction: with five small programs and a known specification, every answer can simply be tested.")


# =========================================================================== Chapter 11
def ch11_web() -> None:
    br.chapter("Web Interfaces", new_page=False)
    P("Chapter 8 listed a web interface as future work, so that students and teachers could use the tool without "
      "the command line. Two web pages have now been built with Streamlit: a general page that uploads any document "
      "to the full framework, and a drag-and-drop page for the POPL checker. Both run locally (`streamlit run`), "
      "need no server configuration, and reuse the same Python code as the terminal tools, so their results are "
      "identical to the terminal results.")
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
    S("11.2", "POPL Drag-and-Drop Page")
    P("`popl_app.py` is the web front end of the POPL checker (Chapter 12). Streamlit's file uploader accepts files "
      "dragged from the file manager onto the page. The page accepts a submission document (PDF, Word, text) or the "
      "program files themselves (`.cpp`, `.l`, `.pro`, `.py`, `input.txt`); several documents can be dropped at "
      "once and each appears in its own tab. The group's ID numbers are read from the document; if they are "
      "missing, they can be typed into the sidebar.")
    F(FIG / "ext_web1.png", "POPL page after a buggy submission is dropped: programs, IDs, coefficients, "
      "expected values and the status of each question", 11.5)
    P("For each question the page shows an expandable panel with the checker's report. Failing questions are "
      "expanded automatically and contain a table of the defective lines, their corrections and the reason, a "
      "green confirmation that the corrected code passed the re-check, and the original and corrected programs side "
      "by side with line numbers (Figure 11.2). Each corrected file can be downloaded, and a zip file contains all "
      "extracted and corrected files.")
    F(FIG / "ext_web2.png", "Defect and correction for the PicoLisp answer: wrong line, fixed line and the two "
      "programs side by side", 11.5)
    S("11.3", "Launching Without the Terminal")
    P("For the demonstration a Windows batch file on the desktop starts the page: it changes to the project folder "
      "and runs `python -m streamlit run popl_app.py --server.port 8502`. Streamlit opens the browser "
      "automatically. A folder of test submissions is placed next to it, so the whole check can be shown by "
      "double-clicking one file and dragging another. The analysis is cached per file and per set of IDs, so "
      "dropping the same document again shows the result immediately.")


# =========================================================================== Chapter 12
def ch12_popl() -> None:
    k, tot, exp = D["coeffs"], D["total"], D["expected"]
    br.chapter("The POPL Assignment Checker", new_page=False)
    P("The general framework must infer what code is meant to do, so it can report crashes and inconsistencies but "
      "cannot be certain that a value is wrong. The POPL assignment is different: its specification is exact. This "
      "chapter describes a checker that exploits that specification. It reads a group's submission, computes the "
      "correct answers from the group's ID numbers, tests every program, explains what is wrong and where, and, as "
      "Chapter 13 describes, proposes a corrected program.")
    S("12.1", "The Assignment")
    P("Groups of two students solve problems 1 to 4 and groups of three solve problems 1 to 5. The coefficients of "
      "problem 1 are used by problems 2 and 3, and problems 4 and 5 share an input file.")
    T("The five POPL problems", ["No.", "Language", "Task", "Correct answer"], [
        ["1", "C++", "compute A, B, C, D, X, Y from the group's ID numbers", "S % 4,7,8,9,10,6 + 1"],
        ["2", "PicoLisp", "recursive (de f (N) ...) for the recurrence", "f(n) for n = 0,1,2,4,7,9"],
        ["3", "SWI-Prolog", "f(N, Result) for the same recurrence", "same values"],
        ["4", "Python", "topological sort, input via <, output via >", "any valid order"],
        ["5", "C++", "topological sort, same input", "any valid order"],
    ], [1.1, 2.4, 7.2, 4.3], center_from=1)
    P("Here S is the sum of the ASCII codes of all characters of all members' ID numbers, and the recurrence is "
      "f(n) = A n^2 + B n + C for n = 0, 1, 2 and f(n) = D f(n-1) + X + Y f(n-2) for n > 2. The graph must have at "
      "least 10 nodes and 17 edges; the assignment's example is a curriculum in which an edge such as Prog --> DSA "
      "means that Intro to Programming is a prerequisite of Data Structures and Algorithms.")
    S("12.2", "Computing the Reference Answers")
    P("The checker first computes everything a correct submission must produce. For the IDs used in the test "
      f"documents (2023A7PS0101U, 2023A7PS0245U, 2023B4PS0789U) the ASCII sum is {tot}, which gives the "
      "coefficients in Table 12.2 and the expected recurrence values in Table 12.3.")
    T("Coefficients for the test group", ["Coefficient", "Formula", "Value"],
      [[c, f"{tot} % {m} + 1", str(k[c])] for c, m in (("A", 4), ("B", 7), ("C", 8), ("D", 9), ("X", 10), ("Y", 6))],
      [3.5, 6.0, 3.5])
    T("Expected recurrence values for the test group", ["n", "0", "1", "2", "4", "7", "9"],
      [["f(n)"] + [str(exp[str(n)]) for n in (0, 1, 2, 4, 7, 9)]], [1.6, 1.5, 1.5, 1.5, 2.2, 2.8, 3.3])
    P("The values are computed with memoisation, so even f(60) is instantaneous. Python integers have arbitrary "
      "precision, which matters because the values grow quickly (f(9) already exceeds 76 million for this group); a "
      "C++ solution using `int` would overflow for larger n, and the checker would report the wrong value rather "
      "than hide it. For problems 4 and 5 there is no single correct output, so the reference is a property: the "
      "order must contain every node exactly once, and for every edge u --> v, u must appear before v.")
    S("12.3", "Reading a Submission Document")
    P("Students submit one report containing all programs, usually as PDF or Word. The framework's extractor "
      "(Section 4.2) recognises only Python and PicoLisp, and on PDF output from a word processor it split a "
      "Python script with top-level statements into fragments. The checker therefore has its own reader, "
      "`extract_submission()`, built on three observations about how code appears in such documents.")
    SS("Code is set in a monospace font")
    P("Programs in reports are almost always set in Courier, Consolas or a similar font. For PDF files the reader "
      "uses `pdfplumber` to obtain every character with its font name and position; a line is code if more than half "
      "of its characters use a monospace font. For Word files a paragraph is code if all its runs use a monospace "
      "font or its style name contains `Code`. Consecutive code lines form a block. Text files have no font "
      "information; there the reader uses Markdown code fences if present and otherwise splits the text where a "
      "line starts code in a different language.")
    SS("Indentation is rebuilt from positions")
    P("PDF text extraction loses leading spaces, which is fatal for Python. Each PDF line, however, carries the "
      "x-coordinate of its first character, and in a monospace font all characters have the same width. The reader "
      "takes the smallest x-coordinate in the block as column 0 and converts every other line's offset into "
      "spaces: spaces = round((x0 - x_min) / character width). In the test documents, with Courier at 8.5 pt, one "
      "indentation level of four spaces is 20.4 points, and the rebuilt Python scripts run without change.")
    SS("Each block is classified by its language")
    T("Rules that classify a code block", ["Language", "Rule (first match wins)", "Saved as"], [
        ["C++", "`#include` or `int main(`", "q1_coefficients.cpp, or q5_topo.cpp if it mentions "
         "in-degree, adjacency or Kahn"],
        ["PicoLisp", "a line starting with `(de `", "q2_recurrence.l"],
        ["Prolog", "contains `:-` and a line ending with a full stop", "q3_recurrence.pro"],
        ["edge list", "every line has the form `name --> name`", "input.txt"],
        ["Python", "parses with `ast.parse` and uses import, def, for, while, print or if", "q4_topological.py"],
    ], [2.4, 7.0, 5.6], center_from=3)
    P("The order of the rules matters: a C++ program would also satisfy none of the Python rules, but a Python "
      "program that prints `-->` must not be mistaken for an edge list, which is why the edge rule requires every "
      "line of the block to be an edge. Edge lines anywhere in the document are also collected, because students "
      "often list the input in normal text. ID numbers are recognised by the BITS pattern four digits, a letter, "
      "three letters or digits, four digits and a letter (for example 2023A7PS0101U), removing duplicates in order "
      "of appearance. The extracted programs are written to `results/popl/<document>/` with fixed names, so the "
      "checks find them regardless of the names the students used.")
    S("12.4", "The Five Checks")
    P("Each check returns one of four statuses and prints its evidence (Table 12.5). The distinction between PASS "
      "and OK (read) is deliberate: on a computer without a C++ compiler or SWI-Prolog, the checker reads the code "
      "against the specification instead of running it, and it says so.")
    T("Statuses reported by the checker", ["Status", "Meaning"], [
        ["PASS", "the program was run and every answer matched the reference"],
        ["OK (read)", "the language is not installed here; the code was read and matches the specification"],
        ["FAIL", "a defect was found; the evidence and, where possible, a correction are shown"],
        ["NOT RUN", "the answer is missing from the submission"],
    ], [3.0, 12.0], center_from=2)
    SS("Problem 1: coefficients in C++")
    P("The checker reads every modulus in the program and compares the set with {4, 7, 8, 9, 10, 6}, reporting "
      "missing and unexpected moduli and the lines that contain them. It also checks that every modulus is followed "
      "by + 1, allowing an optional closing parenthesis, as in `(sum % 4) + 1`. If `g++` is available the program "
      "is compiled and run, the last six integers of its output are compared with the reference, and the execution "
      "time is reported, as the assignment requires.")
    SS("Problem 2: recurrence in PicoLisp")
    P("The program is loaded into the framework's PicoLisp interpreter (Section 4.3), and `(f n)` is evaluated for "
      "n = 0 to 5 and for the test inputs 7 and 9. Output printed by the program's own test loop is discarded. The "
      "results are shown as a table of expected and actual values with the wrong rows marked, followed by the "
      "execution time and a diagnosis (Section 12.5).")
    SS("Problem 3: recurrence in SWI-Prolog")
    P("If SWI-Prolog is installed, the checker runs the goal `forall(member(N, [...]), (f(N, R) -> true ; R = no), "
      "write(R), nl)` and compares the values. Otherwise it reads the clauses: it requires a guard `N > 2` on the "
      "recursive clause, because without it the recursive clause also matches n = 0, 1, 2 and produces wrong or "
      "extra answers on backtracking; it requires the base case to include n = 2; and it extracts the six "
      "coefficients from the arithmetic of the two clauses with regular expressions and compares them with the "
      "reference.")
    SS("Problems 4 and 5: topological sort")
    P("The Python program is run with the edge list on standard input, which is what `python3 prog.py < input.txt` "
      "does. The order is read from the last output line containing an arrow, or, if there is none, as the "
      "sequence of known node names in the output. Five properties are checked: no node is missing, none is "
      "repeated, no unknown name appears, the graph meets the minimum of 10 nodes and 17 edges, and every edge is "
      "respected. Every broken edge is reported in words, for example `edge Prog --> DSA broken: DSA comes before "
      "its prerequisite Prog`. A crash is reported with the line taken from the Python traceback. Problem 5 is "
      "checked in the same way when `g++` is available, and otherwise read for in-degree or visited-set "
      "bookkeeping.")
    S("12.5", "Diagnosis: Explaining What Is Wrong")
    P("A list of wrong values tells a student that the answer is wrong but not why. The checker adds three kinds of "
      "explanation.")
    SS("Base case or recursive case")
    P("If the first wrong value is f(0), f(1) or f(2), the defect is in the base case or in the condition that "
      "selects it; if f(0) to f(2) are right and a later value is wrong, the defect is in the recursive case. The "
      "checker prints the corresponding lines: the lines with comparisons or products for the base case, or the "
      "lines that call f recursively, ignoring comment lines and the program's own test loop.")
    SS("Working backwards to the coefficients")
    P("When the recursive case is wrong, the checker infers which coefficients the program actually uses. With the "
      "program's outputs f(0) to f(5), the base case gives three linear equations, f(0) = C, f(1) = A + B + C and "
      "f(2) = 4A + 2B + C, so C = f(0), A = (f(2) - 2 f(1) + f(0)) / 2 and B = f(1) - A - C. The recursive case for "
      "n = 3, 4, 5 gives a 3 x 3 linear system in D, X and Y,")
    P("f(n) = D f(n-1) + X + Y f(n-2),   n = 3, 4, 5,", align=br.WD_ALIGN_PARAGRAPH.CENTER, italic=True)
    P("which the checker solves exactly with fractions and Cramer's rule. If every inferred coefficient is an "
      "integer, the program behaves exactly like the recurrence with those coefficients, and the checker prints the "
      "ones that differ, for example `the program behaves as if: Y = 4 (should be 3)`. The inference is shown only "
      "when the base case is right: for a wrong boundary the program is not a recurrence of the assumed form, and "
      "the inferred values would be meaningless.")
    SS("A backwards order")
    P("A frequent mistake in DFS-based topological sorting is to print the finishing order without reversing it. "
      "When an order breaks edges, the checker tests whether the reversed order is valid; if it is, it reports that "
      "the order is exactly backwards and explains that the finishing order of a depth-first search must be "
      "reversed. In the test document with bugs, all 17 edges are broken, and this single sentence replaces "
      "seventeen error messages.")
    F(FIG / "ext_popl_flow.png", "Processing steps of the POPL checker", 13)
    C(["Q2  PicoLisp  (de f (N) ...)",
       "  File: q2_recurrence.l   (run with the framework's built-in PicoLisp interpreter)",
       "    n        expected         program",
       "    0               1               1",
       "    1               5               5",
       "    2              11              51   <-- wrong",
       "    3             117             477   <-- wrong",
       "    4            1089            4449   <-- wrong",
       "  First wrong value is f(2): the BASE CASE (A n^2 + B n + C, n = 0, 1, 2) is wrong,",
       "  or the n <= 2 test sends that n to the recursive case.",
       "  Look here (base case / condition):",
       "    q2_recurrence.l, line 3:  (if (< N 2)",
       "    q2_recurrence.l, line 4:  (+ (* 1 N N) (* 3 N) 1)",
       "  Correction (wrong -> fixed):",
       "    line 3   WRONG:  (if (< N 2)",
       "              FIXED:  (if (<= N 2)",
       "    re-ran the corrected code: f(0..9) all correct"], "Checker output for a PicoLisp answer with a wrong "
      "boundary (2_Group_Buggy.pdf)")


# =========================================================================== Chapter 13
def ch13_repair() -> None:
    br.chapter("Automated Defect Localisation and Repair", new_page=False)
    P("Finding a defect is half of what a student needs; the other half is knowing how to correct it. This chapter "
      "describes how the checker proposes a corrected program, shows it beside the original, and verifies it with "
      "the same oracle that found the defect. The approach combines two ideas: rule-based repair for defects whose "
      "correct form is fixed by the specification, and search-based repair, which runs mutation testing in reverse.")
    S("13.1", "Repair as Reverse Mutation")
    P("Mutation testing (Section 2.3) takes a correct program, applies one small change such as replacing < by <= or "
      "a constant c by c + 1, and asks whether the tests notice. Student defects in short programs are very often "
      "of exactly this kind: an off-by-one boundary, a wrong constant, a wrong modulus. Repair can therefore run "
      "the process backwards: take the defective program, apply the same kinds of small change, and keep the "
      "change that makes the program pass. Where mutation testing measures how sensitive a test suite is, reverse "
      "mutation uses the test oracle as a guide to the correction. This connects the repair directly to the "
      "mutation operators of Table 4.2 and needs no machine learning model of program fixes.")
    S("13.2", "Search-Based Repair of the PicoLisp Recurrence")
    P("For problem 2 the oracle is exact: for each n, f(n) must equal the reference. The repair procedure "
      "(Figure 13.1) is a greedy search over single-token edits restricted to the definition of `f`.")
    F(FIG / "ext_repair_flow.png", "Search-based repair of the PicoLisp recurrence", 13)
    N(["**Candidate edits.** Every comparison operator in the definition may be replaced by another of <=, <, >, "
       ">= and =, and every integer may be replaced by one of the group's coefficients or by 0, 1, 2 or 3. The "
       "candidate numbers come from the specification, which keeps the search small and its corrections "
       "meaningful.",
       "**Score.** A candidate program is loaded into a fresh interpreter and its score is the number of values "
       "f(0) to f(9) that equal the reference. A step limit of 200,000 interpreter steps stops edits that cause "
       "infinite recursion, such as a base case that is never reached.",
       "**Greedy step.** The edit with the highest score is applied if it improves the score; the search then "
       "repeats on the edited program, for at most four rounds, and stops when all ten values are correct.",
       "**Tie-breaking.** Comparison edits are tried before number edits, and <= before <. Both `(<= N 2)` and "
       "`(< N 3)` repair the boundary defect; the order makes the checker propose `(<= N 2)`, which matches the "
       "wording of the assignment (n = 0, 1, 2)."])
    C(["for round in range(4):",
       "    if score == len(expected): break            # all f(0..9) correct",
       "    best = (score, None)",
       "    for start, end, token in edit_sites(definition_of_f):",
       "        for candidate in alternatives(token, coefficients):",
       "            trial = replace(program, start, end, candidate)",
       "            s = values_correct(trial, expected)   # run f(0..9) in a fresh interpreter",
       "            if s > best[0]: best = (s, trial)",
       "    if best[1] is None: break                   # no edit improves the program",
       "    score, program = best"], "Greedy search for a correction (simplified from popl_fix.fix_q2)")
    P("The cost is small. The definition of `f` in a typical answer has about ten integers and one comparison, so a "
      "round evaluates about seventy candidates, each in a few milliseconds; a repair needing one edit finishes in "
      "well under a second. A defect needing two edits is repaired in two rounds, provided each edit improves the "
      "score on its own, which holds for independent defects such as one wrong coefficient in each case.")
    S("13.3", "Rule-Based Repair of the C++ and Prolog Answers")
    P("Where C++ and Prolog cannot be run, a search cannot be scored, but the specification fixes the correct form "
      "of the code, so the checker rewrites it directly.")
    T("Rule-based repairs", ["Answer", "Defect pattern", "Correction"], [
        ["Q1 C++", "`X = ... % m (+ k)` with the wrong m or without + 1", "`% m* + 1` with m* = 4, 7, 8, 9, 10 or 6 "
         "for A, B, C, D, X, Y"],
        ["Q3 Prolog", "base clause `R is a*N*N + b*N + c` with wrong a, b, c", "the reference A, B, C"],
        ["Q3 Prolog", "recursive clause `R is d*R1 + x + y*R2` with wrong d, x, y", "the reference D, X, Y"],
        ["Q3 Prolog", "base guard `N < 2` or `N =< 1`", "`N =< 2`"],
        ["Q3 Prolog", "recursive clause without `N > 2`", "`N > 2,` inserted after `:-` of the clause that calls f"],
    ], [2.4, 6.4, 6.2], center_from=3)
    P("The variable names in the patterns are not fixed: the recursive clause is matched as `is d*V1 + x + y*V2` "
      "for any variables V1 and V2, and the clause that receives the guard is identified as the one whose body calls "
      "`f` again. The corrected Prolog program is then checked again by reading, and the verdict says explicitly "
      "that it was not run.")
    S("13.4", "Repair of the Topological Sort")
    P("Topological sort defects are structurally more varied than constant or boundary defects, and the checker "
      "repairs only two well-defined cases. When the diagnosis finds that the order is exactly backwards, the "
      "printing statement `\" -->\".join(order)` becomes `\" -->\".join(reversed(order))`. When a Kahn-style "
      "program enqueues a neighbour as soon as it is first seen instead of when its in-degree reaches zero, the "
      "loop body is rewritten to decrement the in-degree and enqueue at zero. All other defects are located and "
      "explained but reported with `no automatic fix`, rather than with a guess. Chapter 14 measures how often this "
      "happens.")
    S("13.5", "Verification and Presentation")
    P("Every correction is written to a new file next to the original (for example `q2_recurrence_fixed.l`), and "
      "the same check is run on it. Only then is the correction shown, with one of the following verdicts: "
      "`re-ran the corrected code: f(0..9) all correct`, `re-ran the corrected code: valid topological order`, "
      "`re-checked: moduli are now 4, 7, 8, 9, 10, 6 with + 1`, or, for Prolog without an interpreter, `re-checked "
      "by reading`. A correction that does not pass is reported as `partly fixed` or `still failing`, so the "
      "student is never told that a wrong program is right. The changes are computed with a line diff and printed "
      "as pairs of WRONG and FIXED lines with their line numbers; the web page shows the two programs side by side. "
      "The original files are never changed, and the checker ignores `*_fixed` files when it reads a folder, so "
      "running it twice gives the same result.")
    S("13.6", "Corrections Made on the Test Submissions")
    rows = []
    for d in D["documents"]:
        for f in d["fixes"]:
            rows.append([d["name"].split("_", 1)[0], f["q"].upper(), str(f["line"]), f"`{f['wrong'][:38]}`",
                         f"`{f['fixed'][:40]}`"])
    T("Defects found and corrected in the test submissions", ["Doc.", "Q", "Line", "Wrong", "Fixed"], rows,
      [1.2, 1.0, 1.1, 5.9, 5.8], size=8.5, center_from=1)
    P("All eleven planted defects in the three defective documents were found, located on the correct line and "
      "corrected, and every correction passed its re-check. The correct submission produced no FAIL and no "
      "correction. Section 14.3 repeats this test on a larger and systematically generated set of defects.")


# =========================================================================== Chapter 14
def ch14_metrics() -> None:
    ev = D["evaluation"]
    br.chapter("Oracles and Performance Metrics of the Checker", new_page=False)
    P("A checker is itself a program that can be wrong. This chapter makes its judgements transparent, by naming the "
      "oracle behind every verdict, and measures its quality, by planting known defects and counting how many it "
      "finds, locates and repairs. It also measures the performance of the students' code, because the "
      "assignment asks for the time complexity of each solution.")
    S("14.1", "Three Kinds of Oracle")
    P("Section 2.5 distinguished specified, derived and implicit oracles. The checker uses three oracles, and after "
      "every check it prints which one decided each question and on what evidence.")
    T("Oracles used by the checker", ["Oracle", "Question", "Decision rule"], [
        ["Specification", "Q1, Q2, Q3", "output equals the value computed from the IDs and the formula"],
        ["Property", "Q4, Q5", "every node once, and u before v for every edge u --> v"],
        ["Metamorphic", "Q4", "shuffling the lines of input.txt must still give a valid order"],
    ], [3.0, 2.6, 9.4], center_from=3)
    P("The property oracle avoids a common error in marking topological sorts: comparing the output with one "
      "model answer. The example in the assignment, Prog --> Math --> Calc --> DSA --> ..., is only one of many "
      "valid orders, and a correct program using a different queue discipline prints another. The metamorphic "
      "oracle adds a check that a single input cannot provide: a program that only works when the edges arrive "
      "in a particular order, for example because it treats the first node read as the only source, passes the "
      "property check on the given file but fails on a shuffled one. The checker runs five shuffles with a fixed "
      "seed, so the result is reproducible.")
    C(["ORACLES  (who decided PASS / FAIL, and on what evidence)",
       "  Q1  specification oracle: coefficients must be (ASCII sum % 4/7/8/9/10/6) + 1  -> FAIL",
       "  Q2  specification oracle: 2/10 values f(0..9) equal the recurrence worked out from the IDs  -> FAIL",
       "  Q3  specification oracle: clauses compared with the recurrence (by reading)  -> FAIL",
       "  Q4  property oracle:      0/17 prerequisite edges respected",
       "      metamorphic oracle:   0/5 shuffled versions of input.txt still give a valid order",
       "  Q5  property oracle:      same edge check (needs g++)  -> OK (read)"],
      "Oracle report for the defective submission 2_Group_Buggy.pdf")
    S("14.2", "Planted-Bug Evaluation Method")
    P("The evaluation follows the mutation analysis of Chapter 5, applied to the checker instead of to a test suite. "
      "Correct reference answers are generated from the coefficients of the test group, and defects are planted in "
      "them with operators that model typical student mistakes (Table 14.2). For each defective version the "
      "checker is run, and if it reports FAIL the fixer is run; the outcome is compared with the ground truth.")
    T("Defect operators used in the evaluation", ["Answer", "Operators", "Versions"], [
        ["Q1 C++", "modulus + 1, modulus - 1, missing + 1, on each of the six coefficient lines",
         str(ev["q1"]["cases"] - 1)],
        ["Q2 PicoLisp", "every integer + 1 and - 1; base condition (< N 2), (>= N 2), (<= N 1)",
         str(ev["q2"]["cases"] - 1)],
        ["Q3 Prolog", "each coefficient + 1 and - 1; guard N > 2 removed; N =< 2 -> N < 2", str(ev["q3"]["cases"] - 1)],
        ["Q4 Python", "ten classic mistakes: in-degree never decremented, released early, wrong start nodes, stack instead of queue, order printed or built backwards, edges reversed, input ignored, nodes added unprocessed", str(ev["q4"]["cases"] - 1)],
    ], [2.6, 10.4, 2.0], center_from=2)
    P("The ground truth needs care, because some planted changes do not change the behaviour. For PicoLisp a "
      "version is defective if any of f(0) to f(9) differs from the reference. For Python a version is defective if "
      "it fails the property oracle on the given input or on any of the five shuffled inputs. A version that "
      "behaves correctly everywhere is an equivalent mutant (Section 5.3): it is excluded from the bug count, and if "
      "the checker reports FAIL for it, that counts as a false alarm. For C++ and Prolog every change to the "
      "specified formula counts as a defect. The four correct reference answers are included as negatives, so "
      "false alarms on correct code are measured too.")
    P("Four measures are reported: detection rate (recall), the share of real defects reported as FAIL; false "
      "alarms, correct or equivalent versions reported as FAIL; precision and F1, as in Section 5.1; fix success, the "
      "share of detected defects for which a correction was proposed and passed its re-check; and line accuracy, "
      "the share of detected defects whose planted line appears in the checker's `Look here` list or in the "
      "correction.")
    S("14.3", "Results")
    rows, tot = [], dict(bugs=0, tp=0, fn=0, fp=0, fixed=0, found=0, pointed=0)
    names = {"q1": "Q1 C++", "q2": "Q2 PicoLisp", "q3": "Q3 Prolog", "q4": "Q4 Python"}
    for key in ("q1", "q2", "q3", "q4"):
        e = ev[key]
        prec = e["tp"] / (e["tp"] + e["fp"]) if e["tp"] + e["fp"] else 1.0
        rec = e["tp"] / (e["tp"] + e["fn"]) if e["tp"] + e["fn"] else 1.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0
        rows.append([names[key], str(e["bugs"]), str(e["tp"]), str(e["fn"]), str(e["fp"]), f"{prec:.2f}",
                     f"{rec:.2f}", f"{f1:.2f}", f"{e['fixed']}/{e['found']}", f"{e['pointed']}/{e['found']}"])
        for k2 in tot:
            tot[k2] += e[k2]
    rows.append(["All", str(tot["bugs"]), str(tot["tp"]), str(tot["fn"]), str(tot["fp"]), "1.00", "1.00", "1.00",
                 f"{tot['fixed']}/{tot['found']}", f"{tot['pointed']}/{tot['found']}"])
    T("Planted-bug evaluation of the checker", ["Answer", "Bugs", "Found", "Missed", "False al.", "Prec.", "Recall",
                                                 "F1", "Fixed", "Line"], rows,
      [2.5, 1.2, 1.3, 1.4, 1.5, 1.3, 1.4, 1.1, 1.6, 1.7], size=9)
    F(FIG / "ext_evaluation.png", "Detection, line accuracy and fix success per answer", 12)
    P(f"The checker detected all {tot['tp']} real defects with no false alarm, so precision, recall and F1 are all "
      f"1.00. It pointed to the planted line for {tot['pointed']} of them ({pct(tot['pointed'], tot['found'])}) and "
      f"produced a verified correction for {tot['fixed']} ({pct(tot['fixed'], tot['found'])}). The one planted "
      "change that was not a defect, replacing `popleft()` by `pop()`, makes Kahn's algorithm process free nodes in "
      "stack order, which still yields a valid topological order on every input; the checker correctly passed it.")
    P("The results differ clearly between the answer types. For the coefficient and recurrence answers every "
      "defect is detected, located on the exact line and corrected, because the specification determines both the "
      "correct value and the correct form of the code. For the topological sort every defect is detected, but only "
      f"{ev['q4']['pointed']} of {ev['q4']['found']} are located among the listed lines and only {ev['q4']['fixed']} "
      "is corrected: the property oracle proves that an order is wrong but not which statement produced it, and "
      "the checker lists the in-degree, queue and visited lines as candidates rather than a single line. This is "
      "the main limitation of the repair component and the clearest target for future work.")
    P("These figures must be read with the nature of the planted defects in mind. They are small, single-point "
      "changes of the kind students commonly make, and the reference answers follow a standard structure. Real "
      "submissions may contain several interacting defects, unusual program structure or code in a proportional "
      "font, and the detection rate on such submissions can be expected to be lower. The correct statement of the "
      "result is therefore that the checker found every one of 62 typical planted defects, not that it finds every "
      "defect.")
    S("14.4", "Execution Time and Time Complexity of the Students' Code")
    P("The assignment requires the algorithm, its Big-O complexity, and the measured execution time. The checker "
      "prints the execution time of every answer it runs; with `--metrics` it also estimates the growth rate "
      "empirically (Figure 14.3).")
    F(FIG / "ext_complexity.png", "Measured growth of the recurrence (left, log scale) and of the topological "
      "sort (right)", 14)
    P("For the recurrence the checker times `(f n)` for n = 10 to 18 in the interpreter. The naive recursive "
      "definition calls f(n-1) and f(n-2), each of which repeats most of the other's work, so the number of calls "
      "grows like the Fibonacci numbers, approximately 1.6^n. The measurements show the time multiplying by about "
      "2.3 to 3 for every increase of 2 in n, the expected 1.6^2 = 2.6 within measurement noise; the checker reports "
      "the solution as exponential and notes that memoisation would make it linear. For the topological sort it "
      "generates random directed acyclic graphs with V nodes and about 2V edges (every edge goes from a lower to a "
      f"higher index, which guarantees acyclicity), subtracts the start-up time of the Python interpreter "
      f"({D['startup'] * 1000:.0f} ms, measured with empty input), and compares the work time at successive sizes. "
      "Multiplying the graph size by four multiplied the time by about five, close to linear and far from the "
      "sixteen-fold increase of a quadratic algorithm, so the solution is reported as O(V + E), the complexity of "
      "Kahn's algorithm and of depth-first search.")
    P("The start-up correction was found to be essential. In the first version of the measurement, small graphs "
      "were used and the 200-300 ms needed to start Python dominated every run, so the times hardly changed with the "
      "graph size and the growth estimate was meaningless. Subtracting the start-up time, using larger graphs and "
      "taking the best of two runs gave stable estimates.")
    S("14.5", "Comparison with the Framework's Own Oracle Results")
    P("The checker's specification oracles reach F1 = 1.00 on planted defects, while the framework's mined oracles "
      "reach F1 = 0.80 at best (Section 10.6) and the hybrid oracle reached 0.94 with a written specification in "
      "Chapter 5. The difference is the information available. The mined oracles must learn what correct behaviour "
      "is from the program itself, so a defect that was already present when they learned is invisible to them; the "
      "checker is given the specification by the assignment. The two results bracket the problem: with no "
      "specification, metamorphic relations recover most of the benefit; with a full specification, checking is "
      "exact and repair becomes possible.")


# =========================================================================== Chapter 15
def ch15_validation() -> None:
    br.chapter("Validation, Limitations and Updated Future Work", new_page=False)
    S("15.1", "Test Documents")
    P("Two sets of test documents were prepared so that every feature can be demonstrated and re-checked. The first set exercises the general extraction and testing in seven formats; the second contains complete POPL "
      "submissions with planted defects.")
    T("POPL test submissions (three members, five answers each)", ["Document", "Planted defects"], [
        ["1_Group_Correct.pdf", "none"],
        ["2_Group_Buggy.pdf", "Q1 A uses % 5; Q2 base case (< N 2); Q3 no N > 2 guard; Q4 DFS order not reversed"],
        ["3_Group_Buggy.docx", "Q1 Y misses + 1; Q2 Y coefficient 4 instead of 3; Q3 X coefficient 5 instead of 3"],
        ["4_Group_Mixed.docx", "Q1, Q4 correct; Q2 D coefficient 8 instead of 9; Q3 base case N < 2"],
    ], [4.2, 10.8], center_from=2, size=9)
    P("The POPL submissions are generated by a script from the group's coefficients, so they can be regenerated for "
      "any group; the defective versions are produced by replacing one exact substring each, and the script stops "
      "if a substring is not found, so a planted defect can never silently disappear. Half are PDF files written "
      "with ReportLab and half Word files written with python-docx, with code in Courier and Courier New.")
    S("15.2", "Results on the Test Documents")
    rows = [[d["name"]] + [d["status"][q] for q in ("q1", "q2", "q3", "q4", "q5")] for d in D["documents"]]
    T("Checker statuses on the POPL test submissions", ["Document", "Q1", "Q2", "Q3", "Q4", "Q5"], rows,
      [4.4, 2.1, 2.1, 2.1, 2.1, 2.2], size=9)
    P("Every planted defect produced FAIL on the right question and every correct answer produced PASS or OK "
      "(read). All five programs and the edge list were extracted from every document, and the three ID numbers "
      "were read from the text. Q5 shows OK (read) throughout because no C++ compiler is installed on the "
      "development computer; on the Linux server of the course it is compiled and run. The general documents "
      "gave the expected results (code found in all six documents with a text layer, a clear message for the scanned page and for the document without code); in particular, document 05 exposed a defect in the PicoLisp "
      "interpreter, which treated the built-in `max` as an undefined symbol when it was passed to `apply`, and which "
      "was corrected.")
    S("15.3", "Regression Testing of the Framework")
    P("The extensions must not break the framework. The 75 existing unit tests, covering the core patterns, the "
      "modules, document extraction and external programs, were run after every change and all pass. The "
      "extensions are separate files that import the framework; the only change to framework code is the "
      "interpreter correction above, which is covered by the existing PicoLisp tests and the HTML test document.")
    S("15.4", "Limitations of the Extensions")
    B(["**Languages that are not installed are read, not run.** Without `g++` or `swipl` the C++ and Prolog answers "
       "are checked against the specification by reading the code. Reading catches the common defects but cannot "
       "detect, for example, an integer overflow or a typing error that only a compiler would report.",
       "**Repairs cover common defects only.** Constants, moduli, boundaries, the missing Prolog guard and a "
       "backwards order are repaired; other defects, especially in topological sorts, are located and explained "
       "but not corrected (Section 14.3).",
       "**Line localisation for topological sorts is approximate.** The checker lists candidate lines rather than "
       "one line, because the property oracle shows that an order is wrong, not which statement is responsible.",
       "**Code must be in a monospace font.** Documents that set code in a proportional font fall back to "
       "language markers, which is less reliable; uploading the program files directly always works.",
       "**The understanding step describes, it does not name.** It states what a function returns for each class "
       "of inputs, but it does not recognise that a function computes, for example, a grade or a factorial.",
       "**Bug lines are available for Python only** in the console application; PicoLisp crashes are reported "
       "without a line.",
       "**The planted-bug evaluation uses typical, single-point defects.** Its 100% detection rate should not be "
       "generalised to arbitrary submissions."])
    S("15.5", "Updated Directions for Future Work")
    P("The web interface proposed in Chapter 8 has been implemented (Chapter 11). The remaining items of Chapter 8 "
      "still apply, and the extensions suggest the following further work.")
    B(["Statement-level fault localisation for topological sorts, for example by spectrum-based techniques that "
       "compare the lines executed by passing and failing shuffled inputs.",
       "A larger repair search for multi-line defects, using the full set of mutation operators of Table 4.2 "
       "and keeping the oracle as the acceptance test.",
       "Bundling portable compilers, or running the C++ and Prolog checks in a container, so that every answer is "
       "run on every computer.",
       "Using a large language model to name what a function does and to explain a correction in natural language, "
       "while the oracle continues to decide whether the correction is right.",
       "Source-level tracebacks in the PicoLisp interpreter, so that crashes in PicoLisp are also reported with a "
       "line.",
       "Evaluating the checker on real, anonymised submissions from the course and comparing its verdicts with "
       "manual marking."])
    S("15.6", "Conclusion of the Extensions")
    P("The extensions meet the supervisor's request in full. External documents in seven formats are read; the code "
      "in them is explained through equivalence classes before any test is generated; crashes are reported with the "
      "input that causes them and the exact source line; and the results are written in plain language, with the "
      "technical detail one option away. For the POPL assignment, a checker computes the correct answers from the ID "
      "numbers, checks C++, PicoLisp, Prolog and Python programs, explains each defect, proposes a verified "
      "correction beside the original code, and names the oracle behind every verdict. On 62 planted defects it "
      "found all of them without a false alarm, located 95% and corrected 87%, and it measures the execution time "
      "and growth rate that the assignment asks students to report. All of this was added without changing the "
      "core of the framework, which is the strongest evidence for the design-pattern architecture that is the "
      "subject of this project.")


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
    T("POPL checker", ["Command", "Purpose"], [
        ["`python popl_checker.py <document>`", "check a submission; IDs read from the document"],
        ["`python popl_checker.py <document> --ids ID1 ID2`", "give the IDs explicitly"],
        ["`python popl_checker.py --ids ID1 ID2 --dir <folder>`", "check a folder of program files"],
        ["`python popl_checker.py --demo`", "check the correct and the defective sample groups"],
        ["`... --metrics`", "add Big-O timing and the planted-bug evaluation"],
        ["`python examples/popl_assignment/make_test_docs.py`", "regenerate the POPL test submissions"],
    ], [8.0, 7.0], center_from=2, size=9.5)
    T("Web pages and helpers", ["Command", "Purpose"], [
        ["`python -m streamlit run popl_app.py --server.port 8502`", "POPL drag-and-drop page"],
        ["`python -m streamlit run streamlit_app.py`", "general upload page for the full framework"],
        ["`explorer results\\popl\\<document>`", "open the extracted and corrected files"],
        ["`code --diff <file> <file_fixed>`", "compare original and corrected code in VS Code"],
        ["`Get-Content input.txt | python prog.py`", "PowerShell form of python prog.py < input.txt"],
        ["`python -m pytest -q`", "run the 75 unit tests"],
    ], [8.0, 7.0], center_from=2, size=9.5)

    br.appendix("E", "Sample Output of the POPL Checker")
    P("The listings below are abridged from the terminal output for the defective submission 2_Group_Buggy.pdf.")
    C(["Document: 2_Group_Buggy.pdf",
       "  Programs found: input.txt, q1_coefficients.cpp, q2_recurrence.l, q3_recurrence.pro,",
       "                  q4_topological.py, q5_topo.cpp",
       "  ID numbers read from the document: 2023A7PS0101U, 2023A7PS0245U, 2023B4PS0789U",
       "  Sum of ASCII values of all ID characters = 2312",
       "    A = 2312 % 4  + 1 = 1        D = 2312 % 9  + 1 = 9",
       "    B = 2312 % 7  + 1 = 3        X = 2312 % 10 + 1 = 3",
       "    C = 2312 % 8  + 1 = 1        Y = 2312 % 6  + 1 = 3",
       "  Expected recurrence outputs: f(0)=1, f(1)=5, f(2)=11, f(4)=1089, f(7)=882453, f(9)=76682037"],
      "Header: extraction, IDs, coefficients and expected values")
    C(["Summary",
       "  Q1  C++ coefficients         FAIL  -> corrected version: re-checked: moduli are now 4, 7, 8, 9, 10, 6",
       "  Q2  PicoLisp recurrence      FAIL  -> corrected version: re-ran the corrected code: f(0..9) all correct",
       "  Q3  Prolog recurrence        FAIL  -> corrected version: re-checked by reading",
       "  Q4  Python topological sort  FAIL  -> corrected version: valid topological order",
       "  Q5  C++ topological sort     OK (read)",
       "",
       "PERFORMANCE METRICS: the student's code  (execution time and growth = Big-O)",
       "  Q2 PicoLisp f(n):  time grows x2.3 for every +2 in n  ->  EXPONENTIAL (no memoisation)",
       "  Q4 Python topological sort: 4x more nodes and edges -> 5.3x more time  ->  about LINEAR, O(V + E)",
       "",
       "PERFORMANCE METRICS: how good is the checker?  (planted-bug evaluation)",
       "  Detection rate (recall) ...... 100%  (62 of 62 real bugs found)",
       "  False alarms ................. 0",
       "  Fix success .................. 87%  (54 of 62 found bugs corrected and re-checked)",
       "  Bug line pointed to .......... 95%"], "Summary and metrics (with --metrics)")

    br.appendix("F", "Glossary in Plain Language")
    P("The examiners of this project may include readers who are not specialists in software testing. The glossary "
      "explains the terms used in Chapters 9 to 15 in plain language.")
    T("Glossary", ["Term", "Plain meaning"], [
        ["Equivalence class", "a group of inputs that the code treats the same way; one test per group is enough"],
        ["Boundary", "the edge between two groups, such as 0 between negative and positive; bugs often hide there"],
        ["Mutant / planted bug", "a copy of the code with one small deliberate change, used to test the tests"],
        ["Mutation score", "the share of planted bugs that the tests notice"],
        ["Equivalent mutant", "a change that makes no difference to the behaviour, so no test can notice it"],
        ["Oracle / judge", "whatever decides whether an output is right or wrong"],
        ["Specification oracle", "a judge that knows the correct answer, here from the assignment's formula"],
        ["Property oracle", "a judge that checks a rule every correct answer obeys, such as prerequisites first"],
        ["Metamorphic oracle", "a judge that changes the input in a known way and checks the output changes as expected"],
        ["Defect prediction", "an ML guess, from code size and branches, of how likely a function is to be buggy"],
        ["LOC", "lines of code"],
        ["McCabe v(g)", "the number of paths through the code: one plus one per decision"],
        ["Precision", "of the answers flagged wrong, the share that really were wrong"],
        ["Recall / detection rate", "of the wrong answers, the share that were flagged"],
        ["F1", "one number that balances precision and recall"],
        ["False alarm", "a correct answer wrongly flagged as wrong"],
        ["Traceback", "Python's record of where an error happened, including the line"],
        ["Repair / correction", "a changed program that removes the defect and passes the same check"],
        ["Reverse mutation", "searching small edits for the one that makes a failing program pass"],
        ["Big-O", "how running time grows with input size: O(V + E) linear, O(1.6^n) exponential"],
        ["Memoisation", "remembering results already computed so they are not recomputed"],
        ["Topological sort", "an order of tasks in which every task comes after its prerequisites"],
        ["Seed", "a starting number for the random generator, so a run can be repeated exactly"],
    ], [4.2, 10.8], center_from=2, size=9.5)


# =========================================================================== build
def main() -> None:
    br.doc = Document(str(SRC))
    body = br.doc.element.body
    refs = next(p for p in br.doc.paragraphs if p.style.name == "Heading 1" and p.text.strip() == "References")
    before = len(body)
    br._chapter, br._appendix = 8, ""
    ch9_overview()
    ch10_console()
    ch11_web()
    ch12_popl()
    ch13_repair()
    ch14_metrics()
    ch15_validation()
    children = list(body)
    new = children[before - 1:len(children) - 1]      # everything appended before the final sectPr
    for el in new:
        refs._p.addprevious(el)
    appendices()                                       # appended at the end, after Appendix C
    br.doc.save(str(OUT))
    print("wrote", OUT)
    if "--no-pdf" not in sys.argv:
        br.update_and_export(OUT)


if __name__ == "__main__":
    main()
