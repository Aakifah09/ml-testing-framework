"""Benchmark category ii) Data-structure heavy: list processing (7 functions)."""


def sum_list(xs):
    total = 0
    for x in xs:
        total += x
    return total


def max_in_list(xs):
    if not xs:
        return None
    best = xs[0]
    for x in xs[1:]:
        if x > best:
            best = x
    return best


def count_even(xs):
    count = 0
    for x in xs:
        if x % 2 == 0:
            count += 1
    return count


def is_sorted(xs):
    for i in range(len(xs) - 1):
        if xs[i] > xs[i + 1]:
            return False
    return True


def remove_duplicates(xs):
    seen = []
    for x in xs:
        if x not in seen:
            seen.append(x)
    return seen


def linear_search(xs, target):
    for i in range(len(xs)):
        if xs[i] == target:
            return i
    return -1


def insertion_sort(xs):
    result = list(xs)
    for i in range(1, len(result)):
        key = result[i]
        j = i - 1
        while j >= 0 and result[j] > key:
            result[j + 1] = result[j]
            j -= 1
        result[j + 1] = key
    return result
