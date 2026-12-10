"""Run actual parameter loading and existing-VM selection through native Ansible.

Python owns temporary fixtures and checks files/process outcomes. No hypervisor
or guest operation runs. Rationale: ../README.md#explicit-rhel-vm-parameter-checks.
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
CANARY = "synthetic-rhsm-activation-canary"
ABSENT = object()


def parameters():
    return {
        "vms": [{"name": "fixture-guest", "ip": "192.0.2.12", "mac": "52:54:00:00:00:12",
                 "vcpus": 2, "memory_mib": 1024, "disk_size": "20G"}],
        "hypervisor_connection": {"ansible_host": "192.0.2.11", "ansible_user": "fixture",
                                  "ansible_connection": "local"},
        "guest_connection": {"ansible_user": "fixture", "ansible_port": 2222,
                             "ansible_ssh_common_args": "-o HostKeyAlias=fixture-guest"},
        "automation_user": "fixture", "automation_public_keys": ["ssh-ed25519 synthetic-fixture"],
        "domain": "example.invalid", "rhsm_org": "synthetic-org", "rhsm_activation_key": CANARY,
        "dir": "/owned-fixture-vms", "network": "fixture-network",
    }


class RhelVmParameterTests(unittest.TestCase):
    def run_native(self, supplied=ABSENT, existing=False, preexisting_hypervisor=False):
        runner = shutil.which("ansible-playbook")
        if not runner:
            self.skipTest("Existing ansible-playbook is required")
        source = yaml.safe_load((ROOT / "playbooks/vm-deploy-rhel.yml").read_text())
        with tempfile.TemporaryDirectory(prefix="rhel-parameters-") as temporary:
            directory = Path(temporary)
            key = directory / "caller-owned.key"
            key.write_text("synthetic-caller-owned-key\n")
            key.chmod(0o600)
            legacy = directory / "legacy.yml"
            # A skipped static import still registers a mapping without a path.
            # Reproduce that native behavior and use a real owned tempfile in legacy mode.
            legacy.write_text(yaml.safe_dump([
                {"ansible.builtin.tempfile": {"state": "file", "path": str(directory),
                                            "prefix": "legacy-owned-"},
                 "register": "usecase_vm_ssh_key", "no_log": True},
                {"ansible.builtin.set_fact": {"legacy_loader_seen": True}},
            ]))
            first = copy.deepcopy(source[0])
            first["vars"] = {"hosting_aap_hypervisor": "192.0.2.99"}
            if supplied is not ABSENT:
                supplied = copy.deepcopy(supplied)
                if isinstance(supplied, dict) and supplied.get("hypervisor_connection"):
                    supplied["hypervisor_connection"]["ansible_ssh_private_key_file"] = str(key)
                if isinstance(supplied, dict) and supplied.get("guest_connection"):
                    supplied["guest_connection"]["ansible_ssh_private_key_file"] = str(key)
                first["vars"]["rhel_vm_parameters"] = supplied
            for task in first["tasks"]:
                relative = task["ansible.builtin.import_tasks"]
                task["ansible.builtin.import_tasks"] = (
                    str(legacy) if relative.endswith("usecase-vms-load.yml")
                    else str(ROOT / "playbooks" / relative))
            if supplied is ABSENT:
                checks = ["legacy_loader_seen | default(false)", "rhel_vm_parameters is not defined"]
            else:
                checks = [
                    "legacy_loader_seen is not defined",
                    "hostvars['hypervisor'].ansible_host == rhel_vm_parameters.hypervisor_connection.ansible_host",
                    "hostvars['hypervisor'].ansible_host != hosting_aap_hypervisor",
                    "hostvars['hypervisor'].ansible_ssh_private_key_file == expected_key_file",
                    "hostvars['fixture-guest'].ansible_host == '192.0.2.12'",
                    "hostvars['fixture-guest'].ansible_user == 'fixture'",
                    "hostvars['fixture-guest'].ansible_port == 2222",
                    "hostvars['fixture-guest'].ansible_ssh_common_args == '-o HostKeyAlias=fixture-guest'",
                    "hostvars['fixture-guest'].ansible_ssh_private_key_file == expected_key_file",
                    "usecase_vms[0].os == 'rhel'", "usecase_vms[0].disk_size == '20G'",
                    "usecase_vm_domain == 'example.invalid'", "usecase_vm_automation_user == 'fixture'",
                    "vaulted_controller_credentials_red_hat_subscription_activation_key == expected_activation",
                    "usecase_vm_ssh_key is skipped", "usecase_vm_ssh_key.path is not defined",
                ]
            first["tasks"].append({"ansible.builtin.assert": {"that": checks},
                "vars": {"expected_key_file": str(key), "expected_activation": CANARY}, "no_log": True})
            if existing:
                role = yaml.safe_load((ROOT / "playbooks/roles/rhel_vm/tasks/main.yml").read_text())
                selected = {"Pick the VMs to create", "Publish the created VMs",
                            "Add the created VMs to the group rhel_vm_created"}
                first["vars"].update({"rhel_vm_defined": {"list_vms": ["fixture-guest"]},
                                       "rhel_vm_list": "{{ usecase_vms }}"})
                first["tasks"] += [copy.deepcopy(task) for task in role if task["name"] in selected]
                first["tasks"].append({"ansible.builtin.assert": {"that": [
                    "rhel_vm_new | length == 0", "rhel_vm_created | length == 0",
                    "groups.get('rhel_vm_created', []) | length == 0"]}})
            first["tasks"].append({"ansible.builtin.debug": {"msg": "PARAMETERS_READY"}})
            plays = [first]
            if supplied is not ABSENT and isinstance(supplied, dict) and supplied.get("vms"):
                # Execute only the new option assignments, never the provisioning role.
                options = copy.deepcopy(source[1])
                options["tasks"] = [task for task in options["tasks"] if "ansible.builtin.set_fact" in task]
                options["tasks"].append({"ansible.builtin.assert": {"that": [
                    "rhel_vm_dir == '/owned-fixture-vms'", "rhel_vm_network == 'fixture-network'"
                ]}, "no_log": True})
                plays.append(options)
            if existing:
                # Actual setup play has no created hosts, so no guest connection or
                # registration/update task may run for an existing VM.
                setup = copy.deepcopy(source[2])
                setup["tasks"][0]["ansible.builtin.include_role"]["name"] = str(ROOT / "playbooks/roles/rhel_vm")
                plays.append(setup)
            unexpected = directory / "unexpected-hypervisor-write"
            if preexisting_hypervisor:
                plays.append({"hosts": "hypervisor", "gather_facts": False,
                    "tasks": [{"ansible.builtin.copy": {
                        "content": "UNEXPECTED", "dest": str(unexpected), "mode": "0600"}}]})
            plays.append(copy.deepcopy(source[-1]))
            inventory = directory / "inventory.yml"
            hosts = {"localhost": {"ansible_connection": "local"}}
            if preexisting_hypervisor:
                hosts["hypervisor"] = {"ansible_connection": "local"}
            inventory.write_text(yaml.safe_dump({"all": {"hosts": hosts}}))
            playbook = directory / "fixture.yml"
            playbook.write_text(yaml.safe_dump(plays))
            environment = dict(os.environ, ANSIBLE_NOCOLOR="1",
                               ANSIBLE_LOCAL_TEMP=str(directory / "local"))
            result = subprocess.run([runner, "-i", str(inventory), str(playbook)], env=environment,
                                    capture_output=True, text=True, timeout=40)
            output = result.stdout + result.stderr
            self.assertNotIn(CANARY, output)
            self.assertFalse(unexpected.exists(), "Failed validation reached the pre-existing hypervisor play")
            self.assertEqual(key.read_text(), "synthetic-caller-owned-key\n")
            self.assertEqual(list(directory.glob("legacy-owned-*")), [],
                             "Legacy loader-owned temporary key was not removed")
            return result.returncode, output

    def test_explicit_target_is_independent_and_preserves_caller_connection_files(self):
        code, output = self.run_native(parameters())
        self.assertEqual(code, 0, output)
        self.assertIn("PARAMETERS_READY", output)

    def test_missing_hypervisor_fails_without_falling_back_to_catalog(self):
        values = parameters()
        del values["hypervisor_connection"]["ansible_host"]
        code, output = self.run_native(values)
        self.assertNotEqual(code, 0)
        self.assertNotIn("PARAMETERS_READY", output)

    def test_duplicate_vm_names_are_refused(self):
        values = parameters()
        values["vms"].append(copy.deepcopy(values["vms"][0]))
        code, output = self.run_native(values)
        self.assertNotEqual(code, 0)
        self.assertNotIn("PARAMETERS_READY", output)

    def test_malformed_explicit_input_does_not_select_legacy_mode(self):
        code, output = self.run_native(None, preexisting_hypervisor=True)
        self.assertNotEqual(code, 0)
        self.assertNotIn("PARAMETERS_READY", output)

    def test_existing_vm_selects_no_creation_or_first_boot_setup(self):
        code, output = self.run_native(parameters(), existing=True)
        self.assertEqual(code, 0, output)
        self.assertIn("PARAMETERS_READY", output)

    def test_absent_parameters_keep_legacy_catalog_selection(self):
        code, output = self.run_native()
        self.assertEqual(code, 0, output)
        self.assertIn("PARAMETERS_READY", output)


if __name__ == "__main__":
    unittest.main()
