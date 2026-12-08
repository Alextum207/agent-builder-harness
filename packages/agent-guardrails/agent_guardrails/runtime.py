"""Laufzeit-Sicherungen (build-agent: references/runtime-safety.md).

    CircuitBreakerMiddleware()        nach `schwelle` technischen Fehlern in Folge ist ein Zielsystem `abkuehlen_s` gesperrt
    KillSwitchMiddleware(agent_id)    Datei STOP oder STOP-<agent_id> hält den Agent vor dem nächsten Schritt an

Zielsystem = Präfix des Tool-Namens (crm_…, erp_…). Fachliche Fehler (invalid_input, not_found, …) zählen nicht.
"""
import json
import time
from pathlib import Path

from langchain.agents.middleware import AgentMiddleware, hook_config
from langchain.messages import AIMessage

from . import _blocked, _text

TECHNISCH = frozenset({"timeout", "upstream_error", "upstream_rate_limit"})


def _technischer_fehler(result) -> bool:
    try:
        return json.loads(_text(result.content)).get("error_type") in TECHNISCH
    except (TypeError, ValueError, AttributeError):
        return False


class CircuitBreakerMiddleware(AgentMiddleware):
    # ponytail: Zustand im Prozess; bei mehreren Instanzen Zähler und offen_bis in die gemeinsame DB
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
            return _blocked(request, "circuit_open", f"{system} ist nach wiederholten Fehlern gesperrt",
                            "Nicht erneut versuchen; den Fall an einen Menschen geben")
        try:
            result = handler(request)
        except Exception:
            self._zaehle(system, True)
            raise
        self._zaehle(system, _technischer_fehler(result))
        return result


class KillSwitchMiddleware(AgentMiddleware):
    def __init__(self, agent_id: str, ordner: Path | str = "."):
        super().__init__()
        self.flags = [Path(ordner) / "STOP", Path(ordner) / f"STOP-{agent_id}"]

    def gestoppt(self) -> bool:
        return any(f.exists() for f in self.flags)

    @hook_config(can_jump_to=["end"])
    def before_model(self, state, runtime):
        if self.gestoppt():
            return {"messages": [AIMessage("Angehalten durch Kill-Switch. Übergabe an Mensch.")], "jump_to": "end"}
        return None

    def wrap_tool_call(self, request, handler):   # Tool-Calls, die das Modell vor dem Umlegen schon geplant hat
        if self.gestoppt():
            return _blocked(request, "kill_switch", "Agent ist angehalten", "Nichts weiter tun")
        return handler(request)
