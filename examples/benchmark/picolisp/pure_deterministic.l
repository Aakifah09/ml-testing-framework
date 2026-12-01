# Benchmark category i) Pure / deterministic branching logic (7 functions)

(de check-sign (N)
   (cond
      ((> N 0) "positive")
      ((< N 0) "negative")
      (T "zero") ) )

(de max-of-three (A B C)
   (cond
      ((and (>= A B) (>= A C)) A)
      ((>= B C) B)
      (T C) ) )

(de grade (Score)
   (cond
      ((or (< Score 0) (> Score 100)) "invalid")
      ((>= Score 90) "A")
      ((>= Score 75) "B")
      ((>= Score 50) "C")
      (T "F") ) )

(de leap-year? (Year)
   (and
      (=0 (% Year 4))
      (or (n0 (% Year 100)) (=0 (% Year 400))) ) )

(de triangle-type (A B C)
   (cond
      ((or (le0 A) (le0 B) (le0 C) (<= (+ A B) C) (<= (+ A C) B) (<= (+ B C) A)) "invalid")
      ((and (= A B) (= B C)) "equilateral")
      ((or (= A B) (= B C) (= A C)) "isosceles")
      (T "scalene") ) )

(de fizzbuzz (N)
   (cond
      ((=0 (% N 15)) "FizzBuzz")
      ((=0 (% N 3)) "Fizz")
      ((=0 (% N 5)) "Buzz")
      (T N) ) )

(de quadrant (X Y)
   (cond
      ((or (=0 X) (=0 Y)) 0)
      ((> X 0) (if (> Y 0) 1 4))
      (T (if (> Y 0) 2 3)) ) )
