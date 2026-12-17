"""Universelles, versioniertes Unternehmensobjekt (unveraenderlich)."""
from dataclasses import dataclass
from types import MappingProxyType

RESERVED_ATTRIBUTE_KEYS = frozenset({
    "object_id", "object_type", "organization_id", "object_version",
    "contract", "contract_version", "lifecycle_state", "provenance", "name",
})


def freeze(value):
    """Tiefe, unveraenderliche Kopie: dict -> MappingProxy, list -> tuple."""
    if isinstance(value, (dict, MappingProxyType)):
        return MappingProxyType({k: freeze(v) for k, v in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(freeze(v) for v in value)
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise TypeError(f"Nicht unterstuetzter Attributwert: {type(value).__name__}")


def thaw(value):
    """Gegenstueck zu freeze: liefert JSON-kompatible, unabhaengige Kopie."""
    if isinstance(value, (dict, MappingProxyType)):
        return {k: thaw(v) for k, v in value.items()}
    if isinstance(value, tuple):
        return [thaw(v) for v in value]
    return value


@dataclass(frozen=True)
class EnterpriseObject:
    object_id: str
    object_type: str
    contract: str
    contract_version: str
    object_version: int
    organization_id: str
    name: str
    lifecycle_state: str
    attributes: MappingProxyType
    provenance: MappingProxyType

    def attr(self, key, default=None):
        return self.attributes.get(key, default)

    def to_dict(self) -> dict:
        return {
            "object_id": self.object_id,
            "object_type": self.object_type,
            "contract": self.contract,
            "contract_version": self.contract_version,
            "object_version": self.object_version,
            "organization_id": self.organization_id,
            "name": self.name,
            "lifecycle_state": self.lifecycle_state,
            "attributes": thaw(self.attributes),
            "provenance": thaw(self.provenance),
        }


@dataclass(frozen=True)
class Relationship:
    source_id: str
    relation: str
    target_id: str
    organization_id: str
    origin_object_id: str  # Objekt, aus dessen Definition die Beziehung folgt
    contract_version: str = "0.1"

    def to_dict(self) -> dict:
        return {"source_id": self.source_id, "relation": self.relation,
                "target_id": self.target_id, "organization_id": self.organization_id,
                "origin_object_id": self.origin_object_id,
                "contract": "jvcs.relationship", "contract_version": self.contract_version}
