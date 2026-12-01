#include <stdio.h>

int percentage(int scored, int maximum) {
    return scored * 100 / maximum;
}

int count_even(int values[], int n) {
    int count = 0;
    for (int i = 0; i < n; i++)
        if (values[i] % 2 == 0)
            count++;
    return count;
}
