"""Make test submission documents for popl_checker / popl_app.

    python examples/popl_assignment/make_test_docs.py [output folder]

Each document is one group's assignment answer (3 members, so all five questions), with the
programs written in from the group's real coefficients. Some versions have planted bugs:

  1_Group_Correct.pdf     every answer correct
  2_Group_Buggy.pdf       Q1 A uses % 5;  Q2 base case (< N 2);  Q3 no N > 2 guard;  Q4 DFS order not reversed
  3_Group_Buggy.docx      Q1 Y misses + 1;  Q2 wrong Y coefficient;  Q3 wrong X coefficient
  4_Group_Mixed.docx      Q1 and Q4 correct;  Q2 wrong D coefficient;  Q3 base case N < 2
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from popl_checker import coefficients, recurrence  # noqa: E402

IDS = ["2023A7PS0101U", "2023A7PS0245U", "2023B4PS0789U"]
NAMES = ["Student One", "Student Two", "Student Three"]
TOTAL, K = coefficients(IDS)

EDGES = ["Prog --> DSA", "Prog --> DB", "Prog --> Web", "Math --> DSA", "Math --> Arch", "DSA --> OS",
         "DSA --> Net", "DSA --> Arch", "Calc --> OS", "Calc --> Net", "DB --> Web", "DB --> Cap",
         "Web --> Cap", "OS --> Cap", "Net --> Cap", "Arch --> Cap", "Math --> Calc"]

ids_cpp = ", ".join(f'"{i}"' for i in IDS)
Q1 = f"""#include <iostream>
#include <string>
using namespace std;

int main() {{
    string ids[] = {{{ids_cpp}}};
    int sum = 0;
    for (const string &id : ids)
        for (char ch : id) sum += (int)ch;
    int A = sum % 4 + 1;
    int B = sum % 7 + 1;
    int C = sum % 8 + 1;
    int D = sum % 9 + 1;
    int X = sum % 10 + 1;
    int Y = sum % 6 + 1;
    cout << "A=" << A << " B=" << B << " C=" << C << " D=" << D
         << " X=" << X << " Y=" << Y << endl;
    return 0;
}}"""

Q2 = f"""# f(n) = An^2 + Bn + C for n <= 2, D f(n-1) + X + Y f(n-2) for n > 2
(de f (N)
   (if (<= N 2)
      (+ (* {K['A']} N N) (* {K['B']} N) {K['C']})
      (+ (* {K['D']} (f (- N 1))) {K['X']} (* {K['Y']} (f (- N 2)))) ) )

(for N (0 1 2 4 7 9) (prinl "f(" N ") = " (f N)))"""

Q3 = f"""% f(n) = An^2 + Bn + C for n <= 2, D f(n-1) + X + Y f(n-2) for n > 2
f(N, R) :- N >= 0, N =< 2, R is {K['A']}*N*N + {K['B']}*N + {K['C']}.
f(N, R) :- N > 2, N1 is N - 1, N2 is N - 2,
    f(N1, R1), f(N2, R2),
    R is {K['D']}*R1 + {K['X']} + {K['Y']}*R2."""

Q4 = '''import sys
import time
from collections import deque

start = time.perf_counter()
graph, indegree, nodes = {}, {}, []
for line in sys.stdin:
    parts = line.replace("-->", " ").split()
    if len(parts) != 2:
        continue
    u, v = parts
    for x in (u, v):
        if x not in indegree:
            indegree[x] = 0
            graph[x] = []
            nodes.append(x)
    graph[u].append(v)
    indegree[v] += 1

queue = deque(n for n in nodes if indegree[n] == 0)
order = []
while queue:
    node = queue.popleft()
    order.append(node)
    for nxt in graph[node]:
        indegree[nxt] -= 1
        if indegree[nxt] == 0:
            queue.append(nxt)

print("Final Linear Topological Order String:")
print(" -->".join(order))
print("Execution time (ms):", (time.perf_counter() - start) * 1000, file=sys.stderr)'''

Q4_DFS_BUG = '''import sys

graph, nodes = {}, []
for line in sys.stdin:
    parts = line.replace("-->", " ").split()
    if len(parts) != 2:
        continue
    u, v = parts
    for x in (u, v):
        if x not in graph:
            graph[x] = []
            nodes.append(x)
    graph[u].append(v)

visited = set()
order = []


def dfs(node):
    visited.add(node)
    for nxt in graph[node]:
        if nxt not in visited:
            dfs(nxt)
    order.append(node)


for n in nodes:
    if n not in visited:
        dfs(n)

print("Final Linear Topological Order String:")
print(" -->".join(order))'''

Q5 = """#include <iostream>
#include <map>
#include <queue>
#include <string>
#include <vector>
using namespace std;

int main() {
    map<string, vector<string>> adj;
    map<string, int> indeg;
    vector<string> nodes;
    string u, arrow, v;
    while (cin >> u >> arrow >> v) {
        for (const string &x : {u, v})
            if (!indeg.count(x)) { indeg[x] = 0; nodes.push_back(x); }
        adj[u].push_back(v);
        indeg[v]++;
    }
    queue<string> q;
    for (const string &n : nodes) if (indeg[n] == 0) q.push(n);
    vector<string> order;
    while (!q.empty()) {
        string n = q.front(); q.pop();
        order.push_back(n);
        for (const string &m : adj[n]) if (--indeg[m] == 0) q.push(m);
    }
    cout << "Final Linear Topological Order String:" << endl;
    for (size_t i = 0; i < order.size(); i++) cout << (i ? " -->" : "") << order[i];
    cout << endl;
    return 0;
}"""


def sub(code: str, old: str, new: str) -> str:
    assert old in code, old
    return code.replace(old, new, 1)


VERSIONS = {
    "1_Group_Correct": ("pdf", dict(q1=Q1, q2=Q2, q3=Q3, q4=Q4, q5=Q5)),
    "2_Group_Buggy": ("pdf", dict(
        q1=sub(Q1, "sum % 4 + 1", "sum % 5 + 1"),
        q2=sub(Q2, "(<= N 2)", "(< N 2)"),
        q3=sub(Q3, "f(N, R) :- N > 2, N1", "f(N, R) :- N1"),
        q4=Q4_DFS_BUG, q5=Q5)),
    "3_Group_Buggy": ("docx", dict(
        q1=sub(Q1, "sum % 6 + 1", "sum % 6"),
        q2=sub(Q2, f"(* {K['Y']} (f (- N 2)))", f"(* {K['Y'] + 1} (f (- N 2)))"),
        q3=sub(Q3, f"*R1 + {K['X']} +", f"*R1 + {K['X'] + 2} +"),
        q4=Q4, q5=Q5)),
    "4_Group_Mixed": ("docx", dict(
        q1=Q1,
        q2=sub(Q2, f"(* {K['D']} (f (- N 1)))", f"(* {K['D'] - 1} (f (- N 1)))"),
        q3=sub(Q3, "N >= 0, N =< 2,", "N >= 0, N < 2,"),
        q4=Q4, q5=Q5)),
}

SECTIONS = [
    ("q1", "1. C++ program: coefficients A, B, C, D, X, Y",
     "Each coefficient is the sum of the ASCII values of all characters of the group's ID numbers, "
     "taken modulo 4, 7, 8, 9, 10 and 6, plus 1."),
    ("q2", "2. PicoLisp program: recurrence f(n)",
     "Recursive function (de f (N) ...) using the coefficients from problem 1. "
     "Test inputs: n = 0, 1, 2, 4, 7, 9."),
    ("q3", "3. SWI-Prolog program: recurrence f(N, Result)",
     "The same recurrence relation written as Prolog clauses."),
    ("q4", "4. Python program: topological sort (Kahn's algorithm / DFS)",
     "Run as: python3 group.py < input.txt > output.txt"),
    ("q5", "5. C++ program: topological sort",
     "Run as: ./group_topo < input.txt > output.txt"),
]


def write_pdf(path: Path, codes: dict) -> None:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.platypus import PageBreak, Paragraph, Preformatted, SimpleDocTemplate, Spacer
    styles = getSampleStyleSheet()
    code_style = ParagraphStyle("code", fontName="Courier", fontSize=8.5, leading=11)
    story = [Paragraph("BPDC POPL Assignment 2026: Group Submission", styles["Title"]),
             Paragraph("Group members: " + "; ".join(f"{n} ({i})" for n, i in zip(NAMES, IDS)), styles["Normal"]),
             Spacer(1, 10)]
    for key, title, text in SECTIONS:
        story += [Paragraph(title, styles["Heading2"]), Paragraph(text, styles["Normal"]), Spacer(1, 6),
                  Preformatted(codes[key], code_style), Spacer(1, 10)]
        if key == "q3":
            story.append(PageBreak())
    story += [Paragraph("Input file input.txt (prerequisite edges)", styles["Heading2"]),
              Preformatted("\n".join(EDGES), code_style)]
    SimpleDocTemplate(str(path), pagesize=A4, title=path.stem).build(story)


def write_docx(path: Path, codes: dict) -> None:
    import docx
    from docx.shared import Pt
    d = docx.Document()
    d.add_heading("BPDC POPL Assignment 2026: Group Submission", 0)
    d.add_paragraph("Group members: " + "; ".join(f"{n} ({i})" for n, i in zip(NAMES, IDS)))

    def code(text: str) -> None:
        for line in text.splitlines():
            p = d.add_paragraph()
            p.paragraph_format.space_after = Pt(0)
            run = p.add_run(line)
            run.font.name, run.font.size = "Courier New", Pt(9)
    for key, title, text in SECTIONS:
        d.add_heading(title, 2)
        d.add_paragraph(text)
        code(codes[key])
    d.add_heading("Input file input.txt (prerequisite edges)", 2)
    code("\n".join(EDGES))
    d.save(str(path))


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for name, (kind, codes) in VERSIONS.items():
        target = out / f"{name}.{kind}"
        (write_pdf if kind == "pdf" else write_docx)(target, codes)
        print("wrote", target)
    print(f"IDs {IDS}: sum {TOTAL}, coefficients {K}; expected f: "
          + ", ".join(f"f({n})={recurrence(K, n)}" for n in (0, 1, 2, 4, 7, 9)))


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "test_docs")
