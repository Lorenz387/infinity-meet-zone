"""Computer Factory (Genesis 0.1): ausschliesslich lokale, deklarative Definitionen.

Entwerfen, validieren, registrieren, versionieren, archivieren.
NICHT: bereitstellen, starten, Ressourcen reservieren.
"""
from ..core.objects import thaw
from .model import (COMPUTER, COMPUTER_BLUEPRINT, REGISTERED, VALIDATED, check_computer_type)

_INHERITED = ("computer_type", "resource_requirements", "application_refs", "software_refs",
              "capability_refs", "permission_requirements", "identity_requirements",
              "security_requirements", "network_requirements", "recovery_contract")


def create_blueprint(registry, ctx, name, attributes, contract_version="0.1"):
    return registry.create(ctx, COMPUTER_BLUEPRINT, name, attributes, contract_version)


def design_computer(registry, ctx, name, attributes, contract_version="0.1"):
    """Entwurf ohne Vorlage. Ergebnis: DRAFT."""
    if "computer_type" in attributes:
        check_computer_type(attributes["computer_type"])
    return registry.create(ctx, COMPUTER, name, attributes, contract_version)


def design_from_blueprint(registry, ctx, blueprint_id, name, department_id=None, overrides=None,
                          contract_version="0.1"):
    """Kopiert die Vorlage in eine eigenstaendige Instanz (DRAFT) und pinnt die Vorlagenversion.

    Vorlage und Instanz bleiben getrennt: spaetere Vorlagenaenderungen veraendern die Instanz nicht.
    """
    blueprint = registry.resolve(ctx, blueprint_id, expected_type=COMPUTER_BLUEPRINT)
    attributes = {k: v for k, v in thaw(blueprint.attributes).items() if k in _INHERITED}
    attributes.update(overrides or {})
    attributes["blueprint_ref"] = {"blueprint_id": blueprint.object_id,
                                   "blueprint_version": blueprint.object_version}
    if department_id is not None:
        attributes["department_id"] = department_id
    return registry.create(ctx, COMPUTER, name, attributes, contract_version)


def validate_computer(registry, ctx, computer):
    return registry.transition(ctx, computer.object_id, computer.object_version, VALIDATED)


def register_computer(registry, ctx, computer):
    """Registriert eine validierte Definition. Startet nichts, reserviert nichts."""
    return registry.transition(ctx, computer.object_id, computer.object_version, REGISTERED)
