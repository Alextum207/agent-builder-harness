# Handoff: Harness

Stand 2026-12-04. Für den nächsten Agenten. Zuerst [`AGENTS.md`](AGENTS.md) lesen.

## Was der Harness als Nächstes braucht
1. **Company Brain als installierbares Paket:** `company-brain` hat heute `package = false`.
2. **RAG-Teil aus `test-rag-agent` als wiederverwendbares Modul.**
3. **Golden Sets von `test-rag-agent` und `test-lead-agent` auf ≥ 20 Fälle** mit Kategorien und Ausfall-Fällen (evals.md).
4. **Ein echter Workflow end to end** statt nur synthetischer Daten; welcher, entscheidet der Nutzer.

## Skill installieren
Der Entwurf `setup-entwurf/build-agent/` ist seit 2026-12-05 nach `~/.claude/skills/build-agent/` installiert (eigenes lokales Git dort). Beim nächsten Update Dateien kopieren, aber `learnings/inbox.md` zusammenführen: Die installierte Inbox enthält Einträge anderer Projekte, die nicht in dieses öffentliche Repo gehören.

## Offene Harness-Issues
#10–#14 und #16 (API-Gegenlauf, Inbox-Freigabe, zweite Guardrail-Schicht, Node-Evals, Live-Konnektoren, Branch-Schutz).

## Fallen auf diesem Rechner
- OneDrive: `UV_LINK_MODE=copy`. Wenn uv mit „Zugriff verweigert“ an einem alten `*.dist-info` hängt, den Ordner mit PowerShell `Remove-Item -Recurse -Force` löschen und `uv sync --reinstall-package <paket>` ausführen.
- TLS-Proxy: `env -u SSL_CERT_FILE uv … --system-certs`, im Code `truststore.inject_into_ssl()`.
- Windows-Konsole: `PYTHONIOENCODING=utf-8`. `python -I` ignoriert Umgebungsvariablen; dann `sys.stdout` auf UTF-8 umstellen.
- SQLite unter Windows: Offene Verbindungen sperren die Datei. Testzustand per `DROP TABLE` zurücksetzen statt die Datei zu löschen; `tempfile.TemporaryDirectory(ignore_cleanup_errors=True)`.
- Claude-CLI: immer mit eigenem `--system-prompt` aufrufen, sonst kostet ein Aufruf etwa 1,50 $ statt 0,004 $. Ohne Shell starten. `sonnet` ergibt Sonnet 5.5.
- Evals mit LLM-Judge: Der Judge braucht alle Belege, die der Agent hatte, sonst bewertet er korrekte Aussagen als unbelegt.
- Bash-Heredocs mit deutschen Anführungszeichen und Backticks sind fehleranfällig. Längere Texte für `gh` als Datei schreiben und `--body-file` nutzen.

## Nicht tun
- Nichts committen, was in `.git/info/exclude` steht, und nicht danach fragen, was es ist.
- Keine Abhängigkeit mit ELv2, BSL oder SSPL im Kern.
- Nicht auf `main` committen, nicht ohne Anweisung pushen oder mergen.
