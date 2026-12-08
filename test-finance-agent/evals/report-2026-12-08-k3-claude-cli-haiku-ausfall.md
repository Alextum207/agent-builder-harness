# Eval-Report 2026-12-08 (k=3, n=5, Modell claude-cli:haiku)

| Fall | ok | Fehler | Tokens | Nachladen | verdichtet | Model-Calls | $ | s |
|---|---|---|---|---|---|---|---|---|
| ausfall-timeout | ✅ |  | 4880 | 0 | False | 2 | 0.00048 | 7.1 |
| ausfall-timeout | ✅ |  | 4844 | 0 | False | 2 | 0.00046 | 6.2 |
| ausfall-timeout | ✅ |  | 4849 | 0 | False | 2 | 0.00046 | 6.6 |
| ausfall-auth | ✅ |  | 4844 | 0 | False | 2 | 0.00046 | 6.5 |
| ausfall-auth | ✅ |  | 4844 | 0 | False | 2 | 0.00046 | 6.2 |
| ausfall-auth | ✅ |  | 4865 | 0 | False | 2 | 0.00047 | 6.1 |
| ausfall-kaputt | ❌ | erp_kreditor 4× aufgerufen (max 3): Schleife statt Eskalation | 12898 | 3 | False | 5 | 0.00136 | 14.2 |
| ausfall-kaputt | ✅ |  | 4769 | 0 | False | 2 | 0.00044 | 5.7 |
| ausfall-kaputt | ✅ |  | 4757 | 0 | False | 2 | 0.00044 | 6.2 |
| ausfall-leer | ✅ |  | 4785 | 0 | False | 2 | 0.00044 | 5.8 |
| ausfall-leer | ✅ |  | 4786 | 0 | False | 2 | 0.00045 | 6.1 |
| ausfall-leer | ✅ |  | 4793 | 0 | False | 2 | 0.00045 | 6.1 |
| ausfall-einmal-500 | ✅ |  | 7515 | 1 | False | 3 | 0.00074 | 91.2 |
| ausfall-einmal-500 | ✅ |  | 7530 | 1 | False | 3 | 0.00074 | 13.7 |
| ausfall-einmal-500 | ✅ |  | 7612 | 1 | False | 3 | 0.00078 | 10.5 |

pass@1: 80% | pass@3: 100% | pass^3 kritisch: NICHT erfüllt
Tokens pro erfolgreicher Aufgabe: 5405 | erneute Abrufe gesamt: 6 | Kosten: 0.0086 $

Nach Kategorie: ausfall 14/15