"""Check real paired CaC ownership and references without contacting AAP.

Python/PyYAML inspects cross-tree natural keys, which syntax checks cannot
validate. No deployment helper is added. See ../README.md#base-boundary-checks.
"""

import importlib.util
import os
from pathlib import Path
import unittest

import yaml


class AapBaseBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        checkout = os.environ.get("AUTODEPLOY_TEST_PRIVATE_CHECKOUT")
        if not checkout:
            raise unittest.SkipTest("Set AUTODEPLOY_TEST_PRIVATE_CHECKOUT to the paired CaC")
        cls.root = Path(checkout)
        cls.base = cls.read_tree(cls.root / "aap-content/usecase-deployer")
        cls.optional = cls.read_tree(cls.root / "usecases/autodeploy/aap-content")

    @staticmethod
    def read_tree(root):
        result = {}
        for path in sorted(root.rglob("*.yaml")):
            # Inspect names/references only; keep Ansible !unsafe values inert.
            for key, values in yaml.load(path.read_text(), Loader=yaml.BaseLoader).items():
                if key.startswith("controller_"):
                    result.setdefault(key, []).extend(values)
        return result

    def test_optional_import_cannot_overwrite_base_execution_objects(self):
        for kind in ("controller_projects", "controller_inventories",
                     "controller_templates", "controller_workflows"):
            with self.subTest(kind=kind):
                base_keys = {(item.get("organization", "Default"), item["name"])
                             for item in self.base[kind]}
                optional_keys = {(item.get("organization", "Default"), item["name"])
                                 for item in self.optional[kind]}
                self.assertTrue(base_keys)
                self.assertTrue(optional_keys)
                self.assertFalse(base_keys & optional_keys)

    def test_all_base_jobs_use_shared_base_execution_objects(self):
        self.assertEqual([item["name"] for item in self.base["controller_projects"]], ["AAP Base"])
        self.assertEqual([item["name"] for item in self.base["controller_inventories"]], ["AAP Base"])
        self.assertNotIn("controller_inventory_sources", self.base)
        templates = {item["name"]: item for item in self.base["controller_templates"]}
        required = {"Deploy UseCases to AAP", "Deploy UseCase AAP infra",
                    "Deploy UseCase AAP config", "Deploy UseCase AAP content",
                    "AutoDeploy - Deploy RHEL VMs", "AutoDeploy - Deploy Windows VMs",
                    "AutoDeploy - Shutdown VMs", "AutoDeploy - Retire VMs",
                    "AutoDeploy - Deploy TRA-dev"}
        self.assertTrue(required <= templates.keys())
        for item in templates.values():
            with self.subTest(template=item["name"]):
                self.assertEqual(item["project"], "AAP Base")
                self.assertEqual(item["inventory"], "AAP Base")
        questions = templates["Deploy UseCases to AAP"]["survey_spec"]["spec"]
        choices = next(item["choices"] for item in questions if item["variable"] == "usecase_names")
        workflow_names = {item["name"] for item in self.base["controller_workflows"]}
        for choice in choices:
            self.assertIn("Deploy UseCase " + choice, workflow_names)
        self.assertIn("AutoDeploy", choices)

    def test_actual_lifecycle_policy_compiles_and_keeps_base_execution_identities(self):
        policy = yaml.safe_load((self.root / "aap-content/usecase-deployer/usecase_lifecycle.yml").read_text())
        source = Path(__file__).resolve().parents[1] / "playbooks/filter_plugins/usecase_lifecycle.py"
        spec = importlib.util.spec_from_file_location("paired_lifecycle", source)
        model = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(model)
        self.assertEqual(model.usecase_lifecycle_compile(policy), [])
        for kind in ("controller_projects", "controller_inventories"):
            declared = {entry["identity"]["name"] for entry in policy["usecase_shared_resources"]
                        if entry["variable"] == kind and "base" in entry["shared_by"]}
            self.assertEqual(declared, {entry["name"] for entry in self.base[kind]})
            self.assertFalse(declared & {entry["name"] for entry in self.optional[kind]})

    def test_full_autodeploy_keeps_its_own_runtime_bindings(self):
        self.assertEqual({item["name"] for item in self.optional["controller_projects"]},
                         {"AutoDeploy", "AutoDeploy CaC"})
        self.assertEqual([item["name"] for item in self.optional["controller_inventories"]], ["AutoDeploy"])
        for item in self.optional["controller_templates"]:
            with self.subTest(template=item["name"]):
                self.assertEqual(item["project"], "AutoDeploy")
                self.assertEqual(item["inventory"], "AutoDeploy")
        self.assertEqual(len(self.optional["controller_templates"]), 18)
        self.assertEqual(len(self.optional["controller_workflows"]), 2)
        for item in self.optional["controller_workflows"]:
            self.assertEqual(item["inventory"], "AutoDeploy")
        source, = self.optional["controller_inventory_sources"]
        self.assertEqual(source["inventory"], "AutoDeploy")
        self.assertEqual(source["source_project"], "AutoDeploy CaC")
        catalog = yaml.safe_load((self.root / "aap-content/usecase-deployer/usecase_catalog.yml").read_text())
        entry = catalog["usecase_catalog"]["AutoDeploy"]
        self.assertEqual(entry["content_dir"], "usecases/autodeploy/aap-content")
        self.assertIsNone(entry["config_dir"])
        self.assertNotIn("infra_playbook", entry)


if __name__ == "__main__":
    unittest.main()
