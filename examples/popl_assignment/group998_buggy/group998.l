# f(n) = 2n^2 + 3n + 2 for n <= 2, 1*f(n-1) + 2 + 4*f(n-2) for n > 2
(de f (N)
   (if (< N 2)
      (+ (* 2 N N) (* 3 N) 2)
      (+ (* 1 (f (- N 1))) 2 (* 3 (f (- N 2)))) ) )

(for N (0 1 2 4 7 9) (prinl "f(" N ") = " (f N)))
