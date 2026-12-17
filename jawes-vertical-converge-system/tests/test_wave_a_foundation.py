"""Welle A: gemeinsame Vertraege, Identitaeten, Architekturgrenzen."""
import unittest

from jvcs.core import errors
from jvcs.core.contracts import SUPPORTED_CONTRACTS, require_supported
from jvcs.core.identity import IdFactory, parse_id
from jvcs.core.objects import freeze
from tools import check_architecture
from tests.helpers import registry


class IdentityTests(unittest.TestCase):
    def test_deterministic_ids_with_seed(self):
        self.assertEqual(IdFactory(1).new("COMPUTER"), IdFactory(1).new("COMPUTER"))

    def test_unseeded_ids_differ(self):
        f = IdFactory()
        self.assertNotEqual(f.new("COMPUTER"), f.new("COMPUTER"))

    def test_id_format(self):
        kind, token = parse_id(IdFactory(3).new("DEPARTMENT"))
        self.assertEqual(kind, "department")
        self.assertEqual(len(token), 32)

    def test_malformed_ids_rejected(self):
        for bad in ["", "computer-1", "jvcs:computer:XYZ", "jvcs:computer:" + "0" * 31,
                    "jvcs:Computer:" + "0" * 32, None, 42, "jvcs:computer:" + "0" * 32 + " "]:
            with self.subTest(bad=bad), self.assertRaises(errors.JVCSError) as cm:
                parse_id(bad)
            self.assertEqual(cm.exception.code, errors.INVALID_IDENTITY)


class ContractTests(unittest.TestCase):
    def test_supported(self):
        for contract, versions in SUPPORTED_CONTRACTS.items():
            require_supported(contract, versions[0])

    def test_unsupported_versions(self):
        for contract, version in [("jvcs.computer", "0.2"), ("jvcs.computer", "1.0"),
                                  ("jvcs.computer", 0.1), ("jvcs.unknown", "0.1")]:
            with self.subTest(contract=contract, version=version), self.assertRaises(errors.JVCSError) as cm:
                require_supported(contract, version)
            self.assertEqual(cm.exception.code, errors.UNSUPPORTED_CONTRACT_VERSION)


class ObjectImmutabilityTests(unittest.TestCase):
    def test_freeze_blocks_mutation(self):
        frozen = freeze({"a": [1, {"b": 2}]})
        with self.assertRaises(TypeError):
            frozen["a"] = 1
        with self.assertRaises(TypeError):
            frozen["a"][1]["b"] = 3

    def test_freeze_rejects_unknown_values(self):
        with self.assertRaises(TypeError):
            freeze({"a": object()})

    def test_only_implemented_types_registered(self):
        self.assertEqual(registry().object_types,
                         ("COMPUTER", "COMPUTER_BLUEPRINT", "DEPARTMENT", "ENTERPRISE"))


class ArchitectureTests(unittest.TestCase):
    def test_architecture_rules_pass(self):
        self.assertEqual(check_architecture.check(), [])


if __name__ == "__main__":
    unittest.main()
