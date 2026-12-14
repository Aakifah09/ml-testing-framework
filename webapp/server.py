"""Local web server for the testing workbench (Python standard library only, no Streamlit).

    python web_app.py            # opens http://127.0.0.1:8765 in the browser
    python web_app.py --port 9000 --no-browser

Every page action posts JSON to /api/<action>; webapp.service does the work.
The full ML evaluation (all four strategies, the defect ensemble and the four oracles) runs the framework
(`python -m mltest`) as a background job and the page polls it.
"""
from __future__ import annotations

import base64
import io
import json
import os
import re
import subprocess
import sys
import threading
import time
import traceback
import uuid
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from webapp import service

STATIC = Path(__file__).resolve().parent / "static"
ROOT = service.ROOT
SAMPLE_DIRS = ["examples/test_documents", "examples/multilang_docs", "examples/multilang_docs/source_files",
               "examples/python", "examples/documents", "examples/benchmark/python"]
SUPPORTED = {".pdf", ".docx", ".md", ".txt", ".ipynb", ".html", ".htm", ".py", ".java", ".c", ".h", ".cpp",
             ".cc", ".cxx", ".hpp"}
STATE = {"model": "loading"}
JOBS: dict[str, dict] = {}
STEPS = {"test_generation": "Generating tests with 4 strategies and planting bugs",
         "defect_prediction": "Training the defect-prediction ensemble",
         "test_oracle": "Training and comparing the 4 oracles"}


def samples() -> list[dict]:
    out = []
    for d in SAMPLE_DIRS:
        folder = ROOT / d
        if not folder.is_dir():
            continue
        for p in sorted(folder.iterdir()):
            if p.is_file() and p.suffix.lower() in SUPPORTED and not p.name.startswith(("make_", "README")):
                out.append({"path": str(p.relative_to(ROOT)).replace("\\", "/"), "group": d.replace("examples/", "")})
    return out


def open_source(body: dict) -> dict:
    if body.get("sample"):
        path = (ROOT / body["sample"]).resolve()
        if ROOT / "examples" not in path.parents or not path.is_file():
            return {"error": "unknown sample"}
    else:
        name = Path(body.get("filename", "upload.txt")).name
        if Path(name).suffix.lower() not in SUPPORTED:
            return {"error": f"unsupported file type; use one of {', '.join(sorted(SUPPORTED))}"}
        folder = service.WORK / "uploads" / uuid.uuid4().hex[:10]
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / name
        path.write_bytes(base64.b64decode(body["data"]))
    programs = service.extract(path)
    if not programs:
        return {"error": f"no Python, Java, C or C++ code was found in {path.name}. "
                         "Scanned PDFs need OCR first.", "programs": []}
    return {"name": path.name, "programs": programs}


def export_zip(body: dict) -> dict:
    files = service.export(body["code"], body["language"], body["tests"], body.get("stem") or "program")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            z.writestr(f["name"], f["content"])
    return {"files": [f["name"] for f in files], "zip": base64.b64encode(buf.getvalue()).decode()}


# ============================================================================ full ML evaluation (background job)
def start_full_run(body: dict) -> dict:
    progs = [p for p in body.get("programs", []) if p["language"] in service.FRAMEWORK]
    if not progs:
        return {"error": "the full ML evaluation runs on Python code; Java, C and C++ already get "
                         "their full analysis (strategies, oracles, risk) from the Analyse button"}
    job_id = uuid.uuid4().hex[:10]
    folder = service.WORK / "runs" / time.strftime("%Y%m%d_%H%M%S")
    (folder / "code").mkdir(parents=True, exist_ok=True)
    files = []
    for k, p in enumerate(progs, 1):
        f = folder / "code" / f"program_{k:02d}{service.EXT[p['language']]}"
        f.write_text(p["code"], encoding="utf-8")
        files.append(f)
    JOBS[job_id] = {"status": "running", "step": "Starting", "log": [], "started": time.time(), "dir": None}
    threading.Thread(target=_full_run, args=(job_id, files, folder), daemon=True).start()
    return {"job": job_id}


def _full_run(job_id: str, files: list[Path], folder: Path) -> None:
    job = JOBS[job_id]
    command = [sys.executable, "-m", "mltest", "--output", str(folder / "results"), "--examples", "1"]
    for f in files:
        command += ["-s", str(f)]
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1", PYTHONWARNINGS="ignore")
    try:
        proc = subprocess.Popen(command, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, encoding="utf-8", errors="replace")
        for line in proc.stdout:
            job["log"].append(line.rstrip())
            m = re.match(r"\[(\w+)\] pipeline (started|finished in ([\d.]+)s)", line)
            if m and m.group(1) in STEPS:
                job["step"] = STEPS[m.group(1)] + (" ..." if m.group(2) == "started" else f" (done in {m.group(3)} s)")
        code = proc.wait()
        match = re.search(r"Results written to (.+?) \(", "\n".join(job["log"]))
        if code != 0 or not match:
            job.update(status="failed", step="The run failed; see the log")
            return
        run_dir = ROOT / match.group(1).strip()
        job.update(status="done", step="Finished", dir=str(run_dir), results=_read_results(run_dir))
    except Exception as exc:  # noqa: BLE001
        job.update(status="failed", step=f"{type(exc).__name__}: {exc}")


def _read_results(run_dir: Path) -> dict:
    import pandas as pd

    def table(name: str, cols: list[str] | None = None, sort: str | None = None, limit: int = 40):
        path = run_dir / name
        if not path.exists():
            return None
        try:
            df = pd.read_csv(path)
        except pd.errors.EmptyDataError:
            return []
        if cols:
            df = df[[c for c in cols if c in df.columns]]
        if sort and sort in df.columns:
            df = df.sort_values(sort, ascending=False)
        return json.loads(df.head(limit).round(3).to_json(orient="records"))

    risk = table("defect_prediction/external_code_predictions.csv")
    if risk:
        col = next((c for c in risk[0] if c.startswith("ensemble") and c.endswith("_probability")), None) or \
            next((c for c in risk[0] if c.endswith("_probability")), None)
        risk = sorted([{"function": r.get("function"), "risk": r.get(col), "loc": r.get("loc"), "v(g)": r.get("v(g)")}
                       for r in risk], key=lambda r: -(r["risk"] or 0))
    return {"strategies": table("test_generation/strategy_summary.csv",
                                ["strategy", "tests", "mutation_score", "line_coverage", "branch_coverage",
                                 "class_coverage"]),
            "oracles": table("test_oracle/metrics.csv", ["oracle", "precision", "recall", "f1", "false_positive_rate"],
                             sort="f1"),
            "risk": risk,
            "survivors": _survivors(run_dir)}


def _survivors(run_dir: Path) -> list[dict]:
    """One row per planted bug, with the strategies that missed it (a bug every strategy missed says so)."""
    import pandas as pd
    path = run_dir / "test_generation" / "surviving_mutants.csv"
    try:
        df = pd.read_csv(path)
    except (FileNotFoundError, pd.errors.EmptyDataError):
        return []
    names = {"random": "Random", "equivalence": "Input groups", "search": "Search", "ml": "ML-guided"}
    total = 4
    rows = []
    for (program, change), g in df.groupby(["program", "change"], sort=False):
        missed = [names.get(s, s) for s in dict.fromkeys(g["strategy"])]
        rows.append({"program": program, "change": change,
                     "missed_by": "ALL strategies" if len(missed) >= total else ", ".join(missed)})
    return sorted(rows, key=lambda r: (r["missed_by"] != "ALL strategies", r["program"]))


def job_zip(job_id: str) -> bytes | None:
    job = JOBS.get(job_id)
    if not job or not job.get("dir"):
        return None
    folder = Path(job["dir"])
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for f in folder.rglob("*"):
            if f.is_file():
                z.write(f, f.relative_to(folder))
    return buf.getvalue()


# ============================================================================ HTTP
ACTIONS = {
    "open": open_source,
    "detect": lambda b: {"language": service.detect(b["code"])},
    "analyse": lambda b: service.analyse(b["code"], b["language"]),
    "call": lambda b: service.call(b["code"], b["language"], b["function"], b.get("args", "")),
    "check": lambda b: service.check(b["code"], b["language"], b["function"], b.get("tests", [])),
    "repair": lambda b: service.repair(b["code"], b["language"], b["function"], b.get("tests", []),
                                       b.get("fix_crashes", True)),
    "strengthen": lambda b: service.strengthen(b["code"], b["language"], b["function"]),
    "export": export_zip,
    "fullrun": start_full_run,
}


class Handler(BaseHTTPRequestHandler):
    server_version = "MLTestWorkbench/1.0"

    def log_message(self, fmt, *args):  # quiet console
        pass

    def _send(self, status: int, body: bytes, ctype: str, extra: dict | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, data, status: int = 200) -> None:
        self._send(status, json.dumps(data).encode(), "application/json")

    def do_GET(self) -> None:  # noqa: N802
        url = urlparse(self.path)
        if url.path in ("/", "/index.html"):
            return self._send(200, (STATIC / "index.html").read_bytes(), "text/html; charset=utf-8")
        if url.path == "/api/status":
            from mltest.programs.polyglot import runner
            langs = {lang: runner.available(lang) for lang in ("c", "cpp", "java")}
            return self._json({"model": STATE["model"], "compilers": langs})
        if url.path == "/api/samples":
            return self._json({"samples": samples()})
        if url.path == "/api/job":
            job = JOBS.get(parse_qs(url.query).get("id", [""])[0])
            if not job:
                return self._json({"error": "unknown job"}, 404)
            return self._json({k: v for k, v in job.items() if k != "log"} | {"log": job["log"][-12:],
                                                                               "elapsed": time.time() - job["started"]})
        if url.path == "/api/jobzip":
            data = job_zip(parse_qs(url.query).get("id", [""])[0])
            if data is None:
                return self._json({"error": "no results"}, 404)
            return self._send(200, data, "application/zip",
                              {"Content-Disposition": 'attachment; filename="ml_evaluation.zip"'})
        self._json({"error": "not found"}, 404)

    def do_POST(self) -> None:  # noqa: N802
        action = urlparse(self.path).path.removeprefix("/api/")
        if action not in ACTIONS:
            return self._json({"error": "unknown action"}, 404)
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            self._json(ACTIONS[action](body))
        except Exception as exc:  # noqa: BLE001 - report every failure to the page
            traceback.print_exc()
            self._json({"error": f"{type(exc).__name__}: {exc}"})


def _warm() -> None:
    try:
        service.warm_risk_model()
        STATE["model"] = "ready"
    except Exception as exc:  # noqa: BLE001
        STATE["model"] = f"unavailable ({exc})"


def serve(port: int = 8765, open_browser: bool = True) -> None:
    threading.Thread(target=_warm, daemon=True).start()
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{port}"
    print(f"ML testing workbench running at {url}  (Ctrl+C to stop)")
    if open_browser:
        import webbrowser
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
