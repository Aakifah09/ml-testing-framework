// Builds the 10-slide project presentation: report/Project_Presentation.pptx
//
//   NODE_PATH=<folder with node_modules> node report/build_slides.js <path to pptx skill apply_theme.js>
//
// Needs pptxgenjs, react, react-dom, react-icons and sharp. Content and numbers follow
// report/Project_Report_30_pages (seed 42 runs and report/benchmark_results.json).
const path = require("path");
const pptxgen = require("pptxgenjs");
const React = require("react");
const ReactDOMServer = require("react-dom/server");
const sharp = require("sharp");
const fa = require("react-icons/fa");

const HERE = __dirname;
const FIG = path.join(HERE, "figures");
const OUT = path.join(HERE, "Project_Presentation.pptx");
const applyThemePath = process.argv[2];

// Speaker notes: the "What to say" speech of each slide in Presentation_Speech_and_Study_Guide.md
const fs = require("fs");
const GUIDE = fs.readFileSync(path.join(HERE, "Presentation_Speech_and_Study_Guide.md"), "utf8").replace(/\r/g, "");
function speech(n) {
  const block = GUIDE.split(/^## Slide /m).find((b) => b.startsWith(n + ":"));
  if (!block) throw new Error("no speech for slide " + n);
  const say = block.split("### What to say")[1].split(/^(?:### |---)/m)[0];
  return say.split("\n").filter((l) => l.startsWith(">")).map((l) => l.replace(/^> ?/, ""))
    .join("\n").replace(/\*\*/g, "").replace(/\n{3,}/g, "\n\n").trim();
}

const THEME = {
  name: "Testbench",
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "1C2A2E", lt1: "FFFFFF", dk2: "0E4A55", lt2: "EDF3F3",
    accent1: "2A78D6", accent2: "EB6834", accent3: "1BAF7A", accent4: "EDA100",
    accent5: "0E4A55", accent6: "6250D6", hlink: "2A78D6", folHlink: "6250D6",
  },
};
const HEX = { ink: "1C2A2E", muted: "5F6B6E", grid: "DDE3E3", teal: "0E4A55", blue: "2A78D6",
  orange: "EB6834", aqua: "1BAF7A", light: "EDF3F3", white: "FFFFFF" };

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";            // 13.33 x 7.5 in
pres.title = "Implementation of Software Design Patterns for Machine Learning Applications in Automated Software Testing";
pres.author = "Aakifah Minhaj";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
const C = pres.SchemeColor;

// ------------------------------------------------------------------ layouts
pres.defineSlideMaster({
  title: "Title Dark",
  background: { color: C.text2 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 1.2, w: 9.6, h: 2.7, fontSize: 34,
      bold: true, color: C.background1, valign: "bottom", align: "left", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 4.1, w: 9.2, h: 1.0, fontSize: 20,
      color: C.background2, valign: "top", align: "left", margin: 0 }, text: "" } },
  ],
});
pres.defineSlideMaster({ title: "Dark", background: { color: C.text2 }, objects: [] });
pres.defineSlideMaster({
  title: "Content",
  background: { color: C.background1 },
  margin: [0.5, 0.6, 0.6, 0.6],
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 12.1, h: 0.9, fontSize: 32,
      bold: true, color: C.text2, valign: "middle", align: "left", margin: 0 }, text: "" } },
    { text: { text: "Design patterns for ML in automated software testing  |  Aakifah Minhaj", options: {
      x: 0.6, y: 7.0, w: 8, h: 0.3, fontSize: 10, color: C.text1, transparency: 40, margin: 0 } } },
  ],
  slideNumber: { x: 12.2, y: 7.0, w: 0.5, h: 0.3, fontSize: 10, color: HEX.muted, align: "right" },
});

// ------------------------------------------------------------------ helpers
async function icon(Comp, color, size = 256) {
  const svg = ReactDOMServer.renderToStaticMarkup(React.createElement(Comp, { color: "#" + color, size }));
  const buf = await sharp(Buffer.from(svg)).png().toBuffer();
  return "image/png;base64," + buf.toString("base64");
}

async function iconCircle(slide, Comp, x, y, d, name, fill = C.text2, iconColor = HEX.white) {
  slide.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: fill }, line: { color: fill },
    objectName: name + " circle" });
  const pad = d * 0.25;
  slide.addImage({ data: await icon(Comp, iconColor), x: x + pad, y: y + pad, w: d - 2 * pad, h: d - 2 * pad,
    altText: name, objectName: name + " icon" });
}

function card(slide, x, y, w, h, name, fill = C.background2) {
  slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.12, fill: { color: fill },
    line: { color: fill }, objectName: name });
}

function text(slide, t, opts) {
  slide.addText(t, Object.assign({ isTextBox: true, margin: 0, fontSize: 15, color: C.text1, valign: "top" }, opts));
}

function stat(slide, value, label, x, y, w, name, valueColor = C.accent2) {
  text(slide, value, { x, y, w, h: 0.95, fontSize: 48, bold: true, color: valueColor,
    fontFace: THEME.headFontFace, objectName: name + " value" });
  text(slide, label, { x, y: y + 0.95, w, h: 0.6, fontSize: 13, color: C.text1, objectName: name + " label" });
}

function chartBase(extra) {
  return Object.assign({
    catAxisLabelColor: HEX.muted, valAxisLabelColor: HEX.muted,
    catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", catAxisLabelFontSize: 12, valAxisLabelFontSize: 11,
    valGridLine: { color: HEX.grid, size: 0.75 }, catGridLine: { style: "none" },
    showValue: true, dataLabelPosition: "outEnd", dataLabelFontFace: "+mn-lt", dataLabelFontSize: 11,
    dataLabelColor: HEX.ink, legendFontFace: "+mn-lt", legendFontSize: 12, legendColor: HEX.ink,
    titleFontFace: "+mn-lt", titleFontSize: 14, titleColor: HEX.ink, barGapWidthPct: 60,
    valAxisLineShow: false,
  }, extra);
}

function content(title, section) {
  const s = pres.addSlide({ masterName: "Content", sectionTitle: section });
  s.addText(title, { placeholder: "title" });
  return s;
}

// ------------------------------------------------------------------ slides
async function build() {
  // 1 Title -------------------------------------------------------------------------------
  pres.addSection({ title: "Introduction" });
  let s = pres.addSlide({ masterName: "Title Dark", sectionTitle: "Introduction" });
  s.addText("Implementation of Software Design Patterns for Machine Learning Applications in Automated Software Testing", { placeholder: "title" });
  s.addText("Specification-free test generation, defect prediction and test oracles for Python and PicoLisp",
    { placeholder: "body" });
  text(s, [
    { text: "Aakifah Minhaj", options: { bold: true, breakLine: true } },
    { text: "Supervisor: Vijayakumar Balakrishnan, Department of Computer Science", options: { breakLine: true } },
    { text: "BITS Pilani, Dubai Campus  |  November 2026" },
  ], { x: 0.8, y: 5.55, w: 9, h: 1.2, fontSize: 15, color: C.background1, objectName: "presenter" });
  const titleIcons = [[fa.FaCogs, "patterns"], [fa.FaVial, "testing"], [fa.FaBrain, "machine learning"]];
  for (let i = 0; i < titleIcons.length; i++) {
    await iconCircle(s, titleIcons[i][0], 10.9, 1.3 + i * 1.65, 1.3, titleIcons[i][1], C.accent2);
  }
  s.addNotes(speech(1));

  // 2 Problem and objectives ---------------------------------------------------------------
  s = content("Testing tools stop where specifications end", "Introduction");
  const problems = [
    [fa.FaListOl, "Fixed benchmark programs", "Input ranges and correctness rules are written by hand for every program."],
    [fa.FaFilePdf, "Code lives in documents", "PDF and Word files bring curly quotes, page headers and lost indentation."],
    [fa.FaLanguage, "One language only", "Most testing tools cannot trace anything but Python."],
    [fa.FaProjectDiagram, "ML glue code grows", "Models, data and experiments get tangled without a clear architecture."],
  ];
  for (let i = 0; i < problems.length; i++) {
    const y = 1.55 + i * 1.3;
    await iconCircle(s, problems[i][0], 0.6, y, 0.75, problems[i][1]);
    text(s, problems[i][1], { x: 1.6, y: y - 0.02, w: 5.3, h: 0.4, fontSize: 17, bold: true, color: C.text2,
      objectName: "problem " + (i + 1) + " title" });
    text(s, problems[i][2], { x: 1.6, y: y + 0.4, w: 5.3, h: 0.7, fontSize: 14, objectName: "problem " + (i + 1) + " text" });
  }
  card(s, 7.3, 1.55, 5.4, 5.05, "goal card", C.text2);
  text(s, "Goal", { x: 7.65, y: 1.8, w: 4.8, h: 0.4, fontSize: 15, bold: true, color: C.accent2, objectName: "goal label" });
  text(s, "Test any code, from a file or a document, with no specification written.", { x: 7.65, y: 2.2, w: 4.8,
    h: 1.0, fontSize: 19, color: C.background1, fontFace: THEME.headFontFace, objectName: "goal text" });
  text(s, "Six objectives", { x: 7.65, y: 3.35, w: 4.8, h: 0.4, fontSize: 15, bold: true, color: C.accent2,
    objectName: "objectives label" });
  const objectives = [
    ["Pattern-based architecture", "7 patterns, one pipeline"],
    ["Test case generation", "random, ECP, search, ML"],
    ["Defect prediction", "classifiers and an ensemble"],
    ["Test oracles", "rule, metamorphic, ML, hybrid"],
    ["Specification inference", "types, ranges, classes"],
    ["Documents and PicoLisp", "any source, two languages"],
  ];
  text(s, objectives.flatMap((o, i) => [
    { text: o[0], options: { bold: true, bullet: { type: "number" } } },
    { text: "  " + o[1], options: { color: C.background2, breakLine: i < objectives.length - 1 } },
  ]), { x: 7.65, y: 3.8, w: 4.8, h: 2.6, fontSize: 14, color: C.background1, paraSpaceAfter: 4,
    objectName: "objectives list" });
  s.addNotes(speech(2));

  // 3 Architecture --------------------------------------------------------------------------
  pres.addSection({ title: "Design" });
  s = content("One pipeline turns external code into tested programs", "Design");
  s.addImage({ path: path.join(FIG, "fig1_pipeline.png"), x: 0.6, y: 1.4, w: 3.9, h: 5.55,
    altText: "Architecture: input, document extractor, Python and PicoLisp adapters, specification inference, " +
      "equivalence class partitioning, pipeline, three modules, mutation analysis, outputs",
    objectName: "architecture figure" });
  const steps = [
    ["Extract", "Code comes from files or documents, uploaded on the web page or given on the command line."],
    ["Adapt", "Each function is wrapped by its language adapter: Python AST or PicoLisp interpreter."],
    ["Infer", "Parameter types, ranges and equivalence classes come from the code; mutants are generated."],
    ["Generate", "Four strategies build suites, written as runnable pytest files."],
    ["Predict and judge", "Defect models rank functions by risk; oracles judge executions of unseen faults."],
    ["Report", "Every module runs Load > Preprocess > Execute > Evaluate > Report, logged by observers."],
  ];
  for (let i = 0; i < steps.length; i++) {
    const y = 1.5 + i * 0.9;
    s.addShape(pres.shapes.OVAL, { x: 5.1, y, w: 0.55, h: 0.55, fill: { color: C.accent2 }, line: { color: C.accent2 },
      objectName: "step " + (i + 1) + " marker" });
    text(s, String(i + 1), { x: 5.1, y, w: 0.55, h: 0.55, fontSize: 16, bold: true, color: C.background1,
      align: "center", valign: "middle", objectName: "step " + (i + 1) + " number" });
    text(s, [{ text: steps[i][0] + "  ", options: { bold: true, color: C.text2 } }, { text: steps[i][1] }],
      { x: 5.9, y: y - 0.05, w: 6.8, h: 0.8, fontSize: 15, objectName: "step " + (i + 1) + " text" });
  }
  s.addNotes(speech(3));

  // 4 Design patterns -----------------------------------------------------------------------
  s = content("Seven design patterns keep every part replaceable", "Design");
  s.addImage({ path: path.join(FIG, "fig_patterns.png"), x: 0.6, y: 1.45, w: 6.6, h: 5.05,
    altText: "How the patterns connect: TestingFramework reads the Singleton config, creates objects through " +
      "factories, runs the pipeline wrapped by decorators and observed by observers; strategies use model and program adapters",
    objectName: "pattern diagram" });
  const patterns = [
    ["Singleton", "one config, seed and model registry"],
    ["Factory", "objects created by name"],
    ["Strategy", "interchangeable algorithms"],
    ["Decorator", "logging and timing on any stage"],
    ["Observer", "events to console, report, MLflow"],
    ["Adapter", "sklearn / PyTorch; Python / PicoLisp"],
    ["Ensemble", "voting predictor, hybrid oracle"],
  ];
  text(s, patterns.map((p, i) => ({ text: p[0] + ":  ", options: { bold: true, color: C.text2 } }))
    .flatMap((head, i) => [head, { text: patterns[i][1], options: { breakLine: i < patterns.length - 1 } }]),
    { x: 7.6, y: 1.5, w: 5.1, h: 3.4, fontSize: 15, paraSpaceAfter: 6, objectName: "pattern list" });
  card(s, 7.6, 5.1, 5.1, 1.4, "payoff card", C.background2);
  text(s, [{ text: "Payoff: ", options: { bold: true, color: C.accent2 } },
    { text: "PicoLisp was added as one more Adapter. All strategies, oracles and the defect module worked on it unchanged." }],
    { x: 7.85, y: 5.25, w: 4.6, h: 1.1, fontSize: 14, valign: "middle", objectName: "payoff text" });
  s.addNotes(speech(4));

  // 5 Specification-free inputs and equivalence classes ---------------------------------------
  s = content("Inputs and test classes come from the code itself", "Design");
  const cols = [
    [fa.FaFileAlt, "Documents as input", "PDF, Word, Markdown, notebooks and HTML. Curly quotes, page headers, line numbers and lost indentation are repaired."],
    [fa.FaCode, "Two languages", "Python traced through its AST; PicoLisp run by our interpreter (about 2,000 lines, 120 built-ins). Both give the same coverage and mutation data."],
    [fa.FaMagic, "Inferred inputs", "Types from usage: len(p) means a list, p % 4 a number. Ranges and split points from the constants each parameter is compared with."],
  ];
  for (let i = 0; i < cols.length; i++) {
    const y = 1.55 + i * 1.75;
    await iconCircle(s, cols[i][0], 0.6, y, 0.75, cols[i][1], C.accent2);
    text(s, cols[i][1], { x: 1.6, y: y - 0.02, w: 4.6, h: 0.4, fontSize: 17, bold: true, color: C.text2,
      objectName: "input " + (i + 1) + " title" });
    text(s, cols[i][2], { x: 1.6, y: y + 0.4, w: 4.6, h: 1.2, fontSize: 14, objectName: "input " + (i + 1) + " text" });
  }
  card(s, 6.6, 1.55, 6.1, 3.0, "code card", C.text2);
  text(s, ["def grade(score):", "    if score < 0 or score > 100:", "        return \"invalid\"",
    "    if score >= 90:", "        return \"A\"", "    if score >= 80:", "        return \"B\"",
    "    if score >= 70:", "        return \"C\"", "    if score >= 60:", "        return \"D\"",
    "    return \"F\""].map((l, i, a) =>
    ({ text: l, options: { breakLine: i < a.length - 1 } })),
    { x: 6.9, y: 1.62, w: 5.6, h: 2.86, fontSize: 12, valign: "middle", fontFace: "Courier New", color: C.background1,
      objectName: "grade source" });
  text(s, "13 equivalence classes inferred for score", { x: 6.6, y: 4.7, w: 6.1, h: 0.4, fontSize: 16, bold: true,
    color: C.text2, objectName: "classes heading" });
  const classes = ["< 0", "= 0", "(0, 60)", "= 60", "(60, 70)", "= 70", "(70, 80)", "= 80", "(80, 90)", "= 90", "(90, 100)", "= 100", "> 100"];
  for (let i = 0; i < classes.length; i++) {
    const col = i % 7, row = Math.floor(i / 7);
    const boundary = classes[i].startsWith("=");
    const x = 6.6 + col * 0.875, y = 5.15 + row * 0.62;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w: 0.8, h: 0.5, rectRadius: 0.1,
      fill: { color: boundary ? C.accent2 : C.background2 }, line: { color: boundary ? C.accent2 : C.background2 },
      objectName: "class chip " + (i + 1) });
    text(s, classes[i], { x, y, w: 0.8, h: 0.5, fontSize: 11, bold: boundary, align: "center", valign: "middle",
      color: boundary ? C.background1 : C.text1, objectName: "class label " + (i + 1) });
  }
  text(s, "Orange: boundaries, also tested at c - 1 and c + 1. Classes drive the ECP strategy, class coverage, ML features and mined oracle rules.",
    { x: 0.6, y: 6.5, w: 12.1, h: 0.4, fontSize: 12, color: HEX.muted, objectName: "chip legend" });
  s.addNotes(speech(5));

  // 6 Test generation and benchmark ---------------------------------------------------------
  pres.addSection({ title: "Results" });
  s = content("Guided tests beat 200 random ones, even with no spec", "Results");
  s.addChart(pres.charts.BAR, [{ name: "Mutation score", labels: ["Random (200 tests)", "ECP (26)", "Search (22)", "ML-guided (23)"],
    values: [0.873, 0.887, 0.924, 0.946] }], chartBase({
    x: 0.6, y: 1.45, w: 6.1, h: 4.6, barDir: "col", chartColors: [HEX.orange], showLegend: false,
    showTitle: true, title: "Mean mutation score (share of planted bugs caught)",
    valAxisMinVal: 0, valAxisMaxVal: 1.0, valAxisLabelFormatCode: "0.0", dataLabelFormatCode: "0.000",
    catAxisLabelFontSize: 11, objectName: "mutation chart" }));
  const results = [
    ["0.946", "ML-guided mutation score with 23 tests", C.accent2],
    ["100%", "branch coverage for every guided strategy (random: 96.9%)", C.text2],
    ["26/28", "Python functions passed with no specification", C.accent1],
    ["25/28", "PicoLisp functions passed with no specification", C.accent2],
  ];
  for (let i = 0; i < results.length; i++) {
    const x = 7.1 + (i % 2) * 2.85, y = 1.5 + Math.floor(i / 2) * 1.75;
    stat(s, results[i][0], results[i][1], x, y, 2.65, "result " + (i + 1), results[i][2]);
  }
  card(s, 7.1, 5.05, 5.6, 1.25, "benchmark card", C.background2);
  text(s, [{ text: "51 of 56 functions, ", options: { bold: true, color: C.text2 } },
    { text: "28 per language in 4 categories. The few misses are equivalent mutants (a >= b to a > b in max), not weak tests." }],
    { x: 7.3, y: 5.12, w: 5.2, h: 1.1, fontSize: 14, valign: "middle", objectName: "benchmark text" });
  text(s, "Built-in programs: budget 200, seed 42. Success = inputs inferred, regression tests pass, 100% branch coverage, mutation score of at least 0.8.",
    { x: 0.6, y: 6.4, w: 12.1, h: 0.45, fontSize: 12, color: HEX.muted, objectName: "results note" });
  s.addNotes(speech(6));

  // 7 Oracles -----------------------------------------------------------------------------
  s = content("Mined oracles are precise; ML finds the most faults", "Results");
  s.addChart(pres.charts.BAR, [
    { name: "Built-in, written spec", labels: ["Rule", "Metamorphic", "ML", "Hybrid"], values: [0.94, 0.74, 0.72, 0.84] },
    { name: "Python, mined", labels: ["Rule", "Metamorphic", "ML", "Hybrid"], values: [0.57, 0.35, 0.65, 0.46] },
    { name: "PicoLisp, mined", labels: ["Rule", "Metamorphic", "ML", "Hybrid"], values: [0.58, 0.34, 0.66, 0.50] },
  ], chartBase({ x: 0.6, y: 1.45, w: 7.6, h: 5.0, barDir: "col", chartColors: [HEX.blue, HEX.orange, HEX.aqua],
    showLegend: true, legendPos: "t", showTitle: true, title: "F1 on unseen faults", valAxisMinVal: 0,
    valAxisMaxVal: 1.0, valAxisLabelFormatCode: "0.0", dataLabelFormatCode: "0.00", dataLabelFontSize: 10,
    objectName: "oracle chart" }));
  const oracleFacts = [
    ["0.94", "F1 of the rule oracle with a written spec, with no false alarms"],
    ["0.95+", "precision of mined rules, false-positive rate about 1%"],
    ["0.66", "best F1 without a spec: the ML oracle (7-8% false alarms)"],
  ];
  for (let i = 0; i < oracleFacts.length; i++) {
    const y = 1.55 + i * 1.65;
    card(s, 8.6, y, 4.1, 1.45, "oracle fact " + (i + 1));
    text(s, oracleFacts[i][0], { x: 8.85, y: y + 0.15, w: 1.5, h: 1.15, fontSize: 30, bold: true, color: C.accent2,
      fontFace: THEME.headFontFace, valign: "middle", objectName: "oracle fact value " + (i + 1) });
    text(s, oracleFacts[i][1], { x: 10.4, y: y + 0.15, w: 2.1, h: 1.15, fontSize: 14, valign: "middle",
      objectName: "oracle fact text " + (i + 1) });
  }
  s.addNotes(speech(7));

  // 8 Defect prediction -------------------------------------------------------------------
  s = content("Defect prediction: accuracy alone is misleading", "Results");
  const models = ["Decision Tree", "SVM", "Random Forest", "Neural Network", "Soft Ensemble"];
  s.addChart(pres.charts.BAR, [
    { name: "F1", labels: models, values: [0.469, 0.508, 0.417, 0.372, 0.485] },
    { name: "ROC-AUC", labels: models, values: [0.704, 0.779, 0.774, 0.790, 0.783] },
  ], chartBase({ x: 0.6, y: 1.45, w: 7.8, h: 4.6, barDir: "col", chartColors: [HEX.blue, HEX.orange],
    showLegend: true, legendPos: "t", showTitle: true, title: "Synthetic NASA-style data (2,000 modules, 20.1% defective)",
    valAxisMinVal: 0, valAxisMaxVal: 1.0, valAxisLabelFormatCode: "0.0", dataLabelFormatCode: "0.00",
    dataLabelFontSize: 10, objectName: "defect chart" }));
  text(s, [
    { text: "SVM: ", options: { bold: true, color: C.text2 } }, { text: "best F1 (0.508)", options: { breakLine: true } },
    { text: "Neural network: ", options: { bold: true, color: C.text2 } }, { text: "best ROC-AUC (0.790)", options: { breakLine: true } },
    { text: "Random forest: ", options: { bold: true, color: C.text2 } }, { text: "highest accuracy (0.813) but recall only 0.331", options: { breakLine: true } },
    { text: "Ensemble: ", options: { bold: true, color: C.text2 } }, { text: "close to the best on every metric" },
  ], { x: 8.8, y: 1.6, w: 3.9, h: 2.6, fontSize: 15, paraSpaceAfter: 10, objectName: "defect findings" });
  card(s, 8.8, 4.4, 3.9, 1.65, "external code card", C.background2);
  text(s, [{ text: "Your own code: ", options: { bold: true, color: C.accent2 } },
    { text: "the same metrics are computed for every function, so the models rank it by risk. Top of 26 examples: fizzbuzz (PicoLisp), binary_search." }],
    { x: 9.05, y: 4.5, w: 3.4, h: 1.45, fontSize: 14, valign: "middle", objectName: "external code text" });
  text(s, "On real NASA KC1 data the models reach a ROC-AUC of about 0.60 to 0.65.", { x: 0.6, y: 6.2, w: 12.1,
    h: 0.5, fontSize: 13, color: HEX.muted, objectName: "kc1 note" });
  s.addNotes(speech(8));

  // 9 Web upload page ---------------------------------------------------------------------
  pres.addSection({ title: "Application" });
  s = content("Upload any document and test it in the browser", "Application");
  const flow = [
    [fa.FaUpload, "Upload", "PDF, Word, Markdown, notebook, HTML, .py or .l"],
    [fa.FaCode, "Code found", "Extracted, repaired and shown before testing"],
    [fa.FaPlay, "Run tests", "The framework runs with a live log, about 30 seconds"],
    [fa.FaChartBar, "Results", "Tabs: Tests, Debugging, Defect risk, Oracles, Files"],
  ];
  for (let i = 0; i < flow.length; i++) {
    const x = 0.6 + i * 3.1;
    card(s, x, 1.5, 2.8, 1.75, "flow card " + (i + 1));
    await iconCircle(s, flow[i][0], x + 0.25, 1.72, 0.65, flow[i][1], C.accent2);
    text(s, (i + 1) + ". " + flow[i][1], { x: x + 1.05, y: 1.72, w: 1.65, h: 0.65, fontSize: 16, bold: true,
      color: C.text2, valign: "middle", objectName: "flow " + (i + 1) + " title" });
    text(s, flow[i][2], { x: x + 0.25, y: 2.5, w: 2.35, h: 0.9, fontSize: 13, objectName: "flow " + (i + 1) + " text" });
    if (i < flow.length - 1) {
      text(s, "\u203A", { x: x + 2.8, y: 2.05, w: 0.3, h: 0.6, fontSize: 30, bold: true, color: C.accent2,
        align: "center", valign: "middle", objectName: "flow arrow " + (i + 1) });
    }
  }
  card(s, 0.6, 3.55, 7.0, 2.95, "findings card", C.text2);
  text(s, "Found in a student's Word assignment", { x: 0.9, y: 3.75, w: 6.5, h: 0.45, fontSize: 17, bold: true,
    color: C.accent2, objectName: "findings heading" });
  text(s, [
    { text: "average([])  ", options: { bold: true, fontFace: "Courier New" } },
    { text: "crashes: ZeroDivisionError on an empty list", options: { breakLine: true } },
    { text: "percentage(x, 0)  ", options: { bold: true, fontFace: "Courier New" } },
    { text: "crashes: ZeroDivisionError for a maximum of 0", options: { breakLine: true } },
    { text: "Curly quotes and code inside a table repaired automatically", options: { breakLine: true } },
    { text: "4 functions tested; every planted bug caught" },
  ], { x: 0.9, y: 4.3, w: 6.5, h: 2.1, fontSize: 15, color: C.background1, paraSpaceAfter: 12,
    objectName: "findings list" });
  card(s, 7.9, 3.55, 4.8, 2.95, "test docs card", C.background2);
  text(s, [
    { text: "8 test documents", options: { bold: true, color: C.text2, fontSize: 16, breakLine: true } },
    { text: "One per format, each with something to repair or a bug to find. A scanned PDF and a prose-only file are rejected with a clear message.", options: { breakLine: true } },
    { text: " ", options: { fontSize: 6, breakLine: true } },
    { text: "One new file on top of the command line: ", options: { bold: true, color: C.accent2 } },
    { text: "no change to the framework." },
  ], { x: 8.15, y: 3.7, w: 4.3, h: 2.65, fontSize: 15, valign: "middle", objectName: "test docs text" });
  text(s, "Start it with:  streamlit run streamlit_app.py   then open http://localhost:8501",
    { x: 0.6, y: 6.6, w: 12.1, h: 0.35, fontSize: 12, color: HEX.muted, objectName: "start note" });
  s.addNotes(speech(9));

  // 10 Conclusion --------------------------------------------------------------------------
  pres.addSection({ title: "Conclusion" });
  s = pres.addSlide({ masterName: "Dark", sectionTitle: "Conclusion" });
  text(s, "Conclusion and future work", { x: 0.8, y: 0.55, w: 11.7, h: 0.9, fontSize: 36, bold: true,
    color: C.background1, fontFace: THEME.headFontFace, objectName: "closing title" });
  const takeaways = [
    ["51/56", "functions tested end to end with no specification"],
    ["1/8", "of random testing's suite size for equal or better mutation scores"],
    ["0", "framework changes to add PicoLisp or the web upload page"],
  ];
  for (let i = 0; i < takeaways.length; i++) {
    const y = 1.75 + i * 1.6;
    text(s, takeaways[i][0], { x: 0.8, y, w: 2.2, h: 1.1, fontSize: 44, bold: true, color: C.accent2,
      fontFace: THEME.headFontFace, valign: "middle", objectName: "takeaway value " + (i + 1) });
    text(s, takeaways[i][1], { x: 3.1, y, w: 4.0, h: 1.1, fontSize: 17, color: C.background1, valign: "middle",
      objectName: "takeaway text " + (i + 1) });
  }
  card(s, 7.7, 1.75, 4.85, 4.6, "future work card", "155E6B");
  text(s, "Next steps", { x: 8.0, y: 1.95, w: 4.3, h: 0.5, fontSize: 19, bold: true, color: C.background1,
    objectName: "future heading" });
  const future = ["Detect equivalent mutants", "Add JavaScript and Java adapters",
    "Use language models to propose expected outputs", "Test classes and stateful code",
    "Evaluate on real projects, defect data and more seeds", "Host the web page for students; IDE plug-in"];
  text(s, future.map((f, k) => ({ text: f, options: { bullet: true, breakLine: k < future.length - 1 } })),
    { x: 8.0, y: 2.55, w: 4.3, h: 3.6, fontSize: 16, color: C.background1, paraSpaceAfter: 8, objectName: "future list" });
  text(s, "Thank you. Questions?", { x: 0.8, y: 6.6, w: 6, h: 0.5, fontSize: 18, italic: true, color: C.background2,
    objectName: "thanks" });
  s.addNotes(speech(10));

  await pres.writeFile({ fileName: OUT });
  if (applyThemePath) {
    const { applyTheme } = require(applyThemePath);
    await applyTheme(OUT, THEME);
  }
  console.log("wrote", OUT);
}

build().catch((e) => { console.error(e); process.exit(1); });
