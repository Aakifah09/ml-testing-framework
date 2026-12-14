# mltest: design patterns for ML in automated software testing

A Python research prototype that implements three automated testing modules:

1. **Test case generation**
2. **Defect prediction**
3. **Test oracle**

All three run through one Pipeline. Seven design patterns organise the framework: Singleton, Factory, Strategy, Decorator, Observer, Adapter and Ensemble.

The framework is **not tied to particular programs**. Point it at any external source file, folder or
**document containing code (PDF, Word, text/Markdown, Jupyter notebook, HTML)**, in **Python or PicoLisp**,
and it works out everything it needs from the code: input types and ranges,
**equivalence classes** with boundary values, faulty versions (mutants), oracle rules and metamorphic relations.
Nobody has to write a specification. See [Testing your own code](#testing-your-own-code-any-program-python-or-picolisp).

```
User / Configuration  (config/default.json, CLI flags)
        │
        ▼
Singleton: AppConfig / ModelManager ──────────────────────────────┐
        │                                                         │
Factory ──► Pipeline (Load → Preprocess → Execute → Evaluate → Report) ◄──► Strategy
Decorator ─►   (Logging/Timing wrap each stage)                   ◄──► Observer
        │
        ▼
1. Test Case Generation   2. Defect Prediction   3. Test Oracle
        │
        ▼
Output: test cases (CSV/JSON + runnable pytest files), prediction report,
        PASS/FAIL results, events.json, run.log, summary.md
```

## Testing workbench (web app)

```bash
python web_app.py                    # opens http://127.0.0.1:8765 (no extra packages needed)
python console_app.py file.pdf       # the same analysis in the terminal
```

Open a document (PDF, DOCX, Markdown, notebook, HTML, text) or a source file in **Python, Java, C or C++**
(drag it onto the page or pick an example). Every function is shown ranked by predicted defect risk, and each
button does something:

| Tab / button | What it does |
|---|---|
| **Analyse** | Runs one input per input group (equivalence class + boundaries) and the planted bugs; crash lines turn red in the editor, weak spots amber. After you edit the code it re-tests and shows what changed |
| **Behaviour: ✓ Right / ✗ Wrong** | Turns an answer into a regression test, or into a test with the answer you say is correct |
| **Try it** | Calls the function on arguments you type; save the call as a test |
| **Test suite** | Runs your tests (pass / fail with the actual answer); edit expected answers |
| **Weak spots → Find inputs that catch them** | Searches for inputs that catch the planted bugs nothing caught and adds them as tests; reports likely equivalent mutants |
| **Repair → Search for a fix** | Tries every single-token edit (operators, comparisons, `and`/`or`, constants ±1, `not`) for a version that passes your tests and stops crashing; shows the diff and which other answers it changes; **Apply and re-test** edits the code (Undo fix reverts) |
| **Export tests** | Downloads the code, a CSV and a runnable test file: pytest, a C or C++ assert program, or a Java test class |
| **Full ML evaluation** | Runs the whole framework on the Python code: random, ECP, search and ML-guided generation, the defect ensemble and the four oracles; download all results |

Repairs are single-edit suggestions: a bug that needs a new case or guard is reported as not found.
Java needs a JDK; C and C++ use gcc/g++ or the bundled `ziglang` compiler.

## Quick start

```bash
pip install -r requirements.txt      # numpy, pandas, scikit-learn, pytest (+ optional torch)
python -m mltest                     # run all three modules (about 20 s)
python -m mltest --list              # list everything the factories can create
python -m mltest --programs          # show the code under test, its inputs, rules and metamorphic relations
python -m mltest --examples 5        # print more concrete tests / caught bugs / verdicts (0 = none)
python -m pytest                     # framework test suite

python -m mltest --source examples            # test external code: every function in the folder
python -m mltest --source my_code.py          # any Python file (functions, or a script using input()/print)
python -m mltest --source prog.l              # any PicoLisp file
python -m mltest --programs --source prog.l   # show what was inferred: inputs, equivalence classes, mutants
python -m mltest --source lab_manual.pdf      # code inside a PDF / .docx / .md / .ipynb / .html document
python -m mltest --extract --source notes.docx  # only show the code found in a document
```

Each run writes its output to `results/run_<timestamp>/`. That folder contains:

- `summary.md`: one table per module
- `events.json`: every Observer event
- `run.log`: output from `LoggingDecorator`
- `config.json`: the exact configuration that was used
- one subfolder per module

### Common options

```bash
python -m mltest -m defect_prediction --openml kc1                # real NASA/PROMISE data (needs internet)
python -m mltest -m defect_prediction --csv data/pc1.csv --label defects
python -m mltest -m defect_prediction --models svm,random_forest,torch_mlp --no-ensemble
python -m mltest -m test_generation --budget 500 --strategies random,search
python -m mltest -m test_oracle --oracles rule,metamorphic,hybrid
python -m mltest --config my_experiment.json --seed 7 --output experiments
```

To run the generated regression tests, use:
`python -m pytest results/run_<ts>/test_generation/generated_tests`

## Testing your own code (any program, Python or PicoLisp)

```bash
python -m mltest -s path/to/code/                    # all .py / .l files in a folder (recursively)
python -m mltest -s lib.py -s other.l                # several sources (-s is short for --source)
python -m mltest -s lib.py::binary_search            # one function
python -m mltest -s lib.py -f grade,is_leap          # only these functions
python -m mltest -s lib.py --spec ranges.json        # pin parameter types/ranges where the code gives no hint
python -m mltest -s lib.py --with-builtins           # external code and the built-in programs together
```

What gets tested:

| Source | What becomes a program under test |
|---|---|
| `*.py` | every top-level function with parameters (not `_private`, decorated, or `input()`-reading functions) |
| `*.py` script | a file whose top-level code calls `input()` is wrapped into one function: one parameter per `input()` call, typed by its `int(...)`, `float(...)` or `list(map(int, input().split()))` wrapper. Printed text is the output |
| `*.l`, `*.lisp`, `*.lsp`, `*.pil` | every `(de name (Args) ...)`, run on the built-in PicoLisp interpreter |

Everything below is inferred from the code (`programs/inference.py`, `programs/picolisp/analysis.py`):

- **Parameter types.** Annotations and default values come first. Otherwise usage decides:
  `len(p)`, `p[i]` and `for x in p` mean a sequence; `p.lower()` or iterating characters means a string;
  `p % 4` means a number; `if p:` means a flag. In PicoLisp, `(car L)`, `(chop S)`, `(+ N 1)` and so on.
  Parameter names are a weak tie-breaker.
- **Input ranges.** These come from the constants each parameter is compared with (`score >= 90`, `(> Month 12)`)
  and the divisors it is tested against (`year % 400`). If a parameter is passed straight to a helper
  function, the helper's facts are merged in.
- **Mutants.** Python is mutated through its AST. PicoLisp mutation swaps `<`/`<=`/`>`, `+`/`-`, `and`/`or`,
  `if`/`ifn`, `when`/`unless`, `=0`/`n0`, `inc`/`dec` and so on, and changes integer constants by +1.
- **Oracle knowledge** is mined at run time (see module 3).

Programs that `print` instead of `return` are judged on what they print. A sidecar `<file>.spec.json`,
or `--spec FILE`, can pin parameter types and ranges where the code gives no hint
(see `examples/python/grading.spec.json`):

```json
{"bmi_category": {"params": {"weight": {"type": "float", "low": 30, "high": 150},
                             "height": {"type": "float", "low": 1.2, "high": 2.1}}}}
```

Types: `int`, `float`, `bool`, `str` (`min_len`, `max_len`, `literals`), `list[int]`, `list[str]`, `list[float]`.

### Code inside documents (PDF, Word, ...)

Lab manuals, assignments and reports usually hold the code inside a document. `--source` accepts these directly,
and a folder of them works too:

| Document | How the code is found |
|---|---|
| `.pdf` | text and character positions (pdfplumber). Indentation is rebuilt from where each line starts on the page |
| `.docx` | paragraphs and tables (code is often pasted into a one-cell table). Tabs become 4 spaces |
| `.md`, `.txt`, `.rst` | fenced blocks with a language tag; otherwise code-like runs of lines |
| `.ipynb` | code cells, in order (`%magic` and `!shell` lines removed) |
| `.html` | `<pre>` blocks |

`programs/documents.py` separates code from prose ("Aim:", "Output:", sample runs). It finds Python by
`def`/`import`/`input()`/`print()` and indentation, and PicoLisp by balanced `(de ...)` forms. Then it repairs
what the document did to the code:

- smart quotes, long dashes, the minus sign `−`, non-breaking spaces and ligatures (`ﬁ`) become plain ASCII
- page headers and footers repeated on several pages, and page numbers (`Page 3 of 9`), are removed
- printed line numbers (`1  def f(x):`) are removed
- if the code still does not parse, indentation is normalised and, as a last resort, rebuilt from the code
  (`:` opens a block, `return` ends one). Programs where this was needed are flagged "please check"

Each program found is saved as a normal file in `<output_dir>/extracted_code/<document>/` and tested like any
source file. Scripts are named after the document (`lab_manual_p3_script`), and every program records the
page it came from. `--extract` shows the code that was found, where it was saved, and anything skipped.
C, C++, Java and JavaScript code is recognised and reported as skipped. A scanned PDF (only images, no text)
is reported as needing OCR. Try it with `examples/documents/`, which is rebuilt by `make_samples.py`:
a 4-page lab manual PDF, a Word assignment and Markdown notes, giving 12 programs.

### PicoLisp support

PicoLisp code runs on an interpreter written in Python (`programs/picolisp/`), so it needs no PicoLisp
installation (PicoLisp does not run natively on Windows anyway). It is also what makes line, branch and
boundary tracing and mutants possible. It implements the commonly used language: `de`, `let`, `use`,
`setq`, `if`/`ifn`/`when`/`unless`, `cond`/`nond`/`case`, `and`/`or`, `while`/`until`, `for` (all three forms),
`do`, `loop` with `(NIL ..)`/`(T ..)` exits, `make`/`link`, `catch`/`throw`, `recur`/`recurse`, and anonymous
functions `'((X) ...)`. It also provides about 120 built-ins: arithmetic with PicoLisp truncation, comparisons,
`car`/`cdr`…, `mapcar`, `filter`, `sort`, `member`, `chop`/`pack`, `prinl` and more. Semantics follow
PicoLisp: dynamic binding, `NIL` is the only false value (`0` is true), and a list starting with a number is data.

### Equivalence class partitioning

`programs/partition.py` splits each parameter's domain into classes the program should treat alike.
The split points come from the code, so this works for any program:

| Parameter | Classes |
|---|---|
| number | `< c`, `= c`, `> c` for every constant `c` it is compared with (plus 0). The `= c` classes are the boundary values. `% m == 0` and `% m != 0` for every divisor `m` |
| string | empty, one character, several, `== literal` for compared literals, length boundaries, has digit, has upper case, palindrome |
| list | empty, one element, several, sorted, unsorted, duplicates, negative elements, length boundaries, contains a searched-for constant |
| bool | true, false |
| pairs compared in the code (`a == b`) | `a < b`, `a == b`, `a > b` |

For example, `grade(score)` with `score < 0 or score > 100`, `>= 90`, `>= 80` … gets 13 classes:
`score < 0`, `= 0`, `in (0, 60)`, `= 60`, … `= 100`, `> 100`.

The classes are used in four places:

1. The **`equivalence` test-generation strategy**: one representative per class ("each choice"), the
   boundary values `c - 1`, `c` and `c + 1`, then random class combinations.
2. The **`class_coverage` metric** for every suite (`equivalence_classes.csv` lists which classes were hit).
3. **ML features**: class membership for the ML test generator and the ML oracle.
4. **Mined oracle rules** such as "every input with `score in (0, 60)` gives `'F'`".

## Where each pattern lives

| Pattern | Category | Code | Role |
|---|---|---|---|
| Singleton | Creational | `core/config.py`: `AppConfig`, `ModelManager` | Shared config (paths, parameters, seed) and trained-model registry |
| Factory | Creational | `core/factory.py`: `DataLoaderFactory`, `ModelFactory`, `TestStrategyFactory`, `DefectStrategyFactory`, `OracleStrategyFactory`, `ModuleFactory`, `ObserverFactory`, `DecoratorFactory` | Objects are created by name, so clients never import concrete classes |
| Strategy | Behavioral | `modules/*/strategies.py` | Interchangeable algorithms: Random/Search/ML test generation; single-model/ensemble defect prediction; Rule/Metamorphic/ML/Hybrid oracles |
| Decorator | Structural | `core/decorators.py`: `LoggingDecorator`, `TimingDecorator` | Adds logging and timing to any pipeline stage without changing the stage |
| Observer | Behavioral | `core/observer.py`: `ConsoleObserver`, `ReportObserver`, `MLflowObserver` | The pipeline publishes events and observers print, log or track them |
| Pipeline | Workflow | `core/pipeline.py`, `modules/base.py` | Every module is Load → Preprocess → Execute → Evaluate → Report |
| Adapter | Structural | `models/adapters.py`: `SklearnAdapter`, `PyTorchAdapter`; `programs/adapter.py`: `ProgramAdapter`; `programs/picolisp/adapter.py`: `PicoLispAdapter` | One `fit/predict/predict_proba` interface for sklearn and PyTorch. Python functions and PicoLisp definitions become traceable programs under test behind the same interface |
| Ensemble | Structural* | `models/ensemble.py`: `EnsemblePredictor`; `HybridOracle` | Combines several models or oracles by soft/hard/weighted voting |

\*Ensemble is not one of the 23 GoF patterns. Here it is used as a composite: an `EnsemblePredictor` *is* a `ModelAdapter` and *contains* `ModelAdapter`s.

`app.py` connects the patterns. `ModuleFactory` creates a module. Each of the module's five stages is wrapped by the configured decorators. The configured observers are attached to the Pipeline, and then the Pipeline runs.

## The three modules

### 1. Test case generation (`modules/test_generation/`)

- **Programs under test**: built-in `triangle`, `days_in_month`, `gcd` and `insertion_sort` (`programs/subjects.py`),
  or any external code passed with `--source`.
- **Strategies**:
  - `random`: uniform sampling. This is the baseline.
  - `equivalence`: equivalence class partitioning plus boundary value analysis (see above).
  - `search`: coverage-guided evolutionary search. It uses constants mined from the source code and depth-weighted parent selection.
  - `ml`: a classifier from `ModelFactory` learns which execution path each input takes. Generation is then steered toward rare or uncertain paths (active learning).
- **Search objectives**: new branches, lines and output categories, plus **boundary coverage**. Every comparison `x OP y` is instrumented to record `clamp(x - y, -2, 2)`. This rewards inputs on and just beside each decision boundary, which is what kills off-by-one faults.
- **Mutation testing** (`programs/mutation.py`): AST mutants are generated automatically with relational, arithmetic and boolean operator swaps, and integer constants changed by +1. Mutants that loop forever are stopped by an execution-step limit.
- **Metrics**: number of tests, line/branch/boundary coverage, equivalence-class coverage, mutants killed, mutation score, generation time and execution time.
- **Generated pytest files** load the subject with `mltest.programs.external.load_callable`, so they work for external Python and PicoLisp code too.

### 2. Defect prediction (`modules/defect_prediction/`)

- **Data sources**:
  - `synthetic`: offline default. NASA-MDP-style McCabe/Halstead metrics with injected missing values and duplicates.
  - `openml`: KC1, PC1, CM1, JM1, … Falls back to synthetic data when offline, and the source label says so.
  - `csv`: your own dataset.
- **Models**: `decision_tree`, `svm`, `random_forest`, `neural_network`, `logistic_regression`, `naive_bayes`, `knn`, `torch_mlp`, plus a soft- or hard-voting ensemble of any of them.
- **Preprocessing**: deduplicate → coerce to numeric → median imputation → drop constant columns → stratified split → standardise.
- **Metrics**: accuracy, precision, recall, F1, ROC-AUC, training time and prediction time. `predictions.csv` holds per-module probabilities from every model.
- **Your own code** (`--source`): every external function is measured with the same McCabe and Halstead metrics
  (`programs/metrics.py`: `loc`, `v(g)`, `ev(g)`, `iv(g)`, `n`, `v`, `d`, `e`, `uniq_Op`, …). The trained models then
  rank the functions by predicted defect probability. Results go to `external_code_predictions.csv`.

### 3. Test oracle (`modules/test_oracle/`)

- **Ground truth**: mutants act as faulty versions. An execution is labelled FAIL if it behaves differently from the original program.
- **Train/test split**: mutants *and* inputs are split, so learned oracles are evaluated on faults they have never seen.
- **Oracles**:
  - `rule`: partial specification properties. External programs have no written spec, so rules are **mined** from the
    reference version's training runs (`programs/invariants.py`, in the style of Daikon). Only properties that held every
    time are kept: output type, a closed set of outputs, non-negativity, bounds, divisibility, sortedness, permutation.
    **Equivalence-class rules** are kept too, such as `[score in (0, 60)] -> 'F'`, `[year % 4 != 0] -> False`, and
    `[units < 0] -> raises ValueError` (an *expected* exception, which is not judged as a crash).
  - `metamorphic`: relations such as "rotating triangle sides keeps the label" or "gcd(2a, 2b) = 2·gcd(a, b)". No expected output is needed.
    For external programs, candidate relations are **inferred**: swap or rotate same-typed parameters, negate or double
    numbers, shift by a modulus from the code, reverse, rotate or sort lists, reverse, re-case or pad strings. Each is paired
    with an output relation (same, negated, doubled, reversed), and a pair is kept if it held on every sampled input.
    `strategy_params.<oracle>.infer` is `auto` (spec if present, otherwise mined), `always` or `never`.
  - `ml`: random forest over input and output features.
  - `hybrid`: majority (or "any FAIL") vote of the other three.
- **Metrics**: precision, recall, F1, false-positive rate, false-negative rate, share of faulty versions detected, and check time.

## Example results (seed 42, default config)

| Test generation | tests | branch cov. | mutation score |
|---|---|---|---|
| random | 200 | 0.969 | 0.873 |
| equivalence | 24.8 | 0.969 | 0.877 |
| search | 22.8 | 1.000 | 0.896 |
| ml | 23.5 | 1.000 | 0.919 |

Search-based and ML-guided suites reach full branch coverage and a higher mutation score with about 10× fewer tests.
The equivalence strategy reaches 100% equivalence-class coverage (random reaches 98.8%) with about 25 tests.

| Oracle | precision | recall | F1 | FPR |
|---|---|---|---|---|
| rule | 1.000 | 0.880 | 0.936 | 0.000 |
| metamorphic | 0.885 | 0.642 | 0.744 | 0.033 |
| ml | 0.760 | 0.752 | 0.756 | 0.094 |
| hybrid | 0.979 | 0.744 | 0.846 | 0.006 |

**External code** (`python -m mltest -s examples/python -s examples/picolisp`: 26 functions, 10 Python and 16 PicoLisp, with no specs written):

| Test generation | tests | branch cov. | class cov. | mutation score |
|---|---|---|---|---|
| random | 200 | 0.995 | 0.930 | 0.873 |
| equivalence | 15.9 | 0.990 | 1.000 | 0.868 |
| search | 14.1 | 0.995 | 1.000 | 0.871 |
| ml | 15.0 | 0.995 | 1.000 | 0.859 |

| Oracle (mined/inferred) | precision | recall | F1 | FPR |
|---|---|---|---|---|
| rule | 0.972 | 0.386 | 0.553 | 0.004 |
| metamorphic | 0.510 | 0.193 | 0.280 | 0.066 |
| ml | 0.578 | 0.521 | 0.548 | 0.135 |
| hybrid | 0.674 | 0.265 | 0.381 | 0.046 |

Mined rules are conservative: they rarely raise a false alarm, but they catch fewer faults than a hand-written spec.
All 6,316 generated regression tests pass when run with pytest.

On OpenML KC1 (real data, deduplicated), defect models reach ROC-AUC of about 0.60–0.65. The synthetic set gives about 0.70–0.79.

## Extending

Register a new component. No existing code changes:

```python
from mltest.core.factory import ModelFactory, TestStrategyFactory
from mltest.models.adapters import SklearnAdapter
from mltest.modules.test_generation.strategies import TestGenerationStrategy

@ModelFactory.register("gradient_boosting")
def _gb(seed=42, **params):
    from sklearn.ensemble import GradientBoostingClassifier
    return SklearnAdapter(GradientBoostingClassifier(random_state=seed, **params), name="GradientBoosting")

@TestStrategyFactory.register("llm")
class LLMTestStrategy(TestGenerationStrategy):
    name = "llm"
    def generate(self, program, budget):
        ...  # ask an LLM for inputs, return a list of tuples
```

A new program under test needs no code change: `python -m mltest --source file.py` (or `.l`).
To add it as a built-in with hand-written rules and relations, add the function to `programs/subjects.py`
and a `ProgramSpec` to `programs/catalog.py`. A new language needs an adapter with the same interface as
`ProgramBase` (`run`, `mutants`, coverage methods, `facts`). See `programs/picolisp/` for a complete example.

## Caveats worth stating in a report

- **Equivalent mutants**: some mutants are equivalent to the original, so a mutation score of 1.0 is often unreachable.
- **Boundary coverage**: this counts (comparison, distance class) pairs. Some pairs are infeasible (for example, `year % 4` is never negative), so boundary coverage rarely reaches 1.0.
- **Metamorphic false positives**: the metamorphic oracle can flag an execution whose own output is correct, because the *follow-up* run exposed the fault. These show up as false positives even though the version really is faulty.
- **Synthetic data**: the default defect data is synthetic. Use `--openml` or `--csv` for publishable results.
- **Mined oracles detect change, not incorrectness**: rules and relations are mined from the version under test,
  so they find regressions and injected faults, but they cannot tell whether that version was right to begin with.
- **Inference has limits**: a parameter used only through local variables (e.g. `bmi = w / h**2`) gets a generic
  range. Use a spec file for realistic domains. Methods, classes and `*args` functions are skipped.
- **Documents**: extraction is heuristic. Always check the extracted code (`--extract`) for programs flagged
  "indentation reconstructed". Scanned PDFs need OCR first, and only Python and PicoLisp are tested.
- **PicoLisp subset**: dotted pairs, property lists, classes/OOP, databases and I/O beyond printing are not interpreted.
  A file that uses them still loads, and the failing top-level forms are reported as warnings.
- **Defect scores for external code**: the models are trained on module-level metrics from other projects, so the
  probabilities rank functions by risk. They are not calibrated defect rates.
