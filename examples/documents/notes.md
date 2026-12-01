# Notes: list utilities

Two helper functions from the tutorial.

```python
def running_total(xs):
    out, total = [], 0
    for x in xs:
        total += x
        out.append(total)
    return out
```

And one in PicoLisp:

```lisp
(de count-even (Lst)
   (cnt '((X) (=0 (% X 2))) Lst) )
```

```java
public static void main(String[] args) { System.out.println("ignored"); }
```
