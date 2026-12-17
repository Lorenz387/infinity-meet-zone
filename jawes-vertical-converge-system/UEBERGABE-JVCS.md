# Übergabe JVCS Genesis 0.1

**Stand:** Wellen A, B, C abgeschlossen; Prüfstand grün (79 Tests, Architekturprüfung, 24 Gegenproben ohne Überlebende).

## Sofort prüfen
```bash
python3 -B tools/run_checks.py
python3 -B tools/mutate.py
python3 -B tools/measure.py
```
Nur mit Python 3.13.18 getestet; keine Abhängigkeiten außer der Standardbibliothek.

## Lesereihenfolge
1. `docs/JVCS-GENESIS-01-REPORT.md` – was gebaut, getestet, gefunden, offen ist
2. `docs/JVCS-MASTER-ARCHITECTURE.md` – Schichten, Status, Entscheidungen, Regeln
3. `docs/JVCS-COMPUTER-CONTRACT.md`, `docs/JVCS-COMPUTER-LIFECYCLE.md`, `docs/JVCS-ENTERPRISE-OBJECTS.md`
4. `docs/JVCS-SECURITY-BOUNDARIES.md`, `docs/JVCS-JAWES-READINESS.md`, `docs/JVCS-ROADMAP.md`

## Minimalbeispiel
```python
from jvcs.system import build_registry
from jvcs.declarative import load_declaration
from jvcs.computer import inspect_computer

reg = build_registry(seed=1)
ent, ctx, objs = load_declaration(reg, "reference/converge-manufacturing-reference.json")
print(inspect_computer(reg, ctx, objs["pc-b-production"].object_id)["runtime"]["status_label"])
```

## Regeln für die Weiterarbeit
- Neue Objekttypen nur über `TypeSpec` im gemeinsamen Register registrieren, nie ein zweites Register.
- Neue Wellen bekommen ihre Dokumente erst, wenn sie bearbeitet werden.
- Laufzeitzustände bleiben unerreichbar, bis ein echter, nachweisbarer Laufzeitanbieter existiert.
- Keine Integration mit JAWES, engine-os, SynthHub oder anderen Produkten ohne ausdrückliche Freigabe.

## Bekannte Einschränkungen
Keine Persistenz (Zustand lebt nur im Prozess), keine Oberfläche, keine Ressourcenplanung, keine Authentifizierung.
