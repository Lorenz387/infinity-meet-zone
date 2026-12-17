"""Architekturpruefung (statisch, AST). Exit 0 = bestanden.

Regeln:
  R1 Keine Netzwerk-, Prozess- oder dynamischen Codeausfuehrungsmodule im Produktcode (jvcs/).
  R2 Keine eval/exec/compile/__import__ und keine os.system/popen/exec*/spawn*.
  R3 Schichten: core importiert keine Fachmodule; enterprise und computer importieren nur core
     (und das Paket-Wurzelmodul); enterprise und computer kennen sich nicht.
  R4 Keine Referenzunternehmen im Kerncode (Namen aus reference/ duerfen nicht in jvcs/ stehen).
  R5 Dateizugriff nur in jvcs/declarative.py (lesend).
"""
import ast
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PKG = ROOT / "jvcs"
FORBIDDEN_MODULES = {"socket", "urllib", "http", "subprocess", "ssl", "ftplib", "smtplib", "asyncio",
                     "multiprocessing", "ctypes", "importlib", "pickle", "shelve", "requests", "telnetlib"}
FORBIDDEN_CALLS = {"eval", "exec", "compile", "__import__"}
FORBIDDEN_OS = {"system", "popen", "execv", "execve", "execl", "execlp", "spawnl", "spawnv", "fork", "kill"}
LAYERS = {
    "core": {"core"},
    "enterprise": {"core", ""},
    "computer": {"core", ""},
}
FILE_ACCESS_ALLOWED = {"declarative.py"}


def _layer(path):
    rel = path.relative_to(PKG).parts
    return rel[0] if len(rel) > 1 else None


def check():
    problems = []
    reference_names = []
    for ref in sorted((ROOT / "reference").glob("*.json")):
        data = json.loads(ref.read_text(encoding="utf-8"))
        reference_names.append(data["enterprise"]["name"])
    for path in sorted(PKG.rglob("*.py")):
        rel = path.relative_to(ROOT)
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(rel))
        layer = _layer(path)
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""]
                for name in names:
                    if isinstance(node, ast.ImportFrom) and node.level:
                        # Relative Importe -> Schichtregel (nur fuer Dateien in Unterpaketen)
                        if layer is not None:
                            if node.level == 1:
                                target = layer
                            elif node.level == 2:
                                target = (name or "").split(".")[0]
                            else:
                                target = "<ausserhalb>"
                            if target != layer and target not in LAYERS[layer]:
                                problems.append(f"R3 {rel}: Schichtverletzung -> {target or 'jvcs'}")
                        continue
                    if name.split(".")[0] == "jvcs" and layer is not None:
                        problems.append(f"R3 {rel}: absoluter Paketimport {name} in Unterpaket")
                    if name.split(".")[0] in FORBIDDEN_MODULES:
                        problems.append(f"R1 {rel}: verbotenes Modul {name}")
            elif isinstance(node, ast.Call):
                func = node.func
                if isinstance(func, ast.Name) and func.id in FORBIDDEN_CALLS:
                    problems.append(f"R2 {rel}:{node.lineno} verbotener Aufruf {func.id}")
                if isinstance(func, ast.Name) and func.id == "open" and path.name not in FILE_ACCESS_ALLOWED:
                    problems.append(f"R5 {rel}:{node.lineno} Dateizugriff ausserhalb declarative.py")
                if (isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name)
                        and func.value.id == "os" and func.attr in FORBIDDEN_OS):
                    problems.append(f"R2 {rel}:{node.lineno} verbotener Aufruf os.{func.attr}")
        for ref_name in reference_names:
            if ref_name in source:
                problems.append(f"R4 {rel}: Referenzunternehmen '{ref_name}' im Kerncode")
    return problems


if __name__ == "__main__":
    found = check()
    for p in found:
        print(p)
    print(f"Architekturpruefung: {'BESTANDEN' if not found else 'FEHLGESCHLAGEN'} ({len(found)} Befunde)")
    sys.exit(1 if found else 0)
