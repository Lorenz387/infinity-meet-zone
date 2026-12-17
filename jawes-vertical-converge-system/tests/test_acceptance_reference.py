"""Abnahme nach Abschnitt 62 (nur Schritte der Wellen A-C) und Referenzunternehmen (58, 59, 61)."""
import copy
import json
import tempfile
import unittest

from jvcs.computer import inspect_computer
from jvcs.core import errors
from jvcs.declarative import apply_declaration, load_declaration
from jvcs.core.registry import OrgContext
from tests.helpers import LOGISTICS, MANUFACTURING, registry


class ReferenceAcceptance(unittest.TestCase):
    def setUp(self):
        self.reg = registry()
        self.man, self.ctx_m, self.om = load_declaration(self.reg, MANUFACTURING)
        self.log, self.ctx_l, self.ol = load_declaration(self.reg, LOGISTICS)

    def test_steps_1_to_4_enterprise_and_departments(self):
        self.assertEqual(self.man.name, "Converge Manufacturing Reference")
        deps = self.reg.search(self.ctx_m, object_type="DEPARTMENT")
        self.assertEqual(sorted(d.attr("kind") for d in deps),
                         ["ENGINEERING", "FINANCE", "LOGISTICS", "MANAGEMENT", "PRODUCTION", "QUALITY"])
        contains = [r for r in self.reg.all_relationships(self.ctx_m) if r.relation == "CONTAINS"]
        self.assertEqual({r.target_id for r in contains}, {d.object_id for d in deps})
        self.assertTrue(all(r.source_id == self.man.object_id for r in contains))

    def test_steps_5_to_7_four_registered_computers(self):
        computers = self.reg.search(self.ctx_m, object_type="COMPUTER")
        self.assertEqual(sorted(c.name for c in computers),
                         ["Engineering Department Computer", "Enterprise Computer",
                          "Finance Department Computer", "Production Department Computer"])
        self.assertTrue(all(c.lifecycle_state == "REGISTERED" for c in computers))
        self.assertEqual(len({c.object_id for c in computers}), 4)
        for key, dep in (("pc-a-engineering", "engineering"), ("pc-b-production", "production"),
                         ("pc-c-finance", "finance")):
            self.assertEqual(self.om[key].attr("department_id"), self.om[dep].object_id)
        self.assertIsNone(self.om["pc-enterprise"].attr("department_id"))

    def test_steps_8_9_inspector_and_declared_resources(self):
        declared = {k: inspect_computer(self.reg, self.ctx_m, self.om[k].object_id)["resources"]["declared"]
                    for k in ("pc-a-engineering", "pc-b-production", "pc-c-finance")}
        self.assertEqual(declared["pc-a-engineering"], {"cpu_units": 4, "memory_gib": 8})
        self.assertEqual(declared["pc-b-production"], {"cpu_units": 6, "memory_gib": 12})
        self.assertEqual(declared["pc-c-finance"], {"cpu_units": 4, "memory_gib": 8})
        # Abschnitt 60: Summe der Anforderungen A+B+C (nur Aufsummierung, keine Planung - Welle D)
        self.assertEqual(sum(d["cpu_units"] for d in declared.values()), 14)
        self.assertEqual(sum(d["memory_gib"] for d in declared.values()), 28)

    def test_steps_13_14_versioning_and_history(self):
        pc = self.om["pc-a-engineering"]
        from jvcs.core.objects import thaw
        attrs = thaw(pc.attributes)
        attrs["description"] = "Version 2 der Definition"
        new = self.reg.update(self.ctx_m, pc.object_id, pc.object_version, attributes=attrs)
        view = inspect_computer(self.reg, self.ctx_m, pc.object_id, version=pc.object_version)
        self.assertEqual(view["identity"]["object_version"], pc.object_version)
        self.assertNotIn("description", self.reg.resolve(self.ctx_m, pc.object_id, version=pc.object_version).attributes)
        self.assertEqual(new.object_version, pc.object_version + 1)

    def test_steps_15_16_same_named_computer_separate(self):
        a, b = self.om["pc-c-finance"], self.ol["pc-finance"]
        self.assertEqual(a.name, b.name)
        self.assertNotEqual(a.object_id, b.object_id)
        self.assertNotEqual(a.organization_id, b.organization_id)
        self.assertEqual(self.om["finance"].name, self.ol["finance"].name)
        # gleichnamig, aber andere Anforderungen: keine Rechteuebernahme
        self.assertNotEqual(set(a.attr("permission_requirements")), {"department.objects.read", "department.objects.write"})

    def test_steps_17_18_foreign_and_manipulated_rejected(self):
        with self.assertRaises(errors.JVCSError) as cm:
            self.reg.resolve(self.ctx_l, self.om["pc-c-finance"].object_id)
        self.assertEqual(cm.exception.code, errors.OBJECT_NOT_RESOLVABLE)
        forged = OrgContext(self.man.object_id, self.ctx_l.handle)
        with self.assertRaises(errors.JVCSError) as cm:
            self.reg.resolve(forged, self.om["pc-c-finance"].object_id)
        self.assertEqual(cm.exception.code, errors.INVALID_CONTEXT)
        # Fremde Abteilung als Zuordnung fuer eigenen Computer
        from jvcs.computer import design_computer
        from tests.helpers import computer_attrs
        with self.assertRaises(errors.JVCSError) as cm:
            design_computer(self.reg, self.ctx_l, "Spy", computer_attrs(self.om["engineering"].object_id))
        self.assertEqual(cm.exception.code, errors.ORPHAN_REFERENCE)

    def test_step_25_not_provisioned(self):
        for obj in list(self.om.values()) + list(self.ol.values()):
            if obj.object_type != "COMPUTER":
                continue
            ctx = self.ctx_m if obj.organization_id == self.man.object_id else self.ctx_l
            view = inspect_computer(self.reg, ctx, obj.object_id)
            self.assertFalse(view["runtime"]["provisioned"])
            self.assertNotEqual(view["lifecycle"]["state"], "RUNNING")

    def test_deterministic_reproduction(self):
        other = registry()
        man2, _, om2 = load_declaration(other, MANUFACTURING)
        self.assertEqual(man2.object_id, self.man.object_id)
        self.assertEqual({k: v.object_id for k, v in om2.items()}, {k: v.object_id for k, v in self.om.items()})


class DeclarationNegativeTests(unittest.TestCase):
    def setUp(self):
        self.reg = registry()
        with open(MANUFACTURING, encoding="utf-8") as fh:
            self.data = json.load(fh)

    def assertDeclarationFails(self, data, code):
        before = len(self.reg._history)
        with self.assertRaises(errors.JVCSError) as cm:
            apply_declaration(self.reg, data)
        self.assertEqual(cm.exception.code, code, cm.exception)
        self.assertEqual(len(self.reg._history), before, "Teilanwendung trotz Fehler")

    def test_unknown_fields_and_contract(self):
        d = copy.deepcopy(self.data); d["admin"] = True
        self.assertDeclarationFails(d, errors.INVALID_DECLARATION)
        d = copy.deepcopy(self.data); d["contract_version"] = "0.9"
        self.assertDeclarationFails(d, errors.UNSUPPORTED_CONTRACT_VERSION)

    def test_orphan_and_duplicate_local_keys(self):
        d = copy.deepcopy(self.data); d["computers"][1]["department"] = "nope"
        self.assertDeclarationFails(d, errors.INVALID_DECLARATION)
        d = copy.deepcopy(self.data); d["departments"][1]["key"] = d["departments"][0]["key"]
        self.assertDeclarationFails(d, errors.INVALID_DECLARATION)

    def test_semantic_error_rolls_back_everything(self):
        d = copy.deepcopy(self.data)
        d["computers"][-1]["attributes"]["resource_requirements"] = {"cpu_units": -1, "memory_gib": 8}
        self.assertDeclarationFails(d, errors.VALIDATION_FAILED)
        d = copy.deepcopy(self.data); d["computers"][0]["target_state"] = "RUNNING"
        self.assertDeclarationFails(d, errors.INVALID_DECLARATION)

    def test_corrupt_file(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as fh:
            fh.write('{"declaration_contract": "jvcs.enterprise_declaration", ')
        with self.assertRaises(errors.JVCSError) as cm:
            load_declaration(self.reg, fh.name)
        self.assertEqual(cm.exception.code, errors.INVALID_DECLARATION)


if __name__ == "__main__":
    unittest.main()
