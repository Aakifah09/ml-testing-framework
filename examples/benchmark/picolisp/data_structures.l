# Benchmark category ii) Data-structure heavy: list processing (7 functions)

(de sum-list (Lst)
   (let S 0
      (for X Lst
         (setq S (+ S X)) )
      S ) )

(de max-in-list (Lst)
   (when Lst
      (let M (car Lst)
         (for X (cdr Lst)
            (when (> X M)
               (setq M X) ) )
         M ) ) )

(de count-even (Lst)
   (let C 0
      (for X Lst
         (when (=0 (% X 2))
            (inc 'C) ) )
      C ) )

(de sorted? (Lst)
   (let Ok T
      (while (and Ok (cdr Lst))
         (when (> (car Lst) (cadr Lst))
            (setq Ok NIL) )
         (setq Lst (cdr Lst)) )
      Ok ) )

(de remove-duplicates (Lst)
   (let Seen NIL
      (for X Lst
         (unless (member X Seen)
            (setq Seen (append Seen (list X))) ) )
      Seen ) )

(de linear-search (Lst Target)
   (let (I 1 Found -1)
      (for X Lst
         (when (and (= Found -1) (= X Target))
            (setq Found I) )
         (inc 'I) )
      Found ) )

(de insert-sorted (X Lst)
   (cond
      ((not Lst) (list X))
      ((<= X (car Lst)) (cons X Lst))
      (T (cons (car Lst) (insert-sorted X (cdr Lst)))) ) )

(de insertion-sort (Lst)
   (let R NIL
      (for X Lst
         (setq R (insert-sorted X R)) )
      R ) )
