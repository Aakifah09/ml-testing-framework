# List and string programs in PicoLisp

(de insert-sorted (X Lst)
   (cond
      ((not Lst) (list X))
      ((<= X (car Lst)) (cons X Lst))
      (T (cons (car Lst) (insert-sorted X (cdr Lst)))) ) )

(de isort (Lst)
   (let R NIL
      (for X Lst
         (setq R (insert-sorted X R)) )
      R ) )

(de max-of (Lst)
   (let M (car Lst)
      (for X (cdr Lst)
         (when (> X M)
            (setq M X) ) )
      M ) )

(de count-positive (Lst)
   (cnt '((X) (gt0 X)) Lst) )

(de palindrome? (Str)
   (let L (chop (lowc Str))
      (= L (reverse L)) ) )

(de squares (Lst)
   (mapcar '((X) (* X X)) Lst) )
