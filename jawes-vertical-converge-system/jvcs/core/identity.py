"""Stabile Objektidentitaeten.

Format: ``jvcs:<kind>:<32 hex>``. Namen sind niemals Identitaeten.
Die Identitaet enthaelt bewusst KEINE Organisationskennung: die Zugehoerigkeit
steht ausschliesslich im Registereintrag und kann daher nicht durch eine
manipulierte ID-Zeichenkette behauptet werden.
"""
import random
import re
import uuid

from . import errors

ID_PATTERN = re.compile(r"^jvcs:(?P<kind>[a-z][a-z_]{1,40}):(?P<token>[0-9a-f]{32})$")


def parse_id(value) -> tuple:
    """Gibt (kind, token) zurueck oder wirft INVALID_IDENTITY."""
    if not isinstance(value, str):
        raise errors.JVCSError(errors.INVALID_IDENTITY, "Identitaet muss eine Zeichenkette sein",
                               value_type=type(value).__name__)
    match = ID_PATTERN.match(value)
    if match is None:
        raise errors.JVCSError(errors.INVALID_IDENTITY, "Identitaet hat kein gueltiges Format")
    return match.group("kind"), match.group("token")


def kind_for_type(object_type: str) -> str:
    return object_type.lower()


class IdFactory:
    """Erzeugt Identitaeten. Mit `seed` deterministisch (Pruefstand), sonst uuid4."""

    def __init__(self, seed=None):
        self._rng = random.Random(seed) if seed is not None else None

    def new(self, object_type: str) -> str:
        if self._rng is not None:
            token = f"{self._rng.getrandbits(128):032x}"
        else:
            token = uuid.uuid4().hex
        return f"jvcs:{kind_for_type(object_type)}:{token}"
