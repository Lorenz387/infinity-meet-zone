"""Deklarative Unternehmensbeschreibung (jvcs.enterprise_declaration 0.1).

Referenzunternehmen liegen als Daten in reference/*.json, nicht im Kerncode.
Die Anwendung ist atomar: entweder vollstaendig oder gar nicht.
Lokale Schluessel ("key") sind nur Verweise innerhalb der Datei, keine Identitaeten.
"""
import json

from .computer.factory import (create_blueprint, design_computer, design_from_blueprint,
                               register_computer, validate_computer)
from .core import errors
from .core.contracts import require_supported
from .enterprise.model import create_department, create_enterprise

_TOP_KEYS = {"declaration_contract", "contract_version", "enterprise", "departments", "blueprints", "computers"}
_TARGET_STATES = ("DRAFT", "VALIDATED", "REGISTERED")
MAX_ITEMS = 1000


def _fail(message, **details):
    raise errors.JVCSError(errors.INVALID_DECLARATION, message, **details)


def _keys(item, allowed, where):
    if not isinstance(item, dict):
        _fail(f"{where}: Objekt erwartet")
    unknown = sorted(set(item) - allowed)
    if unknown:
        _fail(f"{where}: unbekannte Felder", fields=unknown)


def _items(data, key):
    items = data.get(key, [])
    if not isinstance(items, list) or len(items) > MAX_ITEMS:
        _fail(f"{key}: Liste mit hoechstens {MAX_ITEMS} Eintraegen erwartet")
    return items


def check_declaration(data) -> None:
    """Strukturpruefung der gesamten Datei, bevor irgendetwas angelegt wird."""
    _keys(data, _TOP_KEYS, "Deklaration")
    if data.get("declaration_contract") != "jvcs.enterprise_declaration":
        _fail("declaration_contract fehlt oder ist falsch")
    require_supported("jvcs.enterprise_declaration", data.get("contract_version"))
    _keys(data.get("enterprise"), {"name", "industry_family", "description"}, "enterprise")
    seen = set()
    for section, allowed in (("departments", {"key", "name", "kind", "description"}),
                             ("blueprints", {"key", "name", "attributes"}),
                             ("computers", {"key", "name", "blueprint", "department", "attributes",
                                            "target_state"})):
        for i, item in enumerate(_items(data, section)):
            _keys(item, allowed, f"{section}[{i}]")
            key = item.get("key")
            if not isinstance(key, str) or not key or key in seen:
                _fail(f"{section}[{i}]: fehlender oder doppelter lokaler Schluessel", key=key)
            seen.add(key)
    dep_keys = {d["key"] for d in _items(data, "departments")}
    bp_keys = {b["key"] for b in _items(data, "blueprints")}
    for comp in _items(data, "computers"):
        if comp.get("department") is not None and comp["department"] not in dep_keys:
            _fail("computers: verwaiste Abteilungsreferenz", key=comp["key"])
        if comp.get("blueprint") is not None and comp["blueprint"] not in bp_keys:
            _fail("computers: verwaiste Vorlagenreferenz", key=comp["key"])
        if comp.get("target_state", "DRAFT") not in _TARGET_STATES:
            _fail("computers: target_state nur DRAFT, VALIDATED oder REGISTERED", key=comp["key"])


def apply_declaration(registry, data):
    """Legt das Unternehmen an. Rueckgabe: (enterprise, ctx, {lokaler_schluessel: objekt})."""
    check_declaration(data)
    with registry.transaction():
        ent = data["enterprise"]
        enterprise, ctx = create_enterprise(registry, ent.get("name"), ent.get("industry_family"),
                                            ent.get("description"))
        objects = {}
        for dep in data.get("departments", []):
            objects[dep["key"]] = create_department(registry, ctx, dep.get("name"), dep.get("kind"),
                                                    dep.get("description"))
        for bp in data.get("blueprints", []):
            objects[bp["key"]] = create_blueprint(registry, ctx, bp.get("name"), bp.get("attributes", {}))
        for comp in data.get("computers", []):
            dep_id = objects[comp["department"]].object_id if comp.get("department") else None
            attrs = comp.get("attributes", {})
            if comp.get("blueprint"):
                obj = design_from_blueprint(registry, ctx, objects[comp["blueprint"]].object_id,
                                            comp.get("name"), department_id=dep_id, overrides=attrs)
            else:
                attrs = dict(attrs)
                if dep_id:
                    attrs["department_id"] = dep_id
                obj = design_computer(registry, ctx, comp.get("name"), attrs)
            target = comp.get("target_state", "DRAFT")
            if target in ("VALIDATED", "REGISTERED"):
                obj = validate_computer(registry, ctx, obj)
            if target == "REGISTERED":
                obj = register_computer(registry, ctx, obj)
            objects[comp["key"]] = obj
    return enterprise, ctx, objects


def load_declaration(registry, path):
    with open(path, "r", encoding="utf-8") as handle:
        try:
            data = json.load(handle)
        except json.JSONDecodeError as exc:
            _fail("Deklarationsdatei ist kein gueltiges JSON", line=exc.lineno)
    return apply_declaration(registry, data)
