# Tools

## Inhalt
- Tool-Auswahl
- Tool-Vertrag (Schema, Rückgabe, Fehler)
- Fremdsysteme per API
- Beispiel
- Granularität und Risiko
- Anti-Patterns

## Tool-Auswahl (Quelle: A2, A3)
- Wenige, durchdachte Tools für die wichtigsten Abläufe; erweitern nur bei beobachtetem Bedarf.
- Nicht jede API-Route einzeln wrappen: mehrstufige Abläufe zu einem Tool bündeln (z. B. `crm_find_or_create_lead` statt `search` + `create`).
- Gezielte Suche statt Datendump.
- Jedes Tool hat einen eindeutigen Zweck; wenn ein Mensch nicht sagen könnte, welches Tool passt, kann es der Agent auch nicht.
- Namen mit Präfix nach System und Ressource: `crm_leads_search`, `mail_send`.

## Tool-Vertrag
**Eingabe:** immer ein Pydantic-Modell mit Feldbeschreibungen und Grenzen (`max_length`, `Literal`, `ge/le`). Eindeutige Feldnamen (`user_id` statt `user`). Fehlerträchtiges unmöglich machen, z. B. Enums statt Freitext (Quelle: A1 „poka-yoke“).

**Rückgabe:** immer ein Dict in diesem Format:
```python
{"status": "ok" | "warning" | "error",
 "summary": "ein Satz, was passiert ist",
 "data": {...},                    # nur aussagekräftige Felder, keine UUID-Wüsten
 "next_actions": ["..."]}          # was der Agent sinnvoll als Nächstes tun kann
```
**Fehler:** gleiches Format mit `status: "error"` plus `error_type` und `fix_hint` mit einem korrekten Beispielaufruf. Keine Tracebacks, keine nackten Fehlercodes (Quelle: A2, F9).

**Große Ausgaben:** kürzen, mit Hinweis wie weiter eingrenzen/paginieren (`"summary": "50 von 812 Treffern, nutze filter=..."`). Bei Tools mit großen Antworten ein Feld `response_format: Literal["knapp", "ausführlich"]` (Standard knapp); sehr große Ergebnisse nach `workspace/` schreiben und nur Pfad plus Kurzfassung zurückgeben (context.md).

**Retries:** max. 3, nur bei vorübergehenden Fehlern (Netzwerk, Rate-Limit, 5xx). Bei Auth- oder Validierungsfehlern sofort abbrechen.

**Idempotenz:** Schreibende Tools nehmen einen `idempotency_key` oder arbeiten per Upsert, damit ein Wiederholungsaufruf keinen Schaden anrichtet.

## Fremdsysteme per API
Gilt für jedes Tool, das ein Kundensystem (ERP, CRM, Einkauf) über HTTP anspricht. Vorher die API-Doku des Systems und der HTTP-Library holen (context7 oder offizielle Doku).

**Auth:** Eigene technische Identität pro Agent (security.md), nie das Konto eines Menschen. Token aus der Umgebung oder einem Secret-Store, nie im Prompt oder Log. OAuth-Token cachen und bei 401 genau einmal erneuern; scheitert auch das, `auth_expired` an den Menschen.

**Statuscodes → Tool-Vertrag:** Das Tool übersetzt, das Modell sieht nie den rohen Code.
| Antwort | `error_type` | Verhalten |
|---|---|---|
| 200/201 | – | `ok`, nur nötige Felder in `data` |
| 400/422 | `invalid_input` | kein Retry; `fix_hint` mit korrektem Beispielaufruf |
| 401 | `auth_expired` | einmal Token erneuern, sonst Mensch |
| 403 | `permission_denied` | kein Retry, Mensch |
| 404 | `not_found` | kein Retry; „nicht gefunden“ ist eine Antwort, nichts erfinden |
| 409 | `conflict` | aktuellen Stand lesen, nicht blind überschreiben |
| 429 | `upstream_rate_limit` | `Retry-After` abwarten, Backoff mit Jitter, max. 3 Versuche |
| 5xx, Timeout, Verbindungsabbruch | `upstream_error` / `timeout` | Backoff, max. 3 Versuche, dann Mensch |

**Timeouts:** an jedem Aufruf explizit setzen (Verbindung und Lesen getrennt). Ein Tool, das hängt, hält den ganzen Lauf auf.

**Pagination:** Listen-Endpunkte liefern Seiten. Das Tool folgt Cursor oder `next`-Link bis zum Ende oder bis zu einer festen Obergrenze und meldet dann „500 von 812, filtere nach …“. Nie die erste Seite als vollständig ausgeben.

**Idempotenz bei schreibenden Aufrufen:** Ein Retry nach Timeout darf keine zweite Bestellung anlegen. Unterstützt die API `Idempotency-Key`, einen Schlüssel aus Lauf-ID und fachlicher ID bilden (`f"{run_id}:{beleg}"`). Sonst vor dem Anlegen per externer Referenz nachsehen, ob es den Datensatz schon gibt.

**Webhooks statt Polling:** Meldet das System Ereignisse („Bestellung freigegeben“), einen Webhook-Endpunkt nutzen statt alle paar Minuten zu fragen (deploy.md). Signatur prüfen (HMAC mit gemeinsamem Secret), sofort 2xx antworten und die Arbeit im Hintergrund erledigen, Ereignis-ID speichern und Duplikate verwerfen (Systeme senden doppelt).

**Testen:** Jede Zeile der Tabelle ist ein Ausfall-Fall mit `FaultInjectionMiddleware` (evals.md „Ausfall-Fälle“); das Tool selbst bekommt einen Unit-Test pro Statuscode gegen einen Fake-Server.

## Beispiel
```python
from typing import Literal
from pydantic import BaseModel, Field
from langchain.tools import tool

def ok(summary, data=None, next_actions=()):
    return {"status": "ok", "summary": summary, "data": data or {}, "next_actions": list(next_actions)}

def fail(error_type, summary, fix_hint):
    return {"status": "error", "error_type": error_type, "summary": summary, "fix_hint": fix_hint}

class ScoreInput(BaseModel):
    lead_id: str = Field(description="CRM-ID des Leads, z. B. 'L-1042'")
    tier: Literal["A", "B", "C"] = Field(description="A = kaufbereit, B = interessiert, C = kalt")
    reason: str = Field(max_length=300)

@tool(args_schema=ScoreInput)
def crm_leads_set_score(lead_id: str, tier: str, reason: str) -> dict:
    """Setzt die Qualifizierungsstufe eines Leads im CRM. Überschreibt eine vorhandene Stufe (idempotent)."""
    ...
    return ok(f"Lead {lead_id} auf {tier} gesetzt", {"lead_id": lead_id, "tier": tier},
              ["mail_draft_followup, falls tier == 'A'"])

TOOLS = [crm_leads_set_score]
IRREVERSIBLE = {"mail_send"}          # → Freigabe, siehe scaffold.md
```

## Beschreibungen
Wie für einen neuen Junior-Entwickler: was das Tool tut, wann man es nimmt und wann nicht, Abgrenzung zu ähnlichen Tools, ein Beispiel. Kleine Verbesserungen an Beschreibungen bringen oft große Effekte (Quelle: A2).

## Granularität und Risiko
| Risiko | Beispiele | Regel |
|---|---|---|
| lesend | suchen, abrufen | frei |
| reversibel schreibend | Entwurf speichern, Feld setzen | frei, idempotent |
| irreversibel | senden, zahlen, löschen, deployen | eigenes kleines Tool, in `IRREVERSIBLE`, Freigabe |
| Code/Shell/Netzwerk frei | Shell, beliebige URL | vermeiden; wenn nötig siehe security.md |

## Anti-Patterns
- Viele Tools mit überlappender Bedeutung.
- Regeln wie „nutze immer Tool X“ nur im Prompt statt im Code.
- Fehler ohne Hinweis auf den nächsten Schritt.
- Rohe API-Antworten ungefiltert in den Kontext.

## Tools prüfen
Tools mit echten, mehrstufigen Aufgaben testen; Transkripte lesen: viele redundante Aufrufe deuten auf fehlende Filter/Pagination, falsche Parameter auf unklare Beschreibungen (Quelle: A2).
