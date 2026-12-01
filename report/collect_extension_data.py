"""Collect real numbers and figures for the extended (60-page) report.

    python report/collect_extension_data.py      -> report/extension_data.json + report/figures/ext_*.png
"""
from __future__ import annotations

import io
import json
import sys
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
FIG = HERE / "figures"

import matplotlib  # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

import popl_checker as pc  # noqa: E402
import popl_fix as pf  # noqa: E402
import popl_metrics as pm  # noqa: E402

plt.rcParams.update({"font.family": "Times New Roman", "font.size": 11})
INK, ACCENT, GREY, RED = "#1F3A5F", "#2E7D6B", "#8A8A8A", "#B03A2E"


def flow(path: Path, boxes: list[tuple[str, str]], title: str | None = None, width: float = 10.0) -> None:
    """Left-to-right / wrapped flow diagram of labelled boxes."""
    per_row = 4
    rows = (len(boxes) + per_row - 1) // per_row
    fig, ax = plt.subplots(figsize=(width, 1.9 * rows + 0.3))
    ax.set_xlim(0, per_row * 3)
    ax.set_ylim(0, rows * 2.2)
    ax.axis("off")
    pos = []
    for i, (head, body) in enumerate(boxes):
        r, c = divmod(i, per_row)
        if r % 2:
            c = per_row - 1 - c
        x, y = c * 3 + 0.2, (rows - 1 - r) * 2.2 + 0.35
        pos.append((x, y))
        ax.add_patch(FancyBboxPatch((x, y), 2.5, 1.45, boxstyle="round,pad=0.04,rounding_size=0.12",
                                    fc="#EEF3F8" if i % 2 == 0 else "#EDF6F2", ec=INK, lw=1.2))
        ax.text(x + 1.25, y + 1.12, head, ha="center", va="center", fontsize=11, weight="bold", color=INK)
        ax.text(x + 1.25, y + 0.5, body, ha="center", va="center", fontsize=8.6, color="#222222", wrap=True)
    for (x1, y1), (x2, y2) in zip(pos, pos[1:]):
        if abs(y1 - y2) < 0.1:
            a, b = (x1 + 2.55, y1 + 0.72), (x2 - 0.05, y2 + 0.72)
            if x2 < x1:
                a, b = (x1 - 0.05, y1 + 0.72), (x2 + 2.55, y2 + 0.72)
        else:
            a, b = (x1 + 1.25, y1 - 0.02), (x2 + 1.25, y2 + 1.5)
        ax.annotate("", xy=b, xytext=a, arrowprops=dict(arrowstyle="-|>", color=ACCENT, lw=1.6))
    if title:
        ax.set_title(title, fontsize=12, color=INK)
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


def main() -> None:
    data: dict = {}
    # ------------------------------------------------------------ test documents through the checker
    docs = sorted((ROOT / "examples" / "popl_assignment" / "test_docs").glob("*_Group_*"))
    data["documents"] = []
    for doc in docs:
        folder = ROOT / "results" / "popl" / doc.stem
        sub = pf.extract_submission(doc, folder)
        info, results = pf.analyse(sub.ids, folder)
        data["documents"].append({
            "name": doc.name, "programs": sorted(sub.files), "ids": sub.ids,
            "status": {r.key: r.status for r in results},
            "fixes": [{"q": r.key, "line": c[0], "wrong": c[1].strip(), "fixed": c[2].strip(), "verified": r.fix.verified}
                      for r in results if r.fix for c in r.fix.changes]})
        data["coeffs"], data["total"], data["expected"] = info["coeffs"], info["total"], info["expected"]
    # ------------------------------------------------------------ planted-bug evaluation
    import popl_metrics
    captured = {}
    original = popl_metrics._table
    popl_metrics._table = lambda rows: captured.setdefault("rows", rows)
    with redirect_stdout(io.StringIO()):
        pm.evaluate(data["documents"][0]["ids"])
    popl_metrics._table = original
    rows = captured["rows"]
    per_q = {}
    for key in ("q1", "q2", "q3", "q4"):
        rs = [r for r in rows if r["q"] == key]
        tp = sum(r["truth"] and r["flagged"] for r in rs)
        fp = sum(not r["truth"] and r["flagged"] for r in rs)
        fn = sum(r["truth"] and not r["flagged"] for r in rs)
        found = [r for r in rs if r["truth"] and r["flagged"]]
        per_q[key] = dict(cases=len(rs), bugs=tp + fn, tp=tp, fp=fp, fn=fn,
                          equiv=sum(not r["truth"] for r in rs) - 1,
                          fixed=sum(r["fixed"] for r in found), pointed=sum(r["pointed"] for r in found),
                          exact=sum(r["exact"] for r in found), found=len(found))
    data["evaluation"] = per_q
    data["mutants"] = [{"q": r["q"], "what": r["what"], "truth": r["truth"], "flagged": r["flagged"],
                        "fixed": r["fixed"]} for r in rows if r["what"] != "correct reference"]
    # ------------------------------------------------------------ complexity timings (correct submission)
    import random
    import subprocess
    import time
    folder = ROOT / "results" / "popl" / docs[0].stem
    files = pc.pick_files(folder)
    from mltest.programs.picolisp.interpreter import Interpreter
    from mltest.programs.picolisp.reader import read_all
    lisp = Interpreter(max_steps=10 ** 9)
    with redirect_stdout(io.StringIO()):
        lisp.load_text(files["q2"].read_text(encoding="utf-8"), on_error=lambda f, e: None)
    f_times = {}
    for n in range(8, 21, 2):
        t = time.perf_counter()
        with redirect_stdout(io.StringIO()):
            lisp.eval(read_all(f"(f {n})")[0])
        f_times[n] = time.perf_counter() - t
    data["f_times"] = f_times

    def run(text: str) -> float:
        best = 1e9
        for _ in range(2):
            t = time.perf_counter()
            subprocess.run([sys.executable, str(files["q4"])], input=text, capture_output=True, text=True)
            best = min(best, time.perf_counter() - t)
        return best
    startup = run("")
    rng, topo = random.Random(1), []
    for v in (5000, 10000, 20000, 40000, 80000, 160000):
        edges = {(rng.randrange(i), i) for i in range(1, v) for _ in range(2)}
        text = "\n".join(f"N{a} N{b}" for a, b in edges) + "\n"
        topo.append((v, len(edges), max(run(text) - startup, 1e-6)))
    data["topo_times"], data["startup"] = topo, startup
    # ------------------------------------------------------------ console run numbers (latest run)
    import pandas as pd
    runs = sorted((ROOT / "results" / "console").glob("run_*"))
    if runs:
        last = runs[-1]
        data["console"] = {
            "strategies": pd.read_csv(last / "test_generation/strategy_summary.csv").round(3).to_dict("records"),
            "oracles": pd.read_csv(last / "test_oracle/metrics.csv").round(3).to_dict("records"),
            "risk": pd.read_csv(last / "defect_prediction/external_code_predictions.csv")[
                ["function", "loc", "v(g)", "ensemble_soft_probability"]].round(3).to_dict("records")}
    (HERE / "extension_data.json").write_text(json.dumps(data, indent=1, default=str))

    # ------------------------------------------------------------ figures
    flow(FIG / "ext_console_flow.png", [
        ("1. Choose file", "document or code file\n(PDF, DOCX, MD, TXT,\nIPYNB, HTML, .py, .l)"),
        ("2. Code found", "extract_programs()\nkeeps only code,\nsaves one file each"),
        ("3. Understand", "infer inputs, build\nequivalence classes,\nrun one input per class"),
        ("4. Localise", "re-run crashing input,\nread traceback,\nreport file and line"),
        ("5. Test", "framework subprocess:\ngeneration, prediction,\noracles (3 modules)"),
        ("6. Explain", "plain-language results\nA-E; --details for\nraw tables and log")])
    flow(FIG / "ext_popl_flow.png", [
        ("1. Read document", "PDF / DOCX / text;\nmonospace font marks\nthe code blocks"),
        ("2. Classify", "C++, PicoLisp, Prolog,\nPython, edge list;\nIDs by pattern"),
        ("3. Reference", "ASCII sum -> A..Y;\nf(n) recurrence;\nvalid-order property"),
        ("4. Check", "run (PicoLisp, Python,\ng++/swipl if present)\nor read the code"),
        ("5. Diagnose", "base vs recursive case,\ncoefficient inference,\nbroken edges"),
        ("6. Repair", "rule-based edits and\nsearch over small\nedits (reverse mutation)"),
        ("7. Verify", "re-check the corrected\ncode with the same\noracle"),
        ("8. Report", "terminal / web page:\nwrong vs fixed lines,\noracles, metrics")])
    flow(FIG / "ext_repair_flow.png", [
        ("Failing program", "oracle reports FAIL\n(f(n) values differ)"),
        ("Candidate edits", "every number -> a\ncoefficient or 0..3;\nevery comparison -> others"),
        ("Score", "run f(0..9); count\nvalues equal to the\nspecification"),
        ("Greedy step", "keep the edit with the\nhighest score; repeat\nup to 4 rounds"),
        ("Verify", "all 10 values correct\n-> corrected code;\nelse partly fixed")])
    # evaluation chart
    labels = ["Q1 C++", "Q2 PicoLisp", "Q3 Prolog", "Q4 Python"]
    keys = ["q1", "q2", "q3", "q4"]
    det = [per_q[k]["tp"] / max(per_q[k]["bugs"], 1) * 100 for k in keys]
    fix = [per_q[k]["fixed"] / max(per_q[k]["found"], 1) * 100 for k in keys]
    line = [per_q[k]["pointed"] / max(per_q[k]["found"], 1) * 100 for k in keys]
    fig, ax = plt.subplots(figsize=(8, 3.6))
    x = range(len(keys))
    for off, vals, name, col in ((-0.27, det, "bugs detected", INK), (0, line, "bug line pointed to", ACCENT),
                                 (0.27, fix, "bugs fixed and re-checked", GREY)):
        bars = ax.bar([i + off for i in x], vals, 0.26, label=name, color=col)
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, v + 1.5, f"{v:.0f}", ha="center", fontsize=8.5)
    ax.set_xticks(list(x), labels)
    ax.set_ylabel("% of planted bugs")
    ax.set_ylim(0, 115)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, fontsize=9, ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.13))
    fig.tight_layout()
    fig.savefig(FIG / "ext_evaluation.png", dpi=200)
    plt.close(fig)
    # complexity chart
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(9, 3.4))
    ns = sorted(f_times)
    a1.plot(ns, [f_times[n] * 1000 for n in ns], "o-", color=INK)
    a1.set_yscale("log")
    a1.set_xlabel("n")
    a1.set_ylabel("time for f(n) (ms, log scale)")
    a1.set_title("Q2 recurrence: exponential", fontsize=11)
    a2.plot([v for v, _, _ in topo], [t * 1000 for *_, t in topo], "o-", color=ACCENT)
    a2.set_xlabel("nodes V (edges about 2V)")
    a2.set_ylabel("work time (ms)")
    a2.set_title("Q4 topological sort: linear", fontsize=11)
    for a in (a1, a2):
        a.spines[["top", "right"]].set_visible(False)
        a.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG / "ext_complexity.png", dpi=200)
    plt.close(fig)
    # oracle chart from console run
    if runs:
        o = data["console"]["oracles"]
        fig, ax = plt.subplots(figsize=(7, 3.2))
        names = [r["oracle"] for r in o]
        ax.bar([i - 0.2 for i in range(len(o))], [r["recall"] * 100 for r in o], 0.4, color=INK,
               label="wrong answers caught (recall)")
        ax.bar([i + 0.2 for i in range(len(o))], [r["false_positive_rate"] * 100 for r in o], 0.4, color=RED,
               label="false alarms (FPR)")
        ax.set_xticks(range(len(o)), names)
        ax.set_ylabel("%")
        ax.spines[["top", "right"]].set_visible(False)
        ax.legend(frameon=False, fontsize=9)
        fig.tight_layout()
        fig.savefig(FIG / "ext_oracles.png", dpi=200)
        plt.close(fig)
    print(json.dumps({k: v for k, v in data.items() if k in ("evaluation", "coeffs", "startup")}, indent=1))


if __name__ == "__main__":
    main()
