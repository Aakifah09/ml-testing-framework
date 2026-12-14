"""Runs the framework on the Python code of each test document and writes experiments/data/test_documents.json.

    python experiments/run_test_documents.py
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mltest.programs.documents import extract_programs  # noqa: E402
from mltest.programs.external import extraction_folder  # noqa: E402

DOCS = sorted((ROOT / "examples" / "test_documents").glob("0*_*"))
OUT = ROOT / "results" / "test_documents"


def main() -> None:
    rows = []
    for doc in DOCS:
        rep = extract_programs(doc, extraction_folder())
        py = [p for p in rep.programs if p.language == "python"]
        other = sorted({p.language for p in rep.programs if p.language != "python"})
        row = {"document": doc.name, "format": doc.suffix.lstrip(".").upper(), "python_programs": len(py),
               "other_languages": other, "skipped": list(rep.skipped),
               "repairs": sorted({n for p in py for n in p.notes})}
        if py:
            cmd = [sys.executable, "-m", "mltest", "--output", str(OUT), "--seed", "42", "--examples", "1"]
            for p in py:
                cmd += ["-s", str(p.path)]
            log = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                                 errors="replace").stdout
            run = ROOT / re.search(r"Results written to (.+?) \(", log).group(1)
            s = pd.read_csv(run / "test_generation" / "strategy_summary.csv").set_index("strategy")
            row["strategies"] = {k: {c: round(float(s.loc[k, c]), 3) for c in
                                     ("tests", "branch_coverage", "class_coverage", "mutation_score")}
                                 for k in s.index}
            m = pd.read_csv(run / "test_generation" / "metrics.csv")
            row["functions"] = sorted(m["program"].unique().tolist()) if "program" in m else []
            crash_file = run / "test_generation" / "test_cases.csv"
            tc = pd.read_csv(crash_file)
            err = tc[tc["output"].astype(str).str.contains("Error", na=False)] if "output" in tc else tc.iloc[0:0]
            row["crashing_functions"] = sorted(err["program"].unique().tolist()) if "program" in err else []
            o = pd.read_csv(run / "test_oracle" / "metrics.csv")
            row["oracles"] = {r["oracle"]: {k: round(float(r[k]), 3) for k in ("precision", "recall", "f1")}
                              for _, r in o.iterrows()} if "oracle" in o else {}
        rows.append(row)
        print(doc.name, row.get("python_programs"), row.get("strategies", {}).get("equivalence"), flush=True)
    (ROOT / "experiments" / "data" / "test_documents.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
