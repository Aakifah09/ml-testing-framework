#include <iostream>
#include <string>
#include <vector>
using namespace std;

int largest(const vector<int>& v) {
    int best = v[0];
    for (size_t i = 1; i < v.size(); i++)
        if (v[i] > best) best = v[i];
    return best;
}

bool is_palindrome(const string& s) {
    int i = 0, j = (int)s.size() - 1;
    while (i < j) {
        if (s[i] != s[j]) return false;
        i++; j--;
    }
    return true;
}
