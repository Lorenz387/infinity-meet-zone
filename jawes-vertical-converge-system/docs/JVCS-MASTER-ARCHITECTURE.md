# JVCS – Master-Architektur und Architekturgrenzen

## Zielarchitektur (Abschnitt 06) mit Status

Legende: **IMPL** = implementiert und getestet · **TEIL** = Vertrag/Teilaspekt implementiert ·
**GEPLANT** = nur beschrieben, kein Code

| Schicht | Status Genesis 0.1 | Wo |
|---|---|---|
| Synthetic Cloud Fabric | GEPLANT | – |
| Synthetic Computer Runtime | GEPLANT (Laufzeitzustände im Vertrag, technisch unerreichbar) | `computer/model.py` |
| Enterprise Object Architecture | IMPL (4 Typen) | `core/` |
| Enterprise Environment Engine | GEPLANT (Welle E) | – |
| Vertical Computing Engine | GEPLANT | – |
| Enterprise Intelligence | GEPLANT | – |
| Enterprise Software Factory | GEPLANT | – |
| Enterprise Workforce | GEPLANT | – |
| Enterprise Automation | GEPLANT | – |
| Vertical Industries | TEIL (Branchenfamilien als Wertebereich, keine Blueprints) | `enterprise/model.py` |
| Cross-Enterprise Convergence | GEPLANT; heute gilt strikte Isolation | – |
| Synthetic Web Connectivity | GEPLANT | – |

## Gemeinsame Grundlage (Abschnitt 07) – umgesetzt
| Baustein | Umsetzung |
|---|---|
| Identitäten | `jvcs:<kind>:<32 hex>`, vom Register vergeben; Namen sind nie Identitäten |
| Objekte | `EnterpriseObject`, tief unveränderlich (`MappingProxyType`/Tupel) |
| Versionen | Objektversion (1..n, vollständige Historie) getrennt von Vertragsversion (`"0.1"`) |
| Beziehungen | typisiert, aus Objektdefinitionen abgeleitet, nur innerhalb einer Organisation, erlaubte Tripel registriert |
| Lebenszyklen | je Typ deklarativ (`Lifecycle`), Übergänge nur über `Registry.transition` |
| Ressourcen | nur als deklarierte Anforderungen, begrenzt (Welle D offen) |
| Berechtigungen | nur als Anforderungen; keine Erteilung; Teilmengenregel gegenüber Blueprint |
| Arbeitskontexte | `OrgContext` (vom Register ausgestellter Fähigkeits-Handle) |
| Ausführungsverträge | Laufzeitwächter: jeder Laufzeitzustand → `NO_RUNTIME_PROVIDER` |
| Ergebnisse/Ereignisse | Herkunft (`provenance`) je Objektversion; kein Ereignisbus |
| Wiederherstellung | `Registry.transaction()` (alles oder nichts, prozessintern); Dateipersistenz offen (Welle E) |

## Architekturentscheidungen
- **AE1 Ein Register für alle Typen.** Fachmodule registrieren `TypeSpec`s; kein Register je Oberfläche.
- **AE2 Organisationszugehörigkeit nur im Registereintrag**, nicht in der ID. Eine manipulierte ID kann keine Zugehörigkeit behaupten.
- **AE3 Fremd = unbekannt.** Fremde Objekte liefern exakt denselben Fehler wie nicht existierende (`OBJECT_NOT_RESOLVABLE`).
- **AE4 Kontexte werden ausgestellt, nicht konstruiert.** Selbstgebaute oder widerrufene `OrgContext` → `INVALID_CONTEXT`. Ausdrücklich keine Authentifizierung.
- **AE5 Unveränderliche Objektversionen.** Änderung = neue Version mit optimistischer Sperre (`expected_version`).
- **AE6 Referenzunternehmen sind Daten** (`reference/*.json`), nie Kerncode (Architekturregel R4).
- **AE7 Laufzeitzustände sind beschrieben, aber unerreichbar**, solange kein Laufzeitanbieter existiert.
- **AE8 Nur Standardbibliothek**, keine Graphdatenbank (Graphsicht = begrenzte direkte Beziehungen).

## Schichtregeln (statisch geprüft, `tools/check_architecture.py`)
- R1 keine Netzwerk-/Prozess-/Dynamikmodule in `jvcs/` (socket, urllib, http, subprocess, importlib, pickle …)
- R2 kein `eval`/`exec`/`compile`/`__import__`, keine `os.system/popen/exec*/spawn*/fork/kill`
- R3 `core` importiert keine Fachmodule; `enterprise` und `computer` nur `core`; sie kennen einander nicht
- R4 keine Referenzunternehmensnamen im Paket
- R5 Dateizugriff nur in `declarative.py` (lesend)

Werkzeuge in `tools/` (Mutationstests) starten Testläufe als Kindprozess; das ist Werkzeug-, kein Produktcode.

## Projektbereichsgrenzen (Abschnitt 04)
- Neues Verzeichnis `jawes-vertical-converge-system`; vorher geprüft: kein gleichnamiger Bereich vorhanden.
- Kein Zugriff auf JAWES, engine-os oder SynthHub in dieser Umgebung → nichts gelesen, nichts verändert.
