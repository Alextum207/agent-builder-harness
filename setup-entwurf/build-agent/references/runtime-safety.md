# Laufzeit-Sicherungen

Was den Agent im Lauf stoppt, ohne halbe Wirkung zu hinterlassen. Call-Limits und `recursion_limit` stehen in scaffold.md, das Budget in cost-and-caching.md. Hier kommen Retries, Circuit Breaker, Kill-Switch und Rückabwicklung dazu.

## Inhalt
- Retries und Fallback
- Circuit Breaker
- Kill-Switch
- Rückabwicklung
- Prüf-Gate

## Retries und Fallback (Quelle: L4)
- `ToolRetryMiddleware` und `ModelRetryMiddleware` von LangChain statt eigener Schleifen.
- **Falle:** Der Standard für `retry_on` wiederholt auch unbekannte Exceptions. Deshalb `retry_on` immer ausdrücklich setzen, nur für vorübergehende Fehler (Timeout, Verbindung, 429, 5xx); siehe tools.md „Statuscodes“.
- `ToolRetryMiddleware(tools=[...])` nur für lesende oder idempotente Tools. Ein schreibendes Tool ohne `idempotency_key` wird nicht automatisch wiederholt.
- `on_failure="continue"` (Standard) gibt den Fehler an das Modell zurück; der Agent muss dann den Ausgang „an Mensch“ nehmen und darf die fehlenden Daten nicht erfinden. Der Ausfall-Fall in evals.md prüft genau das.
- Ein Ersatzmodell (`ModelFallbackMiddleware`) ändert das Verhalten. Nur einsetzen, wenn es dasselbe Golden Set besteht; im Trace steht, welches Modell geantwortet hat.

## Circuit Breaker
Retry hilft einem einzelnen Aufruf. Der Breaker schützt das Zielsystem und das Budget über viele Aufrufe und Läufe: Nach `schwelle` Fehlern in Folge ruft kein Tool dieses Systems mehr an, bis `abkuehlen_s` vorbei sind. Das Tool antwortet sofort mit `circuit_open`, und der Lauf geht an den Menschen.
Umsetzung im zentralen Paket (`agent_guardrails/runtime.py`, getestet in `test_guardrails.py` Abschnitt 9):
```python
from agent_guardrails.runtime import CircuitBreakerMiddleware, KillSwitchMiddleware
middleware=[TracingMiddleware(...), KillSwitchMiddleware(agent_id), CircuitBreakerMiddleware(schwelle=5, abkuehlen_s=60), ...]
```
- Reihenfolge: vor `ToolRetryMiddleware` in der Liste, damit jeder fehlgeschlagene Versuch zählt, oder dahinter, damit nur der endgültige Ausfall zählt. Eins davon wählen und im Code kommentieren.
- Zielsystem = Präfix des Tool-Namens (`erp_…`). Nur `timeout`, `upstream_error`, `upstream_rate_limit` und Exceptions zählen; fachliche Fehler (`invalid_input`, `not_found`, `permission_denied`) nicht, denn das System läuft, nur der Aufruf war falsch. Ein Erfolg setzt den Zähler zurück.
- Zustand im Prozess reicht bei einer Instanz. Bei mehreren Instanzen (deploy.md, `PostgresSaver`) Zähler und `offen_bis` in dieselbe Datenbank.
- Den Alarm aus deploy.md auf Tool-Ergebnisse mit `circuit_open` legen: Eine Öffnung heißt, ein Zielsystem ist ausgefallen.

## Kill-Switch
Ein Schalter außerhalb des Agents, den der Betreiber ohne Deploy umlegt: Datei, Umgebungsvariable der Plattform oder Datenbankzeile `agent_enabled`. Nie über Prompt oder Chat.
`KillSwitchMiddleware(agent_id, ordner=".")` prüft die Dateien `STOP` (alle Agents) und `STOP-<agent_id>`. Vor jedem Modellaufruf springt sie ans Ende mit „Übergabe an Mensch“; Tool-Calls, die das Modell vor dem Umlegen schon geplant hat, antworten mit `kill_switch` und laufen nicht.
- Als erste Middleware nach `TracingMiddleware` einbinden, damit sie vor Freigabe, Rechten und Tools greift.
- `POST /run` lehnt neue Läufe mit 503 ab, solange der Schalter steht (deploy.md). Offene Freigaben bleiben stehen und werden nach dem Wiederanschalten neu geprüft, nicht automatisch ausgeführt.
- Wer schalten darf, steht in `config.md` (`kill_switch: datei STOP-<agent_id>, Betreiber: …`). Der Schalter wird im Abnahmetest einmal umgelegt.

## Rückabwicklung
LangGraph-Checkpoints drehen nur den Zustand des Agents zurück, nie die Wirkung im Fremdsystem. `update_state` auf einem alten Checkpoint legt einen neuen Zweig an, die Geschichte bleibt. Ein Replay ab einem Checkpoint führt die folgenden Nodes erneut aus, inklusive LLM-Aufrufen, Tool-Aufrufen und Interrupts (Quelle: L6). Ohne Idempotenz schreibt ein Replay also doppelt.
- **Erst prüfen, dann schreiben:** Bei mehreren schreibenden Schritten erst alles lesen, berechnen und prüfen, dann in einem kurzen Block schreiben (Plan-then-Execute, clarify-and-pattern.md). Je kürzer der Schreibblock, desto seltener eine halbe Wirkung.
- **Aktions-Log mit Gegenaktion:** Jedes schreibende Tool schreibt vor der Rückgabe eine Zeile `{run_id, tool, idempotency_key, gegenaktion}` in eine Tabelle, z. B. `{"tool": "crm_leads_set_score", "args": {"lead_id": "L-1042", "tier": "B"}}` mit dem alten Wert. `undo_run(run_id)` führt die Gegenaktionen in umgekehrter Reihenfolge aus, selbst idempotent. Muster aus Sagas: Kompensation statt Transaktion.
- **Irreversibel heißt ohne Gegenaktion:** Gesendete Mails und Zahlungen lassen sich nicht zurückholen. Darum stehen sie hinter der Freigabe (security.md) und am Ende des Schreibblocks.
- **Nach Absturz fortsetzen, nicht neu starten:** Der Lauf setzt am letzten Checkpoint fort; schreibende Tools erkennen bereits erledigte Aufrufe am `idempotency_key` (tools.md).
- `undo_run` gehört nicht in die Tool-Liste des Agents. Es ist ein Werkzeug für den Betreiber.

## Messen
Der Breaker hilft über viele Läufe, nicht im einzelnen: Ein Agent, der nach einem Fehler aufgibt, besteht die Ausfall-Fälle aus evals.md auch ohne ihn. Gemessen wird deshalb eine Serie: dieselbe Agent-Instanz, mehrere Fragen nacheinander, Zielsystem dauerhaft ausgefallen, einmal ohne und einmal mit Breaker. Kennzahlen: Aufrufe, die das ausgefallene System erreichen, Model-Calls, Kosten, erfundene Werte, gemeldeter Ausfall.
Referenz: `test-finance-agent/evals/run_dauerausfall.py`. Ergebnis dort (6 Läufe, Haiku): ERP-Aufrufe 14 → 3, Model-Calls 20 → 14, Kosten −44 %.

## Prüf-Gate
Über den echten Einstiegspunkt, als Fälle in `evals/cases.jsonl`:
1. `FaultInjectionMiddleware({"erp_kreditor": "server"})` über mehrere Aufrufe → Breaker öffnet, weitere Aufrufe antworten `circuit_open`, der Lauf endet beim Menschen ohne erfundene Daten.
2. Kill-Switch während eines Laufs umlegen → keine weitere Tool-Wirkung, Lauf endet mit Übergabe.
3. Lauf nach dem ersten schreibenden Tool abbrechen und fortsetzen → keine doppelte Wirkung.
4. `undo_run` nach einem Testlauf → Zielsystem wie vorher (nur gegen das Test-System).
