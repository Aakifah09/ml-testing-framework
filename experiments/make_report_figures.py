"""Extra figures for the 30-page project report (PNG, 300 dpi, sized for a single-column A4 page).

    python experiments/make_report_figures.py

Numbers come from report/benchmark_results.json (run_benchmark.py) and from the default run
(`python -m mltest`, seed 42), whose summary.md values are reproduced in BUILTIN / DEFECT / ORACLE below.
"""
from __future__ import annotations

import json
from pathlib import Path
from statistics import mean

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "report" / "figures"
S1, S2, S3 = "#2a78d6", "#eb6834", "#1baf7a"      # categorical slots 1-3 (validated all-pairs)
INK, MUTED, GRID = "#1f1f1e", "#5f5e58", "#e4e3de"
BOX, BOX_HI = "#f1f0ec", "#cfe3fb"
plt.rcParams.update({"font.family": "Times New Roman", "font.size": 9, "axes.edgecolor": MUTED,
                     "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": MUTED, "text.color": INK})

STRATEGIES = ["random", "equivalence", "search", "ml"]
LABELS = {"random": "Random", "equivalence": "ECP", "search": "Search", "ml": "ML-guided"}

# Default run, seed 42 (four built-in programs)
BUILTIN = {"random": (200.0, 0.873), "equivalence": (26.25, 0.887), "search": (21.75, 0.924), "ml": (23.0, 0.946)}
DEFECT = [("Decision Tree", 0.469, 0.704), ("SVM", 0.508, 0.779), ("Random Forest", 0.417, 0.774),
          ("Neural Network", 0.372, 0.790), ("Soft Ensemble", 0.485, 0.783)]
ORACLE_F1 = {"Rule": (0.940, 0.57, 0.58), "Metamorphic": (0.741, 0.35, 0.34),
             "ML": (0.721, 0.65, 0.66), "Hybrid": (0.837, 0.46, 0.50)}


def _clean(ax) -> None:
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.grid(axis="y", color=GRID, linewidth=0.6, zorder=0)


def builtin_chart(path: Path) -> None:
    """Small multiples: suite size and mutation score per strategy (built-in programs)."""
    fig, (a, b) = plt.subplots(1, 2, figsize=(6.0, 2.4), dpi=300)
    xs = range(len(STRATEGIES))
    names = [LABELS[s] for s in STRATEGIES]
    for ax, idx, title, fmt, top in ((a, 0, "Mean tests per suite", "{:.1f}", 230),
                                     (b, 1, "Mean mutation score", "{:.3f}", 1.1)):
        values = [BUILTIN[s][idx] for s in STRATEGIES]
        bars = ax.bar(xs, values, 0.55, color=S1, zorder=3)
        for bar, v in zip(bars, values):
            ax.text(bar.get_x() + bar.get_width() / 2, v + top * 0.015, fmt.format(v), ha="center",
                    va="bottom", fontsize=8)
        ax.set_xticks(list(xs))
        ax.set_xticklabels(names, fontsize=8)
        ax.set_ylim(0, top)
        ax.set_title(title, fontsize=9)
        _clean(ax)
    fig.tight_layout()
    fig.savefig(path, facecolor="white")
    plt.close(fig)


def benchmark_dot_chart(rows: list[dict], path: Path) -> None:
    """Dot plot: mean mutation score per strategy and language over the 56 benchmark functions."""
    fig, ax = plt.subplots(figsize=(5.6, 2.3), dpi=300)
    for k, (language, color, label, dy) in enumerate((("python", S1, "Python", 0.12),
                                                     ("picolisp", S2, "PicoLisp", -0.12))):
        for i, s in enumerate(STRATEGIES):
            scores = [r["strategies"][s]["mutation_score"] for r in rows
                      if r["language"] == language and r["mutants"]]
            m = mean(scores)
            ax.scatter([m], [i + dy], s=46, color=color, zorder=3, edgecolor="white", linewidth=1.5,
                       label=label if i == 0 else None)
            ax.text(m + 0.0015, i + dy, f"{m:.3f}", va="center", fontsize=7.5, color=INK)
    ax.set_yticks(range(len(STRATEGIES)))
    ax.set_yticklabels([LABELS[s] for s in STRATEGIES])
    ax.invert_yaxis()
    ax.set_xlim(0.915, 0.962)
    ax.set_xlabel("Mean mutation score (functions with at least one mutant)")
    ax.grid(axis="x", color=GRID, linewidth=0.6, zorder=0)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    fig.tight_layout()
    fig.savefig(path, facecolor="white")
    plt.close(fig)


def oracle_chart(path: Path) -> None:
    fig, ax = plt.subplots(figsize=(6.0, 2.6), dpi=300)
    names = list(ORACLE_F1)
    width = 0.26
    series = (("Built-in programs, written spec", S1), ("Python benchmark, mined", S2),
              ("PicoLisp benchmark, mined", S3))
    for k, (label, color) in enumerate(series):
        xs = [i + (k - 1) * (width + 0.02) for i in range(len(names))]
        values = [ORACLE_F1[n][k] for n in names]
        bars = ax.bar(xs, values, width, color=color, label=label, zorder=3)
        for bar, v in zip(bars, values):
            ax.text(bar.get_x() + bar.get_width() / 2, v + 0.015, f"{v:.2f}", ha="center", va="bottom",
                    fontsize=7)
    ax.set_xticks(range(len(names)))
    ax.set_xticklabels(names)
    ax.set_ylabel("F1 on unseen faults")
    ax.set_ylim(0, 1.12)
    _clean(ax)
    ax.legend(frameon=False, fontsize=7.5, loc="upper center", ncol=3, bbox_to_anchor=(0.5, 1.15))
    fig.tight_layout()
    fig.savefig(path, facecolor="white")
    plt.close(fig)


def defect_chart(path: Path) -> None:
    fig, ax = plt.subplots(figsize=(6.0, 2.6), dpi=300)
    width = 0.36
    for k, (label, color) in enumerate((("F1", S1), ("ROC-AUC", S2))):
        xs = [i + (k - 0.5) * (width + 0.02) for i in range(len(DEFECT))]
        values = [row[1 + k] for row in DEFECT]
        bars = ax.bar(xs, values, width, color=color, label=label, zorder=3)
        for bar, v in zip(bars, values):
            ax.text(bar.get_x() + bar.get_width() / 2, v + 0.015, f"{v:.3f}", ha="center", va="bottom",
                    fontsize=7)
    ax.set_xticks(range(len(DEFECT)))
    ax.set_xticklabels([row[0] for row in DEFECT], fontsize=8)
    ax.set_ylim(0, 1.0)
    ax.set_ylabel("Score")
    _clean(ax)
    ax.legend(frameon=False, fontsize=8, loc="upper center", ncol=2, bbox_to_anchor=(0.5, 1.13))
    fig.tight_layout()
    fig.savefig(path, facecolor="white")
    plt.close(fig)


def _box(ax, x, y, w, h, title, body, fill=BOX):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                facecolor=fill, edgecolor=MUTED, linewidth=1.0))
    ax.text(x + w / 2, y + h - 0.2, title, ha="center", va="top", fontsize=8.5, weight="bold")
    ax.text(x + w / 2, y + h - 0.52, body, ha="center", va="top", fontsize=7.3, linespacing=1.25)


def _arrow(ax, p, q, label=None, dashed=False, offset=(0.0, 0.12), ha="center"):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=9, color=MUTED, linewidth=0.9,
                                 linestyle=(0, (3, 2)) if dashed else "-", shrinkA=2, shrinkB=2))
    if label:
        ax.text((p[0] + q[0]) / 2 + offset[0], (p[1] + q[1]) / 2 + offset[1], label, fontsize=6.4,
                color=MUTED, ha=ha, va="bottom", style="italic")


def pattern_diagram(path: Path) -> None:
    """How the seven patterns connect (simplified class diagram)."""
    fig, ax = plt.subplots(figsize=(6.4, 4.9), dpi=300)
    ax.set_xlim(0, 12.8)
    ax.set_ylim(0.6, 10.3)
    ax.axis("off")
    L, M, R, W = 0.2, 4.7, 9.2, 3.4
    _box(ax, L, 8.7, W, 1.45, "AppConfig / ModelManager", "Singleton\nconfig, seed, model registry")
    _box(ax, M, 8.7, W, 1.45, "TestingFramework", "client (app.py): wires the\npatterns from the configuration", BOX_HI)
    _box(ax, R, 8.7, W, 1.45, "Factories (8)", "Factory\nmodules, models, strategies,\noracles, loaders, observers")
    _box(ax, L, 6.2, W, 1.75, "Logging / TimingDecorator", "Decorator\nwraps every Stage behind\nthe same Stage interface")
    _box(ax, M, 6.2, W, 1.75, "Pipeline / Module", "Load > Preprocess > Execute\n> Evaluate > Report\n(Subject of the observers)", BOX_HI)
    _box(ax, R, 6.2, W, 1.75, "Console / Report / MLflow", "Observer\nreceive pipeline events\n(events.json, run.log)")
    _box(ax, L, 3.3, W, 1.95, "Strategies", "Strategy\nRandom / ECP / Search / ML\nSingle model / Ensemble\nRule / Metamorphic / ML / Hybrid")
    _box(ax, M, 3.3, W, 1.95, "ModelAdapter", "Adapter\nSklearnAdapter\nPyTorchAdapter\nfit / predict / predict_proba")
    _box(ax, R, 3.3, W, 1.95, "ProgramBase", "Adapter\nProgramAdapter (Python AST)\nPicoLispAdapter (interpreter)\nrun / mutants / facts")
    _box(ax, M, 0.9, W, 1.5, "Ensemble (composite)", "EnsemblePredictor, HybridOracle\nis a member type and\ncontains many members")
    _arrow(ax, (M, 9.42), (L + W, 9.42), "reads")
    _arrow(ax, (M + W, 9.42), (R, 9.42), "create(name)")
    _arrow(ax, (M + W / 2, 8.7), (M + W / 2, 7.95), "runs", offset=(0.1, -0.08), ha="left")
    _arrow(ax, (M, 7.07), (L + W, 7.07), "wrapped by")
    _arrow(ax, (M + W, 7.07), (R, 7.07), "notify()")
    _arrow(ax, (M + 0.6, 6.2), (L + W / 2, 5.25), "delegates to", offset=(-0.15, 0.05), ha="right")
    _arrow(ax, (L + W, 4.27), (M, 4.27), "uses")
    _arrow(ax, (M + W - 0.6, 6.2), (R + W / 2, 5.25), "runs and mutates", offset=(0.15, 0.05), ha="left")
    _arrow(ax, (M + W / 2, 2.4), (M + W / 2, 3.3), "implements", dashed=True, offset=(0.1, -0.08), ha="left")
    fig.tight_layout()
    fig.savefig(path, facecolor="white")
    plt.close(fig)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rows = json.loads((ROOT / "report" / "benchmark_results.json").read_text())["functions"]
    pattern_diagram(OUT / "fig_patterns.png")
    builtin_chart(OUT / "fig_builtin_strategies.png")
    benchmark_dot_chart(rows, OUT / "fig_benchmark_strategies.png")
    oracle_chart(OUT / "fig_oracles.png")
    defect_chart(OUT / "fig_defect.png")
    print("figures written to", OUT)


if __name__ == "__main__":
    main()
