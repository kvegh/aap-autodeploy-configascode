"""Offline regression checks for inventory names and retirement file selection.

Run inside the project's Ansible 2.20 execution environment. Expressions and
find filters come from the real playbooks; no host or API is contacted.
"""

import copy
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import yaml
from ansible.modules.find import pfilter
from ansible.parsing.dataloader import DataLoader
from ansible.template import Templar, trust_as_template


PROJECT_ROOT = Path(__file__).resolve().parents[1]
STAGES = (
    "stage-1-OS-install",
    "stage-2-basics-repos",
    "stage-3-external-repo-fill",
    "stage-4-internal-repo-import",
    "stage-5-patch-level-cutoff-set",
    "stage-6-OS-patched",
    "stage-7-apps-baseline",
    "stage-8-apps-upgraded",
)


class RetirementSelectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        plays = yaml.safe_load((PROJECT_ROOT / "playbooks/vm-retire.yml").read_text())
        inventory_play = next(
            play for play in plays if "usecase_vm_host_names" in play.get("vars", {})
        )
        cls.host_expression = inventory_play["vars"]["usecase_vm_host_names"]
        tasks = yaml.safe_load(
            (PROJECT_ROOT / "playbooks/roles/libvirt_vm/tasks/retire.yml").read_text()
        )
        host_tasks = yaml.safe_load(
            (PROJECT_ROOT / "playbooks/tasks/usecase-vms-load.yml").read_text()
        )
        cls.windows_host_expression = next(
            task["ansible.builtin.add_host"]["ansible_host"] for task in host_tasks
            if task.get("name") == "Add the Windows VMs"
        )
        cls.find_arguments = next(
            task["ansible.builtin.find"] for task in tasks if "ansible.builtin.find" in task
        )

    @staticmethod
    def render(expression, variables):
        templar = Templar(loader=DataLoader(), variables=variables)
        return templar.template(trust_as_template(expression))

    def host_names(self, vms):
        return self.render(
            self.host_expression,
            {"usecase_vms": vms, "usecase_vm_domain": "example.internal"},
        )

    def selected_files(self, vms, filenames):
        patterns = self.render(
            self.find_arguments["patterns"], {"libvirt_vm_list": vms}
        )
        return {
            name
            for name in filenames
            if pfilter(name, patterns, [], self.find_arguments.get("use_regex", False))
        }

    def test_windows_connection_accepts_the_existing_flat_profile(self):
        self.assertEqual(self.render(self.windows_host_expression,
                                    {"item": {"ip": "192.0.2.10"}}), "192.0.2.10")

    def test_windows_connection_uses_the_first_declared_nic(self):
        item = {"nics": [{"ip": "192.0.2.11"}, {"ip": "192.0.2.12"}],
                "ip": "192.0.2.99"}
        self.assertEqual(self.render(self.windows_host_expression, {"item": item}),
                         "192.0.2.11")

    def test_selected_vm_alias_is_included(self):
        names = self.host_names([{"name": "worker-v1", "inventory_alias": "worker"}])
        self.assertEqual(
            names, ["worker-v1", "worker-v1.example.internal", "worker"]
        )

    def test_undeclared_aliases_are_not_inferred(self):
        self.assertEqual(
            self.host_names([{"name": "worker-v1"}]),
            ["worker-v1", "worker-v1.example.internal"],
        )

    def test_alias_deduplication_preserves_case(self):
        names = self.host_names(
            [
                {"name": "worker-a", "inventory_alias": "worker-a"},
                {"name": "worker-b", "inventory_alias": "Worker-A"},
            ]
        )
        self.assertEqual(names.count("worker-a"), 1)
        self.assertIn("Worker-A", names)
        self.assertNotIn("unselected", names)

    def test_all_supported_windows_stage_files_are_selected(self):
        vms = [{"name": "demo", "os": "windows"}]
        files = {"demo.qcow2"} | {
            f"demo-{stage}.{extension}"
            for stage in STAGES
            for extension in ("qcow2", "nvram")
        }
        self.assertEqual(self.selected_files(vms, files), files)

    def test_unrelated_disks_snapshots_and_backups_are_preserved(self):
        files = {
            "demo-other.qcow2",
            "demo-other-stage-1-OS-install.qcow2",
            "base-image.qcow2",
            "demo-stage-1-OS-install.qcow2.bak",
            "demo-stage-1-OS-install.log",
            "demo-stage-9-future.qcow2",
            "demo.qcow2.bak",
        }
        self.assertEqual(
            self.selected_files([{"name": "demo", "os": "windows"}], files), set()
        )

    def test_linux_cleanup_only_selects_its_exact_disk(self):
        files = {"demo.qcow2", "demo-other.qcow2", "demo-stage-1-OS-install.qcow2"}
        self.assertEqual(
            self.selected_files([{"name": "demo", "os": "rhel"}], files),
            {"demo.qcow2"},
        )

    def test_vm_name_regex_characters_are_literal(self):
        files = {"demo.vm.qcow2", "demoxvm.qcow2", "demo.vm-extra.qcow2"}
        self.assertEqual(
            self.selected_files([{"name": "demo.vm", "os": "windows"}], files),
            {"demo.vm.qcow2"},
        )

    def test_empty_selection_and_repeated_cleanup_preserve_remaining_files(self):
        files = {"demo.qcow2", "demo-stage-1-OS-install.nvram", "other.qcow2"}
        self.assertEqual(self.selected_files([], files), set())
        vms = [{"name": "demo", "os": "windows"}]
        remaining = files - self.selected_files(vms, files)
        self.assertEqual(remaining, {"other.qcow2"})
        self.assertEqual(self.selected_files(vms, remaining), set())


class InfraVariableLoadingTests(unittest.TestCase):
    """Use native include_vars to verify documentation does not break VM loading."""

    def load_infra(self, valid_yaml=True):
        runner = shutil.which("ansible-playbook")
        self.assertIsNotNone(runner, "The existing target Ansible runtime is required")
        tasks = yaml.safe_load(
            (PROJECT_ROOT / "playbooks/tasks/usecase-vms-load.yml").read_text()
        )
        load_task = copy.deepcopy(next(
            task for task in tasks
            if task.get("name") == "Load the use case's infra configuration"
        ))
        with tempfile.TemporaryDirectory(prefix="vm-infra-loading-") as temporary:
            directory = Path(temporary)
            infra = directory / "aap-infra"
            infra.mkdir()
            (infra / "README.md").write_text("Documentation: [not YAML")
            (infra / "notes.txt").write_text("Notes: [not YAML")
            (infra / "vms.yml").write_text(
                "fixture_vm_name: demo\n" if valid_yaml else "broken: [unterminated\n"
            )
            playbook = directory / "load.yml"
            playbook.write_text(yaml.safe_dump([{
                "name": "Load the actual VM infra variable task",
                "hosts": "localhost", "connection": "local", "gather_facts": False,
                "vars": {"usecase_scratch": {"path": str(directory)}},
                "tasks": [load_task, {
                    "name": "Require the selected YAML value",
                    "ansible.builtin.assert": {"that": "fixture_vm_name == 'demo'"},
                }],
            }]))
            environment = dict(os.environ, ANSIBLE_NOCOLOR="1",
                               ANSIBLE_LOCAL_TEMP=str(directory / "local"))
            result = subprocess.run([runner, "-i", "localhost,", str(playbook)],
                                    env=environment, capture_output=True,
                                    text=True, timeout=30)
            return result.returncode, result.stdout + result.stderr

    def test_unreachable_guest_skips_unregister_and_continues_cleanup(self):
        runner = shutil.which("ansible-playbook")
        self.assertIsNotNone(runner, "The existing target Ansible runtime is required")
        plays = yaml.safe_load((PROJECT_ROOT / "playbooks/vm-retire.yml").read_text())
        play = copy.deepcopy(next(
            play for play in plays if play["hosts"] == "usecase_vms_rhel"
        ))
        # Replace only the certified role boundary with a marker that must not run.
        play["tasks"][-1] = {"name": "Reject an unreachable role invocation",
                               "ansible.builtin.fail": {"msg": "UNREGISTER_ROLE_ENTERED"}}
        with tempfile.TemporaryDirectory(prefix="vm-unreachable-") as temporary:
            directory = Path(temporary)
            inventory = directory / "inventory.yml"
            inventory.write_text(yaml.safe_dump({"all": {"children": {
                "usecase_vms_rhel": {"hosts": {"offline-guest": {
                    "ansible_connection": "ssh", "ansible_host": "127.0.0.1",
                    "ansible_port": 1,
                    "ansible_ssh_common_args": "-o ConnectTimeout=1 -o BatchMode=yes",
                }}},
            }, "hosts": {"localhost": {"ansible_connection": "local",
                "usecase_vms": [{"name": "offline-guest", "register": True}]}}}}))
            playbook = directory / "retire.yml"
            playbook.write_text(yaml.safe_dump([play, {
                "name": "Continue the retirement cleanup after the unreachable guest",
                "hosts": "localhost", "connection": "local", "gather_facts": False,
                "tasks": [{"name": "Record continued cleanup",
                           "ansible.builtin.debug": {"msg": "RETIREMENT_CLEANUP_CONTINUES"}}],
            }]))
            environment = dict(os.environ, ANSIBLE_NOCOLOR="1",
                               ANSIBLE_LOCAL_TEMP=str(directory / "local"))
            result = subprocess.run([runner, "-i", str(inventory), str(playbook)],
                                    env=environment, capture_output=True,
                                    text=True, timeout=30)
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, output)
            self.assertIn("RETIREMENT_CLEANUP_CONTINUES", output)
            self.assertNotIn("UNREGISTER_ROLE_ENTERED", output)

    def test_documentation_is_ignored_and_yaml_values_are_loaded(self):
        code, output = self.load_infra()
        self.assertEqual(code, 0, output)

    def test_malformed_yaml_still_fails(self):
        code, output = self.load_infra(valid_yaml=False)
        self.assertNotEqual(code, 0, output)


if __name__ == "__main__":
    unittest.main()
