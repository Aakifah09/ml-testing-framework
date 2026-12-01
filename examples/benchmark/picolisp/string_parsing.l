# Benchmark category iv) String parsing (7 functions)

(de palindrome? (Str)
   (let L (chop (lowc Str))
      (= L (reverse L)) ) )

(de count-vowels (Str)
   (let C 0
      (for Ch (chop (lowc Str))
         (when (member Ch '("a" "e" "i" "o" "u"))
            (inc 'C) ) )
      C ) )

(de reverse-string (Str)
   (pack (reverse (chop Str))) )

(de count-char (Str Ch)
   (cnt '((X) (= X Ch)) (chop Str)) )

(de numeric-string? (Str)
   (and
      (> (length Str) 0)
      (fully '((C) (and (>= C "0") (<= C "9"))) (chop Str)) ) )

(de password-strength (Pw)
   (cond
      ((< (length Pw) 8) "weak")
      ((and
          (find '((C) (and (>= C "0") (<= C "9"))) (chop Pw))
          (find '((C) (upp? C)) (chop Pw)) )
         "strong" )
      (T "medium") ) )

(de shout (Str)
   (if (= Str "")
      ""
      (pack (uppc Str) "!") ) )
