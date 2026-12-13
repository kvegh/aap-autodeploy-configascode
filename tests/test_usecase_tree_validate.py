"""Run actual tree and loaded-resource guards with native local Ansible.

Fixtures contain only owned temporary files and never contact AAP. The loaded
resource check is selected from the production present task file so these tests
do not need unrelated state credentials or replace the guard with a mock.
"""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
TASKS = ROOT / "playbooks/tasks"


class UseCaseTreeValidationTests(unittest.TestCase):
    def run_guard(self, variant="valid", phase="content", resources=None):
        runner = shutil.which("ansible-playbook")
        if not runner:
            self.skipTest("Existing ansible-playbook is required")
        with tempfile.TemporaryDirectory(prefix="usecase-tree-guard-") as temporary:
            directory = Path(temporary)
            repository = directory / "repository"
            repository.mkdir()
            selected = repository / "selected"
            selected.mkdir()
            outside = directory / "outside"
            outside.mkdir()
            (outside / "outside.yml").write_text("controller_projects: []\n")
            selected_path = "selected"
            if variant == "valid":
                nested = selected / "Default/controller_projects.d"
                nested.mkdir(parents=True)
                (nested / "project.yaml").write_text("controller_projects:\n  - name: fixture_project\n")
            elif variant == "missing":
                selected.rmdir()
            elif variant == "plain-file":
                selected.rmdir()
                selected.write_text("controller_projects: []\n")
            elif variant == "non-yaml":
                (selected / "README.md").write_text("No resource input.\n")
            elif variant == "linked-input":
                (selected / "linked.yml").symlink_to(outside / "outside.yml")
            elif variant == "linked-directory":
                (selected / "linked").symlink_to(outside, target_is_directory=True)
            elif variant == "escape":
                selected_path = "../outside"
            elif variant == "absolute":
                selected_path = str(outside)
            elif variant == "linked-root":
                selected.rmdir()
                selected.symlink_to(outside, target_is_directory=True)
            elif variant == "null":
                selected_path = None
            elif variant != "empty":
                raise ValueError(variant)

            steps = [{
                "ansible.builtin.include_tasks": str(TASKS / "usecase-tree-validate.yml"),
                # The catalog's explicit null boundary skips the complete phase.
                "when": "fixture_selection is not none",
            }]
            if resources is not None:
                present = yaml.safe_load((TASKS / "usecase-lifecycle-present-begin.yml").read_text())
                steps += [next(task for task in present if task.get("name") ==
                               "Require loaded resources for a declared configuration or content phase")]
            steps += [{"ansible.builtin.debug": {"msg": "SELECTED_TREE_GUARDS_PASSED"}}]
            play = directory / "play.yml"
            play.write_text(yaml.safe_dump([{
                "hosts": "localhost", "connection": "local", "gather_facts": False,
                "vars": {
                    "usecase_scratch": {"path": str(repository)},
                    "usecase_tree_path": selected_path,
                    "usecase_tree": str(repository / selected_path) if selected_path else str(selected),
                    "fixture_selection": selected_path,
                    "usecase_lifecycle_phase": phase,
                    "usecase_lifecycle_input_variables": resources,
                }, "tasks": steps,
            }]))
            environment = dict(os.environ, ANSIBLE_NOCOLOR="1",
                               ANSIBLE_LOCAL_TEMP=str(directory / "local"),
                               ANSIBLE_REMOTE_TEMP=str(directory / "remote"))
            result = subprocess.run([runner, "-i", "localhost,", str(play)],
                                    env=environment, capture_output=True, text=True, timeout=30)
            return result.returncode, result.stdout + result.stderr

    def assert_refused(self, variant, **arguments):
        code, output = self.run_guard(variant, **arguments)
        self.assertNotEqual(code, 0, output)
        self.assertNotIn("SELECTED_TREE_GUARDS_PASSED", output)

    def test_existing_selected_tree_accepts_nested_regular_yaml(self):
        code, output = self.run_guard(resources={"controller_projects": [{"name": "fixture_project"}]})
        self.assertEqual(code, 0, output)
        self.assertIn("SELECTED_TREE_GUARDS_PASSED", output)

    def test_declared_missing_or_non_directory_tree_is_refused(self):
        for variant in ("missing", "plain-file"):
            with self.subTest(variant=variant):
                self.assert_refused(variant)

    def test_empty_tree_and_unrelated_files_are_refused(self):
        for variant in ("empty", "non-yaml"):
            with self.subTest(variant=variant):
                self.assert_refused(variant)

    def test_linked_inputs_do_not_supply_selected_yaml(self):
        for variant in ("linked-input", "linked-directory"):
            with self.subTest(variant=variant):
                self.assert_refused(variant)

    def test_absolute_escaping_and_linked_roots_are_refused(self):
        for variant in ("absolute", "escape", "linked-root"):
            with self.subTest(variant=variant):
                self.assert_refused(variant)

    def test_explicit_null_selection_keeps_the_phase_skip_boundary(self):
        code, output = self.run_guard("null")
        self.assertEqual(code, 0, output)
        self.assertIn("SELECTED_TREE_GUARDS_PASSED", output)

    def test_empty_loaded_content_and_configuration_are_refused(self):
        for phase in ("content", "config"):
            with self.subTest(phase=phase):
                self.assert_refused("valid", phase=phase, resources={})

    def test_explicit_empty_infra_mapping_remains_valid(self):
        code, output = self.run_guard(phase="infra", resources={})
        self.assertEqual(code, 0, output)
        self.assertIn("SELECTED_TREE_GUARDS_PASSED", output)


if __name__ == "__main__":
    unittest.main()
