"""Writes the IEEE conference paper as LaTeX (IEEEtran) from the same content as build_paper.py.

    python report/build_paper_tex.py   -> report/paper_tex/paper.tex (+ figures/), and paper_tex.zip for Overleaf
"""
from __future__ import annotations

import re
import shutil
from pathlib import Path

import build_paper as P

HERE = Path(__file__).resolve().parent
OUT = HERE / "paper_tex"
out: list[str] = []
_sub_open = False


def esc(text: str) -> str:
    rep = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_",
           "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}
    s = "".join(rep.get(ch, ch) for ch in text)
    s = s.replace("<=", r"$\leq$").replace(">=", r"$\geq$").replace("<", r"$<$").replace(">", r"$>$")
    s = s.replace("$\\leq$", r"$\leq$")
    return s.replace("\u2013", "--").replace("\u2014", "---").replace("\u201c", "``").replace("\u201d", "''")


def code(text: str) -> str:
    s = esc(text).replace("$<$", "<").replace("$>$", ">").replace(r"$\leq$", "<=").replace(r"$\geq$", ">=")
    return r"\texttt{" + s.replace("'", r"\textquotesingle{}") + "}"


def tex(text: str) -> str:
    parts = re.split(r"(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)", text)
    res = []
    for part in parts:
        if not part:
            continue
        if part.startswith("**"):
            res.append(r"\textbf{" + tex(part[2:-2]) + "}")
        elif part.startswith("*") and part.endswith("*") and len(part) > 1:
            res.append(r"\emph{" + tex(part[1:-1]) + "}")
        elif part.startswith("`"):
            res.append(code(part[1:-1]))
        else:
            res.append(esc(part))
    s = "".join(res)
    s = re.sub(r"\[(\d+)\]", r"\\cite{b\1}", s)
    while True:
        t = re.sub(r"\\cite\{([^}]*)\}, \\cite\{([^}]*)\}", r"\\cite{\1,\2}", s)
        if t == s:
            return s
        s = t


def para(text, indent=True, *a, **k):
    m = re.fullmatch(r"\*(\d\) .+?):\*", text)
    if m:                                   # "1) Test Case Generation Results:" run-in heading
        out.append(r"\subsubsection{" + esc(m.group(1)[3:]) + "}")
        return
    out.append(("" if indent else r"\noindent ") + tex(text) + "\n")


def heading(text):
    out.append(r"\section{" + esc(text) + "}")


def subheading(text):
    out.append(r"\subsection{" + esc(re.sub(r"^[A-Z]\. ", "", text)) + "}")


def bullets(items):
    out.append(r"\begin{itemize}" + "".join(r"\item " + tex(i) + "\n" for i in items) + r"\end{itemize}")


def numbered(items):
    out.append(r"\begin{enumerate}" + "".join(r"\item " + tex(i) + "\n" for i in items) + r"\end{enumerate}")


_fig = 0


def figure(path, caption, width=3.35):
    global _fig
    _fig += 1
    out.append(rf"""\begin{{figure}}[!t]
\centering
\includegraphics[width={min(width / 3.5, 1):.2f}\columnwidth]{{figures/{Path(path).name}}}
\caption{{{esc(caption)}}}
\label{{fig{_fig}}}
\end{{figure}}""")


def code_figure(lines, caption):
    global _fig
    _fig += 1
    body = "\n".join(lines)
    out.append(rf"""\begin{{figure}}[!t]
\begin{{lstlisting}}
{body}
\end{{lstlisting}}
\caption{{{esc(caption)}}}
\label{{fig{_fig}}}
\end{{figure}}""")


def table(title, headers, rows, widths):
    total = sum(widths)
    if len(headers) == 2:
        spec = "|l|" + rf"p{{{widths[1] / total * 0.72:.2f}\columnwidth}}|"
    else:
        spec = "|l|" + "c|" * (len(headers) - 1)
    lines = [r"\begin{table}[!t]", r"\caption{" + esc(title) + "}", r"\centering", r"\footnotesize",
             r"\setlength{\tabcolsep}{3pt}", r"\begin{tabular}{" + spec + "}", r"\hline",
             " & ".join(r"\textbf{" + tex(h) + "}" for h in headers) + r" \\ \hline"]
    lines += [" & ".join(tex(c) for c in r) + r" \\ \hline" for r in rows]
    lines += [r"\end{tabular}", r"\end{table}"]
    out.append("\n".join(lines))


for name in ("para", "heading", "subheading", "bullets", "numbered", "figure", "code_figure", "table"):
    setattr(P, name, globals()[name])

PREAMBLE = r"""\documentclass[conference]{IEEEtran}
\IEEEoverridecommandlockouts
\usepackage{cite}
\usepackage{amsmath,amssymb}
\usepackage{graphicx}
\usepackage{textcomp}
\usepackage{xcolor}
\usepackage{listings}
\usepackage[T1]{fontenc}
\lstset{basicstyle=\ttfamily\scriptsize, backgroundcolor=\color[HTML]{1E1E1E}, basicstyle=\ttfamily\scriptsize\color[HTML]{D4D4D4},
  frame=none, columns=fullflexible, keepspaces=true, upquote=true, xleftmargin=4pt, xrightmargin=4pt}

\begin{document}

\title{Specification-Free Automated Software Testing with Design Patterns and Machine Learning}

\author{\IEEEauthorblockN{Aakifah Minhaj}
\IEEEauthorblockA{\textit{Department of Computer Science} \\
\textit{Birla Institute of Technology and Science, Pilani -- Dubai}\\
Dubai, UAE \\
aakifahminhaj05@gmail.com}
\and
\IEEEauthorblockN{Vijayakumar Balakrishnan}
\IEEEauthorblockA{\textit{Department of Computer Science} \\
\textit{Birla Institute of Technology and Science, Pilani -- Dubai}\\
Dubai, UAE \\
vijay@dubai.bits-pilani.ac.in}
}

\maketitle
"""


def main() -> None:
    import inspect
    src = inspect.getsource(P.abstract)
    abstract = " ".join(re.findall(r'"([^"]*)"', src.split('runs(p,', 1)[1].split("size=9", 1)[0]))
    index = " ".join(re.findall(r'"([^"]*)"', src.split('runs(q,', 1)[1].split("size=9", 1)[0]))
    out.append(r"\begin{abstract}" + tex(abstract.lstrip("— ")) + r"\end{abstract}")
    out.append(r"\begin{IEEEkeywords}" + esc(index.lstrip("— ")) + r"\end{IEEEkeywords}")
    P.body()
    refs = [r"\begin{thebibliography}{00}"]
    for n, r in enumerate(P.REFERENCES, 1):
        r = tex(r)
        r = re.sub(r"(https?://\S+)", r"\\url{\1}", r.replace(r"\_", "_")) if "http" in r else r
        refs.append(rf"\bibitem{{b{n}}} {r}")
    refs.append(r"\end{thebibliography}")
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "figures").mkdir(parents=True)
    for f in ("fig1_pipeline.png", "fig_python.png"):
        shutil.copy(P.FIG / f, OUT / "figures" / f)
    doc = PREAMBLE.replace(r"\usepackage{listings}", "\\usepackage{listings}\n\\usepackage{url}") + "\n\n".join(out) \
        + "\n\n" + "\n".join(refs) + "\n\n\\end{document}\n"
    (OUT / "paper.tex").write_text(doc, encoding="utf-8")
    shutil.make_archive(str(HERE / "paper_tex"), "zip", OUT)
    print("wrote", OUT / "paper.tex", "and paper_tex.zip")


if __name__ == "__main__":
    main()
