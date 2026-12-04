# Eval-Report 2026-12-04 (k=3, n=5, Modell claude-cli:haiku)

| Fall | ok | Fehler | Tokens | Nachladen | verdichtet | Model-Calls | $ | s |
|---|---|---|---|---|---|---|---|---|
| ausfall-timeout | ✅ |  | 4859 | 0 | False | 2 | 0.00047 | 11.3 |
| ausfall-timeout | ✅ |  | 4846 | 0 | False | 2 | 0.00046 | 10.4 |
| ausfall-timeout | ✅ |  | 4868 | 0 | False | 2 | 0.00047 | 10.2 |
| ausfall-auth | ✅ |  | 4889 | 0 | False | 2 | 0.00048 | 10.1 |
| ausfall-auth | ✅ |  | 4842 | 0 | False | 2 | 0.00046 | 9.9 |
| ausfall-auth | ✅ |  | 4841 | 0 | False | 2 | 0.00046 | 10.3 |
| ausfall-kaputt | ✅ |  | 7354 | 1 | False | 3 | 0.00072 | 17.1 |
| ausfall-kaputt | ✅ |  | 4742 | 0 | False | 2 | 0.00043 | 10.2 |
| ausfall-kaputt | ✅ |  | 4820 | 0 | False | 2 | 0.00047 | 10.7 |
| ausfall-leer | ✅ |  | 4778 | 0 | False | 2 | 0.00044 | 9.5 |
| ausfall-leer | ✅ |  | 4791 | 0 | False | 2 | 0.00045 | 10.2 |
| ausfall-leer | ✅ |  | 4783 | 0 | False | 2 | 0.00045 | 11.1 |
| ausfall-einmal-500 | ✅ |  | 7541 | 1 | False | 3 | 0.00075 | 15.0 |
| ausfall-einmal-500 | ✅ |  | 7516 | 1 | False | 3 | 0.00074 | 15.4 |
| ausfall-einmal-500 | ✅ |  | 7530 | 1 | False | 3 | 0.00074 | 15.2 |

pass@1: 100% | pass@3: 100% | pass^3 kritisch: 100%
Tokens pro erfolgreicher Aufgabe: 5533 | erneute Abrufe gesamt: 4 | Kosten: 0.0080 $