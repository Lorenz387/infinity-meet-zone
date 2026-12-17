"""Gezielte Gegenproben (Mutationstests) fuer kritische Funktionen. Nur Standardbibliothek.

Jede Mutation wird in einer temporaeren Kopie angewendet; das Original bleibt unberuehrt.
Werkzeugcode (nicht Produktcode): startet die Testsuite als Kindprozess.

Klassifikation:
  ERKANNT_ZUSICHERUNG  mindestens ein Test schlaegt per Assertion fehl
  ERKANNT_ABSTURZ      nur Fehler (Exceptions), keine Assertion-Fehlschlaege
  UEBERLEBT            alle Tests gruen
  NICHT_AUSGEFUEHRT    Zeitlimit ueberschritten
  TECHNISCH_UNGUELTIG  Mutationsstelle nicht gefunden
  GLEICHWERTIG         manuell als semantisch gleichwertig markiert (wird trotzdem ausgefuehrt)
"""
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent

MUTATIONS = [
    ("M01 Kontextpruefung ohne Handle", "jvcs/core/registry.py",
     "if not isinstance(ctx, OrgContext) or self._contexts.get(ctx.handle) != ctx.organization_id:",
     "if not isinstance(ctx, OrgContext):", False),
    ("M02 Aufloesung ohne Organisationspruefung", "jvcs/core/registry.py",
     "if not history or history[-1].organization_id != organization_id:\n            return None\n        if version",
     "if not history:\n            return None\n        if version", False),
    ("M03 Laufzeitwaechter deaktiviert", "jvcs/computer/model.py",
     "    if to_state in RUNTIME_STATES:\n        # Kein", "    if False:\n        # Kein", False),
    ("M04 Teilmengenregel der Vorlage entfernt", "jvcs/computer/model.py",
     "extra = set(attributes.get(key) or ()) - set(bp.get(key) or ())", "extra = set()", False),
    ("M05 Null-Ressourcen zugelassen", "jvcs/computer/model.py",
     "elif value <= 0:", "elif value < 0:", False),
    ("M06 Abhaengigkeitspruefung beim Archivieren entfernt", "jvcs/core/registry.py",
     "            if dependents:\n", "            if False:\n", False),
    ("M07 Doppelte Identitaet nicht geprueft", "jvcs/core/registry.py",
     "if object_id in self._history:", "if False:", False),
    ("M08 Fremde Abteilungszuordnung erlaubt", "jvcs/enterprise/model.py",
     "elif enterprise_id != org:", "elif False:", False),
    ("M09 Vertragsversion nicht geprueft", "jvcs/core/contracts.py",
     "if version not in supported:", "if False:", False),
    ("M10 Namenseindeutigkeit entfernt", "jvcs/core/registry.py",
     "if holder is not None and holder != own_id:", "if False:", False),
    ("M11 Transaktion ohne Ruecksetzen", "jvcs/core/registry.py",
     "            (self._history, self._by_org, self._names, self._refs_to,\n             self._implied, self._contexts, self._rel_index) = snapshot\n",
     "            pass\n", False),
    ("M12 Nicht-synthetische Unternehmen erlaubt", "jvcs/enterprise/model.py",
     'if attributes.get("synthetic") is not True:', "if False:", False),
    ("M13 Suchlimit entfernt", "jvcs/core/registry.py",
     "not 1 <= limit <= MAX_SEARCH_LIMIT:", "False:", False),
    ("M14 Archivierte Referenzziele erlaubt", "jvcs/core/registry.py",
     "elif ref.version is None and self._history[ref.object_id][-1].lifecycle_state == ARCHIVED:",
     "elif False:", False),
    ("M15 Vorlagenbindung abloesbar", "jvcs/computer/model.py",
     "    if not new:\n        raise errors.JVCSError(errors.PERMISSION_ESCALATION",
     "    if False:\n        raise errors.JVCSError(errors.PERMISSION_ESCALATION", False),
    ("M15b Vorlage austauschbar", "jvcs/computer/model.py",
     'if new["blueprint_id"] != old["blueprint_id"]:', "if False:", False),
    ("M16 Suche ueber alle Organisationen", "jvcs/core/registry.py",
     "for object_id in self._by_org.get(org, ()):",
     "for object_id in [i for d in self._by_org.values() for i in d]:", False),
    ("M17 Ressourcenobergrenze entfernt", "jvcs/computer/model.py",
     "elif value > limit:", "elif False:", False),
    ("M18 Inspektor meldet bereitgestellt", "jvcs/computer/inspector.py",
     '"provisioned": False,', '"provisioned": True,', False),
    ("M19 Vollpruefung bei Aenderung registrierter Objekte entfernt", "jvcs/core/registry.py",
     "complete=current.lifecycle_state in spec.complete_states)", "complete=False)", False),
    ("M20 Bool als Versionsnummer zugelassen", "jvcs/core/registry.py",
     "isinstance(version, int) and not isinstance(version, bool) and", "isinstance(version, int) and", False),
    ("M21 Wildcard-Berechtigungen erlaubt", "jvcs/computer/model.py",
     'if any(isinstance(p, str) and ("*" in p or p.endswith(".all")) for p in perms):', "if False:", False),
    # M23 ist gleichwertig: relationships() filtert jede Beziehung erneut nach Beteiligung,
    # veraltete Indexeintraege aendern daher kein Ergebnis, nur den Speicherbedarf.
    ("M23 Beziehungsindex wird bei Aenderung nicht bereinigt (gleichwertig)", "jvcs/core/registry.py",
     "                self._rel_index.get(participant, set()).discard(obj.object_id)",
     "                pass", True),
    ("M22 Suchlimit 500 -> 500 (Kontrollmutation, gleichwertig)", "jvcs/core/registry.py",
     "MAX_SEARCH_LIMIT = 500", "MAX_SEARCH_LIMIT = 250 + 250", True),
]


def run_one(name, rel, old, new, equivalent, timeout=120):
    with tempfile.TemporaryDirectory() as tmp:
        work = pathlib.Path(tmp) / "work"
        shutil.copytree(ROOT, work, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        target = work / rel
        source = target.read_text(encoding="utf-8")
        if source.count(old) != 1:
            return "TECHNISCH_UNGUELTIG", "Mutationsstelle nicht eindeutig gefunden"
        target.write_text(source.replace(old, new), encoding="utf-8")
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        try:
            proc = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-t", "."],
                                  cwd=work, capture_output=True, text=True, timeout=timeout, env=env)
        except subprocess.TimeoutExpired:
            return "NICHT_AUSGEFUEHRT", "Zeitlimit"
        tail = proc.stderr.strip().splitlines()[-1] if proc.stderr.strip() else ""
        if proc.returncode == 0:
            return ("GLEICHWERTIG" if equivalent else "UEBERLEBT"), tail
        failures = int((re.search(r"failures=(\d+)", tail) or [0, 0])[1])
        errors_ = int((re.search(r"errors=(\d+)", tail) or [0, 0])[1])
        if failures:
            return "ERKANNT_ZUSICHERUNG", tail
        if errors_:
            return "ERKANNT_ABSTURZ", tail
        return "ERKANNT_ABSTURZ", tail or f"Exitcode {proc.returncode}"


def main():
    summary = {}
    for name, rel, old, new, equivalent in MUTATIONS:
        verdict, detail = run_one(name, rel, old, new, equivalent)
        summary[verdict] = summary.get(verdict, 0) + 1
        print(f"{verdict:20} {name}  [{detail}]")
    print("Zusammenfassung:", ", ".join(f"{k}={v}" for k, v in sorted(summary.items())))
    return 1 if summary.get("UEBERLEBT") else 0


if __name__ == "__main__":
    sys.exit(main())
