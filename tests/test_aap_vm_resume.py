"""Exercise the actual guarded resume path and shared setup-group selection.

Only the domain XML retrieval is replaced by an owned fixture; identity queries,
guards and group selection run through native Ansible. No guest operation runs.
Rationale: ../README.md#aap-vm-address-checks.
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
NAME = "fixture-aap-v99"
MAC = "52:54:00:00:00:10"
UUID = "00000000-0000-4000-8000-000000000099"
OTHER_UUID = "00000000-0000-4000-8000-000000000098"
ABSENT = object()


def domain_xml(uuid=UUID, mac=MAC, disk="/owned-fixture/fixture-aap-v99.qcow2"):
    return (f"<domain><name>{NAME}</name><uuid>{uuid}</uuid><devices>"
            f"<disk device='disk'><source file='{disk}'/></disk>"
            f"<interface type='network'><source network='fixture-network'/>"
            f"<mac address='{mac}'/></interface></devices></domain>")


class AapVmResumeTests(unittest.TestCase):
    def run_native(self, resume=ABSENT, existing=True, xml=None, reservation_name=NAME,
                   expected_uuid=UUID):
        runner = shutil.which("ansible-playbook")
        self.assertIsNotNone(runner, "The existing target Ansible runtime is required")
        source = yaml.safe_load((ROOT / "playbooks/31-aap-vm-create.yml").read_text())[0]
        role = yaml.safe_load((ROOT / "playbooks/roles/rhel_vm/tasks/main.yml").read_text())
        variables = copy.deepcopy(source["vars"])
        variables.update({
            "vm_name": NAME, "vm_mac": MAC, "vm_fqdn": "aap.example.invalid",
            "vm_dir": "/owned-fixture", "vm_image": "/owned-fixture/base.qcow2",
            "vm_vcpus": 2, "vm_memory_mib": 1024, "vm_disk_size": "20G",
            "vm_network": "fixture-network", "aap_installer_bundle": "/owned-fixture/bundle.tar.gz",
            "aap_installer_sources_dir": "/owned-fixture/install",
            "vm_network_hosts": {"matches": [{"host": {"name": reservation_name,
                "mac": MAC, "ip": "192.0.2.10"}}]},
            "net_internal": {"aap_address_range": {"start": "192.0.2.10", "end": "192.0.2.12"}},
            "rhel_vm_defined": {"list_vms": [NAME] if existing else []},
            "rhel_vm_list": "{{ [aap_vm_profile] }}",
        })
        if resume is not ABSENT:
            variables["aap_vm_resume_setup"] = resume
        if expected_uuid is not ABSENT:
            variables["aap_vm_resume_expected_uuid"] = expected_uuid
        selected = {task.get("name"): task for task in source["tasks"]}
        guard = copy.deepcopy(selected["Validate the existing AAP VM before resuming setup"])
        for index, task in enumerate(guard["block"]):
            if task["name"] == "Read the selected existing AAP domain":
                guard["block"][index] = {"name": task["name"], "ansible.builtin.set_fact": {
                    "aap_vm_resume_domain": {"get_xml": xml or domain_xml()}}}
        role_selection = {"Pick the VMs to create", "Publish the created VMs",
                          "Add the created VMs to the group rhel_vm_created"}
        tasks = [copy.deepcopy(selected["Require an explicit boolean setup-resume option"]), guard]
        tasks += [copy.deepcopy(task) for task in role if task["name"] in role_selection]
        tasks += [copy.deepcopy(selected["Add only the selected existing AAP VM to the setup group"]),
                  {"ansible.builtin.assert": {"that": [
                      "groups.get('rhel_vm_created', []) == expected_setup_hosts",
                      "rhel_vm_new | length == expected_new_count"]}}]
        variables.update({"expected_setup_hosts": [NAME] if resume is True or not existing else [],
                          "expected_new_count": 0 if existing else 1})
        setup = {"hosts": "rhel_vm_created", "gather_facts": False, "tasks": [
            {"ansible.builtin.assert": {"that": [
                "rhel_vm.name == '" + NAME + "'", "rhel_vm.disk_size == '20G'",
                "rhel_vm.mac == '" + MAC + "'"]}},
            {"ansible.builtin.debug": {"msg": "SETUP_SELECTED_ONCE"}}]}
        plays = [{"hosts": "localhost", "connection": "local", "gather_facts": False,
                  "become": False, "vars": variables, "tasks": tasks}, setup]
        with tempfile.TemporaryDirectory(prefix="aap-resume-") as temporary:
            directory = Path(temporary)
            playbook = directory / "fixture.yml"
            playbook.write_text(yaml.safe_dump(plays))
            environment = dict(os.environ, ANSIBLE_NOCOLOR="1",
                               ANSIBLE_LOCAL_TEMP=str(directory / "local"))
            result = subprocess.run([runner, "-i", "localhost,", str(playbook)], env=environment,
                                    capture_output=True, text=True, timeout=30)
            output = result.stdout + result.stderr
            self.assertNotIn("couldn't resolve module/action", output)
            return result.returncode, output

    def test_default_existing_guest_does_not_select_setup(self):
        code, output = self.run_native()
        self.assertEqual(code, 0, output)
        self.assertNotIn("SETUP_SELECTED_ONCE", output)

    def test_explicit_selected_existing_guest_resumes_shared_setup(self):
        code, output = self.run_native(resume=True)
        self.assertEqual(code, 0, output)
        self.assertEqual(output.count('"msg": "SETUP_SELECTED_ONCE"'), 1, output)

    def test_new_guest_is_not_added_to_setup_twice(self):
        code, output = self.run_native(existing=False)
        self.assertEqual(code, 0, output)
        self.assertEqual(output.count('"msg": "SETUP_SELECTED_ONCE"'), 1, output)

    def test_identity_mismatches_are_refused_before_setup(self):
        for changed in [{"xml": domain_xml(uuid=OTHER_UUID)},
                        {"xml": domain_xml(mac="52:54:00:00:00:20")},
                        {"xml": domain_xml(disk="/owned-fixture/unrelated.qcow2")},
                        {"reservation_name": "unrelated"}]:
            with self.subTest(changed=changed):
                code, output = self.run_native(resume=True, **changed)
                self.assertNotEqual(code, 0, output)
                self.assertIn("TASK [Require the selected domain UUID, disk, MAC and reservation]", output)
                self.assertNotIn("SETUP_SELECTED_ONCE", output)

    def test_resume_requires_the_launch_bound_expected_uuid(self):
        code, output = self.run_native(resume=True, expected_uuid=ABSENT)
        self.assertNotEqual(code, 0, output)
        self.assertNotIn("SETUP_SELECTED_ONCE", output)

    def test_nonboolean_resume_input_is_refused(self):
        code, output = self.run_native(resume="false")
        self.assertNotEqual(code, 0, output)
        self.assertNotIn("SETUP_SELECTED_ONCE", output)


if __name__ == "__main__":
    unittest.main()
