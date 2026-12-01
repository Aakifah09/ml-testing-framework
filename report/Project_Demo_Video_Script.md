# Demo video script

Narration of `Project_Demo_Video.mp4`, which is about 22 minutes long. The same text is shown as captions in the video and is also in `Project_Demo_Video.srt`.

## Part 1: Introduction

### Testing any code automatically

Hello, and welcome to the demo of my project.

The title is: Implementation of Software Design Patterns for Machine Learning Applications in Automated Software Testing.

In this video I explain what the project does and why, the important technical words in simple language, and the seven design patterns.

Then I test eight different documents, live, in the web app.

### Why this project?

First, why do we need this project?

Testing means trying inputs on a program and checking whether the outputs are correct.

Doing this by hand is slow, and people easily miss important cases.

Machine learning can help, but most research tools need a specification first: a person has to write down the valid inputs and the correct answers for every program.

For a student's assignment, or code inside a lab manual, nobody writes that. And that code is often inside a PDF or Word file, and not always in Python.

So my goal was simple: give the app any code, even inside a document, and let it test that code completely by itself.

### What the app does: three jobs

The app does three jobs, and each one uses machine learning.

Job one is test generation: it creates good test inputs automatically.

Job two is defect prediction: it estimates which functions are most likely to contain bugs.

Job three is test oracles: it builds judges that decide whether an output is right or wrong, even when nobody told it the right answer.

### How it works, step by step

Here is how it works, step by step.

First it finds the code inside the document and repairs it, for example curly quotes and lost spaces.

Then it reads the code like a detective, to work out what kind of inputs each function takes.

Then it plants small fake bugs in copies of the code, and creates tests to see which fake bugs they catch.

Finally it ranks the risky functions, builds the judges, and shows everything on the web page.

Inside, every module follows the same five steps: load, preprocess, execute, evaluate and report. We call this the pipeline.

## Part 2: Key words in simple language

### Specification and test case

Now, the important words, in simple language.

A specification is a written description of how a program should behave. Our app does not need one.

A test case is one input together with the output we expect. For example, grade of 95 should give A.

And a test suite is simply a group of test cases.

### Mutant and mutation score

How do we know if our tests are any good? We plant fake bugs.

A mutant is a copy of the code with one small change. For example, score greater or equal to 90 becomes greater or equal to 91.

If a test gives a different answer on the mutant, we say the test killed it: the bug was caught.

The mutation score is the share of fake bugs that were caught. A score of 1 means 100 percent.

### Equivalent mutant

Sometimes a change makes no difference at all. This is called an equivalent mutant.

For example, in a maximum function, changing a greater or equal to b, into a greater than b, gives the same answer when a and b are equal.

No test can ever catch such a change, so the mutation score can stay below 100 percent even when the tests are perfect.

### Equivalence classes and boundaries

Equivalence classes are groups of inputs that behave the same way.

For a grade function, every score from 80 to 89 gives B, so one test from that group is enough.

But bugs like to hide at the edges, so we also test the boundaries: 89, 90 and 91.

Our app finds these groups automatically, from the numbers that appear in the code.

### Coverage

Coverage tells us how much of the code the tests actually ran.

Line coverage counts lines. Branch coverage counts both directions of every if statement: the true side and the false side.

100 percent branch coverage means every decision in the code was tried both ways.

### Four test strategies

The app has four ways, or strategies, to choose test inputs.

Random throws inputs blindly, like darts, and keeps all 200.

ECP, which means equivalence class partitioning, takes one input from each group, plus the edges.

Search keeps only inputs that do something new, and tweaks them to find more.

And ML-guided uses a small decision tree that predicts which path an input will take, and picks inputs that lead to rare or uncertain paths.

### Seed and budget

Two settings you will see in the app are the seed and the budget.

The seed is the starting number for the random number generator. Computers make their random choices from a starting number.

If we use the same seed, we get exactly the same random choices, and exactly the same results, every time. It is like shuffling a pack of cards in exactly the same way.

Our default seed is 42. It could be any number; what matters is that it stays the same.

The budget is the maximum number of times each strategy may run each function. The default is 200.

### Oracle: the judge

An oracle is a judge that decides whether an output is right or wrong.

The rule oracle learns rules from the code's behaviour, such as: if the input is negative, factorial always raises an error.

The metamorphic oracle checks relationships between two runs. For example, swapping the two inputs of a maximum function should give the same answer.

The ML oracle learns from examples what correct and wrong outputs look like, and the hybrid oracle lets all three vote together.

### Defect risk and F1

Defect prediction gives each function a risk score, based on how big and how complicated it is. These measurements are called McCabe and Halstead metrics.

To measure the judges and the models, we use precision, recall and F1.

Precision asks: when it said bug, how often was it right? Recall asks: of all the real bugs, how many did it find?

F1 combines both into one number between 0 and 1. Higher is better.

## Part 3: The seven design patterns

### Seven design patterns

Now the design patterns. A design pattern is a proven way to organise code, like a standard building plan.

We used seven of them, so that every part of the app can be replaced or extended without breaking the rest. This diagram shows how they connect.

### 1. Singleton

One: Singleton. Think of a school that has only one official timetable, and everyone reads the same copy.

In our app there is only one settings object, so every part uses the same settings and the same seed.

### 2. Factory

Two: Factory. At a restaurant you just say: one pizza. You don't build the oven yourself.

In our app, code asks for an object by name, like SVM or random forest, and the factory creates it. Adding a new model means registering one new class.

### 3. Strategy

Three: Strategy. Going to college by bus, car or bike: different methods, same goal.

Our four test methods all share one button called generate, and the four judges share one too, so they can be swapped freely.

### 4. Decorator

Four: Decorator. Like gift wrapping: you add something around the gift without changing it.

Every pipeline step is wrapped with a timer and a logger, without changing the step itself.

### 5. Observer

Five: Observer. Like YouTube subscribers: the channel posts once, and everyone gets notified.

The pipeline announces each step, and the screen, the log file and the report all listen. The live log you will see in the demo comes from this.

### 6. Adapter

Six: Adapter. Like a travel plug adapter.

Python and PicoLisp code are made to look the same to the rest of the app, and so are different machine learning libraries.

Because of this, a whole new language, PicoLisp, was added with zero changes to the rest of the code.

### 7. Ensemble

Seven: Ensemble. Like a panel of judges instead of just one.

Several models vote together on defect risk, and the three oracles vote together in the hybrid judge.

## Part 4: Live demo of the web app (all 8 test documents)

Now let's see the app. This is the web page, running on my laptop at localhost, port 8501.

It has three steps from top to bottom: choose the code, see the code that was found, and test it.

On the left are the settings.

Here we choose which jobs to run: test generation, defect prediction and test oracles.

Here are the four test strategies, and below them the four judges, or oracles.

This slider is the budget: 200 runs per function and strategy.

And this is the seed, 42, so that the results are repeatable.

We keep the defaults, and test eight documents, one after another.

Test one: a scanned PDF. It contains only a picture of code, with no real text.

The app says there is no text in the PDF, and that it needs OCR first, which means turning the picture into text.

It stops here, so nobody can start a test run with no code.

Test two: a Word file with meeting notes, and no code at all.

Again the app clearly says that no Python or PicoLisp code was found. Both bad inputs are handled safely.

Test three: a PDF lab manual. It has page headers, page numbers, and line numbers printed in front of the code.

The app found three programs. Let's open the first one.

The line numbers and headers are gone, and the indentation was rebuilt from the position of the text on the page.

Now I press Run tests.

The app starts the testing engine as a separate program, and shows its log live.

Behind the scenes, the settings singleton is filled in, and the factory creates the three modules.

Each module runs its five steps, wrapped by the timing and logging decorators, while observers print every step to this log.

First it works out the inputs and plants the fake bugs. Then the four strategies create tests.

Then the defect models score the functions, and finally the four judges are trained and tested.

*(The test run finishes.)*

Done. At the top are five headline numbers: functions tested, the best mutation score, kinds of crash, the riskiest function, and the best judge.

In the Tests tab, the left chart shows the mutation score of each strategy, and the right chart shows how many tests each one needed.

Random used 200 tests, while the smart strategies needed only around 10 to 15.

This table shows the most interesting case. For bmi category, 200 random tests caught only 62 percent of the fake bugs, while 13 ECP tests caught all of them, because ECP tests the boundaries.

The app also writes real test files that anyone can run with pytest. Here is one, and it can be downloaded.

Now the Debugging tab. The first table shows inputs that made the code crash.

Here, discount raises a value error when the percentage is negative. That is intended: it rejects invalid input, so it is not a bug.

The second table shows fake bugs that no test caught.

For bmi category, less than 18.5 changed to less than or equal survives, because a decimal number landing exactly on the boundary is extremely unlikely.

The Defect risk tab ranks the functions. bmi category is the riskiest, because it has the most decisions.

The Oracles tab shows how well each judge did on fake bugs it had never seen. Here the rule oracle is best, with an F1 of 0.86.

And the Files tab lets us download everything as one zip file, read the summary, and see the full log.

Test four: a student's Word assignment, with four functions.

Word had changed the quotes into curly quotes, and one function was inside a table. Here it is, already repaired.

Let's run it.

This time, watch what the app finds in the student's code. It does not only measure the tests; it also records every input that makes the code crash.

*(The test run finishes.)*

It found two kinds of crash. Let's open the Debugging tab.

These are real bugs. average crashes with division by zero when the list of marks is empty.

And percentage crashes when the maximum mark is zero. The student should handle both cases.

Below that: every fake bug was caught, and every line and branch was reached.

Test five: a Markdown tutorial, with Python, PicoLisp, and also a C program.

The app found two Python functions and one PicoLisp function. It skipped the C code with a clear message, because it only tests Python and PicoLisp.

Running it now. Both languages go through exactly the same pipeline, thanks to the adapter pattern.

The PicoLisp code runs on our own PicoLisp interpreter, written in Python, which records the same information as the Python tracer: lines, branches and comparisons.

*(The test run finishes.)*

In Debugging, one fake bug survived, in the PicoLisp max list function: greater than became greater or equal.

This is an equivalent mutant. When two numbers are equal, keeping either one gives the same maximum, so no test could ever catch it, and that is fine.

Test six: a Jupyter notebook with two functions, fibonacci and armstrong number.

Let's run it. Notebooks mix code cells with text cells; the app reads only the code.

*(The test run finishes.)*

Every fake bug was caught.

The only crash is fibonacci raising a value error for negative numbers, which the code does on purpose.

Test seven: a web page, in HTML, with three list functions.

Running it. In a web page, code sits inside special code tags; the app finds those blocks and ignores the rest.

*(The test run finishes.)*

Here the app found a real bug.

second largest crashes with an index error when the list has only one value, because then there is no second largest number.

And test eight: plain text exam answers, with no code markers at all, in both Python and PicoLisp.

Plain text is the hardest case, because nothing marks where code starts. The app recognises code by its shape, and keeps a block only if it really parses.

*(The test run finishes.)*

In the Tests tab, for triangle type, search and ML-guided caught 92 percent of the fake bugs, more than random did with 200 tests.

And in Debugging, the surviving changes are mostly equivalent. For example, factorial of 1 is 1, whether the check is greater than 1 or greater or equal to 1.

## Part 5: Summary

### What we saw

Let's summarise.

We tested eight documents. Six with code were tested completely, and the two without usable code were rejected safely.

The app found three real bugs, in average, percentage and second largest, without anyone telling it what the code should do.

The smart strategies needed far fewer tests than random testing, and caught as many bugs or more.

In the full project evaluation, 51 out of 56 functions passed with no specification, and the ML-guided strategy reached a mutation score of 0.946.

### The seven patterns, in one line each

And the seven design patterns made all of this easy to extend.

Singleton for one shared configuration, Factory to create objects by name, Strategy for swappable methods, and Decorator to add timing and logging.

Observer for the live log, Adapter so that two languages look the same, and Ensemble so that models and judges can vote.

Even this web page was added as one new file, with zero changes to the framework.

### Thank you

Thank you for watching.
