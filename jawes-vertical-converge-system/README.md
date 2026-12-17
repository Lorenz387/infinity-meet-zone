# jawes-vertical-converge-system (JVCS) – Genesis 0.1

Eigenständiger Projektbereich für das **JAWES VERTICAL CONVERGE SYSTEM**.
Stand: Wellen A, B und C umgesetzt. Lokale, deklarative Referenzimplementierung in Python 3
(nur Standardbibliothek). **Keine Cloud, keine Laufzeit, keine Prozessstarts, kein Netzwerk.**

## Prüfstand

```bash
python3 -B tools/run_checks.py        # Architekturprüfung + 79 Tests
python3 -B tools/mutate.py            # 24 gezielte Gegenproben
python3 -B tools/measure.py           # lokale Messung 10 / 100 / 1.000 Computerdefinitionen
```

`-B` ist Absicht: siehe Fehler F1 in `docs/JVCS-GENESIS-01-REPORT.md`.

## Aufbau

| Pfad | Inhalt | Welle |
|---|---|---|
| `jvcs/core/` | Identitäten, Vertragsversionen, unveränderliche Objekte, gemeinsames Register, Beziehungen, Fehlercodes | A/B |
| `jvcs/enterprise/` | Unternehmens- und Abteilungsvertrag | B |
| `jvcs/computer/` | Computervertrag, Blueprint, Lebenszyklus, Factory (nur deklarativ), Inspektor-Datenvertrag | C |
| `jvcs/declarative.py` | atomares Laden deklarativer Unternehmensbeschreibungen | B/C |
| `reference/` | Converge Manufacturing Reference, Converge Logistics Reference (vollständig synthetisch) | B/C |
| `tests/` | Positive, negative, Isolations- und Abnahmetests | A–C |
| `tools/` | Architekturprüfung, Prüfstand, Mutationstests, Messung | A |
| `docs/` | Dokumentation nach Abschnitt 77 (nur bearbeitete Wellen) | A–C |

Einstieg: `UEBERGABE-JVCS.md`.
