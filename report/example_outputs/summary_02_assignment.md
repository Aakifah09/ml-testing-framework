# mltest run summary

Seed: 42  
Output folder: `C:\Users\aakif\Projects\ml-testing-framework\results\test_documents\run_20261206_022615`

## 1. Test Case Generation

Average per strategy:

| strategy | tests | line_coverage | branch_coverage | boundary_coverage | class_coverage | mutation_score | generation_time |
|---|---|---|---|---|---|---|---|
| random | 200.000 | 1.000 | 1.000 | 1.000 | 0.964 | 1.000 | 0.029 |
| equivalence | 37.750 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.026 |
| search | 39.500 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.034 |
| ml | 45.500 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 0.573 |

Per program:

| program | strategy | tests | line_coverage | branch_coverage | boundary_coverage | class_coverage | mutants_killed | mutation_score | generation_time |
|---|---|---|---|---|---|---|---|---|---|
| average | random | 200 | 1.000 | 1.000 | 1.000 | 1.000 | 3 | 1.000 | 0.003 |
| average | equivalence | 10 | 1.000 | 1.000 | 1.000 | 1.000 | 3 | 1.000 | 0.034 |
| average | search | 9 | 1.000 | 1.000 | 1.000 | 1.000 | 3 | 1.000 | 0.043 |
| average | ml | 10 | 1.000 | 1.000 | 1.000 | 1.000 | 3 | 1.000 | 1.004 |
| first_word | random | 200 | 1.000 | 1.000 | 1.000 | 0.857 | 1 | 1.000 | 0.002 |
| first_word | equivalence | 127 | 1.000 | 1.000 | 1.000 | 1.000 | 1 | 1.000 | 0.033 |
| first_word | search | 136 | 1.000 | 1.000 | 1.000 | 1.000 | 1 | 1.000 | 0.039 |
| first_word | ml | 159 | 1.000 | 1.000 | 1.000 | 1.000 | 1 | 1.000 | 0.542 |
| safe_divide | random | 200 | 1.000 | 1.000 | 1.000 | 1.000 | 3 | 1.000 | 0.110 |
| safe_divide | equivalence | 7 | 1.000 | 1.000 | 1.000 | 1.000 | 3 | 1.000 | 0.019 |
| safe_divide | search | 8 | 1.000 | 1.000 | 1.000 | 1.000 | 3 | 1.000 | 0.019 |
| safe_divide | ml | 8 | 1.000 | 1.000 | 1.000 | 1.000 | 3 | 1.000 | 0.279 |
| percentage | random | 200 | 1.000 | 1.000 | 1.000 | 1.000 | 4 | 1.000 | 0.001 |
| percentage | equivalence | 7 | 1.000 | 1.000 | 1.000 | 1.000 | 4 | 1.000 | 0.017 |
| percentage | search | 5 | 1.000 | 1.000 | 1.000 | 1.000 | 4 | 1.000 | 0.034 |
| percentage | ml | 5 | 1.000 | 1.000 | 1.000 | 1.000 | 4 | 1.000 | 0.466 |

Stage timings: load 0.19s, preprocess 0.04s, execute 2.74s, evaluate 0.02s, report 0.28s

## 2. Defect Prediction

Dataset: synthetic-nasa-mdp (synthetic)

| model | accuracy | precision | recall | f1 | roc_auc | train_time | predict_time |
|---|---|---|---|---|---|---|---|
| svm | 0.735 | 0.406 | 0.678 | 0.508 | 0.779 | 0.175 | 0.502 |
| ensemble_soft | 0.798 | 0.500 | 0.471 | 0.485 | 0.783 | 3.088 | 0.412 |
| decision_tree | 0.740 | 0.399 | 0.570 | 0.469 | 0.704 | 0.040 | 0.002 |
| random_forest | 0.813 | 0.563 | 0.331 | 0.417 | 0.774 | 2.603 | 0.267 |
| neural_network | 0.808 | 0.548 | 0.281 | 0.372 | 0.790 | 0.491 | 0.005 |

Stage timings: load 0.08s, preprocess 0.10s, execute 7.60s, evaluate 0.27s, report 0.06s

## 3. Test Oracle

| oracle | precision | recall | f1 | false_positive_rate | false_negative_rate | faults_detected | check_time |
|---|---|---|---|---|---|---|---|
| rule | 0.918 | 0.443 | 0.597 | 0.062 | 0.557 | 0.571 | 0.001 |
| metamorphic | 0.945 | 0.687 | 0.795 | 0.062 | 0.313 | 0.857 | 0.044 |
| ml | 0.696 | 0.194 | 0.304 | 0.132 | 0.806 | 0.714 | 0.308 |
| hybrid | 0.914 | 0.423 | 0.578 | 0.062 | 0.577 | 0.714 | 0.579 |

Stage timings: load 0.04s, preprocess 0.13s, execute 8.25s, evaluate 0.32s, report 0.03s
