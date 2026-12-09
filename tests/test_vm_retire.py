"""Offline regression checks for inventory names and retirement file selection.

Run inside the project's Ansible 2.20 execution environment. Expressions and
find filters come from the real playbooks; no host or API is contacted.
"""

from pathlib import Path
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


if __name__ == "__main__":
    unittest.main()
