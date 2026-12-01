// Topological sort (Kahn's algorithm). Usage: ./group998_topo < input.txt > output.txt
#include <iostream>
#include <map>
#include <queue>
#include <string>
#include <vector>
using namespace std;

int main() {
    map<string, vector<string>> adj;
    map<string, int> indeg;
    vector<string> nodes;
    string u, v;
    while (cin >> u >> v) {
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
}
