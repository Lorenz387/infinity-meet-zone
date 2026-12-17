"""Vertragsversionen. Vertragsversion != Objektversion.

Vertragsversion: Version des Schemas/Vertrags (z. B. "0.1").
Objektversion:   fortlaufende Version eines konkreten Objekts (1, 2, 3, ...).
"""
from . import errors

# Unterstuetzte Vertraege in Genesis 0.1. Nur tatsaechlich implementierte.
SUPPORTED_CONTRACTS = {
    "jvcs.enterprise": ("0.1",),
    "jvcs.department": ("0.1",),
    "jvcs.computer": ("0.1",),
    "jvcs.computer_blueprint": ("0.1",),
    "jvcs.relationship": ("0.1",),
    "jvcs.computer_inspection": ("0.1",),
    "jvcs.enterprise_declaration": ("0.1",),
}


def require_supported(contract: str, version) -> None:
    supported = SUPPORTED_CONTRACTS.get(contract)
    if supported is None:
        raise errors.JVCSError(errors.UNSUPPORTED_CONTRACT_VERSION, "Unbekannter Vertrag",
                               contract=contract)
    if version not in supported:
        raise errors.JVCSError(errors.UNSUPPORTED_CONTRACT_VERSION,
                               "Vertragsversion wird nicht unterstuetzt",
                               contract=contract, version=version, supported=list(supported))
