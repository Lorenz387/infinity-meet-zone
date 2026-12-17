"""Reproduzierbarer Pruefstand: Architekturpruefung + vollstaendige Testsuite.

Aufruf:  python3 -B tools/run_checks.py
Ohne Bytecode-Cache (-B / PYTHONDONTWRITEBYTECODE), weil gleich grosse Dateien mit
identischem Zeitstempel sonst veralteten Bytecode laden koennen (beobachtet in Genesis 0.1).
"""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True

from tools import check_architecture  # noqa: E402


def main() -> int:
    problems = check_architecture.check()
    for p in problems:
        print(p)
    print(f"Architekturpruefung: {'BESTANDEN' if not problems else 'FEHLGESCHLAGEN'} ({len(problems)} Befunde)")
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"), top_level_dir=str(ROOT))
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    ok = not problems and result.wasSuccessful()
    print(f"Tests: {result.testsRun} ausgefuehrt, {len(result.failures)} Fehlschlaege, "
          f"{len(result.errors)} Fehler, {len(result.skipped)} uebersprungen")
    print("PRUEFSTAND:", "BESTANDEN" if ok else "FEHLGESCHLAGEN")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
