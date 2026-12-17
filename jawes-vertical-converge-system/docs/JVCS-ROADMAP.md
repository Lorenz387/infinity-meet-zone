# JVCS – Roadmap

| Welle | Inhalt | Status |
|---|---|---|
| A | Projektbereich, Produktdefinition, Architekturgrenzen, Verträge, Prüfstand | **abgeschlossen** |
| B | Unternehmensidentitäten, Abteilungen, Objektauflösung, Versionierung, Isolation, Tests | **abgeschlossen** |
| C | Computervertrag, Register, Lebenszyklus, Blueprint, Inspektor-Datenvertrag | **abgeschlossen** |
| D | Lokale deklarative Ressourcenplanung (Pool 16 CPU / 32 GiB, A/B/C, Ablehnung 4/8, Freigabe), Reservierungszustände REQUESTED…CANCELLED | offen – nächster Schritt |
| E | Unternehmensumgebung, Arbeitskontexte, Workspace-Zuordnung, lokale Speicherung, Wiederherstellung, beschädigte Dateien | offen |
| F | Erste lokale Oberfläche (Unternehmensinspektor, Factory, Register, Ressourceninspektor) | offen; braucht vorher Slate-Untersuchung |
| G | Vollregression, Mutation, Isolation, Messung, Architekturprüfung, Checkpoint | Teile vorgezogen (Mutation, Messung) |

Abhängigkeiten: D braucht C (deklarierte Anforderungen vorhanden). E braucht D für Abnahme 10–12.
F braucht E und JAWES-Zugriff. Keine Integration anderer Produkte vor G.
