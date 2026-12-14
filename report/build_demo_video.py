"""Builds a narrated demo video of the project: a code walkthrough (every main file, its key code and the
design pattern it implements) followed by a live demo of the testing workbench.

    python web_app.py --no-browser          # the workbench must be running (http://127.0.0.1:8765)
    python report/build_demo_video.py       # -> report/demo/ML_Testing_Demo.mp4

Needs: playwright (drives Microsoft Edge and records it), the Windows speech voices (System.Speech)
and imageio-ffmpeg (joins video and narration). Code on the slides is read from the real files.
"""
from __future__ import annotations

import html
import json
import re
import subprocess
import sys
import time
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "report" / "demo"
WORK = OUT / "work"
APP = "http://127.0.0.1:8765"
VOICE = "Microsoft Zira Desktop"
RATE = 22050
W, H = 1280, 720

# ============================================================================ script
# A slide: (title, pattern badge, file, anchor regex, number of lines, highlighted line offsets, bullets, narration)
SLIDES = [
    ("Design Patterns for ML-Based Automated Software Testing", "Overview", None, None, 0, [],
     ["Generates tests, predicts defect-prone code, judges outputs with oracles",
      "Python, Java, C and C++, as files or inside PDF / Word documents",
      "Built from Singleton, Factory, Strategy, Decorator, Observer, Adapter, Template Method and Ensemble",
      "Part 1: the code, file by file.   Part 2: the testing workbench, live"],
     "Welcome. This video explains the ML based automated software testing framework. It generates test cases, "
     "predicts which functions are likely to contain bugs, and decides whether outputs are correct using test oracles. "
     "It works on Python, Java, C and C plus plus code, either as source files or inside PDF and Word documents. "
     "First we walk through the code file by file and see which design pattern each part uses. "
     "Then we use the testing workbench live."),
    ("How the pieces fit", "Architecture", None, None, 0, [],
     ["mltest/__main__.py, app.py: entry point and framework",
      "mltest/core/: config (Singleton), factory, pipeline, observer, decorators",
      "mltest/modules/: test_generation, defect_prediction, test_oracle",
      "mltest/programs/: inference, partition, adapter, mutation, documents, polyglot",
      "mltest/models/, mltest/data/: model adapters, ensemble, data loaders",
      "webapp/, web_app.py, console_app.py: the user interfaces"],
     "Here is the folder layout. The core folder holds the design pattern infrastructure: configuration, factories, "
     "the pipeline, observers and decorators. The modules folder holds the three testing modules: test generation, "
     "defect prediction and the test oracle. The programs folder understands the code under test: it infers input "
     "types, builds equivalence classes, runs code with tracing and plants bugs. Models and data hold the machine "
     "learning models and data sets. Finally the web app and the console app are the user interfaces."),
    ("Entry point: python -m mltest", "Command line", "mltest/__main__.py", r"^def main\(", 29, [16, 17, 22, 23],
     ["parse_args reads flags such as --source, --modules, --seed",
      "configure() fills the AppConfig Singleton",
      "TestingFramework(config).run() runs every module",
      "Results: CSVs, pytest files, events.json, run.log, summary.md"],
     "Everything starts in the main function of the main module. It parses the command line flags, for example "
     "the source files to test, and stores them in the configuration object. Then it creates the testing framework "
     "and calls run. When the run finishes, it prints the results folder, which contains CSV reports, generated "
     "pytest files, an event log and a readable summary."),
    ("AppConfig and ModelManager", "Singleton", "mltest/core/config.py", r"^class SingletonMeta", 17, [6, 7, 8, 9],
     ["A metaclass intercepts object creation",
      "The first call builds the object, every later call returns the same one",
      "A lock makes it thread safe",
      "Why: one shared configuration and seed; models trained once and reused"],
     "The Singleton pattern lives in config dot p y. Singleton meta is a metaclass: when you write AppConfig with "
     "brackets, its call method runs first. If no instance exists yet it creates one, otherwise it returns the "
     "existing instance, under a lock so threads cannot create two. AppConfig and ModelManager use it, so every module "
     "sees the same settings and random seed, and a trained model is stored once and reused."),
    ("Factories with a registry", "Factory", "mltest/core/factory.py", r"^class Factory", 48, [16, 17, 18, 33, 34, 35, 36],
     ["@Factory.register('name') adds a class to the registry",
      "Factory.create('name', **params) builds it from a string",
      "One factory per family: modules, models, strategies, oracles, observers, decorators",
      "Why: new strategies plug in without changing the code that uses them"],
     "The Factory pattern is in factory dot p y. Each family of objects, such as models, test strategies or oracles, "
     "has its own factory with a registry. A class registers itself with a decorator and a short name. Later, "
     "create with that name builds it. So the configuration can simply say random forest or metamorphic, and adding a "
     "new strategy means writing one class and registering it, with no change anywhere else."),
    ("Pipeline: Load, Preprocess, Execute, Evaluate, Report", "Pipeline + Subject", "mltest/core/pipeline.py",
     r"^class Pipeline\(Subject", 29, [14, 17, 20, 22, 26, 27],
     ["A pipeline is an ordered list of stages",
      "run() passes one context dictionary from stage to stage",
      "It is also a Subject: it announces every start, finish and failure",
      "Why: every module runs the same five stages in the same way"],
     "The pipeline runs a list of stages in order, passing a shared context dictionary from one stage to the next. "
     "Pipeline extends Subject, so before and after every stage it calls notify, announcing pipeline started, "
     "stage started, stage finished or stage failed. Each testing module runs as five stages: load, preprocess, "
     "execute, evaluate and report."),
    ("Observers watch the pipeline", "Observer", "mltest/core/observer.py", r"^class Subject", 36, [6, 7, 17, 18, 19, 20],
     ["Subject keeps a list of observers and notifies each one",
      "ConsoleObserver prints progress; ReportObserver records events.json",
      "MLflowObserver can log runs to MLflow",
      "Why: the pipeline never knows who is listening (loose coupling)"],
     "The Observer pattern is in observer dot p y. A subject keeps a list of observers. Notify builds an event and "
     "calls update on each observer. The console observer prints progress, the report observer saves every event "
     "to events dot json, and an optional observer logs to ML flow. The pipeline does not know who is listening, so "
     "we can add a new kind of output without touching the pipeline. The web app uses this progress output too."),
    ("Logging and timing around stages", "Decorator", "mltest/core/decorators.py", r"^class StageDecorator", 50,
     [1, 2, 12, 13, 37, 38, 39, 40, 41, 42, 47, 48, 49],
     ["A decorator wraps a stage and has the same run() interface",
      "TimingDecorator measures how long the inner stage takes",
      "LoggingDecorator logs start, end and errors",
      "Why: add behaviour without editing any stage; stack them freely"],
     "The Decorator pattern is in decorators dot p y. A stage decorator wraps another stage and offers the same run "
     "method. The timing decorator starts a timer, calls the inner stage, then records the time. The logging "
     "decorator writes start and end messages. Because they share the stage interface, they can be stacked, and the "
     "decorate function wraps every stage with the decorators named in the configuration."),
    ("Putting it together", "Framework", "mltest/app.py", r"^def build_pipeline", 32, [1, 2, 3, 4, 22, 23, 24, 25, 26],
     ["build_pipeline: module.stages() wrapped by decorators",
      "run(): ModuleFactory.create(name) for each module",
      "observers attached, pipeline.run(), summary.md written",
      "All the patterns meet here"],
     "app dot p y joins the patterns. Build pipeline takes a testing module, binds it to a new pipeline, and adds "
     "each of its stages wrapped by the configured decorators. The run method loops over the module names, creates "
     "each module through the module factory, attaches the observers and runs the pipeline. At the end it writes "
     "the summary file. Singleton, Factory, Decorator and Observer all meet in these few lines."),
    ("Every module has the same five steps", "Template Method", "mltest/modules/base.py", r"^class TestingModule", 48,
     [31, 32, 34, 35, 37, 38, 40, 41, 43, 44, 46, 47],
     ["TestingModule is an abstract base class",
      "stages() turns load .. report into pipeline stages",
      "Subclasses fill in the five abstract methods",
      "test_generation, defect_prediction and test_oracle all follow it"],
     "base dot p y defines testing module, an abstract class with five abstract methods: load, preprocess, execute, "
     "evaluate and report. Its stages method turns them into pipeline stages in that fixed order. This is the "
     "Template Method idea: the skeleton is fixed and each module fills in the steps. The three testing modules, "
     "test generation, defect prediction and test oracle, are all subclasses."),
    ("Understanding the code: specification inference", "Inference", "mltest/programs/inference.py",
     r"    def visit_Compare", 24, [0, 1, 2, 3],
     ["Walks the function's syntax tree (AST)",
      "x < 10 means x is a number with a boundary at 10",
      "x % 3 gives a divisor; s.upper() means a string; len(xs) a list",
      "Result: types, ranges and boundaries, with no specification written"],
     "Before testing, the framework must know what inputs make sense. inference dot p y walks the syntax tree of "
     "each function. Here, visit compare looks at comparisons: if the code says score less than 90, score is a "
     "number and 90 is a boundary. Modulo gives divisors, string methods mean text, and len means a list. "
     "So the framework infers parameter types, ranges and boundaries without anyone writing a specification."),
    ("Equivalence class partitioning", "ECP", "mltest/programs/partition.py", r"^def _numeric_classes", 50,
     [3, 28, 29, 30, 31, 32, 34, 37, 42, 45],
     ["For each boundary c: classes x < c, x = c, x > c",
      "Divisors give 'divisible by m' classes; strings and lists get empty / one / many",
      "each_choice() builds one input per class",
      "Why: one test per class instead of hundreds of random tests"],
     "partition dot p y turns those facts into equivalence classes. For each numeric boundary it creates the class "
     "below the boundary, the boundary value itself, and the class above it. Divisors give divisible and not "
     "divisible classes, and strings and lists get empty, single and many element classes. One input from each class "
     "covers every distinct behaviour, which is why this strategy needs about twenty times fewer tests than random."),
    ("Running code with tracing", "Adapter", "mltest/programs/adapter.py", r"    def run\(self, inputs: tuple\)", 40,
     [0, 7, 8, 9, 21, 22],
     ["ProgramAdapter gives any Python function one interface: run(inputs)",
      "sys.settrace records the lines and branches executed",
      "A step limit stops infinite loops in buggy versions",
      "Returns ExecutionResult: output or error, lines, branches"],
     "adapter dot p y is the Adapter pattern for programs under test. It turns a plain Python function into an "
     "object with one run method. Run installs a trace function that records every line and branch executed, so we "
     "can measure coverage, and counts steps so that a buggy version with an infinite loop is stopped. The result "
     "holds the output or the error together with the lines and branches covered."),
    ("Mutation analysis: planting bugs", "Mutation", "mltest/programs/mutation.py", r"^class _Mutator", 60,
     [36, 37, 38, 39, 40, 41, 56, 57, 58, 59],
     ["Each mutant changes exactly one operator or constant",
      "< becomes <= or >;  + becomes -;  and becomes or;  4 becomes 5",
      "A test suite kills a mutant when some test behaves differently",
      "Mutation score = killed / total: how strong the tests are"],
     "mutation dot p y plants bugs. The mutator walks the syntax tree and offers one small change at a time: less "
     "than becomes less than or equal, plus becomes minus, and becomes or, or a constant goes up by one. Each "
     "change gives one mutant. If some test behaves differently on the mutant, the mutant is killed. The share of "
     "killed mutants is the mutation score, our main measure of how strong a test suite is."),
    ("Four test generation strategies", "Strategy", "mltest/modules/test_generation/strategies.py",
     r"^        spent = warmup", 21, [8, 9, 10, 11, 13, 14, 15, 16],
     ["random, equivalence, search and ml share one generate() interface",
      "ML-guided: a model learns which inputs reach which paths",
      "It picks inputs it is unsure about or that reach rare paths",
      "Why Strategy: swap the algorithm with one config value"],
     "Test generation uses the Strategy pattern. Random, equivalence class, search based and machine learning "
     "strategies all implement the same generate method, so the module can use any of them. The machine learning "
     "strategy, shown here, is active learning. It trains a classifier, created through the model factory, to "
     "predict which path an input will take. From a pool of candidates it runs those with the highest uncertainty "
     "and rarity, so every test teaches it something new."),
    ("One interface for every model", "Adapter + Factory", "mltest/models/catalog.py",
     r'^@ModelFactory.register\("decision_tree"\)', 46, [0, 1, 13, 14, 35, 36, 41, 42],
     ["SklearnAdapter and PyTorchAdapter: fit, predict, predict_proba",
      "catalog.py registers decision tree, SVM, random forest, logistic regression, naive Bayes, kNN, neural nets",
      "ModelFactory.create_model('random_forest')",
      "Why: the rest of the code never depends on a library"],
     "Models use two patterns together. adapters dot p y wraps scikit learn and PyTorch models behind one interface "
     "of fit, predict and predict proba. catalog dot p y registers every model with the model factory under a short "
     "name: decision tree, support vector machine, random forest, logistic regression, naive Bayes, k nearest "
     "neighbours and neural networks. Any other part of the framework asks for a model by name."),
    ("Defect prediction: soft-voting ensemble", "Ensemble", "mltest/models/ensemble.py", r"    def predict_proba", 15,
     [1, 2, 3],
     ["Inputs: LOC, McCabe v(g), Halstead volume, effort ... per function",
      "Soft voting: average the members' probabilities of 'buggy'",
      "Hard voting: count the members' yes / no votes",
      "Result: a risk ranking, ROC-AUC 0.78 on held-out data"],
     "Defect prediction combines several models in an ensemble. Each function is described by code metrics: lines "
     "of code, McCabe cyclomatic complexity and the Halstead measures. With soft voting, predict proba stacks every "
     "member's probability that the function is buggy and averages them. Hard voting would only count yes or no "
     "votes and lose the confidence. The averaged probability ranks functions by risk, with an ROC AUC of 0 point 7 8."),
    ("Code metrics", "Metrics", "mltest/programs/metrics.py", r"^def _halstead", 30, [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
     ["Halstead: n1, n2 distinct operators / operands; N1, N2 totals",
      "volume = N log2 n;  difficulty = n1/2 x N2/n2;  effort = D x V",
      "McCabe v(g) = decisions + 1",
      "Same columns as the NASA defect data the models learn from"],
     "metrics dot p y computes those features. Halstead counts distinct and total operators and operands, then derives "
     "volume, difficulty, effort and an estimate of bugs. McCabe complexity counts the decision points plus one. "
     "The columns match the NASA style defect data the ensemble is trained on, so the trained model can score any "
     "new function."),
    ("Test oracles: is the answer right?", "Strategy + Ensemble", "mltest/modules/test_oracle/strategies.py",
     r'^@OracleStrategyFactory.register\("hybrid"\)', 38, [24, 25, 26, 27, 28, 29, 30, 31],
     ["Rule oracle: rules mined from runs and the spec (output never negative ...)",
      "Metamorphic oracle: relations between runs (f(x) = f(shuffled x) ...)",
      "ML oracle: an anomaly model of normal input / output pairs",
      "Hybrid: members vote; ties count as FAIL"],
     "Oracles decide pass or fail without a known answer. There are four strategies. The rule oracle checks rules "
     "mined from runs or from a written specification. The metamorphic oracle checks relations between two runs, for "
     "example shuffling the input must not change the result. The machine learning oracle flags unusual outputs. "
     "The hybrid oracle, shown here, lets the others vote, and resolves a tie as fail to be safe."),
    ("Mining rules and metamorphic relations", "Oracle inference", "mltest/programs/invariants.py",
     r"^def infer_relations", 38, [0, 1, 2],
     ["Candidate transforms: permute, negate, double, reverse, rotate ...",
      "A relation is kept only if it held on every sample run",
      "mine_rules does the same for output rules",
      "Why: oracles without anyone writing an expected value"],
     "invariants dot p y builds those oracles automatically. For metamorphic relations it tries candidate "
     "transformations of the input, such as permuting, negating, doubling or reversing, and checks how the output "
     "changes. A relation is kept only if it held on every sample run. Mine rules does the same for properties of a "
     "single output. So the oracles work without anyone writing expected values."),
    ("Reading code out of documents", "Extraction", "mltest/programs/documents.py", r"^def _repair_python", 24,
     [0, 1, 2, 3],
     ["PDF (with positions), DOCX, Markdown, notebooks, HTML, text",
      "Finds code blocks, drops page headers, footers and line numbers",
      "Fixes curly quotes and rebuilds Python indentation",
      "A block is kept only when it parses"],
     "documents dot p y reads code out of documents. It extracts text from PDF, Word, Markdown, notebooks and HTML, "
     "finds the blocks that look like code, removes page headers, footers and listing line numbers, turns curly "
     "quotes back into straight quotes, and rebuilds Python indentation from the PDF's text positions. Repair python "
     "only accepts a block once it actually parses."),
    ("Java, C and C++", "Polyglot engine", "mltest/programs/polyglot/engine.py", r"^def analyse\(", 30,
     [8, 9, 10, 11, 12, 13, 14, 18, 19],
     ["languages.py: detect the language, parse function signatures",
      "runner.py: generates a harness, compiles with gcc / zig cc / javac",
      "One compile runs the original and every mutant on every input",
      "UBSan turns undefined behaviour in C into a visible crash"],
     "For Java, C and C plus plus, the polyglot engine does the same work. languages dot p y detects the language "
     "and parses function signatures. runner dot p y writes a test harness that contains the original function and "
     "every mutant, compiles it once with g c c, zig or java c, and runs every input on every version. Analyse, "
     "shown here, builds the input groups, random and pooled inputs, runs them, and computes crashes, mutation "
     "scores and surviving mutants."),
    ("Workbench back end", "Facade", "webapp/service.py", r"^class Target", 30, [0, 1, 2],
     ["Target: one function in any language, one interface",
      "analyse, call, check, repair, strengthen, export",
      "repair: try every single-token edit, keep those that pass your tests",
      "strengthen: search inputs that kill surviving mutants"],
     "The new web app's back end is service dot p y. Target gives one function, in any of the four languages, a "
     "single interface: its input groups, how to run it, and its single token edits. On top of that sit the actions: "
     "analyse, call, check a test suite, repair, strengthen and export. Repair reuses mutation in reverse: it tries "
     "every one token edit and keeps those that make your tests pass. Strengthen searches for inputs that kill "
     "the surviving mutants."),
    ("Server and page", "Web app", "webapp/server.py", r"^ACTIONS = \{", 13, list(range(1, 12)),
     ["Python standard library HTTP server, no Streamlit",
      "Each button posts JSON to /api/<action>",
      "Full ML evaluation runs python -m mltest as a background job",
      "index.html: editor, function cards, tabs, all plain JavaScript"],
     "server dot p y is a small HTTP server from Python's standard library. Each button on the page posts JSON to "
     "an action in this table, which calls the service. The full machine learning evaluation runs the complete "
     "framework as a background job, and the page polls for progress. The page itself is a single HTML file with "
     "plain JavaScript. Now let us use it."),
]

# A demo step: (narration, list of actions); actions run while the narration plays
DEMO = [
    ("This is the testing workbench. You can drop a document or a source file anywhere on the page, or choose an "
     "example. Let us open a lab manual PDF that contains Java, C, C plus plus and Python code.",
     [("pause", 2), ("select_sample", "examples/multilang_docs/multilang_lab.pdf"), ("wait_idle",)]),
    ("The extractor found four programs, one tab per language. The Java program is analysed straight away. On the "
     "right, every function is ranked by predicted defect risk from the soft voting ensemble.",
     [("pause", 2), ("open_fn", "average"), ("pause", 3)]),
    ("Opening average shows the mutation scores for input group tests and random tests, the McCabe complexity and "
     "the lines of code. The behaviour table runs one input from each equivalence class. An empty list crashes with "
     "an arithmetic exception, divide by zero, and the line number turns red in the editor.",
     [("scroll_fn",), ("pause", 4), ("goto_crash",), ("pause", 3)]),
    ("Now the C program. Pressing Analyse compiles it once with every planted bug and runs all the inputs.",
     [("tab", 1), ("analyse",), ("open_fn", "percentage"), ("pause", 2)]),
    ("percentage crashes when the maximum is zero, again a division by zero, pointed at line four. Next, a Python "
     "function with a planted bug. New code loads a grade function where the A grade wrongly starts above 90.",
     [("pause", 3), ("new_code",), ("analyse",), ("open_fn", "grade"), ("pause", 2)]),
    ("The input groups come from the boundaries in the code. For 90, the code says B. That is wrong, so we press "
     "Wrong and type the correct answer, A. Two correct answers are confirmed with Right, so they become regression "
     "tests.",
     [("wrong", "90", "'A'"), ("pause", 1), ("sub", "behaviour"), ("right", "95"), ("right", "-41"), ("pause", 2)]),
    ("In the Repair tab we search for a fix. The workbench tries every single token edit and keeps those that pass "
     "our tests without changing other answers. It finds greater than or equal to 90, shown as a diff.",
     [("sub", "repair"), ("click_act", "repair"), ("wait_idle",), ("pause", 4)]),
    ("Apply and re-test changes the code, re-runs the analysis and the test suite. The changed line is green, and "
     "all our tests now pass.",
     [("click_act", "apply"), ("wait_idle",), ("pause", 1), ("open_fn", "grade"), ("sub", "tests"), ("pause", 4)]),
    ("Try it calls the function on any arguments. And weak spots lists planted bugs that no test caught. Find "
     "inputs that catch them searches for new inputs, such as boundary values, and adds them to the suite.",
     [("sub", "try"), ("type_try", "100"), ("click_act", "call"), ("pause", 3), ("sub", "weak"),
      ("click_act", "strengthen"), ("wait_idle",), ("pause", 4)]),
    ("Export tests downloads the code, a CSV, and a runnable pytest file. For C and C plus plus it writes an assert "
     "program, and for Java a test class.",
     [("sub", "tests"), ("pause", 2), ("click_act", "export"), ("wait_idle",), ("pause", 3)]),
    ("Finally, the full machine learning evaluation runs the whole framework on the Python code: random, equivalence, "
     "search and ML guided generation, the defect ensemble, and the four oracles.",
     [("full_run",), ("wait_job",), ("pause", 2)]),
    ("Here are the results: the mutation score and coverage of each strategy, precision, recall and F1 of each "
     "oracle, and the defect risk ranking. Everything can be downloaded as a zip. That completes the demo. Thank you.",
     [("scroll_modal",), ("pause", 6)]),
]


# ============================================================================ narration (Windows speech)
def synthesise(texts: list[str]) -> list[Path]:
    WORK.mkdir(parents=True, exist_ok=True)
    jobs = [{"text": t, "path": str(WORK / f"say_{i:02d}.wav")} for i, t in enumerate(texts)]
    spec = WORK / "say.json"
    spec.write_text(json.dumps(jobs), encoding="utf-8")
    ps = f"""
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$s.SelectVoice('{VOICE}'); $s.Rate = 0
$fmt = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo({RATE}, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono)
foreach ($j in (Get-Content -Raw -Encoding UTF8 '{spec}' | ConvertFrom-Json)) {{
  $s.SetOutputToWaveFile($j.path, $fmt); $s.Speak($j.text) }}
$s.SetOutputToNull()
"""
    subprocess.run([r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe", "-NoProfile", "-Command", ps],
                   check=True)
    return [Path(j["path"]) for j in jobs]


def seconds(path: Path) -> float:
    with wave.open(str(path)) as w:
        return w.getnframes() / w.getframerate()


# ============================================================================ slides
def excerpt(file: str, anchor: str, n: int) -> tuple[int, list[str]]:
    lines = (ROOT / file).read_text(encoding="utf-8").splitlines()
    start = next(i for i, l in enumerate(lines) if re.search(anchor, l))
    return start + 1, lines[start:start + n]


def slide_html(i: int, total: int, slide) -> str:
    title, badge, file, anchor, n, marks, bullets, _ = slide
    if file:
        first, lines = excerpt(file, anchor, n)
        size = 14 if len(lines) <= 30 else 12 if len(lines) <= 40 else 10.5
        code = "".join(
            f'<div class="l{" hl" if k in marks else ""}"><span class="n">{first + k}</span>{html.escape(line) or " "}</div>'
            for k, line in enumerate(lines))
        left = f'<div class="file">{html.escape(file)}</div><div class="code" style="font-size:{size}px">{code}</div>'
        cols = "1.45fr 1fr"
    else:
        left, cols = "", "0 1fr"
    items = "".join(f"<li>{html.escape(b)}</li>" for b in bullets)
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
body{{margin:0;width:{W}px;height:{H}px;font-family:'Segoe UI',sans-serif;background:#f5f6f8;color:#1d2433;overflow:hidden}}
.top{{background:#2e3a8c;color:#fff;padding:16px 28px;display:flex;align-items:center;gap:16px}}
.top h1{{font-size:26px;margin:0;font-weight:600}} .badge{{background:#ffcf5c;color:#2e2a10;font-weight:700;padding:4px 12px;border-radius:999px;font-size:15px}}
.count{{margin-left:auto;opacity:.7}} .grid{{display:grid;grid-template-columns:{cols};gap:22px;padding:20px 28px;height:{H - 110}px}}
.file{{font:600 14px Consolas,monospace;color:#2e3a8c;margin-bottom:6px}}
.code{{background:#0f1424;color:#d6dcf0;border-radius:10px;padding:10px 0;font-family:Consolas,monospace;line-height:1.38;height:{H - 160}px;overflow:hidden}}
.l{{white-space:pre;padding:0 14px}} .l.hl{{background:rgba(255,207,92,.18);box-shadow:inset 4px 0 #ffcf5c}}
.n{{display:inline-block;width:38px;color:#6b7593;text-align:right;margin-right:14px}}
ul{{margin:0;padding-left:22px;font-size:{21 if file else 27}px;line-height:1.5}} li{{margin-bottom:14px}}
.side{{background:#fff;border:1px solid #e3e6eb;border-radius:10px;padding:22px 24px}}
</style></head><body><div class="top"><h1>{html.escape(title)}</h1><span class="badge">{html.escape(badge)}</span>
<span class="count">{i + 1} / {total}</span></div><div class="grid"><div>{left}</div><div class="side"><ul>{items}</ul></div></div></body></html>"""


# ============================================================================ the demo actions
CURSOR = """
window.addEventListener('DOMContentLoaded', () => {
  const d = document.createElement('div');
  d.style.cssText = 'position:fixed;width:22px;height:22px;border-radius:50%;background:rgba(255,80,80,.45);' +
    'border:2px solid #e33;z-index:99999;pointer-events:none;transform:translate(-50%,-50%);transition:all .12s;left:-50px';
  document.body.appendChild(d);
  document.addEventListener('mousemove', e => { d.style.left = e.clientX + 'px'; d.style.top = e.clientY + 'px'; });
  document.addEventListener('mousedown', () => d.style.background = 'rgba(255,80,80,.9)');
  document.addEventListener('mouseup', () => d.style.background = 'rgba(255,80,80,.45)');
});"""


def wait_idle(page, timeout=600_000):
    page.wait_for_timeout(400)
    page.wait_for_function("getComputedStyle(document.getElementById('busy')).display === 'none'", timeout=timeout)


def glide(page, locator):
    box = locator.bounding_box()
    if box:
        page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, steps=18)
        page.wait_for_timeout(250)


def click(page, locator):
    locator.scroll_into_view_if_needed()
    glide(page, locator)
    locator.click()


def row_button(page, args: str, act: str):
    return page.locator(f"xpath=//tr[td[contains(@class,'mono') and normalize-space()='{args}']]"
                        f"//button[@data-act='{act}']").first


def do(page, step, state):
    kind, *a = step
    if kind == "pause":
        page.wait_for_timeout(int(a[0] * 1000))
    elif kind == "select_sample":
        glide(page, page.locator("#samples"))
        page.select_option("#samples", a[0])
    elif kind == "wait_idle":
        wait_idle(page)
    elif kind == "open_fn":
        loc = page.locator(f".fn-head[data-fn='{a[0]}']")
        if not page.locator(f".fn.open .fn-head[data-fn='{a[0]}']").count():
            click(page, loc)
    elif kind == "scroll_fn":
        page.locator("#functions").evaluate("e => e.scrollBy({top: 260, behavior: 'smooth'})")
    elif kind == "goto_crash":
        crash = page.locator("#gutter .crash").first
        if crash.count():
            click(page, crash)
    elif kind == "tab":
        click(page, page.locator("#progTabs .tab").nth(a[0]))
    elif kind == "analyse":
        click(page, page.locator("#analyseBtn"))
        wait_idle(page)
    elif kind == "new_code":
        click(page, page.locator("#pasteBtn"))
    elif kind == "sub":
        click(page, page.locator(f"[data-sub='{a[0]}']"))
    elif kind == "wrong":
        state["dialog"] = a[1]
        click(page, row_button(page, a[0], "wrong"))
    elif kind == "right":
        btn = row_button(page, a[0], "confirm")
        if not btn.count():                      # that example is not in the table: confirm the next row instead
            btn = page.locator("[data-act='confirm']").first
        if btn.count():
            click(page, btn)
    elif kind == "click_act":
        click(page, page.locator(f"[data-act='{a[0]}']").first)
    elif kind == "type_try":
        box = page.locator("#tryArgs")
        click(page, box)
        box.fill("")
        box.type(a[0], delay=120)
    elif kind == "full_run":
        click(page, page.locator("#fullBtn"))
    elif kind == "wait_job":
        page.wait_for_selector("#zipBtn", timeout=600_000)
    elif kind == "scroll_modal":
        page.locator("#modalBody").evaluate("e => e.scrollBy({top: 330, behavior: 'smooth'})")
        page.wait_for_timeout(3500)
        page.locator("#modalBody").evaluate("e => e.scrollBy({top: 400, behavior: 'smooth'})")


# ============================================================================ main
def main() -> int:
    from urllib.request import urlopen
    from playwright.sync_api import sync_playwright

    try:
        urlopen(APP + "/api/status", timeout=5)
    except Exception:
        print("Start the workbench first:  python web_app.py --no-browser")
        return 1
    texts = [s[-1] for s in SLIDES] + [d[0] for d in DEMO]
    print(f"Narration: {len(texts)} segments ...")
    clips = synthesise(texts)
    lengths = [seconds(c) for c in clips]
    print(f"  {sum(lengths) / 60:.1f} minutes of speech")

    slide_dir = WORK / "slides"
    slide_dir.mkdir(parents=True, exist_ok=True)
    starts: list[float] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge")
        context = browser.new_context(viewport={"width": W, "height": H}, record_video_dir=str(WORK / "video"),
                                      record_video_size={"width": W, "height": H}, accept_downloads=True)
        context.add_init_script(CURSOR)
        page = context.new_page()
        t0 = time.monotonic()
        state = {"dialog": "'A'"}
        page.on("dialog", lambda d: d.accept(state["dialog"]))
        k = 0
        for i, slide in enumerate(SLIDES):
            f = slide_dir / f"slide_{i:02d}.html"
            f.write_text(slide_html(i, len(SLIDES), slide), encoding="utf-8")
            page.goto(f.as_uri())
            page.wait_for_timeout(300)
            starts.append(time.monotonic() - t0)
            page.wait_for_timeout(int((lengths[k] + 0.9) * 1000))
            k += 1
            print(f"  slide {i + 1}/{len(SLIDES)}")
        page.goto(APP)
        page.wait_for_selector("#samples option[value*='multilang_lab']", state="attached")
        page.wait_for_timeout(800)
        for j, (_, steps) in enumerate(DEMO):
            begin = time.monotonic() - t0
            starts.append(begin)
            for step in steps:
                do(page, step, state)
            left = begin + lengths[k] + 0.9 - (time.monotonic() - t0)
            if left > 0:
                page.wait_for_timeout(int(left * 1000))
            k += 1
            print(f"  demo step {j + 1}/{len(DEMO)}")
        total = time.monotonic() - t0 + 0.5
        page.wait_for_timeout(500)
        video = Path(page.video.path())
        context.close()
        browser.close()

    # narration track: each clip at the moment its segment started on screen
    track = np.zeros(int((total + 2) * RATE), dtype=np.int16)
    for start, clip in zip(starts, clips):
        with wave.open(str(clip)) as w:
            data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
        a = int(start * RATE)
        end = min(len(track), a + len(data))
        track[a:end] = data[: end - a]
    audio = WORK / "narration.wav"
    with wave.open(str(audio), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(track.tobytes())

    import imageio_ffmpeg
    out = OUT / "ML_Testing_Demo.mp4"
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-i", str(video), "-i", str(audio),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "medium", "-crf", "22",
                    "-c:a", "aac", "-b:a", "128k", "-shortest", str(out)], check=True)
    print(f"Video: {out}  ({total / 60:.1f} minutes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
