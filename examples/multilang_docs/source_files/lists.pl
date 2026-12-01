% average of a list, and factorial
avg(L, A) :- sum_list(L, S), length(L, N), A is S / N.

fact(0, 1) :- !.
fact(N, F) :- N > 0, N1 is N - 1, fact(N1, F1), F is N * F1.
