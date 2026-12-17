"""Welle B: Unternehmensidentitaeten, Abteilungen, Objektaufloesung, Versionierung, Isolation."""
import unittest

from jvcs.core import errors
from jvcs.core.identity import IdFactory
from jvcs.core.registry import OrgContext, Registry
from jvcs.enterprise import create_department, create_enterprise, register_enterprise_types
from tests.helpers import registry


class EnterpriseTests(unittest.TestCase):
    def setUp(self):
        self.reg = registry()
        self.ent, self.ctx = create_enterprise(self.reg, "Alpha", "MANUFACTURING")

    def assertCode(self, code, fn, *args, **kwargs):
        with self.assertRaises(errors.JVCSError) as cm:
            fn(*args, **kwargs)
        self.assertEqual(cm.exception.code, code, cm.exception)
        return cm.exception

    # ---- positive
    def test_enterprise_is_own_organization(self):
        self.assertEqual(self.ent.organization_id, self.ent.object_id)
        self.assertEqual(self.ent.object_version, 1)
        self.assertEqual(self.ent.contract_version, "0.1")
        self.assertEqual(self.reg.resolve(self.ctx, self.ent.object_id), self.ent)

    def test_department_creation_and_assignment(self):
        dep = create_department(self.reg, self.ctx, "Engineering", "ENGINEERING")
        rels = self.reg.relationships(self.ctx, dep.object_id)
        self.assertEqual([(r.source_id, r.relation, r.target_id) for r in rels],
                         [(self.ent.object_id, "CONTAINS", dep.object_id)])

    def test_search_bounded_and_filtered(self):
        for kind in ("ENGINEERING", "FINANCE", "QUALITY"):
            create_department(self.reg, self.ctx, kind.title(), kind)
        self.assertEqual(len(self.reg.search(self.ctx, object_type="DEPARTMENT")), 3)
        self.assertEqual([o.name for o in self.reg.search(self.ctx, name_contains="fin")], ["Finance"])
        self.assertEqual(len(self.reg.search(self.ctx, object_type="DEPARTMENT", limit=2)), 2)
        for bad in (0, 501, True, "10"):
            self.assertCode(errors.LIMIT_EXCEEDED, self.reg.search, self.ctx, limit=bad)

    def test_versioning_keeps_history(self):
        dep = create_department(self.reg, self.ctx, "Engineering", "ENGINEERING")
        v2 = self.reg.update(self.ctx, dep.object_id, 1, attributes={
            "kind": "ENGINEERING", "enterprise_id": self.ent.object_id, "description": "neu"})
        self.assertEqual(v2.object_version, 2)
        self.assertEqual(v2.contract_version, dep.contract_version)  # Vertragsversion != Objektversion
        self.assertEqual(self.reg.resolve(self.ctx, dep.object_id, version=1), dep)
        self.assertEqual([v.object_version for v in self.reg.history(self.ctx, dep.object_id)], [1, 2])
        for bad in (0, 3, -1, True, "1", 1.0):
            with self.subTest(version=bad):
                self.assertCode(errors.OBJECT_NOT_RESOLVABLE, self.reg.resolve, self.ctx, dep.object_id,
                                version=bad)
        self.assertEqual(v2.provenance["previous_version"], 1)

    def test_archive_department(self):
        dep = create_department(self.reg, self.ctx, "Engineering", "ENGINEERING")
        arch = self.reg.archive(self.ctx, dep.object_id, 1)
        self.assertEqual(arch.lifecycle_state, "ARCHIVED")
        self.assertEqual(self.reg.search(self.ctx, object_type="DEPARTMENT"), ())
        self.assertEqual(len(self.reg.search(self.ctx, object_type="DEPARTMENT", include_archived=True)), 1)
        self.assertEqual(self.reg.relationships(self.ctx, dep.object_id), ())
        # Name wird nach Archivierung frei
        create_department(self.reg, self.ctx, "Engineering", "ENGINEERING")

    def test_archive_enterprise_requires_no_active_departments(self):
        create_department(self.reg, self.ctx, "Engineering", "ENGINEERING")
        self.assertCode(errors.DEPENDENT_OBJECTS, self.reg.archive, self.ctx, self.ent.object_id, 1)

    def test_returned_objects_cannot_alter_registry(self):
        dep = create_department(self.reg, self.ctx, "Engineering", "ENGINEERING")
        with self.assertRaises(TypeError):
            dep.attributes["kind"] = "FINANCE"
        with self.assertRaises(Exception):
            dep.name = "x"
        d = dep.to_dict()
        d["attributes"]["kind"] = "FINANCE"
        self.assertEqual(self.reg.resolve(self.ctx, dep.object_id).attr("kind"), "ENGINEERING")

    # ---- negative
    def test_duplicate_enterprise_identity(self):
        class Repeating(IdFactory):
            def new(self, object_type):
                return f"jvcs:{object_type.lower()}:" + "a" * 32
        reg = Registry(Repeating())
        register_enterprise_types(reg)
        create_enterprise(reg, "A")
        self.assertCode(errors.DUPLICATE_IDENTITY, create_enterprise, reg, "B")

    def test_id_factory_kind_mismatch(self):
        class Wrong(IdFactory):
            def new(self, object_type):
                return "jvcs:computer:" + "b" * 32
        reg = Registry(Wrong())
        register_enterprise_types(reg)
        self.assertCode(errors.INVALID_IDENTITY, create_enterprise, reg, "A")

    def test_non_synthetic_or_science_enterprise_rejected(self):
        self.assertCode(errors.VALIDATION_FAILED, self.reg.create_root, "ENTERPRISE", "Real",
                        {"synthetic": False}, "0.1")
        self.assertCode(errors.VALIDATION_FAILED, create_enterprise, self.reg, "Lab", "SCIENCE")

    def test_invalid_contract_version(self):
        self.assertCode(errors.UNSUPPORTED_CONTRACT_VERSION, create_enterprise, self.reg, "B",
                        contract_version="9.9")
        self.assertCode(errors.UNSUPPORTED_CONTRACT_VERSION, create_department, self.reg, self.ctx,
                        "X", "FINANCE", contract_version="0.2")

    def test_unknown_object_type(self):
        self.assertCode(errors.UNKNOWN_OBJECT_TYPE, self.reg.create, self.ctx, "TEAM", "T", {}, "0.1")
        self.assertCode(errors.UNKNOWN_OBJECT_TYPE, self.reg.create_root, "DEPARTMENT", "T", {}, "0.1")
        self.assertCode(errors.INVALID_TRANSITION, self.reg.create, self.ctx, "ENTERPRISE", "T",
                        {"synthetic": True}, "0.1")

    def test_invalid_department_assignment(self):
        self.assertCode(errors.VALIDATION_FAILED, create_department, self.reg, self.ctx, "X", "SCIENCE")
        other, _ = create_enterprise(self.reg, "Beta")
        self.assertCode(errors.VALIDATION_FAILED, self.reg.create, self.ctx, "DEPARTMENT", "X",
                        {"kind": "FINANCE", "enterprise_id": other.object_id}, "0.1")
        self.assertCode(errors.VALIDATION_FAILED, self.reg.create, self.ctx, "DEPARTMENT", "X",
                        {"kind": "FINANCE", "enterprise_id": "beta"}, "0.1")

    def test_reserved_attribute_keys_rejected(self):
        for key in ("organization_id", "object_id", "object_version", "lifecycle_state"):
            with self.subTest(key=key):
                self.assertCode(errors.VALIDATION_FAILED, self.reg.create, self.ctx, "DEPARTMENT", "X",
                                {"kind": "FINANCE", "enterprise_id": self.ent.object_id, key: "x"}, "0.1")

    def test_unknown_attributes_and_bad_names(self):
        self.assertCode(errors.VALIDATION_FAILED, self.reg.create, self.ctx, "DEPARTMENT", "X",
                        {"kind": "FINANCE", "enterprise_id": self.ent.object_id, "admin": True}, "0.1")
        for name in ("", "   ", None, "x" * 121):
            self.assertCode(errors.VALIDATION_FAILED, create_department, self.reg, self.ctx, name, "FINANCE")

    def test_duplicate_name_within_organization(self):
        create_department(self.reg, self.ctx, "Finance", "FINANCE")
        self.assertCode(errors.DUPLICATE_NAME, create_department, self.reg, self.ctx, "finance", "FINANCE")

    def test_version_conflict_and_archived_immutable(self):
        dep = create_department(self.reg, self.ctx, "Finance", "FINANCE")
        self.reg.update(self.ctx, dep.object_id, 1, name="Finance 2")
        self.assertCode(errors.VERSION_CONFLICT, self.reg.update, self.ctx, dep.object_id, 1, name="X")
        self.reg.archive(self.ctx, dep.object_id, 2)
        self.assertCode(errors.ARCHIVED_OBJECT, self.reg.update, self.ctx, dep.object_id, 3, name="Y")

    def test_invalid_transition(self):
        dep = create_department(self.reg, self.ctx, "Finance", "FINANCE")
        self.assertCode(errors.INVALID_TRANSITION, self.reg.transition, self.ctx, dep.object_id, 1, "RUNNING")
        self.reg.archive(self.ctx, dep.object_id, 1)
        self.assertCode(errors.ARCHIVED_OBJECT, self.reg.transition, self.ctx, dep.object_id, 2, "ACTIVE")

    def test_failed_write_changes_nothing(self):
        before = self.reg.search(self.ctx, include_archived=True)
        self.assertCode(errors.VALIDATION_FAILED, create_department, self.reg, self.ctx, "X", "NOPE")
        self.assertEqual(self.reg.search(self.ctx, include_archived=True), before)

    def test_transaction_rolls_back(self):
        with self.assertRaises(errors.JVCSError):
            with self.reg.transaction():
                create_department(self.reg, self.ctx, "Finance", "FINANCE")
                create_department(self.reg, self.ctx, "Bad", "NOPE")
        self.assertEqual(self.reg.search(self.ctx, object_type="DEPARTMENT"), ())
        create_department(self.reg, self.ctx, "Finance", "FINANCE")  # Name nicht blockiert


class IsolationTests(unittest.TestCase):
    def setUp(self):
        self.reg = registry()
        self.a, self.ctx_a = create_enterprise(self.reg, "Alpha")
        self.b, self.ctx_b = create_enterprise(self.reg, "Beta")
        self.dep_a = create_department(self.reg, self.ctx_a, "Finance", "FINANCE")
        self.dep_b = create_department(self.reg, self.ctx_b, "Finance", "FINANCE")

    def test_same_names_separate_identities(self):
        self.assertNotEqual(self.dep_a.object_id, self.dep_b.object_id)
        self.assertEqual(self.dep_a.name, self.dep_b.name)
        self.assertEqual(self.reg.search(self.ctx_a, name_contains="Finance"), (self.dep_a,))

    def test_foreign_resolution_indistinguishable_from_unknown(self):
        with self.assertRaises(errors.JVCSError) as foreign:
            self.reg.resolve(self.ctx_a, self.dep_b.object_id)
        with self.assertRaises(errors.JVCSError) as unknown:
            self.reg.resolve(self.ctx_a, "jvcs:department:" + "f" * 32)
        self.assertEqual(foreign.exception.code, errors.OBJECT_NOT_RESOLVABLE)
        self.assertEqual(str(foreign.exception), str(unknown.exception))

    def test_foreign_write_archive_history_inspect_rejected(self):
        for fn, args in [(self.reg.update, (self.ctx_a, self.dep_b.object_id, 1)),
                         (self.reg.archive, (self.ctx_a, self.dep_b.object_id, 1)),
                         (self.reg.history, (self.ctx_a, self.dep_b.object_id)),
                         (self.reg.inspect, (self.ctx_a, self.dep_b.object_id)),
                         (self.reg.relationships, (self.ctx_a, self.dep_b.object_id)),
                         (self.reg.validate, (self.ctx_a, self.dep_b.object_id)),
                         (self.reg.resolve, (self.ctx_a, self.b.object_id))]:
            with self.subTest(fn=fn.__name__), self.assertRaises(errors.JVCSError) as cm:
                fn(*args)
            self.assertEqual(cm.exception.code, errors.OBJECT_NOT_RESOLVABLE)
        self.assertEqual(self.reg.resolve(self.ctx_b, self.dep_b.object_id).object_version, 1)

    def test_forged_context_rejected(self):
        forged = OrgContext(self.b.object_id, "0" * 32)
        stolen_handle = OrgContext(self.b.object_id, self.ctx_a.handle)
        for ctx in (forged, stolen_handle, None, self.b.object_id):
            with self.subTest(ctx=ctx), self.assertRaises(errors.JVCSError) as cm:
                self.reg.resolve(ctx, self.dep_b.object_id)
            self.assertEqual(cm.exception.code, errors.INVALID_CONTEXT)

    def test_context_from_other_registry_rejected(self):
        other = registry(seed=1)
        _, ctx_other = create_enterprise(other, "Gamma")
        self.assertEqual(error_code(lambda: self.reg.search(ctx_other)), errors.INVALID_CONTEXT)

    def test_revoked_context_rejected(self):
        self.reg.revoke_context(self.ctx_a)
        self.assertEqual(error_code(lambda: self.reg.search(self.ctx_a)), errors.INVALID_CONTEXT)

    def test_manipulated_identity_kind_rejected(self):
        token = self.dep_a.object_id.split(":")[2]
        for manipulated in ("jvcs:computer:" + token, self.dep_a.object_id.upper(), self.dep_a.object_id + "0"):
            with self.subTest(m=manipulated), self.assertRaises(errors.JVCSError) as cm:
                self.reg.resolve(self.ctx_a, manipulated)
            self.assertIn(cm.exception.code, (errors.OBJECT_NOT_RESOLVABLE, errors.INVALID_IDENTITY))

    def test_relationship_views_isolated(self):
        ids_a = {r.target_id for r in self.reg.all_relationships(self.ctx_a)}
        self.assertEqual(ids_a, {self.dep_a.object_id})


def error_code(fn):
    try:
        fn()
    except errors.JVCSError as exc:
        return exc.code
    return None


if __name__ == "__main__":
    unittest.main()
