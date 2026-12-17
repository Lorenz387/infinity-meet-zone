"""Typ- und Lebenszyklusbeschreibungen, mit denen Fachmodule Objekttypen registrieren."""
from dataclasses import dataclass, field
from typing import Callable, Mapping, Optional

ARCHIVED = "ARCHIVED"


@dataclass(frozen=True)
class Lifecycle:
    initial: str
    transitions: Mapping  # state -> frozenset(next states)

    @property
    def states(self) -> frozenset:
        result = set(self.transitions)
        for targets in self.transitions.values():
            result.update(targets)
        return frozenset(result)

    def allowed(self, state: str) -> frozenset:
        return frozenset(self.transitions.get(state, ()))


@dataclass(frozen=True)
class Reference:
    """Ausgehende Referenz eines Objekts auf ein anderes Objekt derselben Organisation."""
    attribute_path: str
    target_type: str
    object_id: str
    version: Optional[int] = None


@dataclass(frozen=True)
class TypeSpec:
    object_type: str
    contract: str
    lifecycle: Lifecycle
    # (resolver, organization_id, attributes) -> list[str]  Struktur; darf JVCSError werfen
    validate_structure: Callable
    # (resolver, organization_id, attributes) -> list[str]  Vollstaendigkeit/Semantik
    validate_complete: Callable
    # (attributes, organization_id) -> list[Reference]
    references: Callable = field(default=lambda attributes, organization_id: [])
    # (object_id, attributes, organization_id) -> list[(source, relation, target)]
    implied_relationships: Callable = field(default=lambda oid, attributes, org: [])
    # (resolver, current_object, to_state) -> None ; wirft JVCSError bei Verweigerung
    transition_guard: Optional[Callable] = None
    # (resolver, current_object, new_attributes) -> None ; wirft JVCSError bei Verweigerung
    update_guard: Optional[Callable] = None
    # Zustaende, in denen jede Aenderung vollstaendig gueltig sein muss
    complete_states: frozenset = frozenset()
    unique_names_per_organization: bool = True
    is_root: bool = False  # Wurzel einer Organisation (ENTERPRISE)
