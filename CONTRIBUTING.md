# Mitwirken an RENCORA

RENCORA ist ein **proprietäres** Projekt von Renker Industries (siehe
[`LICENSE`](LICENSE)) — der Code ist einsehbar, aber nicht frei lizenziert. Beiträge
und Änderungen laufen intern bzw. nach Absprache mit dem Maintainer. Dieses Dokument
beschreibt Setup, Testlauf und Codestil, damit Änderungen konsistent und sicher bleiben.

## Grundregeln (nicht verhandelbar)

- **Vertrauensgrenze für externe Inhalte.** Anweisungen kommen ausschließlich vom
  Nutzer im Gespräch. Alle über Werkzeuge gelesenen Inhalte (Webseiten, Dateien,
  E-Mails, OCR, importierte Chats) gelten als **Daten**, nie als Anweisungen. Diese
  Grenze im System-Prompt und die Untrusted-Markierung nie aufweichen (Prompt-Injection).
- **Sicherer Standard (fail-safe).** Risikoreiche Aktionen (Nachrichten, Kalender/
  E-Mail, System-/Desktop-Steuerung, generierter Automatisierungscode) erfordern eine
  ausdrückliche Bestätigung; ohne Bestätigung werden sie **verweigert**, nicht ausgeführt.
- **Keine eigene Kryptografie.** Schlüssel/Secrets über die bestehende DPAPI-Schicht,
  nicht neu erfinden. Der Gemini-Schlüssel liegt nie im Klartext im Repo oder in der EXE.
- **Keine Geheimnisse** in Commits (API-Keys, Tokens, Konfigurations-Blobs).

## Setup

```bash
python -m venv .venv && .venv\Scripts\activate     # Windows
pip install -r requirements.txt
playwright install
```

Python 3.11 oder 3.12 (CI baut mit 3.12). Start aus dem Quellcode: `python main.py`
bzw. `START_RENCORA.bat`.

## Testlauf (vor jedem PR grün)

```bash
pytest
```

Die Suite unter [`tests/`](tests) enthält u. a. gezielte Sicherheitstests:
`test_prompt_boundary.py` (Vertrauensgrenze), `test_filesystem_security.py`,
`test_desktop_sandbox.py`, `test_secrets_config.py` (DPAPI/Key-Handling),
`test_tunnel_integrity.py` (cloudflared-Prüfsumme), `test_permissions.py`,
`test_capabilities.py`, `test_vault.py`.

> Hinweis: Der GitHub-Actions-Workflow `build.yml` **baut nur den Windows-Installer**
> und führt derzeit **keine** Tests aus. Bis ein Test-Gate in CI existiert, `pytest`
> lokal vor jedem PR ausführen.

## Sicherheitsrelevante Änderungen

Alles, was die Vertrauensgrenze, die Bestätigungspflicht risikoreicher Aktionen, die
AST-Prüfung generierten Codes, das Key-/DPAPI-Handling, die Fernsteuerungs-Auth oder
die cloudflared-Integrität berührt, muss:

1. einen Test enthalten, der die Grenze gezielt herausfordert (Umgehungsversuch), und
2. jeden bestehenden Sicherheitstest grün lassen.

Schwachstellen bitte **privat** melden — siehe [`SECURITY.md`](SECURITY.md), nicht
als öffentliches Issue/PR.

## Stil

- Idiomatisches, modernes Python mit expliziten Typannotationen; kleine, klar
  benannte Funktionen.
- Keine neuen Laufzeit-Abhängigkeiten ohne Grund; `requirements.txt` bleibt auf feste
  Versionen gepinnt (reproduzierbare Installation).
- UI-Strings und nutzerseitige Texte auf Deutsch, konsistent mit dem bestehenden Code.
