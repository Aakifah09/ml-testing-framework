# Test documents

Eight documents for testing the workbench (`python web_app.py`), the console app or the command line (`python -m mltest -s <file>`). There is one for each supported format, plus two that should be rejected. Each one tests something specific.

Rebuild them with `python examples/test_documents/make_test_documents.py`.

## How to test

1. Run `python web_app.py`; the workbench opens at http://127.0.0.1:8765.
2. Click **Open file...** and pick a file from this folder, or choose it from **Examples...**.
3. Check the functions found, then use the tabs of each function card, or **Full ML evaluation**, and compare with the tables below.

Settings: defaults (all modules, all strategies, 200 runs, seed 42). A run takes about 30 seconds. The same seed always gives the same numbers.

## What each document tests

| File | Format | What it tests | Functions found |
|---|---|---|---|
| `01_lab_manual.pdf` | PDF | Page headers, page numbers, **printed line numbers** in front of the code, indentation that exists only as the text position | `discount`, `bmi_category`, `leap_year` (Python) |
| `02_assignment_with_bugs.docx` | Word | **Curly quotes**, code inside a **table**, tab indentation, and **two functions that crash** | `average`, `first_word`, `safe_divide`, `percentage` (Python) |
| `03_tutorial_strings.md` | Markdown | Fenced code blocks and a C block | `count_vowels`, `caesar` (Python) |
| `04_notebook_numbers.ipynb` | Jupyter | Code cells mixed with markdown cells and a `print` call | `fibonacci`, `is_armstrong` (Python) |
| `05_list_exercises.html` | HTML | `<pre><code>` blocks in a web page, **one function that crashes** | `remove_duplicates`, `second_largest`, `rotate_left` (Python) |
| `06_exam_answers.txt` | Plain text | Code with no markers at all, between paragraphs of prose, | `triangle_type` (Python) |
| `07_scanned_page.pdf` | PDF | A **picture** of code with no text layer, which should be rejected | none |
| `08_no_code.docx` | Word | A document with only prose, which should be rejected | none |

## Expected results

### Functions found

| File | Expected message |
|---|---|
| 01 | 3 programs extracted, with the note "indentation reconstructed from the code - please check". The code must show no line numbers and no header text. |
| 02 | 4 programs extracted. In the code, `“ ”` has become `" "` and `‘undefined’` has become `'undefined'`. |
| 03 | 2 Python programs extracted; the C block is reported as not supported |
| 04 | 1 program extracted, containing both functions |
| 05 | 3 programs extracted |
| 06 | 1 program extracted |
| 07 | Warning "no text in the PDF (scanned image?) - run OCR first", and nothing is tested |
| 08 | Warning "no Python code found", and nothing is tested |

### Behaviour tab

| File | Inputs that make the code crash | Is it a real bug? |
|---|---|---|
| 01 | `discount`: `ValueError: percent must be 0-100`, e.g. `(10, -22)` | **No.** The function rejects invalid input on purpose |
| 02 | `average`: `ZeroDivisionError` for `([],)`, an empty list | **Yes.** It should handle an empty list |
| 02 | `percentage`: `ZeroDivisionError` for `(-3, 0)`, a maximum of 0 | **Yes.** There is no check for `maximum == 0` |
| 04 | `fibonacci`: `ValueError` for negative `n` | **No.** Intended |
| 05 | `second_largest`: `IndexError` for `([-19],)`, a single value | **Yes.** The bug the page describes |
| 03, 06 | none | |

**Changes no test could detect** (planted bugs that survived):

| File | Survivor | Why |
|---|---|---|
| 01 | `bmi < 18.5 -> bmi <= 18.5` (and the same at 25 and 30) | A float exactly on the boundary is very unlikely to be generated |
| 01 | `percent > 100 -> percent > 101`, `year % 400 -> year % 401` | Hard-to-reach values; years divisible by 401 are rare |
| 06 | `triangle_type`: `a <= 0 -> a < 0`, `a + b <= c -> a + b < c`, and similar | `0` and "degenerate" triangles give the same answer through a later check |
| 02, 04, 05 | none: "Every planted bug was caught" | |

**Code never reached:** none for all six files. Every line and branch was reached.

### Full ML evaluation: mutation score (share of planted bugs caught)

| File | Function | Random (200 tests) | ECP | Search | ML |
|---|---|---|---|---|---|
| 01 | `bmi_category` | 0.62 | **1.00** (13 tests) | **1.00** | **1.00** |
| 01 | `discount` | 0.93 | **1.00** | **1.00** | 0.93 |
| 01 | `leap_year` | **1.00** | **1.00** | 0.92 | 0.92 |
| 02 | all 4 functions | 1.00 | 1.00 | 1.00 | 1.00 |
| 03 | `count_vowels`, `caesar` | 1.00 | 1.00 | 1.00 | 1.00 |
| 04 | both | 1.00 | 1.00 | 1.00 | 1.00 |
| 05 | all 3 | 1.00 | 1.00 | 1.00 | 1.00 |
| 06 | `triangle_type` | 0.88 | 0.88 | **0.92** | **0.92** |

`01_lab_manual.pdf` is the best one to demo: on `bmi_category`, 200 random tests catch 62% of the planted bugs, while 13 ECP tests catch all of them.

### Defect risk tab (highest risk)

| File | Riskiest function |
|---|---|
| 01 | `bmi_category` (0.39) |
| 02 | `average` (0.12) |
| 03 | `caesar` (0.42) |
| 04 | `is_armstrong` (0.17) |
| 05 | `remove_duplicates` (0.15) |
| 06 | `triangle_type` (0.30) |

### Oracles tab (best F1)

| File | Best oracle |
|---|---|
| 01 | rule, 0.86 |
| 02 | metamorphic, 0.80 |
| 03 | ML, 0.78 |
| 04 | ML, 0.56 |
| 05 | rule / metamorphic / hybrid, 0.50 |
| 06 | rule, 0.86 |

## Suggested demo order

1. **07** and **08**: show that the workbench rejects files with no usable code.
2. **01**: show code recovered from a PDF, and the strategy comparison.
3. **02**: show the Behaviour tab finding two real crashes in a student's submission.
4. **06**: show an equivalent mutant in `triangle_type` explained.
