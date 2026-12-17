"""Lokale Messung (Abschnitt 66). Keine Aussage ueber Cloud-Skalierbarkeit.

Misst je N in (10, 100, 1000) Computerdefinitionen in EINEM Unternehmen mit 13 Abteilungen:
Registrierung (Entwurf+Validierung+Registrierung), Objektaufloesung, Validierung,
Unternehmenszuordnung (Beziehungsabfrage je Computer), Suche, Speicher-Spitzenwert (tracemalloc).
"""
import os
import pathlib
import platform
import sys
import time
import tracemalloc

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
sys.dont_write_bytecode = True

from jvcs.computer import design_computer, register_computer, validate_computer  # noqa: E402
from jvcs.enterprise import DEPARTMENT_KINDS, create_department, create_enterprise  # noqa: E402
from jvcs.system import build_registry  # noqa: E402

RECOVERY = {"strategy": "RESTORE_LAST_VALID_DEFINITION"}


def run(n):
    tracemalloc.start()
    reg = build_registry(seed=n)
    _, ctx = create_enterprise(reg, "Measure Enterprise")
    deps = [create_department(reg, ctx, k.title(), k) for k in sorted(DEPARTMENT_KINDS)]
    t = {}
    start = time.perf_counter()
    ids = []
    for i in range(n):
        c = design_computer(reg, ctx, f"PC-{i:05d}", {
            "computer_type": "SYNTHETIC_DEPARTMENT_COMPUTER", "department_id": deps[i % len(deps)].object_id,
            "resource_requirements": {"cpu_units": 1 + i % 8, "memory_gib": 2 + i % 16},
            "network_requirements": "LOCAL_ONLY", "recovery_contract": dict(RECOVERY)})
        c = register_computer(reg, ctx, validate_computer(reg, ctx, c))
        ids.append(c.object_id)
    t["registrierung"] = time.perf_counter() - start
    start = time.perf_counter()
    for oid in ids:
        reg.resolve(ctx, oid)
    t["aufloesung"] = time.perf_counter() - start
    start = time.perf_counter()
    for oid in ids:
        assert reg.validate(ctx, oid)["valid"]
    t["validierung"] = time.perf_counter() - start
    start = time.perf_counter()
    for oid in ids:
        reg.relationships(ctx, oid)
    t["zuordnung_beziehungen"] = time.perf_counter() - start
    start = time.perf_counter()
    found = reg.search(ctx, object_type="COMPUTER", limit=500)
    t["suche_limit_500"] = time.perf_counter() - start
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return t, peak, len(found)


def main():
    print(f"Bedingungen: Python {platform.python_version()} ({platform.python_implementation()}), "
          f"{platform.system()} {platform.machine()}, os.cpu_count()={os.cpu_count()}, "
          "Einzelprozess, tracemalloc aktiv (verlangsamt alle Messwerte), ein Durchlauf je N")
    print(f"{'N':>6} | {'Registr.':>9} | {'Aufl.':>8} | {'Valid.':>8} | {'Bezieh.':>9} | {'Suche':>8} | "
          f"{'Peak-Speicher':>13}")
    for n in (10, 100, 1000):
        t, peak, found = run(n)
        print(f"{n:>6} | {t['registrierung']*1000:>7.1f}ms | {t['aufloesung']*1000:>6.2f}ms | "
              f"{t['validierung']*1000:>6.1f}ms | {t['zuordnung_beziehungen']*1000:>7.1f}ms | "
              f"{t['suche_limit_500']*1000:>6.2f}ms | {peak/1024/1024:>10.2f} MiB  (Treffer {found})")


if __name__ == "__main__":
    main()
