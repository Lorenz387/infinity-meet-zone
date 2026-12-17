"""Gemeinsames Unternehmensregister (Enterprise Registry).

Ein einziges Register fuer alle implementierten Objekttypen. Keine
konkurrierenden Register je Oberflaeche.

Organisationsisolation:
  * Jeder Zugriff erfolgt ueber einen vom Register ausgestellten
    ``OrgContext``. Ein selbst konstruierter Kontext wird abgewiesen.
  * Die Organisationszugehoerigkeit eines Objekts steht nur im Registereintrag.
  * Unbekannte und fremde Objekte liefern denselben Fehler
    (OBJECT_NOT_RESOLVABLE), damit die Existenz fremder Objekte nicht
    erkennbar wird.

WICHTIG: ``OrgContext`` ist ein prozessinterner Faehigkeits-Handle, KEINE
Authentifizierung. Code mit Zugriff auf das Registerobjekt gilt als vertraut.
"""
import secrets
from contextlib import contextmanager
from dataclasses import dataclass, field

from . import errors
from .contracts import require_supported
from .identity import IdFactory, kind_for_type, parse_id
from .objects import RESERVED_ATTRIBUTE_KEYS, EnterpriseObject, Relationship, freeze, thaw
from .types import ARCHIVED, TypeSpec

MAX_NAME_LENGTH = 120
MAX_SEARCH_LIMIT = 500


@dataclass(frozen=True)
class OrgContext:
    organization_id: str
    handle: str = field(repr=False)


class _Resolver:
    """Eingeschraenkte, organisationsgebundene Sicht fuer Validatoren."""

    def __init__(self, registry: "Registry"):
        self._registry = registry

    def lookup(self, organization_id, object_id, expected_type=None, version=None):
        """Liefert das Objekt oder None (unbekannt, fremd, falscher Typ)."""
        return self._registry._lookup(organization_id, object_id, expected_type, version)

    def latest_versions(self, organization_id, object_id):
        history = self._registry._history.get(object_id)
        if not history or history[-1].organization_id != organization_id:
            return 0
        return len(history)


class Registry:
    def __init__(self, id_factory: IdFactory = None, provenance_source: str = "jvcs.genesis-0.1.local"):
        self._ids = id_factory or IdFactory()
        self._source = provenance_source
        self._types = {}
        self._allowed_relations = set()
        self._history = {}        # object_id -> [EnterpriseObject, ...]
        self._by_org = {}         # organization_id -> {object_id: None} (Einfuegereihenfolge)
        self._names = {}          # (org, type, casefold name) -> object_id (nur nicht archiviert)
        self._refs_to = {}        # target_id -> {source_id}
        self._implied = {}        # origin_object_id -> (Relationship, ...)
        self._rel_index = {}      # beteiligte object_id -> {origin_object_id} (vermeidet O(N) je Abfrage)
        self._contexts = {}       # handle -> organization_id
        self._resolver = _Resolver(self)

    # ------------------------------------------------------------------ Typen
    def register_type(self, spec: TypeSpec) -> None:
        if spec.object_type in self._types:
            raise errors.JVCSError(errors.DUPLICATE_IDENTITY, "Objekttyp bereits registriert",
                                   object_type=spec.object_type)
        if spec.lifecycle.initial not in spec.lifecycle.states:
            raise errors.JVCSError(errors.VALIDATION_FAILED, "Startzustand fehlt im Lebenszyklus")
        self._types[spec.object_type] = spec

    def register_relation(self, source_type: str, relation: str, target_type: str) -> None:
        self._allowed_relations.add((source_type, relation, target_type))

    @property
    def object_types(self) -> tuple:
        return tuple(sorted(self._types))

    def _spec(self, object_type) -> TypeSpec:
        spec = self._types.get(object_type)
        if spec is None:
            raise errors.JVCSError(errors.UNKNOWN_OBJECT_TYPE, "Objekttyp ist nicht implementiert",
                                   object_type=object_type)
        return spec

    # -------------------------------------------------------------- Kontexte
    def _check_context(self, ctx) -> str:
        if not isinstance(ctx, OrgContext) or self._contexts.get(ctx.handle) != ctx.organization_id:
            raise errors.JVCSError(errors.INVALID_CONTEXT,
                                   "Organisationskontext wurde nicht von diesem Register ausgestellt")
        return ctx.organization_id

    def _issue_context(self, organization_id) -> OrgContext:
        handle = secrets.token_hex(16)
        self._contexts[handle] = organization_id
        return OrgContext(organization_id, handle)

    def revoke_context(self, ctx: OrgContext) -> None:
        self._check_context(ctx)
        del self._contexts[ctx.handle]

    # ------------------------------------------------------------ Transaktion
    @contextmanager
    def transaction(self):
        """Alles oder nichts. Objekte sind unveraenderlich, flache Kopien genuegen."""
        snapshot = (
            {k: list(v) for k, v in self._history.items()},
            {k: dict(v) for k, v in self._by_org.items()},
            dict(self._names),
            {k: set(v) for k, v in self._refs_to.items()},
            dict(self._implied),
            dict(self._contexts),
            {k: set(v) for k, v in self._rel_index.items()},
        )
        try:
            yield self
        except BaseException:
            (self._history, self._by_org, self._names, self._refs_to,
             self._implied, self._contexts, self._rel_index) = snapshot
            raise

    # -------------------------------------------------------------- Aufloesen
    def _lookup(self, organization_id, object_id, expected_type=None, version=None):
        try:
            parse_id(object_id)
        except errors.JVCSError:
            return None
        history = self._history.get(object_id)
        if not history or history[-1].organization_id != organization_id:
            return None
        if version is None:
            obj = history[-1]
        elif isinstance(version, int) and not isinstance(version, bool) and 1 <= version <= len(history):
            obj = history[version - 1]
        else:
            obj = None
        if obj is None or (expected_type is not None and obj.object_type != expected_type):
            return None
        return obj

    def resolve(self, ctx, object_id, version=None, expected_type=None) -> EnterpriseObject:
        org = self._check_context(ctx)
        parse_id(object_id)  # Formatfehler sind erlaubt erkennbar
        obj = self._lookup(org, object_id, expected_type, version)
        if obj is None:
            raise errors.JVCSError(errors.OBJECT_NOT_RESOLVABLE,
                                   "Objekt ist in dieser Organisation nicht aufloesbar")
        return obj

    def history(self, ctx, object_id) -> tuple:
        latest = self.resolve(ctx, object_id)
        return tuple(self._history[latest.object_id])

    def search(self, ctx, object_type=None, name_contains=None, lifecycle_state=None,
               include_archived=False, limit=100) -> tuple:
        org = self._check_context(ctx)
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= MAX_SEARCH_LIMIT:
            raise errors.JVCSError(errors.LIMIT_EXCEEDED, "Suchlimit ausserhalb 1..%d" % MAX_SEARCH_LIMIT)
        if name_contains is not None and not isinstance(name_contains, str):
            raise errors.JVCSError(errors.VALIDATION_FAILED, "name_contains muss Text sein")
        needle = name_contains.casefold() if name_contains else None
        result = []
        for object_id in self._by_org.get(org, ()):
            obj = self._history[object_id][-1]
            if object_type is not None and obj.object_type != object_type:
                continue
            if not include_archived and obj.lifecycle_state == ARCHIVED:
                continue
            if lifecycle_state is not None and obj.lifecycle_state != lifecycle_state:
                continue
            if needle is not None and needle not in obj.name.casefold():
                continue
            result.append(obj)
            if len(result) >= limit:
                break
        return tuple(result)

    # ------------------------------------------------------------- Validierung
    @staticmethod
    def _check_name(name) -> str:
        if not isinstance(name, str) or not name.strip():
            raise errors.JVCSError(errors.VALIDATION_FAILED, "Name fehlt")
        name = name.strip()
        if len(name) > MAX_NAME_LENGTH:
            raise errors.JVCSError(errors.VALIDATION_FAILED, "Name zu lang", max=MAX_NAME_LENGTH)
        return name

    @staticmethod
    def _check_attributes(attributes) -> dict:
        if not isinstance(attributes, dict):
            raise errors.JVCSError(errors.VALIDATION_FAILED, "Attribute muessen ein Objekt sein")
        reserved = sorted(RESERVED_ATTRIBUTE_KEYS.intersection(attributes))
        if reserved:
            raise errors.JVCSError(errors.VALIDATION_FAILED,
                                   "Reservierte Schluessel duerfen nicht gesetzt werden", keys=reserved)
        try:
            freeze(attributes)
        except TypeError as exc:
            raise errors.JVCSError(errors.VALIDATION_FAILED, str(exc)) from None
        return attributes

    def _reference_issues(self, spec, org, attributes) -> list:
        issues = []
        for ref in spec.references(attributes, org):
            if self._lookup(org, ref.object_id, ref.target_type, ref.version) is None:
                issues.append(f"{ref.attribute_path}: Referenz nicht in dieser Organisation aufloesbar")
            elif ref.version is None and self._history[ref.object_id][-1].lifecycle_state == ARCHIVED:
                issues.append(f"{ref.attribute_path}: Referenz zeigt auf archiviertes Objekt")
        return issues

    def _validate(self, spec, org, attributes, complete: bool) -> None:
        issues = list(spec.validate_structure(self._resolver, org, attributes))
        if issues:
            raise errors.JVCSError(errors.VALIDATION_FAILED, "Strukturpruefung fehlgeschlagen", issues=issues)
        ref_issues = self._reference_issues(spec, org, attributes)
        if ref_issues:
            raise errors.JVCSError(errors.ORPHAN_REFERENCE, "Verwaiste oder fremde Referenz", issues=ref_issues)
        if complete:
            issues = list(spec.validate_complete(self._resolver, org, attributes))
            if issues:
                raise errors.JVCSError(errors.VALIDATION_FAILED, "Vollstaendigkeitspruefung fehlgeschlagen",
                                       issues=issues)

    def validate(self, ctx, object_id) -> dict:
        """Vollstaendige Pruefung ohne Zustandsaenderung."""
        obj = self.resolve(ctx, object_id)
        spec = self._spec(obj.object_type)
        try:
            self._validate(spec, obj.organization_id, thaw(obj.attributes), complete=True)
        except errors.JVCSError as exc:
            return {"valid": False, "code": exc.code, "issues": exc.details.get("issues", [exc.message])}
        return {"valid": True, "code": None, "issues": []}

    def _check_unique_name(self, spec, org, name, own_id=None) -> None:
        if not spec.unique_names_per_organization:
            return
        holder = self._names.get((org, spec.object_type, name.casefold()))
        if holder is not None and holder != own_id:
            raise errors.JVCSError(errors.DUPLICATE_NAME,
                                   "Name ist in dieser Organisation fuer diesen Typ bereits vergeben")

    # -------------------------------------------------------------- Schreiben
    def _new_id(self, object_type) -> str:
        object_id = self._ids.new(object_type)
        kind, _ = parse_id(object_id)
        if kind != kind_for_type(object_type):
            raise errors.JVCSError(errors.INVALID_IDENTITY, "Erzeugte Identitaet passt nicht zum Typ")
        if object_id in self._history:
            raise errors.JVCSError(errors.DUPLICATE_IDENTITY, "Identitaet existiert bereits",
                                   object_id=object_id)
        return object_id

    def _store(self, obj: EnterpriseObject, previous: EnterpriseObject = None) -> None:
        spec = self._types[obj.object_type]
        attributes = thaw(obj.attributes)
        # Beziehungen pruefen, bevor irgendetwas geschrieben wird
        implied = []
        for source, relation, target in spec.implied_relationships(obj.object_id, attributes, obj.organization_id):
            src = obj if source == obj.object_id else self._lookup(obj.organization_id, source)
            tgt = obj if target == obj.object_id else self._lookup(obj.organization_id, target)
            if src is None or tgt is None or (src.object_type, relation, tgt.object_type) not in self._allowed_relations:
                raise errors.JVCSError(errors.INVALID_RELATIONSHIP, "Beziehung ist nicht zulaessig",
                                       relation=relation)
            implied.append(Relationship(source, relation, target, obj.organization_id, obj.object_id))
        # Schreiben
        self._history.setdefault(obj.object_id, []).append(obj)
        self._by_org.setdefault(obj.organization_id, {})[obj.object_id] = None
        if previous is not None:
            self._names.pop((previous.organization_id, previous.object_type, previous.name.casefold()), None)
            for ref in spec.references(thaw(previous.attributes), previous.organization_id):
                self._refs_to.get(ref.object_id, set()).discard(obj.object_id)
        for rel in self._implied.get(obj.object_id, ()):
            for participant in (rel.source_id, rel.target_id):
                self._rel_index.get(participant, set()).discard(obj.object_id)
        if obj.lifecycle_state != ARCHIVED:
            for rel in implied:
                for participant in (rel.source_id, rel.target_id):
                    self._rel_index.setdefault(participant, set()).add(obj.object_id)
            if spec.unique_names_per_organization:
                self._names[(obj.organization_id, obj.object_type, obj.name.casefold())] = obj.object_id
            for ref in spec.references(attributes, obj.organization_id):
                self._refs_to.setdefault(ref.object_id, set()).add(obj.object_id)
            self._implied[obj.object_id] = tuple(implied)
        else:
            self._implied.pop(obj.object_id, None)

    def _build(self, spec, object_id, org, name, contract_version, version, state, attributes, provenance):
        return EnterpriseObject(object_id, spec.object_type, spec.contract, contract_version, version,
                                org, name, state, freeze(attributes), freeze(provenance))

    def create_root(self, object_type, name, attributes, contract_version):
        """Legt eine neue Organisation (Wurzelobjekt) an und stellt ihren Kontext aus."""
        spec = self._spec(object_type)
        if not spec.is_root:
            raise errors.JVCSError(errors.UNKNOWN_OBJECT_TYPE, "Typ ist kein Organisationswurzeltyp")
        require_supported(spec.contract, contract_version)
        name = self._check_name(name)
        attributes = self._check_attributes(attributes)
        object_id = self._new_id(object_type)
        self._validate(spec, object_id, attributes, complete=True)
        obj = self._build(spec, object_id, object_id, name, contract_version, 1, spec.lifecycle.initial,
                          attributes, {"operation": "create", "source": self._source})
        self._store(obj)
        return obj, self._issue_context(object_id)

    def create(self, ctx, object_type, name, attributes, contract_version) -> EnterpriseObject:
        org = self._check_context(ctx)
        spec = self._spec(object_type)
        if spec.is_root:
            raise errors.JVCSError(errors.INVALID_TRANSITION, "Wurzelobjekte nur ueber create_root")
        require_supported(spec.contract, contract_version)
        name = self._check_name(name)
        attributes = self._check_attributes(attributes)
        complete = spec.lifecycle.initial in spec.complete_states
        self._validate(spec, org, attributes, complete=complete)
        self._check_unique_name(spec, org, name)
        object_id = self._new_id(object_type)
        obj = self._build(spec, object_id, org, name, contract_version, 1, spec.lifecycle.initial,
                          attributes, {"operation": "create", "source": self._source})
        self._store(obj)
        return obj

    def _current_for_write(self, ctx, object_id, expected_version):
        current = self.resolve(ctx, object_id)
        if current.lifecycle_state == ARCHIVED:
            raise errors.JVCSError(errors.ARCHIVED_OBJECT, "Archivierte Objekte sind unveraenderlich")
        if expected_version != current.object_version:
            raise errors.JVCSError(errors.VERSION_CONFLICT, "Objektversion ist nicht aktuell",
                                   expected=expected_version, actual=current.object_version)
        return current

    def update(self, ctx, object_id, expected_version, name=None, attributes=None) -> EnterpriseObject:
        current = self._current_for_write(ctx, object_id, expected_version)
        spec = self._spec(current.object_type)
        new_name = current.name if name is None else self._check_name(name)
        new_attributes = thaw(current.attributes) if attributes is None else self._check_attributes(attributes)
        if spec.update_guard is not None:
            spec.update_guard(self._resolver, current, new_attributes)
        self._validate(spec, current.organization_id, new_attributes,
                       complete=current.lifecycle_state in spec.complete_states)
        self._check_unique_name(spec, current.organization_id, new_name, own_id=object_id)
        obj = self._build(spec, object_id, current.organization_id, new_name, current.contract_version,
                          current.object_version + 1, current.lifecycle_state, new_attributes,
                          {"operation": "update", "source": self._source,
                           "previous_version": current.object_version})
        self._store(obj, previous=current)
        return obj

    def transition(self, ctx, object_id, expected_version, to_state) -> EnterpriseObject:
        current = self._current_for_write(ctx, object_id, expected_version)
        spec = self._spec(current.object_type)
        if to_state not in spec.lifecycle.allowed(current.lifecycle_state):
            raise errors.JVCSError(errors.INVALID_TRANSITION, "Zustandsuebergang ist nicht zulaessig",
                                   from_state=current.lifecycle_state, to_state=to_state)
        if spec.transition_guard is not None:
            spec.transition_guard(self._resolver, current, to_state)
        if to_state in spec.complete_states:
            self._validate(spec, current.organization_id, thaw(current.attributes), complete=True)
        if to_state == ARCHIVED:
            dependents = sorted(
                s for s in self._refs_to.get(object_id, ())
                if self._history[s][-1].lifecycle_state != ARCHIVED)
            if dependents:
                raise errors.JVCSError(errors.DEPENDENT_OBJECTS,
                                       "Aktive Objekte verweisen noch auf dieses Objekt",
                                       dependents=dependents)
        obj = self._build(spec, object_id, current.organization_id, current.name, current.contract_version,
                          current.object_version + 1, to_state, thaw(current.attributes),
                          {"operation": "transition", "source": self._source,
                           "previous_version": current.object_version,
                           "from_state": current.lifecycle_state, "to_state": to_state})
        self._store(obj, previous=current)
        return obj

    def archive(self, ctx, object_id, expected_version) -> EnterpriseObject:
        return self.transition(ctx, object_id, expected_version, ARCHIVED)

    # ------------------------------------------------------------- Beziehungen
    def relationships(self, ctx, object_id) -> tuple:
        """Begrenzte Graphsicht: nur direkte Beziehungen eines Objekts der eigenen Organisation."""
        obj = self.resolve(ctx, object_id)
        result = []
        for origin in self._rel_index.get(object_id, ()):
            for rel in self._implied.get(origin, ()):
                if rel.organization_id == obj.organization_id and object_id in (rel.source_id, rel.target_id):
                    result.append(rel)
        return tuple(sorted(result, key=lambda r: (r.relation, r.source_id, r.target_id)))

    def all_relationships(self, ctx) -> tuple:
        org = self._check_context(ctx)
        return tuple(sorted((r for rels in self._implied.values() for r in rels if r.organization_id == org),
                            key=lambda r: (r.relation, r.source_id, r.target_id)))

    def inspect(self, ctx, object_id) -> dict:
        obj = self.resolve(ctx, object_id)
        spec = self._spec(obj.object_type)
        return {
            "object": obj.to_dict(),
            "versions": [v.object_version for v in self._history[object_id]],
            "allowed_transitions": sorted(spec.lifecycle.allowed(obj.lifecycle_state)),
            "relationships": [r.to_dict() for r in self.relationships(ctx, object_id)],
            "validation": self.validate(ctx, object_id),
        }
