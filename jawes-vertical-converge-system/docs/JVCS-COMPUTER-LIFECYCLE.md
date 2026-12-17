# JVCS – Computerlebenszyklus

```
DRAFT ──► VALIDATED ──► REGISTERED ──► PROVISIONING ──► READY ──► RUNNING ⇄ SUSPENDED
  │          │  ▲            │               │            │          │
  │          ▼  │            │               ▼            ▼          ▼
  │        DRAFT             │             FAILED      STOPPED/FAILED ...
  ▼                          ▼
ARCHIVED ◄───────────────────┘   (STOPPED, FAILED ► ARCHIVED)
```

| Übergang | Bedingung in Genesis 0.1 |
|---|---|
| DRAFT → VALIDATED | vollständige Validierung (Pflichtfelder, Abteilungsregel, Referenzen) |
| VALIDATED → REGISTERED | erneute vollständige Validierung |
| VALIDATED → DRAFT | erlaubt (Überarbeitung) |
| REGISTERED → PROVISIONING | **immer abgewiesen: `NO_RUNTIME_PROVIDER`** |
| alle weiteren Laufzeitübergänge | unerreichbar (Startzustand nie erreichbar) |
| * → ARCHIVED | nur ohne aktive abhängige Objekte |

- DRAFT darf unvollständig sein; VALIDATED/REGISTERED müssen bei jeder Änderung vollständig gültig bleiben.
- Änderungen einer registrierten Definition erzeugen eine neue Objektversion, Zustand bleibt REGISTERED.
- **RUNNING kann nicht angezeigt werden:** ein erschöpfender Erreichbarkeitstest belegt, dass von DRAFT aus nur
  `{DRAFT, VALIDATED, REGISTERED, ARCHIVED}` erreichbar sind; Mutation M03 (Wächter aus) wird erkannt.
- Simulation: Es gibt keine Laufzeitsimulation. Die Kennzeichnung ist `execution_mode = DECLARATIVE_ONLY`.
