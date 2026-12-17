"""Computerinspektor-Datenvertrag (jvcs.computer_inspection 0.1).

Trennt strikt: deklariert / reserviert / bereitgestellt. In Genesis 0.1 sind
reserviert und bereitgestellt immer leer, weil es weder Ressourcenplanung
(Welle D) noch Laufzeitanbieter gibt.
"""
from .. import EXECUTION_MODE
from ..core.objects import thaw
from .model import COMPUTER, COMPUTER_LIFECYCLE, RUNTIME_STATES

INSPECTION_CONTRACT = ("jvcs.computer_inspection", "0.1")
NOT_PROVISIONED_LABEL = "NICHT BEREITGESTELLT - nur deklarative Definition (Genesis 0.1, keine Laufzeit)"


def inspect_computer(registry, ctx, computer_id, version=None) -> dict:
    computer = registry.resolve(ctx, computer_id, version=version, expected_type=COMPUTER)
    attrs = thaw(computer.attributes)
    history = registry.history(ctx, computer_id)
    enterprise = registry.resolve(ctx, computer.organization_id)
    department = None
    if attrs.get("department_id"):
        dep = registry.resolve(ctx, attrs["department_id"])
        department = {"department_id": dep.object_id, "name": dep.name, "kind": dep.attr("kind"),
                      "lifecycle_state": dep.lifecycle_state}
    is_latest = computer.object_version == history[-1].object_version
    return {
        "contract": INSPECTION_CONTRACT[0],
        "contract_version": INSPECTION_CONTRACT[1],
        "identity": {
            "computer_id": computer.object_id,
            "name": computer.name,
            "computer_type": attrs.get("computer_type"),
            "contract": computer.contract,
            "contract_version": computer.contract_version,
            "object_version": computer.object_version,
            "is_latest_version": is_latest,
            "available_versions": [v.object_version for v in history],
        },
        "organization": {
            "enterprise_id": enterprise.object_id,
            "enterprise_name": enterprise.name,
            "department": department,
        },
        "lifecycle": {
            "state": computer.lifecycle_state,
            "allowed_transitions": sorted(COMPUTER_LIFECYCLE.allowed(computer.lifecycle_state) - RUNTIME_STATES),
            "runtime_transitions_available": False,
        },
        "runtime": {
            "execution_mode": EXECUTION_MODE,
            "provisioned": False,
            "runtime_instance": None,
            "status_label": NOT_PROVISIONED_LABEL,
        },
        "resources": {
            "declared": attrs.get("resource_requirements"),
            "reserved": None,
            "provisioned": None,
            "note": "Deklarierte Anforderungen sind keine reservierten oder bereitgestellten Ressourcen.",
        },
        "applications": attrs.get("application_refs", []),
        "software": attrs.get("software_refs", []),
        "capabilities": attrs.get("capability_refs", []),
        "permissions": {
            "required": attrs.get("permission_requirements", []),
            "granted": [],
            "note": "Genesis 0.1 erteilt keine Berechtigungen; Anforderungen sind keine Freigaben.",
        },
        "network_requirements": attrs.get("network_requirements"),
        "recovery_contract": attrs.get("recovery_contract"),
        "blueprint": attrs.get("blueprint_ref"),
        "dependencies": [r.to_dict() for r in registry.relationships(ctx, computer_id)],
        "validation": registry.validate(ctx, computer_id) if is_latest else {
            "valid": None, "code": None, "issues": ["historische Version: nicht erneut validiert"]},
        "provenance": thaw(computer.provenance),
    }
