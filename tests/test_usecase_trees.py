"""Run actual tree selection/guards with native Ansible and owned local roles.

The fixture roles read one local value instead of contacting AAP. Python checks
selection, refusal and skip outcomes; it adds no production helper/dependency.
Justification: ../README.md#catalog-subtree-checks.
"""

import copy
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]


class UseCaseTreeTests(unittest.TestCase):
    def run_tree(self, stage, selected="default", usecase_name="example"):
        runner = shutil.which("ansible-playbook")
        if not runner:
            self.skipTest("Existing ansible-playbook is required")
        source = yaml.safe_load((ROOT / f"playbooks/usecase-aap-{stage}.yml").read_text())
        play = copy.deepcopy(source[0])
        with tempfile.TemporaryDirectory(prefix="usecase-tree-test-") as temporary:
            directory = Path(temporary)
            repository = directory / "repository"
            repository.mkdir()
            for path, probe in ((f"aap-{stage}", "ordinary"),
                                (f"usecases/example/aap-{stage}", "selected")):
                tree = repository / path
                tree.mkdir(parents=True)
                (tree / "probe.yml").write_text(yaml.safe_dump({"fixture_tree_value": probe, "controller_projects": [{"name": "fixture_project"}]}))
            outside = directory / "outside"
            outside.mkdir()
            (repository / "outside-link").symlink_to(outside, target_is_directory=True)
            if selected == "absolute":
                selected = str(outside)
            usecase = {} if selected == "default" else {f"{stage}_dir": selected}
            play["vars"].update({"usecase_catalog": {usecase_name: usecase},
                                 "usecase_name": usecase_name,
                                 "usecase_target_aap_fqdn": "aap.example.invalid",
                                 "usecase_target_aap": "example",
                                 "vaulted_aap_instance_tokens": {"example": {"mcp": "fixture-only"}},
                                 "expected_value": "ordinary" if selected == "default" else "selected"})
            # Replace repository access and the separately tested lifecycle/label
            # effects. Actual selection, path guards and CoP role calls still run.
            play["tasks"][0] = {"name": "Use the owned local repository",
                                  "ansible.builtin.set_fact": {"usecase_scratch": {"path": str(repository)}}}

            lifecycle_boundary = directory / "lifecycle-boundary.yml"
            lifecycle_boundary.write_text(yaml.safe_dump([
                {"name": "Keep isolated lifecycle outputs explicit",
                 "ansible.builtin.set_fact": {"usecase_lifecycle_effective_variables": {},
                                               "usecase_lifecycle_present_plan": {"apply": []}}},
                {"name": "Leave lifecycle and labels to their own functional fixtures",
                 "ansible.builtin.debug": {"msg": "SELECTED_TREE_LIFECYCLE_BOUNDARY"}}]))

            def local_imports(tasks):
                for task in tasks:
                    for action in ("ansible.builtin.import_tasks", "ansible.builtin.include_tasks"):
                        selected_path = task.get(action)
                        if selected_path == "tasks/usecase-tree-validate.yml":
                            task[action] = str(ROOT / "playbooks/tasks/usecase-tree-validate.yml")
                        elif selected_path in {
                            "tasks/usecase-lifecycle-present-begin.yml",
                            "tasks/usecase-lifecycle-present-finish.yml",
                            "tasks/usecase-lifecycle-present-fail.yml",
                            "tasks/usecase-lifecycle-native-association.yml",
                            "tasks/aap-content-labels.yml",
                        }:
                            task[action] = str(lifecycle_boundary)
                    for section in ("block", "rescue", "always"):
                        local_imports(task.get(section, []))

            local_imports(play["tasks"])
            collection = directory / "collections/ansible_collections/infra"
            roles = {
                "aap_configuration_extended/roles/filetree_read/tasks/main.yml": [{
                    "name": "Read only the selected fixture subtree",
                    "ansible.builtin.include_vars": {"file": "{{ dir_orgs_vars }}/probe.yml"}}],
                "aap_configuration/roles/dispatch/tasks/main.yml": [{
                    "name": "Verify the actual selected fixture",
                    "ansible.builtin.assert": {"that": ["fixture_tree_value == expected_value"]}},
                    {"ansible.builtin.debug": {"msg": "SELECTED_TREE_APPLIED"}}],
            }
            for relative, tasks in roles.items():
                path = collection / relative
                path.parent.mkdir(parents=True)
                path.write_text(yaml.safe_dump(tasks))
            play["tasks"].append({"ansible.builtin.debug": {"msg": "TREE_STAGE_COMPLETE"}})
            playbook = directory / "fixture.yml"
            playbook.write_text(yaml.safe_dump([play]))
            environment = dict(os.environ, ANSIBLE_NOCOLOR="1",
                               ANSIBLE_LOCAL_TEMP=str(directory / "local"),
                               ANSIBLE_COLLECTIONS_PATH=str(directory / "collections"))
            result = subprocess.run([runner, "-i", "localhost,", str(playbook)], env=environment,
                                    capture_output=True, text=True, timeout=30)
            return result.returncode, result.stdout + result.stderr

    def test_existing_defaults_and_explicit_subtrees_read_only_the_selected_tree(self):
        for stage in ("content", "config"):
            for selected in ("default", f"usecases/example/aap-{stage}"):
                with self.subTest(stage=stage, selected=selected):
                    code, output = self.run_tree(stage, selected)
                    self.assertEqual(code, 0, output)
                    self.assertIn("SELECTED_TREE_APPLIED", output)
                    self.assertIn("TREE_STAGE_COMPLETE", output)

    def test_ad_content_import_finishes_without_running_runtime_readiness(self):
        code, output = self.run_tree("content", usecase_name="Active Directory")
        self.assertEqual(code, 0, output)
        self.assertIn("SELECTED_TREE_APPLIED", output)
        self.assertIn("TREE_STAGE_COMPLETE", output)

    def test_explicit_null_config_does_not_read_or_apply_the_existing_root_config(self):
        code, output = self.run_tree("config", None)
        self.assertEqual(code, 0, output)
        self.assertNotIn("SELECTED_TREE_APPLIED", output)
        self.assertIn("TREE_STAGE_COMPLETE", output)

    def test_invalid_or_escaping_roots_stop_before_read_or_apply(self):
        for stage in ("content", "config"):
            for selected in ("", "absolute", "../outside", "outside-link"):
                with self.subTest(stage=stage, selected=selected):
                    code, output = self.run_tree(stage, selected)
                    self.assertNotEqual(code, 0, output)
                    self.assertNotIn("SELECTED_TREE_APPLIED", output)
                    self.assertNotIn("TREE_STAGE_COMPLETE", output)


if __name__ == "__main__":
    unittest.main()
