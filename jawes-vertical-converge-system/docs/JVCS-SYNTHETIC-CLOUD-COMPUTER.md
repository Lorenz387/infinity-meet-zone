# JVCS – Synthetic Cloud Computer (Konzept und Stand)

Ein Synthetic Cloud Computer ist langfristig eine digitale Computing-Umgebung mit eigener Identität,
Ressourcen, Software, Arbeitskontexten und Sicherheitsgrenzen.

## Sechs strikt getrennte Ebenen (Abschnitt 08)
| Ebene | Genesis 0.1 |
|---|---|
| Logische Computerdefinition | **implementiert** (`COMPUTER`, Vertrag `jvcs.computer` 0.1) |
| Tatsächlich bereitgestellte Rechenressourcen | nicht vorhanden; Inspektor: `resources.provisioned = null` |
| Laufzeitumgebung | nicht vorhanden; Inspektor: `runtime.provisioned = false`, `runtime_instance = null` |
| Benutzeroberfläche | nicht vorhanden (Welle F) |
| Fachliche Fähigkeiten | nur als Verweise (`capability_refs`) |
| Ausführungsberechtigungen | nur als Anforderungen (`permission_requirements`), `granted = []` |

**Eine Computerdefinition ist kein laufender Cloud Computer.** Jede Inspektion trägt das Etikett
`NICHT BEREITGESTELLT - nur deklarative Definition (Genesis 0.1, keine Laufzeit)` und
`execution_mode = DECLARATIVE_ONLY`.

## Computerfamilie (Abschnitt 10)
Beschrieben (`PLANNED_COMPUTER_TYPES`, 12 Typen). **Registriert und akzeptiert nur:**
`SYNTHETIC_ENTERPRISE_COMPUTER`, `SYNTHETIC_DEPARTMENT_COMPUTER` – die beiden Typen, die das
Referenzunternehmen braucht. Alle anderen → `UNKNOWN_COMPUTER_TYPE`.

## Computer Factory (Abschnitt 13) – Genesis-Umfang
Entwerfen (`design_computer`, `design_from_blueprint`), Validieren, Registrieren, Untersuchen
(`inspect_computer`), Versionieren (`Registry.update`), Archivieren. **Nicht:** Konfigurieren einer
Laufzeit, Bereitstellen, Wiederherstellen aus Dateien.

Details: `JVCS-COMPUTER-CONTRACT.md`, `JVCS-COMPUTER-LIFECYCLE.md`.
