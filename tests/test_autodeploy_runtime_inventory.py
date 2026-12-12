"""Run the actual shared runtime-inventory reader with native Ansible.

Python supplies owned local YAML and selects the two production tasks so no
repository download, secret loading or host connection runs. It is a test-only
harness; justification: ../README.md#inventory-runtime-input-checks.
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
SUCCESS = "INVENTORY_RUNTIME_INPUTS_VERIFIED"


class AutoDeployRuntimeInventoryTests(unittest.TestCase):
    def run_reader(self, inventory_exists=True):
        runner = shutil.which("ansible-playbook")
        if not runner:
            self.skipTest("Existing ansible-playbook is required")
        production = yaml.safe_load(
            (ROOT / "playbooks/tasks/usecase-vms-load.yml").read_text())
        names = ("Load the AutoDeploy inventory file",
                 "Pick the shared values of the AutoDeploy inventory")
        reader = [copy.deepcopy(next(task for task in production
                                     if task.get("name") == name)) for name in names]
        with tempfile.TemporaryDirectory(prefix="autodeploy-inventory-test-") as temporary:
            work = Path(temporary)
            if inventory_exists:
                inventory = work / "usecases/example/inventory/hosts.yml"
                inventory.parent.mkdir(parents=True)
                inventory.write_text(yaml.safe_dump({"all": {"vars": {
                    "net_internal": {"address": "192.0.2.10", "domain": "demo.invalid"},
                    "host_ssh_internal_port": 2222,
                    "host_automation_user": "demo-agent",
                    "host_authorized_keys": {"demo-agent": ["fixture-public-key"]},
                    # Other stages use expressions unavailable to this consumer.
                    "unrelated_job_value": "{{ absent_in_this_consumer }}",
                }}}))
            play = {
                "name": "Verify only the existing runtime inventory reader",
                "hosts": "localhost", "connection": "local", "gather_facts": False,
                "vars": {"cac_scratch": {"path": str(work)}, "cac_usecase": "example"},
                "tasks": reader + [
                    {"name": "Require every unchanged shared runtime value",
                     "ansible.builtin.assert": {"that": [
                         "usecase_vm_hypervisor == '192.0.2.10'",
                         "usecase_vm_hypervisor_port == 2222",
                         "usecase_vm_domain == 'demo.invalid'",
                         "usecase_vm_automation_user == 'demo-agent'",
                         "usecase_vm_automation_keys == ['fixture-public-key']",
                     ]}},
                    {"name": "Report the completed local reader check",
                     "ansible.builtin.debug": {"msg": SUCCESS}},
                ],
            }
            path = work / "reader.yml"
            path.write_text(yaml.safe_dump([play], sort_keys=False))
            result = subprocess.run(
                [runner, "-i", "localhost,", str(path)],
                env={**os.environ, "ANSIBLE_LOCAL_TEMP": str(work / "ansible-tmp"),
                     "ANSIBLE_NOCOLOR": "1"},
                capture_output=True, text=True, timeout=30, check=False)
            return result.returncode, result.stdout + result.stderr

    def test_canonical_inventory_preserves_shared_values_and_lazy_templates(self):
        code, output = self.run_reader()
        self.assertEqual(code, 0, output)
        self.assertIn(SUCCESS, output)

    def test_missing_canonical_inventory_fails_without_success(self):
        code, output = self.run_reader(inventory_exists=False)
        self.assertNotEqual(code, 0, output)
        self.assertNotIn(SUCCESS, output)


if __name__ == "__main__":
    unittest.main()
