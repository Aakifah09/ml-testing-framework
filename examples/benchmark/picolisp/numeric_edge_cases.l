# Benchmark category iii) Numeric / edge cases (7 functions)

(de gcd (A B)
   (setq A (abs A) B (abs B))
   (while (n0 B)
      (let R (% A B)
         (setq A B B R) ) )
   A )

(de factorial (N)
   (if (< N 0)
      -1
      (let R 1
         (for I N
            (setq R (* R I)) )
         R ) ) )

(de power (Base Exp)
   (if (< Exp 0)
      0
      (let R 1
         (do Exp
            (setq R (* R Base)) )
         R ) ) )

(de prime? (N)
   (and
      (>= N 2)
      (let (D 2 Ok T)
         (while (and Ok (<= (* D D) N))
            (when (=0 (% N D))
               (setq Ok NIL) )
            (inc 'D) )
         Ok ) ) )

(de sum-of-digits (N)
   (let S 0
      (setq N (abs N))
      (while (> N 0)
         (setq S (+ S (% N 10)))
         (setq N (/ N 10)) )
      S ) )

(de fibonacci (N)
   (if (<= N 0)
      0
      (let (A 0 B 1)
         (do (- N 1)
            (let C (+ A B)
               (setq A B B C) ) )
         B ) ) )

(de collatz-steps (N)
   (if (< N 1)
      -1
      (let Steps 0
         (while (<> N 1)
            (if (=0 (% N 2))
               (setq N (/ N 2))
               (setq N (+ (* 3 N) 1)) )
            (inc 'Steps) )
         Steps ) ) )
