#include <iostream>
#include <string>
using namespace std;

int main() {
    string ids[] = {"2023A7PS0001U", "2023A7PS0002U"};
    int sum = 0;
    for (const string &id : ids)
        for (char ch : id) sum += (int)ch;
    int A = sum % 4 + 1;
    int B = sum % 7 + 1;
    int C = sum % 8 + 1;
    int D = sum % 9 + 1;
    int X = sum % 10 + 1;
    int Y = sum % 6 + 1;
    cout << "A=" << A << " B=" << B << " C=" << C << " D=" << D << " X=" << X << " Y=" << Y << endl;
    return 0;
}
