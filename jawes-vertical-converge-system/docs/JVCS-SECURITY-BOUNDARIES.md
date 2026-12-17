# JVCS – Sicherheitsgrenzen (Genesis 0.1)

**Keine Sicherheitszertifizierung, keine Authentifizierung, keine Kryptografie.** Die folgenden Grenzen
gelten innerhalb eines Python-Prozesses gegenüber Aufrufern, die die öffentliche API nutzen.
Code mit direktem Zugriff auf das Registerobjekt oder dessen private Felder gilt als vertraut.

| Grenze | Durchsetzung | Test/Gegenprobe |
|---|---|---|
| Organisationsisolation beim Auflösen, Ändern, Archivieren, Untersuchen, Suchen | Registereintrag + ausgestellter Kontext | IsolationTests, M02, M16 |
| Fremde Objekte nicht von unbekannten unterscheidbar | identischer Fehler | `test_foreign_resolution_indistinguishable_from_unknown` |
| Manipulierte Organisationsidentität | selbstgebaute, fremde oder widerrufene Kontexte → `INVALID_CONTEXT` | M01 |
| Manipulierte Objektidentität | Format-, Typ- und Organisationsprüfung | `test_manipulated_identity_kind_rejected` |
| Fremde Referenzen (Abteilung, Blueprint) | nur innerhalb der Organisation auflösbar → `ORPHAN_REFERENCE` | Abnahme Schritt 18 |
| Gleichnamige Objekte übernehmen nichts | Identität ≠ Name | Abnahme 15/16 |
| Keine Rechteerweiterung | Berechtigungen nur Anforderungen; Teilmengenregel; Bindung unlösbar; keine Wildcards | M04, M15, M15b, M21 |
| Keine Ausführung | Laufzeitwächter, keine Prozess-/Netzwerkmodule (R1/R2) | M03, Architekturprüfung |
| Ressourcen begrenzt | Obergrenzen, positive Ganzzahlen | M05, M17 |
| Unveränderlichkeit | eingefrorene Objekte, keine Aliasbildung | `test_returned_objects_cannot_alter_registry` |
| Atomarität | `transaction()`; deklarative Dateien alles oder nichts | M11, DeclarationNegativeTests |
| Nur synthetische Unternehmen | `synthetic: true` Pflicht | M12 |

## Bekannte Grenzen / offene Risiken
- `OrgContext.handle` ist ein zufälliger Handle aus `secrets`, kein Geheimnis gegenüber Code im selben Prozess.
- Keine Freigabedauer, kein feingranularer Widerruf außer `revoke_context`, keine Rollenprüfung.
- Keine Protokollierung außer Objekthistorie und `provenance`.
- Keine Persistenz → beschädigte Dateien, unterbrochene Speicherung: offen (Welle E).
- Organisationsübergreifende Freigaben existieren bewusst nicht.
