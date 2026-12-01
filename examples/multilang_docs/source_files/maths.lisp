(defun safe-max (a b)
  (if (> a b) a b))

(defun sign (x)
  (cond ((> x 0) 1)
        ((< x 0) -1)
        (t 0)))
