"""Zusammenbau eines lokalen JVCS-Registers mit allen implementierten Typen."""
from .computer.model import register_computer_types
from .core.identity import IdFactory
from .core.registry import Registry
from .enterprise.model import register_enterprise_types


def build_registry(seed=None) -> Registry:
    registry = Registry(IdFactory(seed))
    register_enterprise_types(registry)
    register_computer_types(registry)
    return registry
