# Fallstudie

Jeder Build endet mit `CASE-STUDY.md` im Projekt. Die Retro (retro.md) richtet sich an den Harness, die Fallstudie an Menschen: an Engineers, die das System prüfen, und an Entscheider, die es einsetzen sollen. Alle Zahlen stammen aus dem Eval-Report und den Traces und tragen einen Link darauf. Ohne Beleg keine Zahl.

## Vorlage
```markdown
# <Agent>: <Problem in einem Satz>

## Kurzfassung für Entscheider (5 Sätze)
Problem und wer es hat · was der Agent übernimmt und was beim Menschen bleibt · Ergebnis in Zahlen
(Trefferquote, Kosten pro Vorgang, Zeit pro Vorgang) · größtes Restrisiko · nächster Schritt.

## Problem
Der Ablauf heute, Schritt für Schritt, mit Ausnahmen und Übergaben. Wo geht Zeit oder Geld verloren?

## Warum ein LLM, und wo nicht
Welche Schritte brauchen Verständnis (LLM), welche sind Regeln oder Rechnen (Code)? Was bleibt beim Menschen?

## Architektur
Muster (Workflow oder Agent) und warum. Diagramm oder Node-Liste. Die sechs Schichten (SKILL.md) je mit einem Satz,
wie sie hier umgesetzt sind. Rechte der Identität, Freigabepunkte.

## Belege
| Kennzahl | Wert | Quelle |
|---|---|---|
| Golden Set | n Fälle, davon … kritisch | evals/cases.jsonl |
| pass@1 / pass^3 kritisch | … | evals/report-<datum>.md |
| Ausfall-Fälle | … von … ohne Erfinden | … |
| Kosten pro erfolgreichem Lauf | … $ | … |
| Latenz pro Lauf (Median) | … s | … |

## Was v1 falsch gemacht hat
Pro Iteration: Fehler (mit Fall-ID), Ursache, Fix, Messwert vorher/nachher.

## Grenzen und Risiken
Bekannte Fehlklassen, was nicht getestet ist, wo ein Mensch draufschauen muss.

## Pitch in zwei Fassungen
- **Engineer (2 min):** Architektur, Entscheidungen, Abwägungen, was ich anders machen würde.
- **Entscheider (2 min):** Problem, Ergebnis, Beleg, Risiko, was es zum Start braucht.
```

## Regeln
- Erst schreiben, wenn der Eval-Report mit k = 3 vorliegt; die Zahlen nie runden, damit sie besser aussehen.
- Keine Personen- oder Kundendaten; Beispiele aus dem Golden Set (erfunden oder pseudonymisiert).
- Bewertet wird der Agent und der Prozess, nie einzelne Beschäftigte.
- Kein Marketing-Ton: Was nicht gemessen ist, steht unter „Grenzen“.
