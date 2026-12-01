# Tutorial 4: Strings

Count the vowels in a string:

```python
def count_vowels(text):
    count = 0
    for ch in text.lower():
        if ch in "aeiou":
            count += 1
    return count
```

Shift every letter by k places (Caesar cipher):

```python
def caesar(text, k):
    out = ""
    for ch in text:
        if ch.isalpha():
            out += chr((ord(ch.lower()) - 97 + k) % 26 + 97)
        else:
            out += ch
    return out
```

The largest number in a list, in PicoLisp:

```lisp
(de max-list (Lst)
   (let M (car Lst)
      (for X (cdr Lst)
         (when (> X M)
            (setq M X) ) )
      M ) )
```

The same idea in C (not tested by mltest, it is skipped):

```c
int max(int a, int b) { return a > b ? a : b; }
```
