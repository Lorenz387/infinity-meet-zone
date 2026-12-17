# JVCS – Computervertrag `jvcs.computer` 0.1 und Blueprint `jvcs.computer_blueprint` 0.1

## Registereigene Felder (nicht über Attribute setzbar – reservierte Schlüssel werden abgewiesen)
`object_id` (Computer-ID) · `object_type = COMPUTER` · `name` · `contract` · `contract_version` ·
`object_version` · `organization_id` (Eigentümer-/Organisationskontext) · `lifecycle_state` (Laufzeitstatus-Grundlage) · `provenance` (Herkunft)

## Attribute
| Attribut | Pflicht für VALIDATED | Regel |
|---|---|---|
| `computer_type` | ja | nur unterstützte Typen |
| `department_id` | bei Abteilungscomputer ja, bei Unternehmenscomputer verboten | muss in derselben Organisation auflösbar und nicht archiviert sein |
| `resource_requirements` | ja (`cpu_units`, `memory_gib`) | ganzzahlig, > 0, Obergrenzen 64 CPU / 512 GiB / 4096 GiB `storage_gib`; andere Ressourcen (GPU …) abgewiesen |
| `network_requirements` | ja | nur `NONE` oder `LOCAL_ONLY` |
| `recovery_contract` | ja | nur `{"strategy": "RESTORE_LAST_VALID_DEFINITION"}` |
| `application_refs`, `software_refs` | nein | Liste ≤ 64, eindeutig |
| `capability_refs`, `permission_requirements`, `identity_requirements`, `security_requirements` | nein | Muster `a.b[.c…]`, keine Wildcards (`*`, `.all`) → `PERMISSION_ESCALATION` |
| `blueprint_ref` | nein | `{blueprint_id, blueprint_version}`; gepinnte Version muss existieren |
| `description` | nein | Text |

Unbekannte Attribute (z. B. `runtime_status`) werden abgewiesen.

**Nicht im Vertrag (bewusst):** Arbeitsumgebung (`workspace`) – Welle E. Prüfstatus wird nicht
gespeichert, sondern vom Inspektor live über `Registry.validate` berechnet.

## Blueprint (Vorlage)
Felder: `purpose`, `computer_type`, `resource_requirements`, Verweislisten, `network_requirements`,
`recovery_contract`, `workspace_kinds`. Lebenszyklus `ACTIVE → ARCHIVED`.

**Vorlage und Instanz bleiben getrennt:** `design_from_blueprint` kopiert die Felder in eine neue
Instanz mit eigener ID und pinnt `blueprint_version`. Spätere Vorlagenänderungen ändern die Instanz nicht.

**Keine Rechteerweiterung durch Vorlagen:**
- `permission_requirements`, `capability_refs`, `identity_requirements` der Instanz ⊆ Vorlage
- `computer_type` muss der Vorlage entsprechen
- Vorlagenbindung kann weder entfernt noch auf eine andere Vorlage umgehängt werden (Fehler F2)
- Vorlage kann nicht archiviert werden, solange aktive Instanzen auf sie verweisen

## Implizite Beziehungen
`DEPARTMENT USES COMPUTER` bzw. `ENTERPRISE USES COMPUTER`; `COMPUTER DERIVED_FROM COMPUTER_BLUEPRINT`.

## Inspektor-Datenvertrag `jvcs.computer_inspection` 0.1
Abschnitte: `identity`, `organization`, `lifecycle` (ohne Laufzeitübergänge), `runtime`
(immer nicht bereitgestellt), `resources` (`declared` / `reserved = null` / `provisioned = null`),
`applications`, `software`, `capabilities`, `permissions` (`required` / `granted = []`),
`network_requirements`, `recovery_contract`, `blueprint`, `dependencies`, `validation`, `provenance`.
Historische Versionen sind untersuchbar; sie werden nicht erneut validiert (`validation.valid = null`).
