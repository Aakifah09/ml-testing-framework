"""Terminal version of the upload page: choose a document or code file, see the code found,
explain what each function does, test it, and read a summary (tests, crashes, undetected bugs, defect risk, oracles).
Languages: Python, PicoLisp, Common Lisp (simple, translated to PicoLisp), Java, C, C++ and Prolog.

    python console_app.py                      # asks for a file
    python console_app.py path/to/file.pdf     # tests that file straight away
    python console_app.py --samples            # pick one of the test documents from a list
    add --details for the full technical log and raw tables
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

import pandas as pd

from mltest.programs.documents import extract_programs
from mltest.programs.external import extraction_folder

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results" / "console"
SAMPLES = sorted((ROOT / "examples" / "test_documents").glob("0*_*"))
SUPPORTED = {".pdf", ".docx", ".md", ".txt", ".ipynb", ".html", ".htm", ".py", ".l", ".java", ".c", ".h", ".cpp",
             ".cc", ".cxx", ".hpp", ".pl", ".pro", ".prolog", ".lisp", ".lsp", ".cl"}
pd.set_option("display.width", 160)
pd.set_option("display.max_colwidth", 60)


def heading(text: str) -> None:
    print("\n" + "=" * 78 + f"\n{text}\n" + "=" * 78)


def read_csv(run_dir: Path, name: str) -> pd.DataFrame | None:
    path = run_dir / name
    if not path.exists():
        return None
    try:
        return pd.read_csv(path)
    except pd.errors.EmptyDataError:   # e.g. no surviving mutants
        return None


def choose_file(argv: list[str]) -> Path | None:
    if argv and argv[0] != "--samples":
        return Path(argv[0]).expanduser()
    if argv and argv[0] == "--samples":
        for i, path in enumerate(SAMPLES, 1):
            print(f"  {i}. {path.name}")
        choice = input("Choose a number: ").strip()
        return SAMPLES[int(choice) - 1] if choice.isdigit() and 1 <= int(choice) <= len(SAMPLES) else None
    text = input("Path of the document or code file (or a number 1-8 for a test document): ").strip().strip('"')
    if text.isdigit() and 1 <= int(text) <= len(SAMPLES):
        return SAMPLES[int(text) - 1]
    return Path(text).expanduser() if text else None


def show_code(source: Path) -> bool:
    heading("1. Code found")
    if source.suffix.lower() in (".py", ".l"):
        print(f"{source.name}: source file\n")
        print(source.read_text(encoding="utf-8"))
        return True
    report = extract_programs(source, extraction_folder())
    print(report.summary())
    for program in report.programs:
        print(f"\n--- {program.language}, page {program.page} " + "-" * 40)
        print(program.code.rstrip())
    if not report.programs:
        print("\nNo Python or PicoLisp code was found. Scanned PDFs need OCR first.")
    return bool(report.programs)


def _kind_of(outputs: list) -> str:
    """A plain-words guess at what a function does, from the outputs it gave."""
    values = [o for o in outputs if o is not None]
    if not values:
        return "returns nothing (it only prints or changes something)"
    if all(isinstance(v, bool) for v in values):
        return "a yes/no check: it answers True or False"
    if all(isinstance(v, str) for v in values) and len(set(values)) <= max(2, len(values) // 2):
        labels = ", ".join(repr(v) for v in dict.fromkeys(values))
        return f"sorts its input into categories: {labels}"
    if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in values):
        return "a calculation: it works out a number"
    if all(isinstance(v, (list, tuple)) for v in values):
        return "builds and returns a list"
    if all(isinstance(v, str) for v in values):
        return "builds and returns text"
    return "returns different kinds of values"


def bug_line(program, inputs) -> str | None:
    """Re-run a crashing input on the original Python function and return 'file, line N: code'."""
    import copy, inspect, traceback
    func = getattr(program.spec, "func", None)
    if program.language.lower() != "python" or func is None:
        return None
    try:
        func(*copy.deepcopy(tuple(inputs)))
    except Exception as exc:
        frames = [f for f in traceback.extract_tb(exc.__traceback__) if f.filename == func.__code__.co_filename]
        if not frames:
            return None
        frame = frames[-1]
        code = (frame.line or "").strip()
        if not code:
            try:
                lines, start = inspect.getsourcelines(func)
                code = lines[frame.lineno - start].strip()
            except (OSError, IndexError):
                code = "?"
        return f"{Path(frame.filename).name}, line {frame.lineno}:  {code}"
    return None


def understand(source: Path, show_heading: bool = True) -> dict:
    """Explain each function by running it once per equivalence class (input group)."""
    import random
    from mltest.programs.external import load_programs

    if show_heading:
        heading("2. Understanding the code (inputs, input groups, behaviour)")
    programs = {}
    for program in load_programs([str(source)]):
        programs[program.spec.name] = program
        spec = program.spec
        rng = random.Random(42)
        print(f"\n### {spec.name}  [{program.language}]")
        print("  Inputs:      " + "; ".join(p.describe() for p in spec.params))
        rows, outputs = [], []
        for cls in program.partition.classes:
            if cls.param is None:
                continue
            try:
                inputs = program.partition.make_input(rng, [cls])
                result = program.run(inputs)
            except Exception as exc:          # a class that cannot be built or run
                rows.append((cls.description, "?", f"could not run: {exc.__class__.__name__}"))
                continue
            shown = ", ".join(repr(v) for v in inputs)
            if result.error:
                rows.append((cls.description, shown, f"CRASH  {result.error.split(chr(10))[0][:60]}"))
                where = bug_line(program, inputs)
                if where:
                    rows.append(("", "", f"   bug at {where}"))
            else:
                outputs.append(result.output)
                rows.append((cls.description, shown, repr(result.output)[:60]))
        print(f"  What it is:  {_kind_of(outputs)}")
        groups = sum(1 for r in rows if r[0])
        print(f"  Behaviour, worked out by running one input from each of its {groups} input groups:")
        width = max((len(r[0]) for r in rows), default=10)
        for group, example, outcome in rows:
            if group:
                print(f"    {group:<{width}}  e.g. {example:<18} -> {outcome}")
            else:
                print(f"    {'':<{width}}       {'':<18}    {outcome.strip()}")
        crashes = [r for r in rows if r[2].startswith("CRASH")]
        if crashes:
            print(f"  Possible bugs: {len(crashes)} input group(s) make it crash (details in the results below).")
    return programs


DETAILS = False      # --details: full live log and the raw tables

STEPS = {"test_generation": "Step 1 of 3: making test inputs, and planting small bugs to see if the tests catch them",
         "defect_prediction": "Step 2 of 3: training the ML model that guesses which code is risky",
         "test_oracle": "Step 3 of 3: training the judges (oracles) that decide right or wrong"}

ERRORS = {"ZeroDivisionError": ("it divides by zero", True), "IndexError": ("it reads past the end of a list", True),
          "TypeError": ("it uses the wrong kind of value", True), "KeyError": ("it looks up a missing key", True),
          "AttributeError": ("it uses something that does not exist", True),
          "RecursionError": ("it keeps calling itself and never stops", True),
          "StepLimitExceeded": ("it runs forever (infinite loop)", True),
          "ValueError": ("it refuses the input (often done on purpose)", False)}

METHODS = {"random": "Random inputs", "equivalence": "One test per input group", "search": "Searching for edge cases",
           "ml": "ML-guided (smart)"}


def run(source: Path) -> Path | None:
    heading("3. Testing (about 30-60 seconds)" if not DETAILS else "3. Running the framework (live log)")
    command = [sys.executable, "-m", "mltest", "-s", str(source), "--output", str(RESULTS), "--examples", "1"]
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1", PYTHONWARNINGS="ignore")
    process = subprocess.Popen(command, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               text=True, encoding="utf-8", errors="replace")
    log = []
    for line in process.stdout:
        log.append(line)
        if DETAILS:
            print(line, end="")
            continue
        m = re.match(r"\[(\w+)\] pipeline (started|finished in ([\d.]+)s)", line)
        if m and m.group(1) in STEPS:
            print(f"  {STEPS[m.group(1)]} ..." if m.group(2) == "started" else f"      done in {m.group(3)} s")
    if process.wait() != 0:
        print("".join(log[-15:]) + "\nThe run failed (see above).")
        return None
    match = re.search(r"Results written to (.+?) \(", "".join(log))
    return ROOT / match.group(1) if match else None


def summary(run_dir: Path, programs: dict | None = None, title: str = "4. Results in plain words") -> None:
    import ast
    heading(title)
    strategies = read_csv(run_dir, "test_generation/strategy_summary.csv")
    cases = read_csv(run_dir, "test_generation/test_cases.csv")
    survivors = read_csv(run_dir, "test_generation/surviving_mutants.csv")
    risk = read_csv(run_dir, "defect_prediction/external_code_predictions.csv")
    oracles = read_csv(run_dir, "test_oracle/metrics.csv")

    # A. how well did the tests work
    if strategies is not None:
        n_funcs = len(programs) if programs else "the"
        print(f"\nA. HOW GOOD ARE THE TESTS?  (we planted small bugs in {n_funcs} functions to check)")
        for r in strategies.itertuples(index=False):
            print(f"   {METHODS.get(r.strategy, r.strategy):<27} {round(r.tests):>4} tests  ->  "
                  f"caught {r.mutation_score * 100:.0f}% of the planted bugs")
        best = strategies.sort_values(["mutation_score", "tests"], ascending=[False, True]).iloc[0]
        print(f"   Best: {METHODS.get(best.strategy, best.strategy)}, it catches the most bugs with the fewest tests.")

    # B. bugs found
    print("\nB. BUGS FOUND  (inputs that make the code crash)")
    errors = None if cases is None else cases[cases["error"].notna() & (cases["error"].astype(str).str.strip() != "")]
    if errors is None or errors.empty:
        print("   None. No test made the code crash.")
    else:
        crashes = (errors.assign(error_type=errors["error"].astype(str).str.split(":").str[0])
                   .groupby(["program", "error_type"], as_index=False).agg(example_input=("inputs", "first")))
        for i, row in enumerate(crashes.itertuples(), 1):
            meaning, real = ERRORS.get(row.error_type, ("it stops with an error", True))
            call = f"{row.program}{str(row.example_input).replace(',)', ')')}"
            program = (programs or {}).get(row.program)
            try:
                where = bug_line(program, ast.literal_eval(row.example_input)) if program else None
            except (ValueError, SyntaxError):
                where = None
            print(f"   {i}. {call} crashes: {meaning}  ({row.error_type})")
            print(f"      {'REAL BUG, fix it' if real else 'Probably on purpose (bad input is rejected)'}"
                  + (f"   ->  {where}" if where else ""))

    # C. weak spots
    print("\nC. WEAK SPOTS  (planted bugs that NO test noticed)")
    if survivors is None or survivors.empty:
        print("   None. Every planted bug was caught.")
    else:
        for r in survivors.drop_duplicates(["program", "change"]).itertuples(index=False):
            print(f"   {r.program}: {r.change}   (add a test for this, or the change makes no difference)")

    # D. which function to check first
    if risk is not None:
        column = next((c for c in risk.columns if c.startswith("ensemble") and c.endswith("_probability")), None) \
            or next(c for c in risk.columns if c.endswith("_probability"))
        crashed = set() if errors is None else set(errors["program"])
        print("\nD. WHICH FUNCTION TO CHECK FIRST  (the ML model's guess from code size and branches)")
        for rank, row in enumerate(risk.sort_values(column, ascending=False).itertuples(index=False), 1):
            p = getattr(row, column)
            level = "HIGH" if p >= 0.5 else "MEDIUM" if p >= 0.25 else "LOW"
            lines, paths = int(row.loc), int(row[risk.columns.get_loc("v(g)")])
            size = "long" if lines > 30 else "medium" if lines > 12 else "short"
            note = "  <- also crashed in the tests" if row.function in crashed else ""
            print(f"   {rank}. {row.function:<18} {level:<7} risk  ({size}, {lines} lines, {paths} "
                  f"path{'s' if paths != 1 else ''}){note}")

    # E. judges
    if oracles is not None:
        print("\nE. THE JUDGES  (oracles: decide if an answer is right WITHOUT knowing the correct answer)")
        names = {"rule": "Rule judge", "metamorphic": "Metamorphic judge", "ml": "ML judge", "hybrid": "Hybrid (vote)"}
        for r in oracles.sort_values("f1", ascending=False).itertuples(index=False):
            print(f"   {names.get(r.oracle, r.oracle):<18} catches {r.recall * 100:3.0f} of 100 wrong answers, "
                  f"false alarm on {r.false_positive_rate * 100:.0f} of 100 right ones")
        best = oracles.sort_values("f1", ascending=False).iloc[0]
        print(f"   Best: {names.get(best.oracle, best.oracle)}.")

    if DETAILS:
        per_function = read_csv(run_dir, "test_generation/metrics.csv")
        heading("Raw tables (--details)")
        for title, df in (("strategies", strategies), ("per function", per_function), ("oracles", oracles)):
            if df is not None:
                print(f"\n{title}:\n" + df.round(3).to_string(index=False))
    print(f"\nAll files (tests, CSVs, summary): {run_dir}")
    if not DETAILS:
        print("For the full technical log and tables, add --details to the command.")


def main(argv: list[str]) -> int:
    global DETAILS
    DETAILS = "--details" in argv
    argv = [a for a in argv if a != "--details"]
    source = choose_file(argv)
    if source is None or not source.exists():
        print("File not found.")
        return 1
    if source.suffix.lower() not in SUPPORTED:
        print(f"Unsupported file type. Use one of: {', '.join(sorted(SUPPORTED))}")
        return 1
    import multilang
    blocks = multilang.find_code(source)
    if any(b.language in multilang.POLYGLOT or b.language == "commonlisp" for b in blocks):
        return multi_language(source, blocks, ask=not argv)
    if not show_code(source):
        return 1
    programs = understand(source)
    if argv or input("\nRun the tests? [Y/n] ").strip().lower() in ("", "y", "yes"):
        run_dir = run(source)
        if run_dir is None:
            return 1
        summary(run_dir, programs)
    return 0


# ============================================================================ Java, C, C++, Prolog, Common Lisp
def multi_language(source: Path, blocks: list, ask: bool) -> int:
    """Documents or files with Java, C, C++, Prolog or Common Lisp code (Python and PicoLisp parts too)."""
    import time
    import multilang
    from mltest.programs.polyglot import engine, languages as L, runner

    stamp = time.strftime("%Y%m%d_%H%M%S")
    folder = RESULTS / f"multilang_{stamp}"
    multilang.save(blocks, folder / "code")
    heading("1. Code found")
    print(f"{source.name}: {len(blocks)} program(s) in "
          + ", ".join(sorted({L.LANG_NAMES[b.language] for b in blocks})))
    for b in blocks:
        note = "  (Common Lisp, translated to PicoLisp)" if b.language == "commonlisp" else ""
        print(f"\n--- {L.LANG_NAMES[b.language]} -> {b.path.relative_to(ROOT)}{note} " + "-" * 20)
        print(b.code.rstrip())

    framework_files = [b.path for b in blocks if b.language in multilang.FRAMEWORK]
    poly = [b for b in blocks if b.language in multilang.POLYGLOT]
    funcs = []
    for b in poly:
        text = b.path.read_text(encoding="utf-8")
        for f in L.parse(text, b.language):
            f.source_name = b.path.name
            funcs.append(f)

    heading("2. Understanding the code (inputs, input groups, behaviour)")
    programs = {}
    for path in framework_files:                       # Python / PicoLisp: the framework's understanding step
        programs.update(understand(path, show_heading=False))
    reports = []
    for f in funcs:
        lang = L.LANG_NAMES[f.language]
        print(f"\n### {f.name}  [{lang}]  ({f.source_name}, line {f.line})")
        if f.skipped:
            print(f"  Not tested: {f.skipped}.")
            continue
        if not runner.available(f.language):
            print(f"  Not tested: no {lang} compiler found on this computer.")
            continue
        print("  Inputs:      " + "; ".join(f"{p.name}: {_describe_param(f, p)}" for p in f.params
                                            if p.name not in f.size_params.values()))
        if f.size_params:
            print("               (" + ", ".join(f"{s} = length of {a}" for a, s in f.size_params.items()) + ")")
        print("  Running it once per input group, and with small planted bugs ...", flush=True)
        rep = engine.analyse(f, folder / "work" / f"{f.language}_{f.name}")
        reports.append(rep)
        if rep.error:
            print(f"  Could not test it: {rep.error}")
            continue
        print(f"  What it is:  {rep.kind}")
        print(f"  Behaviour, worked out by running one input from each of its {len(rep.rows)} input groups:")
        width = max((len(r[0]) for r in rep.rows), default=10)
        for group, example, outcome, where in rep.rows:
            print(f"    {group:<{width}}  e.g. {example:<18} -> {outcome}")
            if where:
                print(f"    {'':<{width}}       {'':<18}    bug at {where}")
        crashes = [r for r in rep.rows if r[2].startswith("CRASH")]
        if crashes:
            print(f"  Possible bugs: {len(crashes)} input group(s) make it crash (details in the results below).")

    run_dir = None
    if framework_files and (not ask or input("\nRun the tests? [Y/n] ").strip().lower() in ("", "y", "yes")):
        run_dir = run_many(framework_files)
    heading("4. Results in plain words" if not framework_files else "4. Results: Java / C / C++ / Prolog")
    good = [r for r in reports if not r.error]
    if good:
        _poly_summary(good, folder)
    elif not framework_files:
        print("   No Java, C, C++ or Prolog function could be tested.")
    if run_dir is not None:
        summary(run_dir, programs, "5. Results: Python / PicoLisp / Lisp")
    print(f"\nExtracted code and test files: {folder}")
    return 0


def _describe_param(f, p) -> str:
    from mltest.programs.polyglot import engine
    if p.type == "int":
        lo, hi = engine.domain(f, p)
        return f"whole number in [{lo}, {hi}]"
    return {"float": "decimal number in [-20, 20]", "bool": "true or false", "char": "one character",
            "str": "text of length 0-8", "int[]": "list of 0-8 whole numbers in [-20, 20]",
            "float[]": "list of 0-8 decimal numbers"}.get(p.type, p.type)


def run_many(files: list[Path]) -> Path | None:
    """Run the framework on several extracted Python / PicoLisp files."""
    heading("3. Testing the Python / PicoLisp code (about 30-60 seconds)")
    command = [sys.executable, "-m", "mltest", "--output", str(RESULTS), "--examples", "1"]
    for f in files:
        command += ["-s", str(f)]
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1", PYTHONWARNINGS="ignore")
    process = subprocess.Popen(command, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               text=True, encoding="utf-8", errors="replace")
    log = []
    for line in process.stdout:
        log.append(line)
        m = re.match(r"\[(\w+)\] pipeline (started|finished in ([\d.]+)s)", line)
        if DETAILS:
            print(line, end="")
        elif m and m.group(1) in STEPS:
            print(f"  {STEPS[m.group(1)]} ..." if m.group(2) == "started" else f"      done in {m.group(3)} s")
    if process.wait() != 0:
        print("".join(log[-15:]) + "\nThe run failed (see above).")
        return None
    match = re.search(r"Results written to (.+?) \(", "".join(log))
    return ROOT / match.group(1) if match else None


def _poly_summary(reports: list, folder: Path) -> None:
    from mltest.programs.polyglot import engine, languages as L
    print(f"\nA. HOW GOOD ARE THE TESTS?  (small planted bugs in {len(reports)} function(s))")
    totals = {}
    for r in reports:
        for name, (tests, score) in r.strategies.items():
            t = totals.setdefault(name, [0, 0.0, 0])
            t[0] += tests
            t[1] += score
            t[2] += 1
    for name, (tests, score, n) in totals.items():
        print(f"   {METHODS.get(name, name):<27} {round(tests / n):>4} tests  ->  caught {score / n * 100:.0f}% "
              "of the planted bugs")
    if totals:
        best = min(totals.items(), key=lambda kv: (-kv[1][1] / kv[1][2], kv[1][0] / kv[1][2]))[0]
        print(f"   Best: {METHODS.get(best, best)}, it catches the most bugs with the fewest tests.")
    print("   Per function:")
    for r in reports:
        parts = ", ".join(f"{METHODS.get(k, k).split(' (')[0]} {v[1] * 100:.0f}% ({v[0]})" for k, v in r.strategies.items())
        print(f"     {r.func.name:<16} [{L.LANG_NAMES[r.func.language]}]  {r.n_mutants} planted bugs:  {parts}")

    print("\nB. BUGS FOUND  (inputs that make the code crash)")
    k = 0
    for r in reports:
        for shown, err, meaning, where, real in r.crashes:
            k += 1
            print(f"   {k}. {r.func.name}({shown}) crashes: {meaning}  ({err})  [{L.LANG_NAMES[r.func.language]}]")
            print(f"      {'REAL BUG, fix it' if real else 'Probably on purpose (bad input is rejected)'}"
                  + (f"   ->  {r.func.source_name}, {where}" if where else ""))
    if not k:
        print("   None. No test made the code crash.")

    print("\nC. WEAK SPOTS  (planted bugs that NO test noticed)")
    weak = [(r.func.name, s) for r in reports for s in r.survivors]
    for name, s in weak[:12]:
        print(f"   {name}: {s}   (add a test for this, or the change makes no difference)")
    if not weak:
        print("   None. Every planted bug was caught.")

    print("\nD. WHICH FUNCTION TO CHECK FIRST  (the ML model's guess from code size and branches)")
    try:
        risks = engine.defect_risk([r.metrics for r in reports])
    except Exception as exc:                          # risk is a guide only; never stop the report
        risks = [None] * len(reports)
        print(f"   (risk model unavailable: {exc})")
    crashed = {r.func.name for r in reports if r.crashes}
    ranked = sorted(zip(reports, risks), key=lambda x: -(x[1] or 0))
    for rank, (r, p) in enumerate(ranked, 1):
        level = "?" if p is None else "HIGH" if p >= 0.5 else "MEDIUM" if p >= 0.25 else "LOW"
        lines, paths = int(r.metrics["lOCode"]), int(r.metrics["v(g)"])
        size = "long" if lines > 30 else "medium" if lines > 12 else "short"
        note = "  <- also crashed in the tests" if r.func.name in crashed else ""
        print(f"   {rank}. {r.func.name:<18} {level:<7} risk  ({size}, {lines} lines, {paths} "
              f"path{'s' if paths != 1 else ''}){note}")

    print("\nE. THE JUDGES  (oracles: decide if an answer is right WITHOUT knowing the correct answer)")
    agg = {"rule": [0, 0, 0, 0], "metamorphic": [0, 0, 0, 0], "hybrid": [0, 0, 0, 0]}
    for r in reports:
        for name in agg:
            agg[name] = [a + b for a, b in zip(agg[name], r.oracles.get(name, [0, 0, 0, 0]))]
    names = {"rule": "Rule judge", "metamorphic": "Metamorphic judge", "hybrid": "Hybrid (either)"}
    for name, (tp, fp, fn, tn) in sorted(agg.items(), key=lambda kv: -kv[1][0]):
        rec = tp / (tp + fn) * 100 if tp + fn else 0
        fpr = fp / (fp + tn) * 100 if fp + tn else 0
        print(f"   {names[name]:<18} catches {rec:3.0f} of 100 wrong answers, false alarm on {fpr:.0f} of 100 right ones")
    rel = sorted({x for r in reports for x in r.oracles.get("_relations", [])})
    if rel:
        print(f"   Relations learned: {', '.join(rel)} (the output must not change)")
    # test cases file
    import csv
    with open(folder / "test_cases.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["language", "function", "inputs", "output", "error", "line"])
        for r in reports:
            for shown, o in r.cases:
                w.writerow([r.func.language, r.func.name, shown, o.value, o.error, o.line])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
