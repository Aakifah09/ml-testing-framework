"""Web interface for mltest: upload a document or code file, see the code found in it,
test it, and browse what the framework found.

    streamlit run streamlit_app.py

The framework runs as a separate process (python -m mltest), exactly as on the command
line, so every run starts from a clean configuration and its log can be shown live.
"""
from __future__ import annotations

import io
import os
import re
import subprocess
import sys
import time
import zipfile
from pathlib import Path

import pandas as pd
import streamlit as st

from mltest.programs.documents import extract_programs
from mltest.programs.external import extraction_folder

ROOT = Path(__file__).resolve().parent
UPLOADS = ROOT / "results" / "uploads"
WEB_RESULTS = ROOT / "results" / "web"
DOC_TYPES = ["pdf", "docx", "md", "txt", "ipynb", "html", "htm"]
CODE_TYPES = ["py", "l"]
TEST_DOCS = ROOT / "examples" / "test_documents"
SAMPLES = {
    "01 Lab manual (PDF)": TEST_DOCS / "01_lab_manual.pdf",
    "02 Assignment with bugs (Word)": TEST_DOCS / "02_assignment_with_bugs.docx",
    "03 Tutorial, Python + PicoLisp (Markdown)": TEST_DOCS / "03_tutorial_strings.md",
    "04 Notebook (Jupyter)": TEST_DOCS / "04_notebook_numbers.ipynb",
    "05 List exercises (HTML)": TEST_DOCS / "05_list_exercises.html",
    "06 Exam answers (text)": TEST_DOCS / "06_exam_answers.txt",
    "07 Scanned page, no text (PDF)": TEST_DOCS / "07_scanned_page.pdf",
    "08 No code (Word)": TEST_DOCS / "08_no_code.docx",
    "grading.py (Python file)": ROOT / "examples" / "python" / "grading.py",
    "math.l (PicoLisp file)": ROOT / "examples" / "picolisp" / "math.l",
}
MODULES = {"test_generation": "Test generation", "defect_prediction": "Defect prediction",
           "test_oracle": "Test oracles"}
STRATEGIES = ["random", "equivalence", "search", "ml"]
ORACLES = ["rule", "metamorphic", "ml", "hybrid"]
PERCENT = {"format": "percent", "min_value": 0.0, "max_value": 1.0}

st.set_page_config(page_title="mltest", page_icon=":material/bug_report:", layout="wide")


# ---------------------------------------------------------------------------- helpers
@st.cache_data(max_entries=20)
def find_code(path: str, modified: float) -> dict:
    """Programs in a document (extracted and repaired) or in a code file. ``modified`` keys the cache."""
    source = Path(path)
    if source.suffix.lower() in (".py", ".l"):
        language = "python" if source.suffix.lower() == ".py" else "picolisp"
        return {"summary": f"{source.name}: a {language} source file", "skipped": [],
                "programs": [{"language": language, "page": None, "code": source.read_text(encoding="utf-8"),
                              "notes": []}]}
    report = extract_programs(source, extraction_folder())
    return {"summary": report.summary(), "skipped": list(report.skipped),
            "programs": [{"language": p.language, "page": p.page, "code": p.code, "notes": list(p.notes)}
                         for p in report.programs]}


def save_upload(upload) -> Path:
    UPLOADS.mkdir(parents=True, exist_ok=True)
    path = UPLOADS / Path(upload.name).name
    data = upload.getvalue()
    if not path.exists() or path.read_bytes() != data:
        path.write_bytes(data)
    return path


def read_csv(run_dir: Path, name: str) -> pd.DataFrame | None:
    path = run_dir / name
    if not path.exists():
        return None
    try:
        return pd.read_csv(path)
    except pd.errors.EmptyDataError:  # e.g. surviving_mutants.csv when every bug was caught
        return None


def zip_folder(folder: Path) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for file in folder.rglob("*"):
            if file.is_file():
                archive.write(file, file.relative_to(folder.parent))
    return buffer.getvalue()


def run_framework(command: list[str]) -> tuple[int, str]:
    """Run mltest, streaming its console output into a live status box."""
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1")
    lines: list[str] = []
    start = time.perf_counter()
    with st.status("Running the framework...", expanded=True) as status:
        stage = st.empty()
        log = st.empty()
        process = subprocess.Popen(command, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   text=True, encoding="utf-8", errors="replace")
        for line in process.stdout:
            lines.append(line)
            match = re.match(r"\[(\w+)\] pipeline started", line)
            if match:
                stage.markdown(f"**Running {MODULES.get(match.group(1), match.group(1)).lower()}...**")
            log.code("".join(lines[-18:]), language=None)
        code = process.wait()
        seconds = time.perf_counter() - start
        if code == 0:
            status.update(label=f"Finished in {seconds:.0f} s", state="complete", expanded=False)
        else:
            status.update(label="The run failed. See the log below.", state="error", expanded=True)
    return code, "".join(lines)


# ---------------------------------------------------------------------------- sidebar
with st.sidebar:
    st.header("Settings")
    modules = st.pills("Modules", list(MODULES), format_func=MODULES.get, selection_mode="multi",
                       default=list(MODULES))
    strategies = st.pills("Test strategies", STRATEGIES, selection_mode="multi", default=STRATEGIES,
                          help="random = baseline, equivalence = ECP and boundaries, search = evolutionary, "
                               "ml = decision tree picks rare or uncertain paths")
    oracles = st.pills("Oracles", ORACLES, selection_mode="multi", default=ORACLES)
    budget = st.slider("Runs per function and strategy", 50, 500, 200, step=50)
    seed = st.number_input("Random seed", value=42, step=1, help="The same seed gives the same results.")
    functions = st.text_input("Only these functions (optional)", placeholder="e.g. grade, gcd",
                              help="Comma-separated function names. Leave empty to test everything found.")

# ---------------------------------------------------------------------------- page
st.title("mltest: test any code, no specification needed")
st.caption("Upload a document or a code file. The framework extracts the code, works out its inputs, "
           "generates tests, plants bugs to measure them, ranks functions by defect risk and builds oracles.")

with st.container(border=True):
    st.subheader(":material/upload_file: 1. Choose the code")
    choice = st.segmented_control("Source", ["Upload a file", "Use a sample"], default="Upload a file",
                                  label_visibility="collapsed")
    source: Path | None = None
    if choice == "Use a sample":
        sample = st.selectbox("Sample", list(SAMPLES))
        source = SAMPLES[sample]
    else:
        upload = st.file_uploader("Document or code file", type=DOC_TYPES + CODE_TYPES,
                                  help="PDF, Word, Markdown, text, notebook or HTML with Python or PicoLisp "
                                       "code in it, or a .py / .l file.")
        if upload is not None:
            source = save_upload(upload)

if source is None:
    st.info("Upload a file or pick a sample to begin.", icon=":material/info:")
    st.stop()

# a different file clears the previous results
if st.session_state.get("source") != str(source):
    st.session_state.update(source=str(source), run_dir=None, log="")

with st.container(border=True):
    st.subheader(":material/code: 2. Code found")
    found = find_code(str(source), source.stat().st_mtime)
    st.markdown(f"**{found['summary'].splitlines()[0]}**")
    for note in found["skipped"]:
        st.caption(f":material/warning: {note}")
    if not found["programs"]:
        st.warning("No Python or PicoLisp code was found in this file. Scanned PDFs need OCR first.",
                   icon=":material/search_off:")
        st.stop()
    for i, program in enumerate(found["programs"], 1):
        where = f", page {program['page']}" if program["page"] else ""
        with st.expander(f"Program {i}: {program['language']}{where}", expanded=len(found["programs"]) <= 2):
            st.code(program["code"], language="python" if program["language"] == "python" else "lisp")
            for note in program["notes"]:
                st.caption(f"Repaired: {note}")

with st.container(border=True):
    st.subheader(":material/play_circle: 3. Test it")
    problems = []
    if not modules:
        problems.append("Choose at least one module in the sidebar.")
    if "test_generation" in modules and not strategies:
        problems.append("Choose at least one test strategy.")
    if "test_oracle" in modules and not oracles:
        problems.append("Choose at least one oracle.")
    for problem in problems:
        st.warning(problem, icon=":material/warning:")
    if st.button("Run tests", type="primary", icon=":material/play_arrow:", disabled=bool(problems)):
        command = [sys.executable, "-m", "mltest", "-s", str(source), "--output", str(WEB_RESULTS),
                   "--seed", str(int(seed)), "--budget", str(budget), "--examples", "1"]
        for module in modules:
            command += ["-m", module]
        if strategies:
            command += ["--strategies", ",".join(strategies)]
        if oracles:
            command += ["--oracles", ",".join(oracles)]
        if functions.strip():
            command += ["-f", ",".join(f.strip() for f in functions.split(",") if f.strip())]
        code, log = run_framework(command)
        match = re.search(r"Results written to (.+?) \(", log)
        st.session_state.log = log
        st.session_state.run_dir = str(ROOT / match.group(1)) if code == 0 and match else None
        if code != 0:
            st.code(log[-6000:], language=None)

run_dir = Path(st.session_state.run_dir) if st.session_state.get("run_dir") else None
if run_dir is None or not run_dir.exists():
    st.stop()

# ---------------------------------------------------------------------------- results
st.header("Results")
summary = read_csv(run_dir, "test_generation/strategy_summary.csv")
per_program = read_csv(run_dir, "test_generation/metrics.csv")
cases = read_csv(run_dir, "test_generation/test_cases.csv")
caught = read_csv(run_dir, "test_generation/caught_bugs.csv")
survivors = read_csv(run_dir, "test_generation/surviving_mutants.csv")
risk = read_csv(run_dir, "defect_prediction/external_code_predictions.csv")
models = read_csv(run_dir, "defect_prediction/metrics.csv")
oracle_metrics = read_csv(run_dir, "test_oracle/metrics.csv")
oracle_programs = read_csv(run_dir, "test_oracle/metrics_per_program.csv")
verdicts = read_csv(run_dir, "test_oracle/oracle_results.csv")

crashes = None
if cases is not None and "error" in cases:
    errors = cases[cases["error"].notna() & (cases["error"].astype(str).str.strip() != "")]
    if not errors.empty:
        crashes = (errors.assign(error_type=errors["error"].astype(str).str.split(":").str[0])
                   .groupby(["program", "error_type"], as_index=False)
                   .agg(example_input=("inputs", "first"), message=("error", "first"), times=("inputs", "size")))

risk_column = None
if risk is not None:
    probability_columns = [c for c in risk.columns if c.endswith("_probability")]
    risk_column = next((c for c in probability_columns if c.startswith("ensemble")), None) or \
        (probability_columns[0] if probability_columns else None)

with st.container(horizontal=True):
    if per_program is not None:
        st.metric("Functions tested", per_program["program"].nunique(), border=True)
    if summary is not None:
        # highest score; on a tie, the strategy that needed the fewest tests
        best = summary.sort_values(["mutation_score", "tests"], ascending=[False, True]).iloc[0]
        st.metric("Best mutation score", f"{best['mutation_score']:.0%}",
                  delta=f"{best['strategy']}, {best['tests']:.0f} tests", delta_color="off", border=True)
    if cases is not None:
        st.metric("Kinds of crash found", 0 if crashes is None else len(crashes), border=True,
                  help="Distinct (function, exception type) pairs raised by generated inputs.")
    if risk is not None and risk_column:
        top = risk.loc[risk[risk_column].idxmax()]
        st.metric("Riskiest function", top["function"], delta=f"risk {top[risk_column]:.2f}",
                  delta_color="off", border=True)
    if oracle_metrics is not None:
        best_oracle = oracle_metrics.loc[oracle_metrics["f1"].idxmax()]
        st.metric("Best oracle", best_oracle["oracle"], delta=f"F1 {best_oracle['f1']:.2f}",
                  delta_color="off", border=True)

tests_tab, debug_tab, risk_tab, oracle_tab, files_tab = st.tabs(
    [":material/science: Tests", ":material/bug_report: Debugging", ":material/warning: Defect risk",
     ":material/gavel: Oracles", ":material/folder: Files"])

with tests_tab:
    if summary is None:
        st.info("Test generation was not run.")
    else:
        st.subheader("Strategies compared")
        st.caption("Mutation score = share of planted bugs the tests caught. Higher is better.")
        left, right = st.columns(2)
        left.bar_chart(summary, x="strategy", y="mutation_score", y_label="mutation score", horizontal=False)
        right.bar_chart(summary, x="strategy", y="tests", y_label="tests kept")
        coverage = {c: st.column_config.ProgressColumn(c.replace("_", " "), **PERCENT)
                    for c in ("line_coverage", "branch_coverage", "boundary_coverage", "class_coverage",
                              "mutation_score")}
        st.dataframe(summary.drop(columns=["name"], errors="ignore"), hide_index=True,
                     column_config={**coverage, "tests": st.column_config.NumberColumn(format="%.1f"),
                                    "generation_time": st.column_config.NumberColumn("time (s)", format="%.3f")})
        st.subheader("Per function")
        st.dataframe(per_program.drop(columns=["name", "execution_time", "mutation_analysis_time"], errors="ignore"),
                     hide_index=True, column_config={**coverage, "generation_time": None})
        test_files = sorted((run_dir / "test_generation" / "generated_tests").glob("*.py"))
        if test_files:
            st.subheader("Generated pytest files")
            chosen = st.selectbox("Test file", test_files, format_func=lambda p: p.name)
            st.code(chosen.read_text(encoding="utf-8"), language="python")
            st.download_button("Download this test file", chosen.read_bytes(), file_name=chosen.name,
                               icon=":material/download:")

with debug_tab:
    if cases is None:
        st.info("Run test generation to get debugging information.")
    else:
        st.subheader(":material/error: Inputs that make the code crash")
        if crashes is None:
            st.success("No generated input made the code raise an exception.", icon=":material/check_circle:")
        else:
            st.caption("Check each one: an error for invalid input (for example ValueError) may be intended; "
                       "TypeError, ZeroDivisionError or IndexError usually point to a real bug.")
            st.dataframe(crashes, hide_index=True)

        st.subheader(":material/visibility_off: Changes no test could detect")
        if survivors is None or survivors.empty:
            st.success("Every planted bug was caught by at least one strategy.", icon=":material/check_circle:")
        else:
            undetected = (survivors.groupby(["program", "change"], as_index=False)
                          .agg(missed_by=("strategy", lambda s: ", ".join(sorted(set(s))))))
            st.caption("Either the change does not alter behaviour (an equivalent mutant, such as >= to > in a "
                       "maximum), or that line has behaviour no test checks. Look at these lines first.")
            st.dataframe(undetected, hide_index=True)

        if per_program is not None:
            gaps = per_program.groupby("program", as_index=False)[["line_coverage", "branch_coverage"]].max()
            gaps = gaps[(gaps["line_coverage"] < 1) | (gaps["branch_coverage"] < 1)]
            st.subheader(":material/route: Code never reached")
            if gaps.empty:
                st.success("Every line and branch was reached.", icon=":material/check_circle:")
            else:
                st.caption("Even the best strategy did not reach all of these functions. The code may be dead, "
                           "or need inputs outside the inferred range (pin them with a --spec file).")
                st.dataframe(gaps, hide_index=True, column_config={
                    c: st.column_config.ProgressColumn(c.replace("_", " "), **PERCENT)
                    for c in ("line_coverage", "branch_coverage")})

        if caught is not None and not caught.empty:
            st.subheader(":material/target: Which input reveals which bug")
            strategy = st.segmented_control("Strategy", sorted(caught["strategy"].unique()),
                                            default=sorted(caught["strategy"].unique())[0], key="caught_strategy")
            shown = caught[caught["strategy"] == strategy] if strategy else caught
            st.dataframe(shown.drop(columns=["mutant"], errors="ignore"), hide_index=True)

with risk_tab:
    if risk is None:
        st.info("Defect prediction was not run, or no functions could be measured.")
    else:
        st.subheader("Your functions ranked by defect risk")
        st.caption("Computed from McCabe (complexity) and Halstead (size) metrics. The score ranks functions; "
                   "it is not a calibrated chance of a bug.")
        ranked = risk.sort_values(risk_column, ascending=False)
        st.bar_chart(ranked, x="function", y=risk_column, y_label="risk", sort=f"-{risk_column}")
        shown_columns = ["function", "language", "loc", "v(g)", "branchCount", "total_Opnd"] + \
            [c for c in risk.columns if c.endswith("_probability")]
        st.dataframe(ranked[[c for c in shown_columns if c in ranked]], hide_index=True, column_config={
            c: st.column_config.ProgressColumn(c.replace("_probability", "").replace("_", " "), **PERCENT)
            for c in risk.columns if c.endswith("_probability")} | {
            "v(g)": st.column_config.NumberColumn("complexity v(g)", format="%d")})
    if models is not None:
        st.subheader("How good the models are")
        st.caption("Trained on NASA-style defect data. Judge by F1 and ROC-AUC: accuracy is misleading when "
                   "most modules are clean.")
        st.dataframe(models.drop(columns=["name"], errors="ignore"), hide_index=True,
                     column_config={c: st.column_config.ProgressColumn(c, **PERCENT)
                                    for c in ("accuracy", "precision", "recall", "f1", "roc_auc")})

with oracle_tab:
    if oracle_metrics is None:
        st.info("Test oracles were not run.")
    else:
        st.subheader("How well each oracle judged unseen bugs")
        st.caption("Precision: how often a FAIL was a real bug. Recall: share of bugs flagged. "
                   "False positive rate: correct runs wrongly flagged.")
        st.bar_chart(oracle_metrics, x="oracle", y="f1", y_label="F1")
        st.dataframe(oracle_metrics.drop(columns=["name", "train_time", "check_time"], errors="ignore"),
                     hide_index=True, column_config={c: st.column_config.ProgressColumn(c.replace("_", " "), **PERCENT)
                                                     for c in ("accuracy", "precision", "recall", "f1",
                                                               "false_positive_rate", "false_negative_rate",
                                                               "faults_detected")})
        if oracle_programs is not None:
            with st.expander("Per function"):
                st.dataframe(oracle_programs.drop(columns=["name"], errors="ignore"), hide_index=True)
        if verdicts is not None:
            st.subheader("Verdicts on buggy versions")
            programs = sorted(verdicts["program"].unique())
            program = st.selectbox("Function", programs, key="verdict_program")
            buggy = verdicts[(verdicts["program"] == program) & (verdicts["version"] != "original")]
            st.dataframe(buggy[["bug", "inputs", "output", "correct_output", "expected", "rule", "metamorphic",
                                "ml", "hybrid", "rule_reason"]].head(200), hide_index=True)

with files_tab:
    st.caption(f"Saved in `{run_dir.relative_to(ROOT)}`")
    st.download_button("Download all results (zip)", zip_folder(run_dir), file_name=f"{run_dir.name}.zip",
                       icon=":material/download:", type="primary")
    summary_file = run_dir / "summary.md"
    if summary_file.exists():
        with st.expander("summary.md", expanded=True):
            st.markdown(summary_file.read_text(encoding="utf-8"))
    with st.expander("Full log"):
        st.code(st.session_state.get("log", ""), language=None)
