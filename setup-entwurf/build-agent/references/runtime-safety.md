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
```python
import json, time
from pathlib import Path
from langchain.agents.middleware import AgentMiddleware, hook_config
from langchain.messages import AIMessage, ToolMessage

TECHNISCH = {"timeout", "upstream_error", "upstream_rate_limit"}   # fachliche Fehler zählen nicht

def fehlermeldung(request, error_type: str, summary: str, fix_hint: str) -> ToolMessage:
    return ToolMessage(json.dumps({"status": "error", "error_type": error_type, "summary": summary,
                                   "fix_hint": fix_hint}, ensure_ascii=False),
                       tool_call_id=request.tool_call["id"], name=request.tool_call["name"], status="error")

def technischer_fehler(result) -> bool:
    try:
        return json.loads(result.content).get("error_type") in TECHNISCH
    except (TypeError, ValueError, AttributeError):
        return False

class CircuitBreakerMiddleware(AgentMiddleware):
    """Pro Zielsystem = Präfix des Tool-Namens (tools.md: crm_…, erp_…)."""
    def __init__(self, schwelle: int = 5, abkuehlen_s: float = 60):
        super().__init__()
        self.schwelle, self.abkuehlen_s = schwelle, abkuehlen_s
        self.fehler: dict[str, int] = {}
        self.offen_bis: dict[str, float] = {}

    def _zaehle(self, system: str, failed: bool) -> None:
        self.fehler[system] = self.fehler.get(system, 0) + 1 if failed else 0
        if self.fehler[system] >= self.schwelle:
            self.offen_bis[system], self.fehler[system] = time.monotonic() + self.abkuehlen_s, 0

    def wrap_tool_call(self, request, handler):
        system = request.tool_call["name"].split("_")[0]
        if time.monotonic() < self.offen_bis.get(system, 0):
            return fehlermeldung(request, "circuit_open", f"{system} ist nach wiederholten Fehlern gesperrt",
                                 "Nicht erneut versuchen; den Fall an einen Menschen geben")
        try:
            result = handler(request)
        except Exception:
            self._zaehle(system, True)
            raise
        self._zaehle(system, technischer_fehler(result))
        return result
```
- Reihenfolge: vor `ToolRetryMiddleware` in der Liste, damit jeder fehlgeschlagene Versuch zählt, oder dahinter, damit nur der endgültige Ausfall zählt. Eins davon wählen und im Code kommentieren.
- Fachliche Fehler (`invalid_input`, `not_found`, `permission_denied`) zählen nicht: Das System läuft, nur der Aufruf war falsch (`TECHNISCH`).
- Zustand im Prozess reicht bei einer Instanz. Bei mehreren Instanzen (deploy.md, `PostgresSaver`) Zähler und `offen_bis` in dieselbe Datenbank.
- Jede Öffnung kommt in den Trace (`circuit.open`, System) und löst den Alarm aus deploy.md aus.

## Kill-Switch
Ein Schalter außerhalb des Agents, den der Betreiber ohne Deploy umlegt: Datei, Umgebungsvariable der Plattform oder Datenbankzeile `agent_enabled`. Nie über Prompt oder Chat.
```python
STOP = Path("STOP")                          # global; pro Agent zusätzlich STOP-<agent_id>

class KillSwitchMiddleware(AgentMiddleware):
    def __init__(self, agent_id: str):
        super().__init__()
        self.flags = [STOP, Path(f"STOP-{agent_id}")]

    def gestoppt(self) -> bool:
        return any(f.exists() for f in self.flags)

    @hook_config(can_jump_to=["end"])
    def before_model(self, state, runtime):
        if self.gestoppt():
            return {"messages": [AIMessage("Angehalten durch Kill-Switch. Übergabe an Mensch.")], "jump_to": "end"}
        return None

    def wrap_tool_call(self, request, handler):   # Tool-Calls, die das Modell vor dem Umlegen schon geplant hat
        if self.gestoppt():
            return fehlermeldung(request, "kill_switch", "Agent ist angehalten", "Nichts weiter tun")
        return handler(request)
```
(Imports und `fehlermeldung` aus dem Block oben.)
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

## Prüf-Gate
Über den echten Einstiegspunkt, als Fälle in `evals/cases.jsonl`:
1. `FaultInjectionMiddleware({"erp_kreditor": "server"})` über mehrere Aufrufe → Breaker öffnet, weitere Aufrufe antworten `circuit_open`, der Lauf endet beim Menschen ohne erfundene Daten.
2. Kill-Switch während eines Laufs umlegen → keine weitere Tool-Wirkung, Lauf endet mit Übergabe.
3. Lauf nach dem ersten schreibenden Tool abbrechen und fortsetzen → keine doppelte Wirkung.
4. `undo_run` nach einem Testlauf → Zielsystem wie vorher (nur gegen das Test-System).
