# Design Patterns for ML-Based Automated Software Testing

**Student:** Aakifah Minhaj (2023A7PS0222U)
**Supervisor:** Prof. B. Vijayakumar, Department of Computer Science, BITS Pilani, Dubai Campus
**Course:** Design Project, I Semester 2026-27

`mltest` is a Python framework that uses seven design patterns (Singleton, Factory, Strategy, Decorator,
Observer, Adapter and Ensemble) to organise three ML-based testing tasks in one pipeline:

1. **Test case generation**: random, equivalence-class (ECP), search-based and ML-guided strategies.
2. **Defect prediction**: decision tree, SVM, random forest, neural network and a soft-voting ensemble on McCabe and Halstead metrics.
3. **Test oracles**: rule, metamorphic, ML and hybrid oracles. When no specification exists, the rules and relations are mined from the code.

The framework needs no specification. It finds code in source files or documents (PDF, Word, Markdown,
notebook, HTML, text), infers input types, ranges and equivalence classes, and then generates and evaluates
the tests. It supports **Python, Java, C and C++**.

## Submitted documents (`report/`)

| File | Content |
|------|---------|
| `ML Testing Report.pdf` | Full design project report |
| `ML Testing PPT.pptx` / `ML Testing PPT.pdf` | Presentation slides |
| `ML Testing Poster.pdf` | A1 poster |
| `ML Testing Conference Paper.docx` | Conference paper manuscript |
| `ML Testing README.docx` | This README as a Word document |

## Key results

| Measure | Result |
|---------|--------|
| Benchmark functions meeting the success criterion | 26 of 28 (the 2 failures are equivalent mutants) |
| Mean mutation score, ECP vs. random (28 functions) | 0.947 with about 24 tests vs. 0.930 with 200 tests |
| ML-guided vs. random (built-in programs) | 0.946 with 23 tests vs. 0.873 with 200 tests |
| Best oracle F1 (unseen faults, written spec) | 0.94 (rule oracle, no false alarms) |
| Best defect model ROC-AUC | 0.79 (neural network); ensemble 0.78 |
| Framework tests | 83 pytest tests, all passing |

## How to run

Requirements: Python 3.10 or later. Java needs a JDK, and C/C++ need a compiler (only for those languages).

```bash
pip install -r requirements.txt

python web_app.py                 # testing workbench in the browser: http://127.0.0.1:8765
python console_app.py file.pdf    # the same analysis in the terminal, in plain language
python -m mltest                  # all three modules on the built-in programs (about 20 s)
python -m mltest -s lab.pdf       # test the code inside a document
python -m pytest -q               # run the 83 framework tests
python experiments/run_benchmark.py   # reproduce the 28-function benchmark
```

### Using the workbench

1. Run `python web_app.py`. The browser opens by itself.
2. Open a file, or pick one from **Examples**. The functions are analysed straight away.
3. Each function card has these tabs:
   - **Behaviour:** one input per equivalence class; mark each answer Right or Wrong.
   - **Try it:** run the function on your own arguments.
   - **Test suite:** run the saved tests and export runnable tests.
   - **Weak spots:** planted bugs the tests missed, with inputs that catch them.
   - **Repair:** proposes a one-token fix.
4. **Full ML evaluation** runs all three modules and gives a zip with every output.

## Project structure

| Path | Content |
|------|---------|
| `mltest/core/` | Singleton, Factory, Pipeline, Decorator and Observer infrastructure |
| `mltest/models/` | Model adapters (scikit-learn, PyTorch) and the ensemble |
| `mltest/modules/` | The three testing modules and their strategies |
| `mltest/programs/` | Program adapters, inference, partitioning, mutation, oracles, document extraction, Java/C/C++ engine |
| `web_app.py`, `webapp/` | Browser testing workbench |
| `console_app.py`, `multilang.py` | Console application and multi-language code finder |
| `examples/` | Benchmark functions, sample programs and the eight test documents |
| `experiments/` | Benchmark and figure scripts; result data in `experiments/data/` |
| `tests/` | 83 pytest tests of the framework |
| `config/default.json` | Default configuration (seed 42, budget 200) |
