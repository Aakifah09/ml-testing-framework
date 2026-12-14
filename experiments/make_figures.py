"""Figures for the report (PNG, 300 dpi, sized for one column of a two-column paper).

    python experiments/make_figures.py      (after run_benchmark.py)
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "report" / "figures"
SUCCESS, FAILED = "#2a78d6", "#eb6834"          # categorical slots 1 and 2 (validated: CVD dE 24.7)
INK, MUTED, GRID, SURFACE = "#1f1f1e", "#5f5e58", "#e4e3de", "#fcfcfb"
plt.rcParams.update({"font.family": "Times New Roman", "font.size": 8, "axes.edgecolor": MUTED,
                     "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": MUTED, "text.color": INK})


def category_chart(rows: list[dict], language: str, title: str, path: Path) -> None:
    categories = ["Pure / Deterministic", "Data-Structure Heavy", "Numeric / Edge-Cases", "String Parsing"]
    ok = [sum(r["success"] for r in rows if r["language"] == language and r["category"] == c) for c in categories]
    bad = [sum(not r["success"] for r in rows if r["language"] == language and r["category"] == c) for c in categories]
    fig, ax = plt.subplots(figsize=(3.4, 2.2), dpi=300)
    fig.patch.set_facecolor("white")
    width = 0.36
    xs = range(len(categories))
    for offset, values, color, label in ((-width / 2 - 0.01, ok, SUCCESS, "Success"),
                                         (width / 2 + 0.01, bad, FAILED, "Failed")):
        bars = ax.bar([x + offset for x in xs], values, width, color=color, label=label, zorder=3)
        for bar, value in zip(bars, values):
            ax.text(bar.get_x() + bar.get_width() / 2, value + 0.12, str(value), ha="center", va="bottom",
                    fontsize=7, color=INK)
    ax.set_xticks(list(xs))
    ax.set_xticklabels(["Pure /\nDeterministic", "Data-Structure\nHeavy", "Numeric /\nEdge-Cases", "String\nParsing"],
                       fontsize=7)
    ax.set_ylabel("Number of functions")
    ax.set_ylim(0, 8)
    ax.set_yticks(range(0, 8))
    ax.grid(axis="y", color=GRID, linewidth=0.6, zorder=0)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.legend(frameon=False, fontsize=7, loc="upper center", ncol=2, bbox_to_anchor=(0.5, 1.13))
    ax.set_title(title, fontsize=8, pad=16)
    fig.tight_layout()
    fig.savefig(path, facecolor="white")
    plt.close(fig)


def strategy_chart(rows: list[dict], path: Path) -> None:
    """Mutation score per strategy and language (single axis), with mean suite size in the labels."""
    from statistics import mean
    strategies = ["random", "equivalence", "search", "ml"]
    names = {"random": "Random", "equivalence": "Equivalence\nclass (ECP)", "search": "Search", "ml": "ML-guided"}
    fig, ax = plt.subplots(figsize=(3.4, 2.2), dpi=300)
    width = 0.36
    for k, (language, color, label) in enumerate((("python", SUCCESS, "Python"), ("picolisp", FAILED, "PicoLisp"))):
        fs = [r for r in rows if r["language"] == language and r["mutants"]]
        scores = [mean(r["strategies"][s]["mutation_score"] for r in fs) for s in strategies]
        tests = [mean(r["strategies"][s]["tests"] for r in fs) for s in strategies]
        offset = (-1 if k == 0 else 1) * (width / 2 + 0.01)
        bars = ax.bar([x + offset for x in range(4)], scores, width, color=color, label=label, zorder=3)
        for bar, score, n in zip(bars, scores, tests):
            ax.text(bar.get_x() + bar.get_width() / 2, score + 0.004, f"{score:.3f}\n({n:.0f})", ha="center",
                    va="bottom", fontsize=5.5, color=INK)
    ax.set_xticks(range(4))
    ax.set_xticklabels([names[s] for s in strategies], fontsize=7)
    ax.set_ylabel("Mean mutation score")
    ax.set_ylim(0.88, 0.975)
    ax.grid(axis="y", color=GRID, linewidth=0.6, zorder=0)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.legend(frameon=False, fontsize=7, loc="upper center", ncol=2, bbox_to_anchor=(0.5, 1.13))
    ax.set_title("Mutation score by strategy (mean tests per suite in brackets)", fontsize=8, pad=16)
    fig.tight_layout()
    fig.savefig(path, facecolor="white")
    plt.close(fig)


def pipeline_figure(path: Path) -> None:
    fig, ax = plt.subplots(figsize=(3.4, 5.0), dpi=300)
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 15)
    ax.axis("off")

    def box(x, y, w, h, text, fill="#ffffff", edge=MUTED, bold=False, size=6.5):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.25",
                                    facecolor=fill, edgecolor=edge, linewidth=0.8))
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size,
                fontweight="bold" if bold else "normal", color=INK, linespacing=1.15)

    def arrow(x1, y1, x2, y2):
        ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=7,
                                     color=MUTED, linewidth=0.8))

    accent = "#cde2fb"
    box(0.4, 13.6, 9.2, 1.1, "External input: Python (.py) source files,\nor documents (PDF, DOCX, MD, IPYNB, HTML)",
        fill="#f1f0ec")
    arrow(5, 13.6, 5, 13.1)
    box(0.4, 12.0, 9.2, 1.1, "Document extractor: find code, repair quotes,\nheaders, line numbers, indentation")
    arrow(5, 12.0, 5, 11.5)
    box(1.0, 10.4, 8.0, 1.1, "Python adapter\nAST tracing, trace hook, mutants")
    arrow(5, 10.4, 5, 9.9)
    box(1.0, 8.8, 8.0, 1.1, "Specification inference\nparameter types, ranges, boundaries, divisors", fill=accent)
    arrow(5, 8.8, 5, 8.3)
    box(1.0, 7.2, 8.0, 1.1, "Equivalence class partitioning\n< c, = c, > c, % m, string / list / relation classes",
        fill=accent)
    arrow(5, 7.2, 5, 6.7)
    box(0.4, 5.6, 9.2, 1.1, "Pipeline: Load > Preprocess > Execute > Evaluate > Report\n"
                            "(Factory, Strategy, Decorator, Observer, Singleton)", size=5.6)
    for x in (1.67, 5.0, 8.33):
        arrow(x if x != 1.67 else 2.2, 5.6, x, 5.0)
    box(0.0, 3.2, 3.2, 1.8, "Test case\ngeneration\nRandom, ECP,\nSearch, ML", bold=False)
    box(3.4, 3.2, 3.2, 1.8, "Defect\nprediction\nmetrics, models,\nensemble")
    box(6.8, 3.2, 3.2, 1.8, "Test oracle\nmined rules,\ninferred MRs,\nML, hybrid")
    for x in (1.6, 5.0, 8.4):
        arrow(x, 3.2, x if x == 5.0 else (2.6 if x < 5 else 7.4), 2.6)
    box(1.0, 1.5, 8.0, 1.1, "Mutation analysis and evaluation\ncoverage, class coverage, mutation score, F1",
        fill="#f1f0ec")
    arrow(5, 1.5, 5, 1.0)
    box(0.4, 0.0, 9.2, 1.0, "Outputs: pytest files, CSV reports, risk ranking, summary.md", fill="#f1f0ec",
        size=5.8)
    fig.savefig(path, facecolor="white", bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)


def strategy_chart_python(rows: list[dict], path: Path) -> None:
    """Mean mutation score per strategy for the 28 Python functions (mean tests per suite in brackets)."""
    from statistics import mean
    strategies = ["random", "equivalence", "search", "ml"]
    names = {"random": "Random", "equivalence": "Equivalence\nclass (ECP)", "search": "Search", "ml": "ML-guided"}
    fs = [r for r in rows if r["language"] == "python" and r["mutants"]]
    scores = [mean(r["strategies"][s]["mutation_score"] for r in fs) for s in strategies]
    tests = [mean(r["strategies"][s]["tests"] for r in rows if r["language"] == "python") for s in strategies]
    fig, ax = plt.subplots(figsize=(3.4, 2.2), dpi=300)
    bars = ax.bar(range(4), scores, 0.55, color=SUCCESS, zorder=3)
    for bar, score, n in zip(bars, scores, tests):
        ax.text(bar.get_x() + bar.get_width() / 2, score + 0.002, f"{score:.3f}\n({n:.0f} tests)", ha="center",
                va="bottom", fontsize=6, color=INK)
    ax.set_xticks(range(4))
    ax.set_xticklabels([names[s] for s in strategies], fontsize=7)
    ax.set_ylabel("Mean mutation score")
    ax.set_ylim(0.90, 0.965)
    ax.grid(axis="y", color=GRID, linewidth=0.6, zorder=0)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.set_title("Python: mutation score by strategy", fontsize=8)
    fig.tight_layout()
    fig.savefig(path, facecolor="white")
    plt.close(fig)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    data = json.loads((ROOT / "report" / "benchmark_results.json").read_text(encoding="utf-8"))
    rows = data["functions"]
    pipeline_figure(OUT / "fig1_pipeline.png")
    category_chart(rows, "python", "Python: generated test suites per category", OUT / "fig_python.png")
    strategy_chart_python(rows, OUT / "fig_strategies_python.png")
    print("figures written to", OUT)


if __name__ == "__main__":
    main()
