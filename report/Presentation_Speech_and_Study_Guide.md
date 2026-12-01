# Presentation speech and study guide

**Project:** Design Patterns for Machine Learning in Automated Software Testing
**Presenter:** Aakifah Minhaj | BITS Pilani, Dubai Campus

This guide has two parts.

- **Part A** is the speech for each of the 10 slides in `Project_Presentation.pptx`. The same text is in each slide's speaker notes, so you can see it in Presenter View. Each speech is about 1.5 minutes, so the whole talk is about 15 to 16 minutes.
- **Part B** teaches the project from start to finish: the testing ideas behind it, what happens in one run, each design pattern with the real code, the three modules, the results, and likely viva questions with answers.

Read Part B once before you practise Part A. The speeches are much easier to say when you understand what each sentence means.

---

# Part A: Speech for each slide

## Slide 1: Title

**On screen:** title, subtitle, your name, supervisor, three icons (patterns, testing, machine learning).

### What to say

> Good morning. My name is Aakifah Minhaj, and my project is "Implementation of Software Design Patterns for Machine Learning Applications in Automated Software Testing".
>
> The three icons on the right are the three ideas in this project. The first is design patterns, which are proven ways of organising code. The second is software testing: checking that a program does what it should. The third is machine learning, which we use to make testing smarter.
>
> In one sentence: I built a testing framework that uses machine learning for three jobs. It generates test cases, it predicts which code is likely to have bugs, and it decides whether a program's output is correct. The whole framework is organised with seven design patterns, so every part can be replaced or extended.
>
> The subtitle names the feature I am most proud of: it is specification-free. You can point it at any Python or PicoLisp function, even one copied from a PDF lab manual, and it tests that function without anyone writing down what the correct behaviour is.
>
> I will start with the problem, then explain the design and the patterns, then show the results, and finish with conclusions and future work.

## Slide 2: Testing tools stop where specifications end

**On screen:** four problems on the left; the Goal and the six objectives in the dark card on the right.

### What to say

> Let me start with the problem, on the left.
>
> Most machine-learning testing tools in research work on a fixed set of benchmark programs. For each program, someone has written the valid input ranges and the rules for a correct output by hand. So the tool cannot test anything new without more manual work.
>
> Second, real code often lives in documents. When you copy code out of a lab manual in PDF or Word, the quotes become curly quotes, page headers get mixed into the code, and Python loses its indentation.
>
> Third, most tools support one language only. Our course also uses PicoLisp, and most tools cannot trace it at all. Fourth, ML projects tend to become a tangle of glue code with no clear structure.
>
> So my goal, on the right, was to test any code, from a file or a document, with no specification written.
>
> That goal gave six objectives. First, a pattern-based architecture: seven design patterns and one pipeline. Next, the three testing activities: test case generation with four strategies, defect prediction with classifiers and an ensemble, and test oracles that decide whether an output is correct. These four were the original project brief.
>
> I added the last two, specification inference and support for documents and PicoLisp, because they make the framework independent of the programs it tests.

## Slide 3: One pipeline turns external code into tested programs

**On screen:** architecture diagram on the left, six numbered steps on the right.

### What to say

> This is the architecture. The diagram on the left shows the data flow, and the six steps on the right are what happens when you run the framework.
>
> Step one, extract. Code comes from source files or documents, either uploaded on the web page or given on the command line. Every program found is saved as a normal source file.
>
> Step two, adapt. Each function is wrapped by an adapter for its language. Python functions are traced through the Python syntax tree. PicoLisp functions run on my interpreter. After this step, the rest of the framework does not care which language a function was written in.
>
> Step three, infer. The framework reads the code to work out the type and range of each parameter and its equivalence classes. It also creates mutants: copies of the function with one small bug planted in each.
>
> Step four, generate. The four strategies build test suites, and each suite is written out as a runnable pytest file.
>
> Step five, predict and judge. Defect models rank the functions by risk, and oracles judge executions of faulty versions they have never seen.
>
> Step six, report. Every module runs the same five stages: Load, Preprocess, Execute, Evaluate and Report. Observers record every event in a log, an events file and a summary.

## Slide 4: Seven design patterns keep every part replaceable

**On screen:** pattern diagram, the list of seven patterns, the Payoff card.

### What to say

> These are the seven design patterns, the core of the project.
>
> **Singleton:** there is exactly one configuration object, one random seed and one model registry, so every module sees the same settings and results can be repeated.
>
> **Factory:** objects are created by name. The code asks the factory for "svm" or "random_forest" and never imports the class directly.
>
> **Strategy:** algorithms are interchangeable. The four test generators all share one interface, and so do the four oracles, so the module can loop over them without knowing which one it is running.
>
> **Decorator:** logging and timing are wrapped around any pipeline stage without changing that stage's code.
>
> **Observer:** the pipeline publishes events, and the console, the report file and MLflow listen to them independently.
>
> **Adapter:** scikit-learn and PyTorch models look the same to the framework, and so do Python and PicoLisp programs.
>
> **Ensemble:** several models vote together, both in the defect predictor and in the hybrid oracle.
>
> The payoff, shown in the card at the bottom: I added a whole second language, PicoLisp, as one more Adapter. Every strategy, every oracle and the defect module worked on it without a single change. That is the strongest evidence that the design works.

## Slide 5: Inputs and test classes come from the code itself

**On screen:** three rows on the left (documents, two languages, inferred inputs); the grade function and its 13 class chips on the right.

### What to say

> This slide shows how the framework avoids needing a specification.
>
> On the left, three things. First, documents as input. It reads PDF, Word, Markdown, notebooks and HTML, and repairs what copying breaks: curly quotes, page headers, line numbers and lost indentation. From three sample documents it recovered 12 programs, and all their generated regression tests passed.
>
> Second, two languages. Python is traced through its syntax tree. PicoLisp runs on my own interpreter, about 2,000 lines with around 120 built-in functions. Both give the same coverage and mutation data, so every later module works on both.
>
> Third, inferred inputs. Types come from how a parameter is used. If the code calls len(p), p is a list. If it computes p % 4, p is a number. Ranges come from the constants the parameter is compared with.
>
> On the right is a real example from the project, the grade function. Score is compared with 0, 100, 90, 80, 70 and 60. Those are the split points, and they give the 13 equivalence classes below. The orange chips are the boundaries, which are also tested one below and one above, because that is where bugs cluster.
>
> Nobody wrote these classes. They drive the ECP strategy, the class-coverage metric, the ML features and the mined oracle rules.

## Slide 6: Guided tests beat 200 random ones, even with no spec

**On screen:** mutation-score chart on the left; four numbers (0.946, 100%, 26/28, 25/28) and the benchmark card on the right.

### What to say

> Now the results. The chart shows the mutation score, the share of planted bugs each strategy caught, on the four built-in programs. Each strategy could run each program at most 200 times, with the seed fixed at 42.
>
> Random testing keeps all 200 inputs. The guided strategies keep only inputs that reach something new, so they end up with only 22 to 26 tests, which you can see in the labels. Even so, every guided strategy beats random. ML-guided is best at 0.946. It trains a decision tree to predict which path an input will take, then picks inputs it expects to take a rare path or is unsure about. That is active learning. Every guided strategy also reached 100% branch coverage, against 96.9% for random.
>
> The built-in programs come with written specifications, so the real test is code without one. I wrote 28 functions in Python and the same 28 in PicoLisp, in four categories, with no specification at all. 26 of 28 passed in Python and 25 of 28 in PicoLisp, so 51 of 56 overall. A function passed if its inputs were inferred, its regression tests passed, and its ECP suite reached full branch coverage with a mutation score of at least 0.8.
>
> The few misses were equivalent mutants, not weak tests. In a max function, changing "a >= b" to "a > b" returns the same value when a equals b, so no test can tell the difference. And the two languages behave almost identically, so the adapter layer does not distort the results.

## Slide 7: Mined oracles are precise; ML finds the most faults

**On screen:** F1 chart with three groups, three fact cards.

### What to say

> Next, test oracles. An oracle decides whether an output is correct. To evaluate them fairly, I ran the correct program and its mutants on many inputs and split both the mutants and the inputs, so each oracle is tested on faults it never saw in training.
>
> The blue bars are the built-in programs with written specifications. There, the rule oracle is excellent: an F1 of 0.94, with no false alarms.
>
> The orange and green bars are the benchmark functions in Python and PicoLisp, where nothing was written and the oracles had to mine their own rules from the correct program's behaviour. The mined rules are very precise, above 0.95, with a false-alarm rate of about 1%. That is because a rule is kept only if it held on every observation. The cost is lower recall: they miss more faults.
>
> Without a specification, the ML oracle has the best F1, about 0.66, but it raises more false alarms, around 7 to 8%.
>
> So the oracles complement each other. A useful way to see it: mined oracles detect a change in behaviour compared with the reference version, which is exactly what regression testing needs.

## Slide 8: Defect prediction: accuracy alone is misleading

**On screen:** F1 and ROC-AUC chart for five models, findings, Your own code card, KC1 note.

### What to say

> The third module is defect prediction. Each module of code is described by McCabe metrics, which measure complexity and branching, and Halstead metrics, which measure size and vocabulary. A classifier learns to predict whether a module is defective. The data has 2,000 modules shaped like the NASA datasets, and about 20% are defective.
>
> Before training, duplicates are removed, missing values are filled in, and the features are standardised.
>
> The key lesson is in the title: accuracy alone is misleading. The random forest has the highest accuracy, 0.81, but it finds only a third of the defective modules. Because 80% of modules are clean, a model can look accurate while missing most bugs. That is why I report F1 and ROC-AUC instead.
>
> The SVM has the best F1 at 0.51 and the neural network the best ROC-AUC at 0.79. The soft-voting ensemble is close to the best on every metric, which makes it the safe choice when you don't know which model will win.
>
> The card on the right shows the practical use. The same metrics are computed for every function you give the framework, so it ranks your own code by risk. Among the 26 examples, fizzbuzz in PicoLisp and binary_search came out on top. On the real NASA KC1 data, ROC-AUC is about 0.60 to 0.65, which is typical for that dataset.

## Slide 9: Upload any document and test it in the browser

**On screen:** four steps across the top; findings from a student's Word assignment on the left; the test documents on the right.

### What to say

> To make the framework usable without the command line, I added a web page.
>
> Across the top are the four steps. First, you upload a file: a PDF, Word document, Markdown file, notebook, web page, or a Python or PicoLisp source file. Second, the page shows the code it found, already repaired, so you can check it before testing. Third, you click Run tests, and the framework runs with a live log. It takes about 30 seconds. Fourth, the results appear in five tabs: Tests, Debugging, Defect risk, Oracles and Files.
>
> The card on the left shows a real example: a student's Word assignment. The page found two crashes that are real bugs. average of an empty list divides by zero, and so does percentage when the maximum is 0. It also repaired the curly quotes and the code inside a table automatically. All four functions were tested, and every planted bug was caught.
>
> On the right: I made eight test documents, one for each format, each with something to repair or a bug to find. Two of them, a scanned PDF and a file with no code, are rejected with a clear message.
>
> The design point is the last line in that card. The web page is one new file that runs the existing command line. Nothing in the framework had to change, which is the same benefit the design patterns gave when PicoLisp was added.

## Slide 10: Conclusion and future work

**On screen:** three takeaways (51/56, 1/8, 0), the Next steps card, "Thank you. Questions?"

### What to say

> To conclude, three numbers.
>
> 51 of 56: functions in two languages tested end to end with no specification written.
>
> One-eighth: the guided strategies used about one-eighth of random testing's suite size and got equal or better mutation scores.
>
> Zero: the number of framework changes needed to add PicoLisp or the web upload page. That is what the design patterns bought us.
>
> I should also be honest about the limits. The benchmark functions are small and deterministic, the results come from a single seed, and the defect predictor uses synthetic data by default.
>
> For future work, on the right: detecting equivalent mutants automatically, adding adapters for JavaScript and Java, using language models to propose expected outputs, testing classes and code with state, evaluating on real projects with more seeds, and hosting the web page for students or building an IDE plug-in.
>
> In summary, design patterns made the framework extensible, and specification inference made it independent of the programs it tests.
>
> Thank you. I'm happy to take questions.

---

# Part B: Learn the project from start to finish

## B1. The project in one paragraph

`mltest` is a Python framework that tests other programs automatically. You give it code, either built-in sample programs or your own files and documents. It works out what inputs the code accepts, generates test cases, plants bugs (mutants) to measure how good those tests are, predicts which code is risky, and builds oracles that decide whether an output is correct. Three machine-learning testing modules do the work. Seven design patterns hold them together, so that any part (a model, a strategy, an oracle, a language) can be added or replaced without editing the rest.

## B2. Testing ideas you must know

| Term | Meaning | Example from the project |
|---|---|---|
| **Test case** | One input plus a check on the output | `grade(95)` should be `"A"` |
| **Test suite** | A set of test cases | The 23 inputs chosen by the ML strategy |
| **Specification** | A written description of correct behaviour | Input ranges, rules and relations written by hand. This project removes the need for one |
| **Oracle** | Whatever decides PASS or FAIL for an output | A rule, a metamorphic relation or an ML model |
| **Line coverage** | Share of code lines executed by the suite | |
| **Branch coverage** | Share of if/else outcomes taken (both true and false) | Guided strategies reach 100% |
| **Mutant** | A copy of the program with one small bug planted | `score >= 90` changed to `score >= 91` |
| **Killing a mutant** | A test gives a different output on the mutant than on the original | `grade(90)`: original says A, mutant says B |
| **Mutation score** | Mutants killed ÷ total mutants. Measures how good a suite is at catching bugs | ML-guided: 0.946 |
| **Equivalent mutant** | A mutant that behaves exactly like the original, so no test can kill it | `max`: `a >= b` changed to `a > b` |
| **Equivalence class partitioning (ECP)** | Split the input domain into groups that should behave the same, and test one input from each | 13 classes for `grade` |
| **Boundary value analysis** | Test exactly at each edge, and one either side of it | 89, 90, 91 |
| **Metamorphic relation** | A rule linking two runs, used when you don't know the exact correct output | `sort(reversed(x)) == sort(x)` |
| **Regression test** | Checks that behaviour has not changed since a reference version | The generated pytest files |
| **Defect prediction** | Using code metrics to estimate which modules are likely to be buggy | |
| **McCabe metrics** | Complexity from the control-flow graph (cyclomatic complexity = decisions + 1) | |
| **Halstead metrics** | Size measures based on counts of operators and operands (volume, difficulty, effort) | |
| **Precision** | Of the items flagged, how many were really faulty | Mined rules: above 0.95 |
| **Recall** | Of the faulty items, how many were flagged | Random forest: 0.331 |
| **F1** | Harmonic mean of precision and recall, so it balances the two | |
| **ROC-AUC** | Probability that the model scores a random faulty item above a random clean one. 0.5 is guessing, 1.0 is perfect | Neural network: 0.790 |
| **Active learning** | The model chooses which examples to try next, where it learns most | The ML test strategy |

**Why accuracy misleads:** if 80% of modules are clean, a model that always answers "clean" gets 80% accuracy and finds zero bugs.

## B3. What happens in one run

Command: `python -m mltest` (all three modules on the built-in programs), or `python -m mltest -s examples/python/grading.py` for your own code.

1. **`mltest/__main__.py`** reads the command-line options and writes them into **`AppConfig`**, the Singleton. Options override `config/default.json`, which overrides the built-in defaults.
2. **`mltest/app.py` → `TestingFramework.run()`**:
   - Seeds every random generator (`seed_everything`), so the run can be repeated exactly.
   - Creates the observers by name through `ObserverFactory` (Factory).
   - For each module name, `ModuleFactory.create(name)` builds the module (Factory).
   - `build_pipeline()` turns the module's five methods into `Stage`s, wraps each in the logging and timing decorators (Decorator), and attaches the observers to the pipeline (Observer).
   - `pipeline.run()` executes Load → Preprocess → Execute → Evaluate → Report, passing one shared `PipelineContext` dictionary from stage to stage.
3. Inside the modules, strategies are created by name (Factory) and called through one interface (Strategy). Programs are reached through `ProgramAdapter` or `PicoLispAdapter` (Adapter), and models through `SklearnAdapter`, `PyTorchAdapter` or `EnsemblePredictor` (Adapter and Ensemble).
4. Output goes to `results/run_<timestamp>/`: `run.log`, `events.json`, `config.json`, `summary.md`, the generated pytest files, CSVs and so on.

How the pieces fit, from `app.py`:

```python
def build_pipeline(module, decorators=()):
    pipeline = Pipeline(module.name)
    module.bind(pipeline)                     # module events go out through the pipeline (Observer)
    for stage in module.stages():             # load, preprocess, execute, evaluate, report
        pipeline.add_stage(decorate(stage, decorators))   # wrapped in logging and timing (Decorator)
    return pipeline
```

## B4. The seven design patterns

For each pattern: the problem it solves, the idea, where it is in the code, and a one-line answer for the viva.

### 1. Singleton (creational): `mltest/core/config.py`

- **Problem:** every module needs the same settings and the same random seed. If each module made its own copy, they could disagree, and results would not be repeatable.
- **Idea:** a class that can only ever have one instance. Asking for it again returns the same object.
- **Code:**

```python
class SingletonMeta(type):
    _instances = {}
    _lock = threading.RLock()
    def __call__(cls, *args, **kwargs):
        with SingletonMeta._lock:                 # thread-safe
            if cls not in SingletonMeta._instances:
                SingletonMeta._instances[cls] = super().__call__(*args, **kwargs)
        return SingletonMeta._instances[cls]

class AppConfig(metaclass=SingletonMeta): ...     # one configuration
class ModelManager(metaclass=SingletonMeta): ...  # one registry of trained models
```

- `AppConfig() is AppConfig()` is always `True`. `reset_instance()` exists so that unit tests can start from a clean state.
- **Viva line:** "The Singleton guarantees one configuration and one seed for the whole run, which makes results reproducible. I implemented it with a metaclass and a lock, so it is thread-safe."

### 2. Factory (creational): `mltest/core/factory.py`

- **Problem:** if modules imported concrete classes (`from sklearn.svm import SVC`), adding a model would mean editing every module that uses models.
- **Idea:** create objects by name from a registry. A new class registers itself, and nothing else changes.
- **Code:**

```python
class Factory:
    def __init_subclass__(cls, **kw):
        cls._creators = {}                       # each factory gets its own registry
    @classmethod
    def register(cls, key):                      # used as a decorator
        def decorator(creator):
            cls._creators[key] = creator
            return creator
        return decorator
    @classmethod
    def create(cls, key, **kwargs):
        return cls._creators[key](**kwargs)      # unknown key -> helpful error listing what exists

@TestStrategyFactory.register("ml")
class MLTestStrategy(TestGenerationStrategy): ...
```

- There are eight factories: DataLoader, Model, TestStrategy, DefectStrategy, OracleStrategy, Module, Observer and Decorator. `python -m mltest --list` prints everything they can create.
- **Viva line:** "Clients ask for objects by name, such as `ModelFactory.create('svm')`. Adding a model is one registered class, with no change to client code. That is the open/closed principle."

### 3. Strategy (behavioural): the `strategies.py` files in each module

- **Problem:** there are several algorithms for the same job: four ways to generate tests, four oracles, single model versus ensemble.
- **Idea:** give the algorithms one shared interface, so the caller can swap them freely.
- **Code:**

```python
class TestGenerationStrategy(ABC):
    @abstractmethod
    def generate(self, program, budget) -> list[tuple]: ...

class OracleStrategy(ABC):
    def train(self, observations): ...
    def check(self, obs) -> Verdict: ...
```

- **Test generation strategies** (`mltest/modules/test_generation/strategies.py`):
  - `random`: picks inputs uniformly from the inferred domain and keeps all of them. This is the baseline.
  - `equivalence`: one input per equivalence class, plus each boundary ±1.
  - `search`: evolutionary search. It starts with random inputs, then mutates inputs already in the archive. `CoverageArchive.offer()` keeps a test only if it reaches a new branch, line, boundary distance, class or output category. Parents that run more lines are preferred.
  - `ml`: active learning. After a random warm-up (25% of the budget), each round builds a pool of 60 candidate inputs. A decision tree, trained on what has run so far, predicts which execution path each candidate will take. The strategy then runs the 5 candidates with the highest score, where score = rarity of the predicted path + uncertainty (1 − highest probability).
- **Oracles** (`mltest/modules/test_oracle/strategies.py`): `rule`, `metamorphic`, `ml` and `hybrid`. See B5.
- **Viva line:** "Each module loops over strategy names, creates each one through the factory, and calls the same method on it. The module never knows which algorithm it is running."

### 4. Decorator (structural): `mltest/core/decorators.py`

- **Problem:** we want logging and timing on every pipeline stage without copying that code into each stage.
- **Idea:** a wrapper that has the same interface as the object it wraps and adds behaviour before and after it. Wrappers can be stacked.
- **Code:**

```python
class StageDecorator(Stage):           # IS a Stage
    def __init__(self, inner: Stage):  # and HAS a Stage
        self._inner = inner
    def run(self, context):
        return self._inner.run(context)

class TimingDecorator(StageDecorator):
    def run(self, context):
        start = perf_counter()
        result = super().run(context)
        result["timings"][self.name] = perf_counter() - start
        return result

# TimingDecorator(LoggingDecorator(load_stage))
```

- Decorators are also created through `DecoratorFactory` and chosen in the config (`"decorators": ["logging", "timing"]`).
- **Viva line:** "The decorator both is a Stage and wraps a Stage, so the pipeline cannot tell the difference. This is the same idea as Python's `@decorator` syntax, but implemented as classes on objects."

### 5. Observer (behavioural): `mltest/core/observer.py`

- **Problem:** several outputs want to know what is happening (console, report file, MLflow), and the pipeline should not depend on any of them.
- **Idea:** the subject keeps a list of observers and notifies all of them when something happens. Observers can be added or removed freely.
- **Code:**

```python
class Subject:
    def attach(self, observer): self._observers.append(observer)
    def notify(self, event_type, **payload):
        event = Event(event_type, self.name, payload)
        for observer in self._observers:
            observer.update(event)

class Pipeline(Subject):    # the pipeline is the subject
    def run(self, ctx):
        self.notify("pipeline_started", ...)
        for stage in self._stages:
            self.notify("stage_started", stage=stage.name)
            ...
```

- The observers are `ConsoleObserver` (prints readable lines), `ReportObserver` (saves events to `events.json`) and `MLflowObserver` (experiment tracking). Modules also publish their own messages through `module.emit()`.
- **Viva line:** "The pipeline only knows it has a list of observers. Adding MLflow tracking was one new observer class, with no change to the pipeline."

### 6. Adapter (structural): `mltest/models/adapters.py`, `mltest/programs/adapter.py`, `mltest/programs/picolisp/adapter.py`

- **Problem:** different libraries and languages have different interfaces. scikit-learn uses `fit` and `predict`, PyTorch uses training loops and tensors, and Python and PicoLisp functions are executed and traced in completely different ways.
- **Idea:** wrap each one so that it presents the single interface the framework expects.
- **Two uses in this project:**
  - **Model adapters:** `ModelAdapter` defines `fit`, `predict` and `predict_proba`. `SklearnAdapter` passes these straight through. `PyTorchAdapter` wraps a training loop and tensors behind the same three methods.
  - **Program adapters:** `ProgramAdapter` (Python) and `PicoLispAdapter` both provide `run(inputs)`, which returns an `ExecutionResult` with the output, error, lines executed, branches taken and comparison distances. Both also provide parameters, an equivalence partition, mutants and static metrics. Python is instrumented by rewriting its AST (`_CompareInstrumenter` records every comparison). PicoLisp is traced by my interpreter (`picolisp/interpreter.py`, about 1,270 lines, plus a reader and analysis module, about 2,000 lines in total).
- **Viva line:** "Because both languages give the same data through the same interface, every strategy, oracle and the defect module worked on PicoLisp unchanged. That is the payoff slide."

### 7. Ensemble: `mltest/models/ensemble.py` and `HybridOracle`

- **Problem:** no single model is best on every metric, as slide 8 shows.
- **Idea:** combine several models and let them vote. (Strictly, Ensemble is an ML technique rather than a Gang-of-Four pattern. Structurally it is a **Composite**: an `EnsemblePredictor` is itself a `ModelAdapter` made of `ModelAdapter`s.)
- **Code:**

```python
class EnsemblePredictor(ModelAdapter):           # an ensemble is also a model (Composite)
    def predict_proba(self, X):
        if self.voting == "soft":                # average the members' probabilities
            return np.average([m.predict_proba(X) for m in self.members], axis=0, weights=self.weights)
        # hard voting: weighted share of the members' votes
```

- `HybridOracle` does the same for oracles. Rule, metamorphic and ML each give a verdict, and the hybrid takes a majority (a tie counts as FAIL, to be safe) or "any FAIL".
- **Viva line:** "Soft voting averages probabilities. The ensemble was close to the best model on every metric, so it is the safe choice when you don't know in advance which model will win."

### How the patterns work together

```
User / CLI ──> AppConfig (Singleton)
                  │
                  ▼
        ModuleFactory.create("test_generation")       (Factory)
                  │
                  ▼
        Pipeline = 5 Stages, each wrapped              (Decorator)
        observers attached                             (Observer)
                  │
                  ▼ execute stage
        TestStrategyFactory.create("ml")               (Factory)
        strategy.generate(program, budget)             (Strategy)
            program = ProgramAdapter / PicoLispAdapter (Adapter)
            model   = ModelFactory.create("decision_tree") -> SklearnAdapter (Adapter)
        EnsemblePredictor / HybridOracle               (Ensemble)
```

## B5. The three modules

All three extend `TestingModule` (`mltest/modules/base.py`) and implement `load`, `preprocess`, `execute`, `evaluate` and `report`. This is the **Template Method** idea: the base class fixes the order of the steps, and subclasses fill them in. Mention this if asked about other patterns.

### Module 1: Test case generation (`mltest/modules/test_generation/`)

- **Load:** gets the programs (built-in, or from `--source`).
- **Preprocess:** infers parameters and equivalence classes, and generates mutants.
- **Execute:** runs each strategy with a budget of 200 executions.
- **Evaluate:** measures line, branch, boundary and class coverage, mutation score and time.
- **Report:** writes CSVs, `caught_bugs.csv` (which input killed which mutant) and runnable pytest files.
- **Mutation operators** (`mltest/programs/mutation.py`, which works on the Python AST):
  - Swap comparison operators (`<` ↔ `<=`, and so on).
  - Swap arithmetic operators (`+` ↔ `-`, and so on).
  - Swap `and` ↔ `or`.
  - Change an integer constant `c` to `c + 1`.
  - PicoLisp has its own equivalent operators.

### Module 2: Defect prediction (`mltest/modules/defect_prediction/`)

- **Load:** synthetic NASA-style data (2,000 modules, about 20% defective), a CSV file, or OpenML (`--openml kc1`).
- **Preprocess:** removes duplicates, fills in missing values, makes a stratified 70/30 split, and standardises with `StandardScaler`. The scaler is fitted on the training data only, so no information leaks from the test data.
- **Execute:** trains decision tree, SVM, random forest and neural network models, plus the soft ensemble.
- **Evaluate:** accuracy, precision, recall, F1 and ROC-AUC. It then computes the same McCabe and Halstead metrics for every external function (`mltest/programs/metrics.py`) and ranks them by predicted risk.

### Module 3: Test oracles (`mltest/modules/test_oracle/`)

- **Building the data:**
  - Generate 60 inputs.
  - Run the correct program and every mutant on them.
  - Each run is labelled PASS if its output matches the correct program's output, and FAIL otherwise.
  - Mutants and inputs are both split 50/50, so every oracle is tested on faults it never saw.
- **Rule oracle:** checks rules. If none were written, it **mines** them from the correct runs (`mltest/programs/invariants.py`): output types, value ranges, and "inputs in class C always give output v". Only rules that held on every observation are kept, which is why precision is so high.
- **Metamorphic oracle:** runs a transformed follow-up input and checks the relation between the two outputs. Relations are inferred by trying candidate transforms (swap arguments, reverse a list, negate a number, and so on) and keeping those that always held for the correct program, for example "same output" or "negated output".
- **ML oracle:** a random forest, one per program, learns PASS or FAIL from input features plus encoded output features.
- **Hybrid oracle:** majority vote of the three.

## B6. Specification inference and documents

- **Type inference** (`mltest/programs/inference.py`): an AST visitor collects "votes" from how each parameter is used. `len(p)` or `for x in p` votes for a list, `p % 4` for an int, `p.upper()` for a string, and a type annotation counts strongly. If a function calls a helper, facts about the helper's parameters are passed back to the caller (`propagate_call_facts`).
- **Ranges:** taken from the constants a parameter is compared with and from the moduli it is divided by, with a margin around them. In the appendix example, `grade`'s score was given the range [-50, 150].
- **Override:** if an inferred range is wrong, a small `--spec` JSON file can pin it (see `examples/python/grading.spec.json`). This is optional.
- **Partitions** (`mltest/programs/partition.py`): the split points become the classes `< c`, `= c` and between neighbouring points. Lists and strings also get classes such as empty, one element and many elements.
- **Documents** (`mltest/programs/documents.py`): extracts code from PDF, DOCX, MD, IPYNB and HTML, then repairs quotes, headers, line numbers and indentation. Only code that parses is kept. Code in other languages is reported and skipped.

## B7. Results: how to explain each number

| Claim | Number | Why it is true |
|---|---|---|
| Guided suites are much smaller | 22–26 tests vs 200 | The archive keeps only inputs that reach something new |
| ...yet catch more bugs | 0.887–0.946 vs 0.873 | Boundary-seeking inputs kill off-by-one and operator mutants |
| Full branch coverage | 100% vs 96.9% | Random sampling rarely hits narrow branches, such as an exact equality |
| Specification-free benchmark | 51/56 | Failures were caused by equivalent mutants, not missed branches |
| Rule oracle with a written spec | F1 0.94 | Human-written rules are complete and exact |
| Mined rules | Precision above 0.95, about 1% false alarms | A rule is kept only if it always held |
| ML oracle without a spec | F1 about 0.66 | Learns patterns that rules miss, but makes some false alarms (7–8%) |
| Random forest accuracy is misleading | 0.813 accuracy, 0.331 recall | 80% of modules are clean |
| KC1 real data | ROC-AUC about 0.60–0.65 | Real defect data is noisy, and this is typical in the literature |

## B8. Limitations (say them before you are asked)

- The benchmark functions are small, pure and deterministic. There are no classes, files, network access or randomness inside them.
- All results come from one seed (42). Several seeds and confidence intervals would make them stronger.
- Equivalent mutants are not detected automatically, so they lower the mutation score.
- Mined oracles check consistency with a reference version, not true correctness. If the reference itself is buggy, the oracle learns the bug. That is why they suit regression testing.
- The defect data is synthetic by default. Real KC1 results are lower.
- The risk scores rank functions. They are not calibrated probabilities that a function has a defect.

## B9. Likely viva questions and answers

1. **Why use design patterns at all?**
   To keep the framework open for extension but closed for modification. The proof is that PicoLisp, new strategies and new oracles were each added as new registered classes with no edits to existing modules.

2. **What is the difference between Factory and Strategy?**
   Factory decides *which object to create* (by name). Strategy is about *using* interchangeable algorithms through one interface. In this project they work together: the factory creates the strategy, and the module calls `generate()` on it.

3. **Decorator vs Adapter: both wrap an object. What is the difference?**
   A decorator keeps the *same* interface and adds behaviour, such as timing. An adapter *changes* an interface into the one the framework expects, for example PyTorch into `fit` and `predict`.

4. **Why is the Singleton thread-safe, and isn't a Singleton global state?**
   A re-entrant lock guards creation. It is effectively global state, so I limited it to configuration and the model registry, and added `reset_instance()` so tests are isolated.

5. **What is mutation testing, and why use it instead of coverage?**
   Coverage only shows that code *ran*. Mutation score shows that the tests would *notice a bug*. A suite can reach 100% coverage and still miss faults.

6. **What is an equivalent mutant? Give an example.**
   A change that does not alter behaviour, so no test can kill it. In `max(a, b)`, changing `a >= b` to `a > b` returns the same value when `a == b`.

7. **How does the ML-guided generator work?**
   It is active learning. A decision tree predicts which path a candidate input will take. Candidates predicted to take rare paths, or where the model is uncertain, are executed first. Only inputs that add new coverage are kept.

8. **How do you get oracles without a specification?**
   Rules and metamorphic relations are mined from the correct program's behaviour and kept only if they always held. The ML oracle learns from labelled runs of the correct program and its mutants.

9. **Isn't that circular? The oracle learns from the program it is testing.**
   Yes, it checks consistency with a reference version. That is exactly regression testing: it catches changes that break existing behaviour. True correctness still needs a human or a specification.

10. **How did you evaluate the oracles fairly?**
    Both the mutants and the inputs were split, so each oracle was tested on faults and inputs it never saw during training.

11. **Why F1 and ROC-AUC instead of accuracy?**
    The classes are imbalanced (20% defective). The random forest reached 0.81 accuracy but found only a third of the defects.

12. **What do soft voting and hard voting mean?**
    Soft voting averages the members' predicted probabilities. Hard voting counts each member's predicted label as one vote.

13. **How does type inference work?**
    Usage votes from the AST: `len(p)` suggests a list, `p % 4` a number, and so on. Ranges come from compared constants. Facts from helper functions are passed back to their callers.

14. **Why PicoLisp, and why write your own interpreter?**
    To prove the architecture is language-independent. No existing PicoLisp runtime gives line, branch and comparison tracing from Python, so the interpreter records exactly what the adapter needs.

15. **What happens to code in a PDF?**
    The text is extracted, quotes, headers and line numbers are cleaned up, and indentation is rebuilt. Only code that parses is kept. Scanned PDFs are reported as needing OCR, and other languages are skipped.

16. **Which other patterns appear?**
    Template Method in `TestingModule` (a fixed sequence of five steps), Composite in `EnsemblePredictor`, and the Pipeline (pipes and filters) architecture.

17. **How are results reproducible?**
    One seed in the Singleton config. `seed_everything()` seeds Python, NumPy and PyTorch, and every strategy receives the same seed. Each run also saves its `config.json`.

18. **What would you do next?**
    Equivalent-mutant detection, JavaScript and Java adapters, LLM-proposed expected outputs, testing stateful code, and evaluation on real projects with more seeds.

## B10. The web upload page (`streamlit_app.py`)

**What it does:** upload a document or code file, see the code it found, click Run tests, then browse the results in tabs (Tests, Debugging, Defect risk, Oracles, Files).

**How it works:**
1. `st.file_uploader` saves the file to `results/uploads/`.
2. `find_code()` calls `extract_programs()` from `documents.py` and shows each program. It is cached with `st.cache_data`.
3. Run tests builds a command (`python -m mltest -s <file> --output results/web ...`) from the sidebar settings and runs it with `subprocess.Popen`. Each output line is streamed into `st.status`, so the log is live.
4. The results folder is read from the last line of the log and kept in `st.session_state`. The page then reads the CSV files and shows them with `st.metric`, `st.bar_chart` and `st.dataframe`.

**The Debugging tab shows four things:**
- inputs that make the code crash (from the `error` column of `test_cases.csv`),
- planted bugs no test caught (`surviving_mutants.csv`),
- functions not fully covered,
- which input revealed which bug (`caught_bugs.csv`).

It finds problems; it does not fix code.

**Viva questions about the page:**
- *Why run the framework as a separate process?* The configuration is a Singleton, so there is only one per Python process. A fresh process gives every run clean settings, needs no change to the framework, and behaves exactly like the command line.
- *Which pattern idea does it show?* Extension without modification. The page is one new file on top of the command-line interface, just as PicoLisp was one new Adapter.
- *How was it tested?* With Streamlit's `AppTest`, which runs the page without a browser, on all 8 documents in `examples/test_documents/`. Their expected results are in that folder's README.

**Start it:** `python -m streamlit run streamlit_app.py`, then open http://localhost:8501.

## B11. Demo commands (if asked to show it working)

```bash
python -m mltest --list                                         # everything the factories can create
python -m mltest --programs -s examples/python/grading.py -f grade   # what was inferred
python -m mltest -m test_generation -s examples/python/grading.py    # tests + mutation score
python -m mltest -s examples/documents/lab_manual.pdf           # code straight from a PDF
python -m mltest -s examples/picolisp/math.l                    # PicoLisp
python -m mltest -m defect_prediction --openml kc1              # real NASA data (needs internet)
python -m pytest tests                                          # the framework's own tests
python -m streamlit run streamlit_app.py                        # the web upload page
```

Results appear in `results/run_<timestamp>/`. Open `summary.md` first.
