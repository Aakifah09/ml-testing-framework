"""Topological sort (Kahn's algorithm). Usage: python3 group999.py < input.txt > output.txt"""
import sys
import time
from collections import deque

start = time.perf_counter()
graph, indegree, nodes = {}, {}, []
for line in sys.stdin:
    parts = line.split()
    if len(parts) != 2:
        continue
    u, v = parts
    for x in (u, v):
        if x not in indegree:
            indegree[x], graph[x] = 0, []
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

if len(order) != len(nodes):
    print("Cycle found: no topological order")
else:
    print("Final Linear Topological Order String:")
    print(" -->".join(order))
print(f"Execution time: {(time.perf_counter() - start) * 1000:.3f} ms", file=sys.stderr)
