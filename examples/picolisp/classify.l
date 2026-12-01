# Classification programs in PicoLisp

(de triangle (A B C)
   (cond
      ((or (le0 A) (le0 B) (le0 C)) "invalid")
      ((or (<= (+ A B) C) (<= (+ A C) B) (<= (+ B C) A)) "invalid")
      ((= A B C) "equilateral")
      ((or (= A B) (= B C) (= A C)) "isosceles")
      (T "scalene") ) )

(de leap-year? (Year)
   (or
      (=0 (% Year 400))
      (and (=0 (% Year 4)) (n0 (% Year 100))) ) )

(de days-in-month (Year Month)
   (cond
      ((or (< Month 1) (> Month 12)) -1)
      ((= Month 2) (if (leap-year? Year) 29 28))
      ((member Month (4 6 9 11)) 30)
      (T 31) ) )

(de grade (Score)
   (cond
      ((or (lt0 Score) (> Score 100)) 'invalid)
      ((>= Score 90) 'A)
      ((>= Score 80) 'B)
      ((>= Score 70) 'C)
      ((>= Score 60) 'D)
      (T 'F) ) )
