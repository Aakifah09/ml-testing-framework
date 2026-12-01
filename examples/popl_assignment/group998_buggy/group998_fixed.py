"""Topological sort (DFS-based). Usage: python3 group998.py < input.txt > output.txt"""
import sys
import time

start = time.perf_counter()
graph, nodes = {}, []
for line in sys.stdin:
    parts = line.split()
    if len(parts) != 2:
        continue
    u, v = parts
    for x in (u, v):
        if x not in graph:
            graph[x] = []
            nodes.append(x)
    graph[u].append(v)

visited, order = set(), []


def dfs(node):
    visited.add(node)
    for nxt in graph[node]:
        if nxt not in visited:
            dfs(nxt)
    order.append(node)          # finishing order


for n in nodes:
    if n not in visited:
        dfs(n)

print("Final Linear Topological Order String:")
print(" -->".join(reversed(order)))       # BUG: finishing order must be reversed
print(f"Execution time: {(time.perf_counter() - start) * 1000:.3f} ms", file=sys.stderr)
