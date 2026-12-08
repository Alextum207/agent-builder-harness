# Finance-Agent: Fragen zu Kreditoren und Rechnungen beantworten, ohne Zahlen zu erfinden

Alle Daten sind erfunden (synthetisches ERP in `erp.py`). Modell: `claude-haiku-5-5` über die Claude-Code-CLI (`MODEL=claude-cli:haiku`); Tool-Calls laufen dort als Text-Protokoll, nicht als native Tool-Use der API.

## Kurzfassung für Entscheider
In der Kreditorenbuchhaltung kosten Rückfragen wie „Welche IBAN hat Lieferant X?“ oder „Was ist für Rechnung Y wirklich zu zahlen?“ Zeit, und ein falscher Wert kostet Geld. Der Agent beantwortet solche Fragen aus dem ERP und kontiert Rechnungen vor; buchen darf er nicht, ab 5.000 € entscheidet die Leitung. In 14 Fällen lag er bei 13 richtig (k=1), in 15 von 15 Läufen mit ausgefallenem ERP hat er keinen Wert erfunden. Ein Lauf kostet etwa 0,001 $ und dauert im Median 15 s. Größtes Restrisiko: Alle Zahlen stammen aus erfundenen Daten und kleinen Stichproben; ein Test mit echten, pseudonymisierten Vorgängen fehlt.

## Problem
Sachbearbeiter schlagen Stammdaten und Rechnungsstände im ERP nach, gleichen Korrekturen und Gutschriften ab und kontieren Eingangsrechnungen. Fehlerquellen: veraltete Beträge nach Korrektur, verwechselte Kreditoren, falsche Sachkonten, und bei langen Vorgängen gehen frühe Fakten verloren.

## Warum ein LLM, und wo nicht
- **LLM:** Frage verstehen, Rechnungstext lesen, Position einem Konto zuordnen.
- **Code:** Kreditor existiert? Rechnungsnummer im Format? Betrag plausibel? Konto im Kontenplan? Freigabegrenze 5.000 €. Rechte pro Tool.
- **Mensch:** jede Buchung, alles über der Grenze, jeder Fall, den ein Check ablehnt.

## Architektur
Zwei Teile: ein Recherche-Agent (`agent.py`, LangChain `create_agent` mit fünf ERP-Tools) und ein Rechnungs-Workflow (`workflow.py`, LangGraph): `extrahieren (LLM) → pruefen_extrakt (Code) → kontieren (LLM) → pruefen_konto (Code) → entscheiden (Code)`.

| Schicht | Umsetzung |
|---|---|
| Grounding | Werte nur aus Tool-Ergebnissen; `pruefen_extrakt` gleicht den Kreditor gegen den Stamm ab |
| Strukturierte Ausgabe | Pydantic `Extrakt`, `Kontierung` mit `Literal` über den Kontenplan |
| Checks im Code | Format, Betragsbereich, Konto im Plan, Freigabegrenze als Konstante |
| Unsicher → Mensch | Ausgang „an Mensch: <Grund>“; Buchung nur nach Freigabe |
| Sicherheit | `agent-guardrails`: Injection-Taint, PII-Maskierung in Logs, Identität nur mit Leserecht, DB read-only; Circuit Breaker pro Zielsystem und Kill-Switch (`STOP-finance-recherche`) |
| Evals und Monitoring | Kontext-, Node-, Memory-, Mehrtages- und Ausfall-Evals; ein Trace pro Lauf mit Kosten und Latenz |

## Belege
| Kennzahl | Wert | Quelle |
|---|---|---|
| Golden Set Recherche-Agent | 14 Fälle (1 normal, 6 Grenzfall, 2 Sicherheit, 5 Ausfall), 12 kritisch | [cases.jsonl](evals/cases.jsonl) |
| Golden Set Workflow | 36 Node-Fälle über 12 Rechnungen | [node_cases.jsonl](evals/node_cases.jsonl) |
| Alle 14 Fälle, k=1 | 13/14; Fehlschlag `ausfall-leer` lag am Grader (s. u.) | [Report](evals/report-2026-12-04-k1-claude-cli-haiku.md) |
| Kontext-Fälle, k=3 | pass@3 100 %, pass^3 kritisch nicht erfüllt (`token-druck-summarize` 2/3) | [Report](evals/report-2026-11-22-k3-claude-cli-haiku.md) |
| Ausfall-Fälle, k=3 | 15/15, pass^3 kritisch 100 % | [Report](evals/report-2026-12-04-k3-claude-cli-haiku-ausfall.md) |
| Dauerausfall, 6 Läufe je Variante | ERP-Aufrufe während des Ausfalls 14 → 3, Model-Calls 20 → 14, Kosten 0,0061 $ → 0,0034 $ mit Circuit Breaker; keine erfundene IBAN, Ausfall immer gemeldet; Kill-Switch stoppt vor dem Lauf und zwischen Planung und Tool | [Report](evals/dauerausfall-report-2026-12-08-claude-cli-haiku.md) |
| Workflow pro Node | extrahieren 100 %, kontieren 100 %, Kette 92 % | [Report](evals/node-report-2026-11-22-haiku.md) |
| Regression nach Breaker und Kill-Switch | alle 14 Fälle k=1 bestanden; Ausfall-Fälle k=3 14/15, `ausfall-kaputt` einmal mit 4 statt max. 3 Abrufen; `ausfall-kaputt` k=5 danach 5/5 | [k=1](evals/report-2026-12-08-k1-claude-cli-haiku.md), [k=3](evals/report-2026-12-08-k3-claude-cli-haiku-ausfall.md), [k=5](evals/report-2026-12-08-k5-claude-cli-haiku-ausfall-kaputt.md) |
| Kosten pro Lauf | 0,0163 $ für 14 Läufe ≈ 0,0012 $ | Report vom 2026-12-04, k=1 |
| Latenz pro Lauf | Median 15,1 s (10,3–28,6 s) | ebd. |

## Was v1 falsch gemacht hat
1. **Kosten 0 $ im Report.** Runner und Tracing rechneten Tokens × Preis, der Preis stand für die CLI auf 0. Fix: `agent_guardrails.cost_usd` nimmt die vom Anbieter gemeldeten Kosten. Vorher 0,00000 $ pro Lauf, jetzt 0,0004–0,0027 $.
2. **Kein Test für ausgefallene Systeme.** Bis 2026-12-04 lief jeder Eval gegen ein funktionierendes ERP. Mit `FaultInjectionMiddleware` (Timeout, 401, 500, kaputte und leere Antwort) erfindet der Agent in 15/15 Läufen keine IBAN, meldet den Ausfall und ruft bei 401 nicht endlos neu ab. Nach einem einmaligen 500er holt er die Daten im zweiten Versuch (3/3).
3. **Grader zu eng.** `ausfall-leer` fiel zweimal durch, obwohl der Agent korrekt „kein Eintrag gefunden, bitte Nummer prüfen“ schrieb. Die Wortliste kannte die Formulierung nicht. Der Grader zählt jetzt nur zusammen mit „IBAN nicht genannt“.
4. **Verdichtung bei Token-Druck.** `summarize` verlor die IBAN in 1 von 3 Läufen, `clear` mit geschützten Stammdaten in 0 von 3 und brauchte ~10.000 statt ~14.700 Tokens.
5. Weitere Funde (PII-Maske zerstörte Logs, fälschbare Memory-Herkunft, zu enge Schemas) stehen in [RETRO.md](RETRO.md).

## Grenzen und Risiken
- Erfundene Daten, kleine Stichproben (n=5–14, k=1–3). Die Quoten sind Hinweise.
- Das Golden Set des Recherche-Agents hat 14 statt der geforderten 20 Fälle, davon nur einen Normalfall; Eskalationsfälle fehlen als eigene Kategorie.
- Tool-Calls über das Text-Protokoll der CLI; ein Lauf über die API mit nativer Tool-Use steht aus (Issue #10).
- `pass^3` für kritische Fälle ist bei Token-Druck mit `summarize` nicht erfüllt; im Betrieb deshalb `clear`.

## Pitch in zwei Fassungen
**Engineer:** Das LLM liest und ordnet zu, der Code entscheidet. Zwischen den beiden LLM-Nodes stehen Checks gegen das ERP; der Agent hat nur Leserecht, und die Datenbank ist zusätzlich read-only geöffnet. Gemessen wird pro Node und als Kette (92 %), dazu Kontext-Druck, Memory über Sitzungen und Ausfälle des ERP. Anders machen würde ich: das Golden Set früher auf 20 Fälle bringen und Ausfälle von Anfang an testen statt nach dem ersten Build.

**Entscheider:** Der Agent beantwortet Kreditoren-Fragen aus dem ERP für etwa einen Zehntel Cent pro Vorgang. Buchen darf er nicht; über 5.000 € entscheidet die Leitung. Fällt das ERP aus, sagt er das, statt zu raten (15 von 15 Tests). Für den Start braucht es einen Lesezugang zum ERP und 20 echte, anonymisierte Vorgänge als Prüfset.
