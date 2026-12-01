"""POPL assignment checker: drag a submission document (or the program files) onto the page.

    streamlit run popl_app.py

For each question it shows PASS / FAIL, where the defect is, and the corrected code beside the original.
"""
from __future__ import annotations

import io
import re
import zipfile
from pathlib import Path

import pandas as pd
import streamlit as st

import popl_checker as pc
from popl_fix import Submission, analyse, extract_submission

ROOT = Path(__file__).resolve().parent
WORK = ROOT / "results" / "popl_web"
DOCS = {".pdf", ".docx", ".txt", ".md"}
CODE = {".cpp", ".l", ".pro", ".pl", ".py"}
LANG = {".cpp": "cpp", ".l": "lisp", ".pro": "prolog", ".pl": "prolog", ".py": "python", ".txt": "text"}
COLOUR = {pc.OK: "green", pc.READ_OK: "green", pc.BAD: "red", pc.SKIP: "gray"}

st.set_page_config(page_title="POPL Assignment Checker", page_icon=":material/fact_check:", layout="wide")
st.title("POPL Assignment Checker")
st.caption("C++ coefficients, PicoLisp and Prolog recurrence, Python and C++ topological sort. "
           "Drop a submission: it finds each program, tests it, shows where the defect is and the corrected code.")

with st.sidebar:
    st.header("Group ID numbers")
    ids_text = st.text_area("Leave empty to read them from the document", placeholder="2023A7PS0101U\n2023A7PS0245U",
                            height=110)
    st.divider()
    st.markdown("**What each status means**\n\n"
                ":green[PASS]: the program ran and every answer was right\n\n"
                ":green[OK (read)]: no compiler on this PC, the code was read and looks right\n\n"
                ":red[FAIL]: defect found, see the correction\n\n"
                ":gray[NOT RUN]: answer missing")
    st.caption("PicoLisp and Python are run here. C++ and Prolog are run when g++ / swipl are installed "
               "(e.g. on the Linux server), otherwise read.")

files = st.file_uploader("Drag and drop a submission document (PDF, Word, text) or the program files "
                         "(.cpp .l .pro .py input.txt)", accept_multiple_files=True,
                         type=[e.lstrip(".") for e in DOCS | CODE])
if not files:
    st.info("Try the test documents in the **POPL_Checker_Test_Docs** folder on your Desktop: "
            "1 is all correct, 2, 3 and 4 have planted bugs.", icon=":material/upload_file:")
    st.stop()


def save(upload, folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / Path(upload.name).name
    target.write_bytes(upload.getvalue())
    return target


@st.cache_data(show_spinner=False)
def run_document(name: str, data: bytes, ids: tuple[str, ...]):
    doc = WORK / "uploads" / name
    doc.parent.mkdir(parents=True, exist_ok=True)
    doc.write_bytes(data)
    sub = extract_submission(doc, WORK / Path(name).stem)
    use = list(ids) or sub.ids
    if not use:
        return sub, None, None
    info, results = analyse(use, sub.folder)
    return sub, use, (info, results)


def run_files(uploads, ids: list[str]):
    folder = WORK / "uploaded_files"
    if folder.exists():
        for f in folder.iterdir():
            f.unlink()
    for u in uploads:
        save(u, folder)
    sub = Submission(Path("uploaded files"), folder, ids, {f.name: f for f in folder.iterdir()})
    return sub, ids, (analyse(ids, folder) if ids else None)


def show(sub: Submission, ids, outcome) -> None:
    found = [n for n in sorted(sub.files)]
    st.write("**Programs found:** " + (", ".join(f"`{n}`" for n in found) or "none"))
    for note in sub.notes:
        st.caption("note: " + note)
    if outcome is None:
        st.error("No ID numbers found in the document. Type them in the sidebar.", icon=":material/badge:")
        return
    info, results = outcome
    st.write("**ID numbers:** " + ", ".join(f"`{i}`" for i in ids))

    left, right = st.columns([1, 2])
    with left:
        st.markdown(f"**Coefficients** (ASCII sum = {info['total']})")
        st.dataframe(pd.DataFrame([{"coef": k, "formula": f"{info['total']} % {m} + 1", "value": info["coeffs"][k]}
                                   for k, m in pc.MODS.items()]), hide_index=True, width="stretch")
    with right:
        st.markdown("**Expected recurrence outputs**")
        st.dataframe(pd.DataFrame([info["expected"]]).rename(columns=lambda n: f"f({n})"), hide_index=True,
                     width="stretch")
        cols = st.columns(len(results))
        for col, r in zip(cols, results):
            col.metric(r.title.split()[0], "OK*" if r.status == pc.READ_OK else r.status,
                       help="* checked by reading the code (no compiler on this PC)" if r.status == pc.READ_OK else None)

    for r in results:
        colour = COLOUR.get(r.status, "gray")
        with st.expander(f"{r.title}  :{colour}[{r.status}]", expanded=r.status == pc.BAD):
            st.code(r.report.strip("\n="), language="text")
            if r.status == pc.BAD and r.fix is None:
                st.warning("No automatic fix for this defect. Look at the lines listed above.")
            if r.fix is None or r.file is None:
                if r.file is not None and r.status != pc.BAD:
                    st.code(r.file.read_text(encoding="utf-8"), language=LANG.get(r.file.suffix, "text"),
                            line_numbers=True)
                continue
            st.markdown("**Defect and correction**")
            st.dataframe(pd.DataFrame([{"line": n, "wrong": w.strip(), "fixed": f.strip(), "why": why}
                                       for n, w, f, why in r.fix.changes]), hide_index=True, width="stretch")
            st.success(r.fix.verified, icon=":material/check_circle:")
            a, b = st.columns(2)
            lang = LANG.get(r.file.suffix, "text")
            wrong_lines = {n for n, *_ in r.fix.changes}
            with a:
                st.markdown("Original code (defect on line " + ", ".join(map(str, sorted(wrong_lines))) + ")")
                st.code(r.file.read_text(encoding="utf-8"), language=lang, line_numbers=True)
            with b:
                st.markdown("Corrected code")
                st.code(r.fix.fixed_code, language=lang, line_numbers=True)
            st.download_button("Download corrected file", r.fix.fixed_code,
                               file_name=r.file.stem + "_fixed" + r.file.suffix, key=f"dl-{sub.folder}-{r.key}",
                               icon=":material/download:")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for f in sorted(sub.folder.iterdir()):
            z.write(f, f.name)
    st.download_button("Download all extracted and corrected files (zip)", buf.getvalue(),
                       file_name=f"{sub.folder.name}_checked.zip", icon=":material/folder_zip:",
                       key=f"zip-{sub.folder}")


ids = [i.strip() for i in re.split(r"[\s,;]+", ids_text) if i.strip()]
documents = [f for f in files if Path(f.name).suffix.lower() in DOCS and not f.name.lower().startswith("input")]
code_files = [f for f in files if f not in documents]

tabs = st.tabs([f.name for f in documents] + (["Program files"] if code_files else []))
for tab, upload in zip(tabs, documents):
    with tab:
        with st.spinner(f"Reading and testing {upload.name}..."):
            outcome = run_document(upload.name, upload.getvalue(), tuple(ids))
        show(*outcome)
if code_files:
    with tabs[-1]:
        if not ids:
            st.error("Type the group's ID numbers in the sidebar to check program files.", icon=":material/badge:")
        else:
            with st.spinner("Testing the program files..."):
                outcome = run_files(code_files, ids)
            show(*outcome)
