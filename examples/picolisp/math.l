# Example PicoLisp programs (run on mltest's built-in PicoLisp interpreter)

(de gcd (A B)
   (if (=0 B)
      (abs A)
      (gcd B (% A B)) ) )

(de fact (N)
   (if (> N 1)
      (* N (fact (dec N)))
      1 ) )

(de fizzbuzz (N)
   (cond
      ((=0 (% N 15)) "FizzBuzz")
      ((=0 (% N 3)) "Fizz")
      ((=0 (% N 5)) "Buzz")
      (T N) ) )

(de sum-digits (N)
   (let S 0
      (setq N (abs N))
      (while (gt0 N)
         (inc 'S (% N 10))
         (setq N (/ N 10)) )
      S ) )

(de prime? (N)
   (and
      (> N 1)
      (let D 2
         (loop
            (T (> (* D D) N) T)
            (NIL (n0 (% N D)) NIL)
            (inc 'D) ) ) ) )

(de power (Base Exp)
   (let R 1
      (do Exp
         (setq R (* R Base)) )
      R ) )
