% f(n) = 2n^2 + 3n + 2 for n <= 2, 1*f(n-1) + 2 + 4*f(n-2) for n > 2
f(N, R) :- N >= 0, N =< 2, R is 2*N*N + 3*N + 2.
f(N, R) :- N > 2, N1 is N - 1, N2 is N - 2,
           f(N1, R1), f(N2, R2),
           R is 1*R1 + 2 + 4*R2.
