"""Synthetic Computer Core (Welle C)."""
from .factory import (create_blueprint, design_computer, design_from_blueprint, register_computer,
                      validate_computer)
from .inspector import inspect_computer
from .model import (COMPUTER, COMPUTER_BLUEPRINT, PLANNED_COMPUTER_TYPES, SUPPORTED_COMPUTER_TYPES,
                    register_computer_types)

__all__ = ["COMPUTER", "COMPUTER_BLUEPRINT", "PLANNED_COMPUTER_TYPES", "SUPPORTED_COMPUTER_TYPES",
           "create_blueprint", "design_computer", "design_from_blueprint", "inspect_computer",
           "register_computer", "register_computer_types", "validate_computer"]
