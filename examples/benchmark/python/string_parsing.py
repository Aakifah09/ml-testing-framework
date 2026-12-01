"""Benchmark category iv) String parsing (7 functions)."""


def is_palindrome(s):
    t = s.lower()
    return t == t[::-1]


def count_vowels(s):
    count = 0
    for ch in s.lower():
        if ch in "aeiou":
            count += 1
    return count


def reverse_words(sentence):
    words = sentence.split()
    return " ".join(reversed(words))


def count_words(sentence):
    return len(sentence.split())


def is_numeric_string(s):
    if len(s) == 0:
        return False
    for ch in s:
        if not ch.isdigit():
            return False
    return True


def password_strength(password):
    if len(password) < 8:
        return "weak"
    has_digit = any(c.isdigit() for c in password)
    has_upper = any(c.isupper() for c in password)
    if has_digit and has_upper:
        return "strong"
    return "medium"


def capitalize_words(sentence):
    out = []
    for word in sentence.split(" "):
        if word:
            out.append(word[0].upper() + word[1:].lower())
        else:
            out.append(word)
    return " ".join(out)
