"""Synthetic-Computer-Vertrag (jvcs.computer 0.1) und Blueprint-Vertrag (jvcs.computer_blueprint 0.1).

Eine Computerdefinition ist KEIN laufender Computer. Genesis 0.1 besitzt keinen
Laufzeitanbieter: alle Laufzeitzustaende (PROVISIONING ... SUSPENDED) sind im
Vertrag beschrieben, aber nicht erreichbar.
"""
import re

from ..core import errors
from ..core.identity import ID_PATTERN
from ..core.objects import thaw
from ..core.types import ARCHIVED, Lifecycle, Reference, TypeSpec

COMPUTER = "COMPUTER"
COMPUTER_BLUEPRINT = "COMPUTER_BLUEPRINT"
DEPARTMENT = "DEPARTMENT"      # Typname aus dem Enterprise-Kern (nur als Zeichenkette referenziert)
ENTERPRISE = "ENTERPRISE"

# Langfristige Familie (Abschnitt 10) - beschrieben, NICHT registriert.
PLANNED_COMPUTER_TYPES = (
    "SYNTHETIC_PERSONAL_COMPUTER", "SYNTHETIC_PROFESSIONAL_COMPUTER", "SYNTHETIC_TEAM_COMPUTER",
    "SYNTHETIC_DEPARTMENT_COMPUTER", "SYNTHETIC_ENTERPRISE_COMPUTER", "SYNTHETIC_INDUSTRIAL_COMPUTER",
    "SYNTHETIC_PROJECT_COMPUTER", "SYNTHETIC_DEVELOPMENT_COMPUTER", "SYNTHETIC_WORKFORCE_COMPUTER",
    "SYNTHETIC_AUTOMATION_COMPUTER", "SYNTHETIC_INFRASTRUCTURE_COMPUTER", "SYNTHETIC_NETWORK_COMPUTER",
)
# Tatsaechlich unterstuetzt in Genesis 0.1 (nur diese werden akzeptiert).
SUPPORTED_COMPUTER_TYPES = frozenset({"SYNTHETIC_ENTERPRISE_COMPUTER", "SYNTHETIC_DEPARTMENT_COMPUTER"})

# Lebenszyklus (Abschnitt 11)
DRAFT, VALIDATED, REGISTERED = "DRAFT", "VALIDATED", "REGISTERED"
PROVISIONING, READY, RUNNING = "PROVISIONING", "READY", "RUNNING"
SUSPENDED, STOPPED, FAILED = "SUSPENDED", "STOPPED", "FAILED"
RUNTIME_STATES = frozenset({PROVISIONING, READY, RUNNING, SUSPENDED, STOPPED, FAILED})

COMPUTER_LIFECYCLE = Lifecycle(initial=DRAFT, transitions={
    DRAFT: frozenset({VALIDATED, ARCHIVED}),
    VALIDATED: frozenset({REGISTERED, DRAFT, ARCHIVED}),
    REGISTERED: frozenset({PROVISIONING, ARCHIVED}),
    PROVISIONING: frozenset({READY, FAILED}),
    READY: frozenset({RUNNING, STOPPED, FAILED}),
    RUNNING: frozenset({SUSPENDED, STOPPED, FAILED}),
    SUSPENDED: frozenset({RUNNING, STOPPED, FAILED}),
    STOPPED: frozenset({READY, ARCHIVED}),
    FAILED: frozenset({ARCHIVED}),
    ARCHIVED: frozenset(),
})

# Deklarierte Ressourcen: Grenzen gegen unbegrenzte Anforderungen.
RESOURCE_LIMITS = {"cpu_units": 64, "memory_gib": 512, "storage_gib": 4096}
REQUIRED_RESOURCES = ("cpu_units", "memory_gib")
NETWORK_REQUIREMENTS = frozenset({"NONE", "LOCAL_ONLY"})
RECOVERY_STRATEGIES = frozenset({"RESTORE_LAST_VALID_DEFINITION"})
REQUIREMENT_PATTERN = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*){1,5}$")
LIST_LIMIT = 64


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def check_computer_type(value):
    if value not in SUPPORTED_COMPUTER_TYPES:
        raise errors.JVCSError(errors.UNKNOWN_COMPUTER_TYPE,
                               "Computertyp ist in Genesis 0.1 nicht unterstuetzt",
                               computer_type=value, supported=sorted(SUPPORTED_COMPUTER_TYPES))


def _resource_issues(resources, required):
    if resources is None:
        return ["resource_requirements: fehlt"] if required else []
    if not isinstance(resources, dict):
        return ["resource_requirements: muss ein Objekt sein"]
    issues = [f"resource_requirements.{k}: nicht unterstuetzte Ressource"
              for k in sorted(set(resources) - set(RESOURCE_LIMITS))]
    for key, limit in RESOURCE_LIMITS.items():
        value = resources.get(key)
        if value is None:
            if required and key in REQUIRED_RESOURCES:
                issues.append(f"resource_requirements.{key}: fehlt")
            continue
        if not _is_int(value):
            issues.append(f"resource_requirements.{key}: muss ganzzahlig sein")
        elif value <= 0:
            issues.append(f"resource_requirements.{key}: muss positiv sein")
        elif value > limit:
            issues.append(f"resource_requirements.{key}: ueberschreitet Grenze {limit}")
    return issues


def _list_issues(attributes, key, pattern=None):
    value = attributes.get(key)
    if value is None:
        return []
    if not isinstance(value, list) or len(value) > LIST_LIMIT:
        return [f"{key}: muss Liste mit hoechstens {LIST_LIMIT} Eintraegen sein"]
    issues = []
    for item in value:
        if not isinstance(item, str) or not item:
            issues.append(f"{key}: Eintraege muessen nicht-leerer Text sein")
        elif pattern is not None and not pattern.match(item):
            issues.append(f"{key}: ungueltiger Eintrag '{item}'")
    if len(set(v for v in value if isinstance(v, str))) != len(value):
        issues.append(f"{key}: doppelte Eintraege")
    return issues


def _permission_wildcard(attributes):
    perms = attributes.get("permission_requirements") or []
    if any(isinstance(p, str) and ("*" in p or p.endswith(".all")) for p in perms):
        raise errors.JVCSError(errors.PERMISSION_ESCALATION,
                               "Pauschale Berechtigungsanforderungen sind unzulaessig")


def _common_issues(attributes):
    issues = []
    issues += _list_issues(attributes, "application_refs")
    issues += _list_issues(attributes, "software_refs")
    issues += _list_issues(attributes, "capability_refs", REQUIREMENT_PATTERN)
    issues += _list_issues(attributes, "permission_requirements", REQUIREMENT_PATTERN)
    issues += _list_issues(attributes, "identity_requirements", REQUIREMENT_PATTERN)
    issues += _list_issues(attributes, "security_requirements", REQUIREMENT_PATTERN)
    net = attributes.get("network_requirements")
    if net is not None and net not in NETWORK_REQUIREMENTS:
        issues.append("network_requirements: Genesis 0.1 erlaubt nur NONE oder LOCAL_ONLY")
    rec = attributes.get("recovery_contract")
    if rec is not None and (not isinstance(rec, dict) or set(rec) != {"strategy"}
                            or rec.get("strategy") not in RECOVERY_STRATEGIES):
        issues.append("recovery_contract: nur {'strategy': 'RESTORE_LAST_VALID_DEFINITION'} unterstuetzt")
    return issues


# ------------------------------------------------------------------ BLUEPRINT
_BLUEPRINT_KEYS = frozenset({
    "purpose", "computer_type", "resource_requirements", "application_refs", "software_refs",
    "capability_refs", "permission_requirements", "identity_requirements", "security_requirements",
    "network_requirements", "recovery_contract", "workspace_kinds",
})


def _blueprint_structure(resolver, org, attributes):
    issues = [f"{k}: unbekanntes Attribut" for k in sorted(set(attributes) - _BLUEPRINT_KEYS)]
    check_computer_type(attributes.get("computer_type"))
    _permission_wildcard(attributes)
    purpose = attributes.get("purpose")
    if not isinstance(purpose, str) or not purpose.strip():
        issues.append("purpose: fehlt")
    issues += _resource_issues(attributes.get("resource_requirements"), required=True)
    issues += _common_issues(attributes)
    issues += _list_issues(attributes, "workspace_kinds")
    if attributes.get("recovery_contract") is None:
        issues.append("recovery_contract: fehlt")
    return issues


BLUEPRINT_LIFECYCLE = Lifecycle(initial="ACTIVE", transitions={"ACTIVE": frozenset({ARCHIVED}),
                                                               ARCHIVED: frozenset()})

BLUEPRINT_SPEC = TypeSpec(
    object_type=COMPUTER_BLUEPRINT, contract="jvcs.computer_blueprint", lifecycle=BLUEPRINT_LIFECYCLE,
    validate_structure=_blueprint_structure, validate_complete=lambda r, o, a: [],
    complete_states=frozenset({"ACTIVE"}),
)


# ------------------------------------------------------------------- COMPUTER
_COMPUTER_KEYS = frozenset({
    "computer_type", "department_id", "resource_requirements", "application_refs", "software_refs",
    "capability_refs", "permission_requirements", "identity_requirements", "security_requirements",
    "network_requirements", "recovery_contract", "blueprint_ref", "description",
})


def _blueprint_ref(attributes):
    ref = attributes.get("blueprint_ref")
    if ref is None:
        return None
    if (not isinstance(ref, dict) or set(ref) != {"blueprint_id", "blueprint_version"}
            or not isinstance(ref.get("blueprint_id"), str) or not ID_PATTERN.match(ref["blueprint_id"])
            or not _is_int(ref.get("blueprint_version")) or ref["blueprint_version"] < 1):
        return False
    return ref


def _computer_structure(resolver, org, attributes):
    issues = [f"{k}: unbekanntes Attribut" for k in sorted(set(attributes) - _COMPUTER_KEYS)]
    if "computer_type" in attributes:
        check_computer_type(attributes["computer_type"])
    _permission_wildcard(attributes)
    issues += _resource_issues(attributes.get("resource_requirements"), required=False)
    issues += _common_issues(attributes)
    dep = attributes.get("department_id")
    if dep is not None and (not isinstance(dep, str) or not ID_PATTERN.match(dep)):
        issues.append("department_id: ungueltige Identitaet")
    ref = _blueprint_ref(attributes)
    if ref is False:
        issues.append("blueprint_ref: erwartet {blueprint_id, blueprint_version}")
    elif ref:
        blueprint = resolver.lookup(org, ref["blueprint_id"], COMPUTER_BLUEPRINT, ref["blueprint_version"])
        if blueprint is not None:
            _check_within_blueprint(attributes, blueprint)
    return issues


def _check_within_blueprint(attributes, blueprint):
    """Eine Instanz darf nie mehr verlangen als ihre Vorlage: keine Rechteerweiterung."""
    bp = blueprint.attributes
    if attributes.get("computer_type", bp["computer_type"]) != bp["computer_type"]:
        raise errors.JVCSError(errors.PERMISSION_ESCALATION, "Computertyp weicht von der Vorlage ab")
    for key in ("permission_requirements", "capability_refs", "identity_requirements"):
        extra = set(attributes.get(key) or ()) - set(bp.get(key) or ())
        if extra:
            raise errors.JVCSError(errors.PERMISSION_ESCALATION,
                                   f"{key}: Erweiterung ueber die Vorlage hinaus", extra=sorted(extra))


def _computer_complete(resolver, org, attributes):
    issues = []
    ctype = attributes.get("computer_type")
    if ctype is None:
        issues.append("computer_type: fehlt")
    issues += _resource_issues(attributes.get("resource_requirements"), required=True)
    if attributes.get("recovery_contract") is None:
        issues.append("recovery_contract: fehlt")
    if attributes.get("network_requirements") is None:
        issues.append("network_requirements: fehlt")
    dep = attributes.get("department_id")
    if ctype == "SYNTHETIC_DEPARTMENT_COMPUTER" and dep is None:
        issues.append("department_id: Abteilungscomputer benoetigt eine Abteilung")
    if ctype == "SYNTHETIC_ENTERPRISE_COMPUTER" and dep is not None:
        issues.append("department_id: Unternehmenscomputer ist keiner Abteilung zugeordnet")
    return issues


def _computer_refs(attributes, org):
    refs = []
    dep = attributes.get("department_id")
    if isinstance(dep, str):
        refs.append(Reference("department_id", DEPARTMENT, dep))
    ref = _blueprint_ref(attributes)
    if ref:
        refs.append(Reference("blueprint_ref", COMPUTER_BLUEPRINT, ref["blueprint_id"], ref["blueprint_version"]))
        # Zusaetzlich: aktuelle Vorlage darf nicht archiviert werden, solange Instanzen aktiv sind.
        refs.append(Reference("blueprint_ref.current", COMPUTER_BLUEPRINT, ref["blueprint_id"]))
    return refs


def _computer_relations(oid, attributes, org):
    rels = []
    dep = attributes.get("department_id")
    rels.append((dep, "USES", oid) if dep else (org, "USES", oid))
    ref = _blueprint_ref(attributes)
    if ref:
        rels.append((oid, "DERIVED_FROM", ref["blueprint_id"]))
    return rels


def _computer_update_guard(resolver, current, new_attributes):
    """Eine Vorlagenbindung kann nicht entfernt oder auf eine andere Vorlage umgehaengt werden.

    Sonst liesse sich die Teilmengenregel (_check_within_blueprint) durch Entfernen der
    Referenz und anschliessendes Erweitern der Anforderungen umgehen.
    """
    old = _blueprint_ref(thaw(current.attributes))
    if not old:
        return
    new = _blueprint_ref(new_attributes)
    if not new:
        raise errors.JVCSError(errors.PERMISSION_ESCALATION, "Vorlagenbindung darf nicht entfernt werden")
    if new["blueprint_id"] != old["blueprint_id"]:
        raise errors.JVCSError(errors.PERMISSION_ESCALATION, "Vorlagenbindung darf nicht ersetzt werden")
    if new["blueprint_version"] < old["blueprint_version"]:
        raise errors.JVCSError(errors.VALIDATION_FAILED, "Vorlagenversion darf nicht zurueckgesetzt werden")


def _computer_guard(resolver, current, to_state):
    if to_state in RUNTIME_STATES:
        # Kein Laufzeitanbieter in Genesis 0.1: niemals PROVISIONING/READY/RUNNING behaupten.
        raise errors.JVCSError(errors.NO_RUNTIME_PROVIDER,
                               "Genesis 0.1 besitzt keinen Laufzeitanbieter; keine Bereitstellung, kein Prozessstart",
                               to_state=to_state)


COMPUTER_SPEC = TypeSpec(
    object_type=COMPUTER, contract="jvcs.computer", lifecycle=COMPUTER_LIFECYCLE,
    validate_structure=_computer_structure, validate_complete=_computer_complete,
    references=_computer_refs, implied_relationships=_computer_relations,
    transition_guard=_computer_guard, update_guard=_computer_update_guard,
    complete_states=frozenset({VALIDATED, REGISTERED}),
)


def register_computer_types(registry) -> None:
    registry.register_type(BLUEPRINT_SPEC)
    registry.register_type(COMPUTER_SPEC)
    registry.register_relation(DEPARTMENT, "USES", COMPUTER)
    registry.register_relation(ENTERPRISE, "USES", COMPUTER)
    registry.register_relation(COMPUTER, "DERIVED_FROM", COMPUTER_BLUEPRINT)
