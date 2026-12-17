"""Welle C: Computervertrag, Register, Lebenszyklus, Blueprint, Inspektor-Datenvertrag."""
import unittest

from jvcs.computer import (PLANNED_COMPUTER_TYPES, SUPPORTED_COMPUTER_TYPES, design_computer,
                           design_from_blueprint, inspect_computer, register_computer, validate_computer)
from jvcs.computer.model import COMPUTER_LIFECYCLE, RUNTIME_STATES
from jvcs.core import errors
from jvcs.core.identity import IdFactory
from jvcs.core.registry import Registry
from jvcs.computer.model import register_computer_types
from jvcs.enterprise import create_department, create_enterprise, register_enterprise_types
from tests.helpers import blueprint, computer_attrs, registry


class ComputerTestBase(unittest.TestCase):
    def setUp(self):
        self.reg = registry()
        self.ent, self.ctx = create_enterprise(self.reg, "Alpha", "MANUFACTURING")
        self.eng = create_department(self.reg, self.ctx, "Engineering", "ENGINEERING")

    def assertCode(self, code, fn, *args, **kwargs):
        with self.assertRaises(errors.JVCSError) as cm:
            fn(*args, **kwargs)
        self.assertEqual(cm.exception.code, code, cm.exception)
        return cm.exception

    def registered(self, name="Eng PC"):
        c = design_computer(self.reg, self.ctx, name, computer_attrs(self.eng.object_id))
        return register_computer(self.reg, self.ctx, validate_computer(self.reg, self.ctx, c))


class LifecycleTests(ComputerTestBase):
    def test_design_validate_register(self):
        c = design_computer(self.reg, self.ctx, "Eng PC", computer_attrs(self.eng.object_id))
        self.assertEqual(c.lifecycle_state, "DRAFT")
        c = validate_computer(self.reg, self.ctx, c)
        self.assertEqual(c.lifecycle_state, "VALIDATED")
        c = register_computer(self.reg, self.ctx, c)
        self.assertEqual((c.lifecycle_state, c.object_version), ("REGISTERED", 3))
        self.assertEqual([v.lifecycle_state for v in self.reg.history(self.ctx, c.object_id)],
                         ["DRAFT", "VALIDATED", "REGISTERED"])

    def test_incomplete_draft_allowed_but_not_validated(self):
        c = design_computer(self.reg, self.ctx, "Draft PC", {"computer_type": "SYNTHETIC_DEPARTMENT_COMPUTER"})
        exc = self.assertCode(errors.VALIDATION_FAILED, validate_computer, self.reg, self.ctx, c)
        self.assertIn("department_id: Abteilungscomputer benoetigt eine Abteilung", exc.details["issues"])
        self.assertEqual(self.reg.resolve(self.ctx, c.object_id).lifecycle_state, "DRAFT")

    def test_register_requires_validated(self):
        c = design_computer(self.reg, self.ctx, "PC", computer_attrs(self.eng.object_id))
        self.assertCode(errors.INVALID_TRANSITION, register_computer, self.reg, self.ctx, c)

    def test_runtime_states_unreachable(self):
        c = self.registered()
        self.assertCode(errors.NO_RUNTIME_PROVIDER, self.reg.transition, self.ctx, c.object_id,
                        c.object_version, "PROVISIONING")
        for state in ("RUNNING", "READY", "SUSPENDED", "STOPPED", "FAILED"):
            self.assertCode(errors.INVALID_TRANSITION, self.reg.transition, self.ctx, c.object_id,
                            c.object_version, state)
        self.assertEqual(self.reg.resolve(self.ctx, c.object_id).lifecycle_state, "REGISTERED")

    def test_no_reachable_path_to_running(self):
        """Erschoepfende Suche: von DRAFT aus ist kein Laufzeitzustand erreichbar."""
        reached, frontier = set(), ["DRAFT"]
        while frontier:
            state = frontier.pop()
            if state in reached:
                continue
            reached.add(state)
            for nxt in COMPUTER_LIFECYCLE.allowed(state):
                if nxt not in RUNTIME_STATES:
                    frontier.append(nxt)
        self.assertEqual(reached & RUNTIME_STATES, set())
        self.assertEqual(reached, {"DRAFT", "VALIDATED", "REGISTERED", "ARCHIVED"})

    def test_lifecycle_contains_all_directive_states(self):
        self.assertEqual(COMPUTER_LIFECYCLE.states, {"DRAFT", "VALIDATED", "REGISTERED", "PROVISIONING",
                                                     "READY", "RUNNING", "SUSPENDED", "STOPPED", "FAILED",
                                                     "ARCHIVED"})

    def test_versioning_registered_definition(self):
        c = self.registered()
        attrs = computer_attrs(self.eng.object_id, resource_requirements={"cpu_units": 6, "memory_gib": 12})
        v4 = self.reg.update(self.ctx, c.object_id, c.object_version, attributes=attrs)
        self.assertEqual((v4.object_version, v4.lifecycle_state), (4, "REGISTERED"))
        old = self.reg.resolve(self.ctx, c.object_id, version=3)
        self.assertEqual(old.attributes["resource_requirements"]["cpu_units"], 4)
        # registrierte Definition darf nicht unvollstaendig werden
        self.assertCode(errors.VALIDATION_FAILED, self.reg.update, self.ctx, c.object_id, 4,
                        attributes={"computer_type": "SYNTHETIC_DEPARTMENT_COMPUTER"})

    def test_department_reassignment_updates_relationships(self):
        c = self.registered()
        fin = create_department(self.reg, self.ctx, "Finance", "FINANCE")
        self.reg.update(self.ctx, c.object_id, c.object_version, attributes=computer_attrs(fin.object_id))
        rels = {(r.source_id, r.relation) for r in self.reg.relationships(self.ctx, c.object_id)}
        self.assertEqual(rels, {(fin.object_id, "USES")})
        self.assertEqual([r.relation for r in self.reg.relationships(self.ctx, self.eng.object_id)], ["CONTAINS"])
        # alte Abteilung ist nicht mehr abhaengig und kann archiviert werden
        self.reg.archive(self.ctx, self.eng.object_id, 1)

    def test_archive_and_dependencies(self):
        c = self.registered()
        self.assertCode(errors.DEPENDENT_OBJECTS, self.reg.archive, self.ctx, self.eng.object_id, 1)
        self.reg.archive(self.ctx, c.object_id, c.object_version)
        self.reg.archive(self.ctx, self.eng.object_id, 1)


class ContractNegativeTests(ComputerTestBase):
    def test_unknown_and_planned_but_unsupported_types(self):
        self.assertEqual(len(PLANNED_COMPUTER_TYPES), 12)
        self.assertTrue(SUPPORTED_COMPUTER_TYPES < set(PLANNED_COMPUTER_TYPES))
        for ctype in ("SYNTHETIC_TEAM_COMPUTER", "QUANTUM_COMPUTER", None, 5):
            with self.subTest(ctype=ctype):
                self.assertCode(errors.UNKNOWN_COMPUTER_TYPE, design_computer, self.reg, self.ctx, "X",
                                computer_attrs(self.eng.object_id, computer_type=ctype))

    def test_invalid_resources(self):
        bad = [{"cpu_units": -4, "memory_gib": 8}, {"cpu_units": 0, "memory_gib": 8},
               {"cpu_units": 4, "memory_gib": -1}, {"cpu_units": 4.5, "memory_gib": 8},
               {"cpu_units": True, "memory_gib": 8}, {"cpu_units": "4", "memory_gib": 8},
               {"cpu_units": 65, "memory_gib": 8}, {"cpu_units": 4, "memory_gib": 10 ** 9},
               {"cpu_units": 4, "memory_gib": 8, "gpu_units": 1}, [4, 8]]
        for res in bad:
            with self.subTest(res=res):
                self.assertCode(errors.VALIDATION_FAILED, design_computer, self.reg, self.ctx, "X",
                                computer_attrs(self.eng.object_id, resource_requirements=res))

    def test_invalid_contract_version(self):
        self.assertCode(errors.UNSUPPORTED_CONTRACT_VERSION, design_computer, self.reg, self.ctx, "X",
                        computer_attrs(self.eng.object_id), contract_version="1.0")

    def test_duplicate_computer_identity(self):
        class Collide(IdFactory):
            def __init__(self):
                super().__init__(1)
                self.calls = 0

            def new(self, object_type):
                if object_type == "COMPUTER":
                    return "jvcs:computer:" + "c" * 32
                return super().new(object_type)
        reg = Registry(Collide())
        register_enterprise_types(reg)
        register_computer_types(reg)
        _, ctx = create_enterprise(reg, "A")
        design_computer(reg, ctx, "PC1", computer_attrs())
        self.assertCode(errors.DUPLICATE_IDENTITY, design_computer, reg, ctx, "PC2", computer_attrs())

    def test_orphan_department_reference(self):
        self.assertCode(errors.ORPHAN_REFERENCE, design_computer, self.reg, self.ctx, "X",
                        computer_attrs("jvcs:department:" + "e" * 32))
        # Typverwechslung: Unternehmens-ID als Abteilung
        self.assertCode(errors.ORPHAN_REFERENCE, design_computer, self.reg, self.ctx, "X",
                        computer_attrs("jvcs:department:" + self.ent.object_id.split(":")[2]))
        self.reg.archive(self.ctx, self.eng.object_id, 1)
        self.assertCode(errors.ORPHAN_REFERENCE, design_computer, self.reg, self.ctx, "X",
                        computer_attrs(self.eng.object_id))

    def test_enterprise_vs_department_computer_rules(self):
        c = design_computer(self.reg, self.ctx, "Ent PC",
                            computer_attrs(self.eng.object_id, computer_type="SYNTHETIC_ENTERPRISE_COMPUTER"))
        self.assertCode(errors.VALIDATION_FAILED, validate_computer, self.reg, self.ctx, c)

    def test_network_and_recovery_bounds(self):
        self.assertCode(errors.VALIDATION_FAILED, design_computer, self.reg, self.ctx, "X",
                        computer_attrs(self.eng.object_id, network_requirements="INTERNET"))
        self.assertCode(errors.VALIDATION_FAILED, design_computer, self.reg, self.ctx, "X",
                        computer_attrs(self.eng.object_id, recovery_contract={"strategy": "MAGIC"}))

    def test_wildcard_permission_rejected(self):
        for perm in ("*", "enterprise.*", "enterprise.objects.all"):
            with self.subTest(perm=perm):
                self.assertCode(errors.PERMISSION_ESCALATION, design_computer, self.reg, self.ctx, "X",
                                computer_attrs(self.eng.object_id, permission_requirements=[perm]))

    def test_unknown_attribute_rejected(self):
        self.assertCode(errors.VALIDATION_FAILED, design_computer, self.reg, self.ctx, "X",
                        computer_attrs(self.eng.object_id, runtime_status="RUNNING"))


class BlueprintTests(ComputerTestBase):
    def setUp(self):
        super().setUp()
        self.bp = blueprint(self.reg, self.ctx)

    def test_instance_copies_and_pins_blueprint(self):
        c = design_from_blueprint(self.reg, self.ctx, self.bp.object_id, "PC", department_id=self.eng.object_id)
        self.assertNotEqual(c.object_id, self.bp.object_id)
        self.assertEqual(c.attributes["blueprint_ref"]["blueprint_version"], 1)
        self.assertEqual(c.attributes["resource_requirements"]["cpu_units"], 4)
        rels = {(r.relation, r.target_id) for r in self.reg.relationships(self.ctx, c.object_id)}
        self.assertIn(("DERIVED_FROM", self.bp.object_id), rels)
        self.assertIn(("USES", c.object_id), rels)

    def test_blueprint_change_does_not_alter_instance(self):
        c = design_from_blueprint(self.reg, self.ctx, self.bp.object_id, "PC", department_id=self.eng.object_id)
        from jvcs.core.objects import thaw
        attrs = thaw(self.bp.attributes)
        attrs["resource_requirements"] = {"cpu_units": 8, "memory_gib": 16}
        self.reg.update(self.ctx, self.bp.object_id, 1, attributes=attrs)
        self.assertEqual(self.reg.resolve(self.ctx, c.object_id).attributes["resource_requirements"]["cpu_units"], 4)

    def test_instance_cannot_exceed_blueprint_permissions(self):
        for key, value in (("permission_requirements", ["department.objects.write"]),
                           ("capability_refs", ["enterprise.finance.approve"]),
                           ("computer_type", "SYNTHETIC_ENTERPRISE_COMPUTER")):
            with self.subTest(key=key):
                self.assertCode(errors.PERMISSION_ESCALATION, design_from_blueprint, self.reg, self.ctx,
                                self.bp.object_id, "PC", self.eng.object_id, {key: value})

    def test_unbinding_blueprint_to_escalate_rejected(self):
        c = design_from_blueprint(self.reg, self.ctx, self.bp.object_id, "PC", department_id=self.eng.object_id)
        from jvcs.core.objects import thaw
        attrs = thaw(c.attributes)
        del attrs["blueprint_ref"]
        attrs["permission_requirements"] = ["department.objects.read", "enterprise.finance.write"]
        self.assertCode(errors.PERMISSION_ESCALATION, self.reg.update, self.ctx, c.object_id, 1, attributes=attrs)
        other = blueprint(self.reg, self.ctx, name="Wide", permission_requirements=["enterprise.finance.write"])
        attrs = thaw(c.attributes)
        attrs["blueprint_ref"] = {"blueprint_id": other.object_id, "blueprint_version": 1}
        attrs["permission_requirements"] = ["enterprise.finance.write"]  # innerhalb der neuen Vorlage gueltig
        self.assertCode(errors.PERMISSION_ESCALATION, self.reg.update, self.ctx, c.object_id, 1, attributes=attrs)

    def test_blueprint_cannot_be_archived_while_used(self):
        design_from_blueprint(self.reg, self.ctx, self.bp.object_id, "PC", department_id=self.eng.object_id)
        self.assertCode(errors.DEPENDENT_OBJECTS, self.reg.archive, self.ctx, self.bp.object_id, 1)

    def test_blueprint_validation(self):
        self.assertCode(errors.UNKNOWN_COMPUTER_TYPE, blueprint, self.reg, self.ctx, name="B2",
                        computer_type="SYNTHETIC_TEAM_COMPUTER")
        self.assertCode(errors.VALIDATION_FAILED, blueprint, self.reg, self.ctx, name="B3", purpose="")
        self.assertCode(errors.PERMISSION_ESCALATION, blueprint, self.reg, self.ctx, name="B4",
                        permission_requirements=["*"])

    def test_foreign_blueprint_rejected(self):
        _, ctx_b = create_enterprise(self.reg, "Beta")
        self.assertCode(errors.OBJECT_NOT_RESOLVABLE, design_from_blueprint, self.reg, ctx_b,
                        self.bp.object_id, "PC")


class InspectorTests(ComputerTestBase):
    def test_inspection_contract(self):
        c = self.registered()
        view = inspect_computer(self.reg, self.ctx, c.object_id)
        self.assertEqual((view["contract"], view["contract_version"]), ("jvcs.computer_inspection", "0.1"))
        self.assertEqual(view["identity"]["available_versions"], [1, 2, 3])
        self.assertEqual(view["organization"]["department"]["name"], "Engineering")
        self.assertEqual(view["resources"]["declared"], {"cpu_units": 4, "memory_gib": 8})
        self.assertIsNone(view["resources"]["reserved"])
        self.assertIsNone(view["resources"]["provisioned"])
        self.assertEqual(view["permissions"]["granted"], [])
        self.assertTrue(view["validation"]["valid"])

    def test_not_provisioned_label(self):
        c = self.registered()
        view = inspect_computer(self.reg, self.ctx, c.object_id)
        self.assertFalse(view["runtime"]["provisioned"])
        self.assertIsNone(view["runtime"]["runtime_instance"])
        self.assertIn("NICHT BEREITGESTELLT", view["runtime"]["status_label"])
        self.assertEqual(view["runtime"]["execution_mode"], "DECLARATIVE_ONLY")
        self.assertNotIn("RUNNING", view["lifecycle"]["allowed_transitions"])
        self.assertNotIn("PROVISIONING", view["lifecycle"]["allowed_transitions"])

    def test_historical_version_inspection(self):
        c = self.registered()
        view = inspect_computer(self.reg, self.ctx, c.object_id, version=1)
        self.assertEqual(view["lifecycle"]["state"], "DRAFT")
        self.assertFalse(view["identity"]["is_latest_version"])
        self.assertIsNone(view["validation"]["valid"])

    def test_inspector_rejects_foreign_and_wrong_type(self):
        c = self.registered()
        _, ctx_b = create_enterprise(self.reg, "Beta")
        self.assertCode(errors.OBJECT_NOT_RESOLVABLE, inspect_computer, self.reg, ctx_b, c.object_id)
        self.assertCode(errors.OBJECT_NOT_RESOLVABLE, inspect_computer, self.reg, self.ctx, self.eng.object_id)


if __name__ == "__main__":
    unittest.main()
