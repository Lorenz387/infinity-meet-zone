"""Unternehmens- und Abteilungsvertrag (jvcs.enterprise 0.1, jvcs.department 0.1)."""
from ..core.identity import ID_PATTERN
from ..core.types import ARCHIVED, Lifecycle, Reference, TypeSpec

ENTERPRISE = "ENTERPRISE"
DEPARTMENT = "DEPARTMENT"
ACTIVE = "ACTIVE"

# Branchenfamilien laut Direktive (Abschnitt 31). Science ist ausdruecklich NICHT Teil von JVCS.
INDUSTRY_FAMILIES = frozenset({
    "MANUFACTURING", "ENGINEERING", "AUTOMOTIVE", "ENERGY", "CONSTRUCTION", "ARCHITECTURE",
    "LOGISTICS", "AGRICULTURE", "FINANCE", "INSURANCE", "HEALTHCARE_ORGANIZATIONS", "COMMERCE",
    "RETAIL", "REAL_ESTATE", "HOSPITALITY", "MEDIA", "CREATIVE_INDUSTRIES", "SOFTWARE",
    "TECHNOLOGY", "TELECOMMUNICATIONS", "MOBILITY", "INFRASTRUCTURE", "ENVIRONMENT",
    "SPACE_INDUSTRY", "PROFESSIONAL_SERVICES", "PUBLIC_SECTOR", "EDUCATION_ORGANIZATIONS",
    "RESEARCH_OPERATIONS",
})

DEPARTMENT_KINDS = frozenset({
    "MANAGEMENT", "OPERATIONS", "ENGINEERING", "DEVELOPMENT", "PRODUCTION", "PROCUREMENT",
    "LOGISTICS", "FINANCE", "QUALITY", "HUMAN_RESOURCES", "SALES", "CUSTOMER_SERVICE",
    "IT_INFRASTRUCTURE",
})

_SIMPLE_LIFECYCLE = Lifecycle(initial=ACTIVE, transitions={ACTIVE: frozenset({ARCHIVED}), ARCHIVED: frozenset()})


def _string_issue(attributes, key, required, max_len=500):
    value = attributes.get(key)
    if value is None:
        return [f"{key}: fehlt"] if required else []
    if not isinstance(value, str) or not value.strip() or len(value) > max_len:
        return [f"{key}: muss nicht-leerer Text (max. {max_len}) sein"]
    return []


# ---------------------------------------------------------------- ENTERPRISE
_ENTERPRISE_KEYS = frozenset({"synthetic", "industry_family", "description"})


def _enterprise_structure(resolver, org, attributes):
    issues = [f"{k}: unbekanntes Attribut" for k in sorted(set(attributes) - _ENTERPRISE_KEYS)]
    if attributes.get("synthetic") is not True:
        issues.append("synthetic: Genesis 0.1 akzeptiert ausschliesslich synthetische Unternehmen (true)")
    family = attributes.get("industry_family")
    if family is not None and family not in INDUSTRY_FAMILIES:
        issues.append("industry_family: unbekannte oder ausgeschlossene Branchenfamilie")
    issues += _string_issue(attributes, "description", required=False)
    return issues


ENTERPRISE_SPEC = TypeSpec(
    object_type=ENTERPRISE, contract="jvcs.enterprise", lifecycle=_SIMPLE_LIFECYCLE,
    validate_structure=_enterprise_structure, validate_complete=lambda r, o, a: [],
    complete_states=frozenset({ACTIVE}), is_root=True,
)


# ---------------------------------------------------------------- DEPARTMENT
_DEPARTMENT_KEYS = frozenset({"kind", "enterprise_id", "description"})


def _department_structure(resolver, org, attributes):
    issues = [f"{k}: unbekanntes Attribut" for k in sorted(set(attributes) - _DEPARTMENT_KEYS)]
    if attributes.get("kind") not in DEPARTMENT_KINDS:
        issues.append("kind: unbekannte Abteilungsart")
    enterprise_id = attributes.get("enterprise_id")
    if not isinstance(enterprise_id, str) or not ID_PATTERN.match(enterprise_id):
        issues.append("enterprise_id: gueltige Unternehmensidentitaet erforderlich")
    elif enterprise_id != org:
        # Eine Abteilung kann nur dem Unternehmen des eigenen Organisationskontexts zugeordnet werden.
        issues.append("enterprise_id: ungueltige Abteilungszuordnung (fremdes Unternehmen)")
    issues += _string_issue(attributes, "description", required=False)
    return issues


def _department_refs(attributes, org):
    eid = attributes.get("enterprise_id")
    return [Reference("enterprise_id", ENTERPRISE, eid)] if isinstance(eid, str) else []


DEPARTMENT_SPEC = TypeSpec(
    object_type=DEPARTMENT, contract="jvcs.department", lifecycle=_SIMPLE_LIFECYCLE,
    validate_structure=_department_structure, validate_complete=lambda r, o, a: [],
    references=_department_refs,
    implied_relationships=lambda oid, a, org: [(a["enterprise_id"], "CONTAINS", oid)],
    complete_states=frozenset({ACTIVE}),
)


def register_enterprise_types(registry) -> None:
    registry.register_type(ENTERPRISE_SPEC)
    registry.register_type(DEPARTMENT_SPEC)
    registry.register_relation(ENTERPRISE, "CONTAINS", DEPARTMENT)


def create_enterprise(registry, name, industry_family=None, description=None, contract_version="0.1"):
    attributes = {"synthetic": True}
    if industry_family is not None:
        attributes["industry_family"] = industry_family
    if description is not None:
        attributes["description"] = description
    return registry.create_root(ENTERPRISE, name, attributes, contract_version)


def create_department(registry, ctx, name, kind, description=None, contract_version="0.1"):
    attributes = {"kind": kind, "enterprise_id": ctx.organization_id}
    if description is not None:
        attributes["description"] = description
    return registry.create(ctx, DEPARTMENT, name, attributes, contract_version)
