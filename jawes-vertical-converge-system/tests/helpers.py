import pathlib

from jvcs.computer import create_blueprint
from jvcs.system import build_registry

ROOT = pathlib.Path(__file__).resolve().parent.parent
MANUFACTURING = ROOT / "reference" / "converge-manufacturing-reference.json"
LOGISTICS = ROOT / "reference" / "converge-logistics-reference.json"
RECOVERY = {"strategy": "RESTORE_LAST_VALID_DEFINITION"}


def registry(seed=20261217):
    return build_registry(seed)


def department_blueprint_attrs(**overrides):
    attrs = {
        "purpose": "Fachliche Abteilungsumgebung",
        "computer_type": "SYNTHETIC_DEPARTMENT_COMPUTER",
        "resource_requirements": {"cpu_units": 4, "memory_gib": 8},
        "capability_refs": ["department.work.plan"],
        "permission_requirements": ["department.objects.read"],
        "network_requirements": "LOCAL_ONLY",
        "recovery_contract": dict(RECOVERY),
    }
    attrs.update(overrides)
    return attrs


def computer_attrs(department_id=None, **overrides):
    attrs = {
        "computer_type": "SYNTHETIC_DEPARTMENT_COMPUTER" if department_id else "SYNTHETIC_ENTERPRISE_COMPUTER",
        "resource_requirements": {"cpu_units": 4, "memory_gib": 8},
        "network_requirements": "LOCAL_ONLY",
        "recovery_contract": dict(RECOVERY),
    }
    if department_id:
        attrs["department_id"] = department_id
    attrs.update(overrides)
    return attrs


def blueprint(reg, ctx, name="Department Blueprint", **overrides):
    return create_blueprint(reg, ctx, name, department_blueprint_attrs(**overrides))
