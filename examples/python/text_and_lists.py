"""Example external program: string and list functions of different topics."""


def is_palindrome(text):
    cleaned = [c.lower() for c in text if c.isalnum()]
    return cleaned == cleaned[::-1]


def password_strength(password):
    if len(password) < 8:
        return "weak"
    has_digit = any(c.isdigit() for c in password)
    has_upper = any(c.isupper() for c in password)
    if has_digit and has_upper:
        return "strong"
    return "medium"


def count_vowels(sentence):
    count = 0
    for ch in sentence.lower():
        if ch in "aeiou":
            count += 1
    return count


def binary_search(xs, target):
    """Index of target in the sorted list xs, or -1."""
    xs = sorted(xs)
    low, high = 0, len(xs) - 1
    while low <= high:
        mid = (low + high) // 2
        if xs[mid] == target:
            return mid
        if xs[mid] < target:
            low = mid + 1
        else:
            high = mid - 1
    return -1


def second_largest(nums):
    if len(nums) < 2:
        return None
    first = second = None
    for n in nums:
        if first is None or n > first:
            first, second = n, first
        elif n != first and (second is None or n > second):
            second = n
    return second
