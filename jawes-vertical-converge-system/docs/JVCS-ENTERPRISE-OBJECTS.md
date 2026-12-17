# JVCS – Enterprise Object Architecture

## Registrierte Objekttypen (nur implementierte)
| Typ | Vertrag | Lebenszyklus | Hinweise |
|---|---|---|---|
| `ENTERPRISE` | `jvcs.enterprise` 0.1 | ACTIVE → ARCHIVED | Organisationswurzel; `organization_id == object_id`; nur `synthetic: true`; `industry_family` aus Abschnitt 31, ohne SCIENCE |
| `DEPARTMENT` | `jvcs.department` 0.1 | ACTIVE → ARCHIVED | `kind` aus 13 Abteilungsarten (Abschnitt 27); `enterprise_id` muss das eigene Unternehmen sein |
| `COMPUTER_BLUEPRINT` | `jvcs.computer_blueprint` 0.1 | ACTIVE → ARCHIVED | siehe Computervertrag |
| `COMPUTER` | `jvcs.computer` 0.1 | DRAFT … ARCHIVED | siehe Computervertrag |

Nicht registriert (geplant): TEAM, ROLE, MEMBER, WORKSPACE, APPLICATION, TOOL, CAPABILITY, PROJECT,
TASK, PROCESS, RESOURCE, PRODUCT, SERVICE, DOCUMENT, RESULT, DECISION, EVENT. Anlegen → `UNKNOWN_OBJECT_TYPE`.

## Register-Operationen (`jvcs.core.registry.Registry`)
`create_root`, `create`, `resolve` (auch historische Version), `search` (Limit 1–500, nur eigene Organisation),
`validate`, `inspect`, `update` (neue Version, optimistische Sperre), `transition`, `archive`, `history`,
`relationships`, `all_relationships`, `transaction`, `revoke_context`.

## Identität
- Vergabe ausschließlich durch das Register; Typkürzel in der ID muss zum Objekttyp passen.
- Doppelte Identität (z. B. kollidierender Generator) → `DUPLICATE_IDENTITY`, nichts wird geschrieben.
- Namen: innerhalb Organisation und Typ eindeutig (case-insensitiv) für aktive Objekte; organisationsübergreifend frei.

## Beziehungen
Erlaubte Tripel: `ENTERPRISE CONTAINS DEPARTMENT`, `DEPARTMENT USES COMPUTER`, `ENTERPRISE USES COMPUTER`,
`COMPUTER DERIVED_FROM COMPUTER_BLUEPRINT`. Beziehungen folgen aus Objektattributen (eine Quelle der
Wahrheit, keine Datenkopien) und tragen `origin_object_id`. Indexiert je Beteiligtem (siehe Fehler F3).

## Fehlercodes
`INVALID_IDENTITY`, `DUPLICATE_IDENTITY`, `OBJECT_NOT_RESOLVABLE`, `INVALID_CONTEXT`, `UNKNOWN_OBJECT_TYPE`,
`UNSUPPORTED_CONTRACT_VERSION`, `VALIDATION_FAILED` (mit `details.issues`), `INVALID_TRANSITION`,
`VERSION_CONFLICT`, `ARCHIVED_OBJECT`, `INVALID_RELATIONSHIP`, `ORPHAN_REFERENCE`, `DEPENDENT_OBJECTS`,
`DUPLICATE_NAME`, `UNKNOWN_COMPUTER_TYPE`, `NO_RUNTIME_PROVIDER`, `PERMISSION_ESCALATION`,
`INVALID_DECLARATION`, `LIMIT_EXCEEDED`.
