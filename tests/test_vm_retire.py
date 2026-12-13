"""Offline regression checks for inventory names and retirement file selection.

Run inside the project's Ansible 2.20 execution environment. Expressions and
find filters come from the real playbooks; no host or API is contacted.
"""

import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import yaml
from ansible.modules.find import pfilter
from ansible.parsing.dataloader import DataLoader
from ansible.template import Templar, trust_as_template


PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROVIDER_UUID = "aaaaaaaa-1111-4222-8333-444444444444"

# Only provider read boundaries are replaced. Unexpected commands, domains or
# absent snapshot metadata fail instead of being interpreted as an empty result.
READ_MODULE = r'''
from ansible.module_utils.basic import AnsibleModule
import json, os
from pathlib import Path
module = AnsibleModule(argument_spec=dict(command=dict(type='str'), name=dict(type='str'),
    state=dict(type='str'), flags=dict(type='list',elements='str')), supports_check_mode=True)
path = Path(os.environ['LIBVIRT_VM_READ_FIXTURE'])
data = json.loads(path.read_text())
command, name = module.params['command'], module.params['name']
network_module = NETWORK_MODULE
try:
    if module.params['state'] or module.params['flags']:
        raise ValueError('Mutation refused')
    if network_module and command == 'list_nets' and name is None:
        result = {'list_nets': list(data['networks'])}
    elif network_module and command == 'get_xml' and name in data['networks']:
        result = {'get_xml': data['networks'][name]}
    elif not network_module and command == 'list_vms' and name is None:
        result = {'list_vms': list(data['domains'])}
    elif not network_module and command == 'get_xml' and name in data['domains']:
        result = {'get_xml': data['domains'][name]['live']}
    else:
        raise ValueError('Unexpected provider read')
    data['calls'].append({'tool': 'virt_net' if network_module else 'virt', 'command': command, 'name': name})
    path.write_text(json.dumps(data))
except (KeyError, ValueError, TypeError) as error:
    module.fail_json(msg='Strict fixture refused an unexpected or incomplete provider read: '+str(error))
module.exit_json(changed=False, **result)
'''

READ_TOOLS = r'''
import json, os, sys
from pathlib import Path
path = Path(os.environ['LIBVIRT_VM_READ_FIXTURE'])
data = json.loads(path.read_text())
arguments = sys.argv[1:]
tool = Path(sys.argv[0]).name
try:
    if tool == 'qemu-img':
        if len(arguments) != 5 or arguments[:4] != ['info','--output=json','--backing-chain','--force-share']:
            raise ValueError('Only exact native read-only image info is allowed')
        output = json.dumps(data['chains'][arguments[4]])
    else:
        if arguments[:2] != ['--connect','qemu:///system']:
            raise ValueError('Unexpected provider connection')
        selected = arguments[2:]
        if selected == ['capabilities']:
            output = data['capabilities']
        elif len(selected) == 3 and selected[:2] == ['dumpxml','--inactive']:
            output = data['domains'][selected[2]]['persistent']
        elif len(selected) == 3 and selected[:2] == ['snapshot-list','--name']:
            output = '\n'.join(data['snapshots'][selected[2]])
        elif len(selected) == 3 and selected[0] == 'snapshot-dumpxml':
            output = data['snapshots'][selected[1]][selected[2]]
        else:
            raise ValueError('Unexpected native command')
    data['calls'].append({'tool': tool, 'argv': arguments})
    path.write_text(json.dumps(data))
    print(output)
except (KeyError, ValueError, TypeError) as error:
    raise SystemExit('Strict fixture refused an unexpected or incomplete native read: '+str(error))
'''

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


class DeploymentRetirementTests(unittest.TestCase):
    """Exercise the receipt guard with native templating and read-only fixtures."""

    @classmethod
    def setUpClass(cls):
        cls.plays = yaml.safe_load((PROJECT_ROOT / "playbooks/vm-retire.yml").read_text())
        cls.loader = yaml.safe_load((PROJECT_ROOT / "playbooks/tasks/usecase-vms-load.yml").read_text())
        cls.preflight = yaml.safe_load(
            (PROJECT_ROOT / "playbooks/roles/libvirt_vm/tasks/retire-preflight.yml").read_text()
        )[0]

    @staticmethod
    def receipt():
        return {"created_by_deploy_usecase": True, "name": "deployment-guest",
                "os": "rhel", "ip": "192.0.2.10",
                "uuid": "11111111-2222-3333-4444-555555555555",
                "provider_uuid": PROVIDER_UUID,
                "disks": ["/opt/vms/deployment-guest.qcow2"],
                "nics": [{"network": "internal", "mac": "52:54:00:11:22:33", "ip": "192.0.2.10"}],
                "inventory_hosts": [{"inventory_id": 4, "host_id": 9,
                                     "name": "deployment-guest"}]}

    @staticmethod
    def render(expression, variables):
        templar = Templar(loader=DataLoader(), variables=variables)
        return templar.template(trust_as_template(expression))

    def test_receipt_selection_excludes_runtime_and_preexisting_catalog_vms(self):
        selection = next(task["ansible.builtin.set_fact"]["usecase_vms"]
                         for task in self.loader if task["name"] == "Pick the chosen VMs")
        all_vms = [{"name": name} for name in
                   ["deployment-guest", "runtime-tra", "preexisting-guest"]]
        selected = self.render(selection, {"usecase_vms_all": all_vms,
            "usecase_vm_names": "all", "usecase_vm_names_list": ["all"],
            "usecase_retire_deployment_only": True,
            "usecase_retire_receipt": [self.receipt()]})
        self.assertEqual(selected, [{"name": "deployment-guest"}])
        self.assertEqual(self.render(selection, {"usecase_vms_all": all_vms,
            "usecase_vm_names": "all", "usecase_vm_names_list": ["all"],
            "usecase_retire_deployment_only": True, "usecase_retire_receipt": []}), [])

    def test_same_vm_name_with_changed_uuid_or_disks_is_refused(self):
        task = next(task for task in self.preflight["block"]
                    if task["name"] == "Verify all current domain UUIDs and exact disk sets")
        receipt = self.receipt()
        xml = ("<domain><name>deployment-guest</name><uuid>" + receipt["uuid"] +
               "</uuid><devices><disk type='file' device='disk'>"
               "<source file='/opt/vms/deployment-guest.qcow2'/></disk>"
               "<interface type='network'><mac address='52:54:00:11:22:33'/>"
               "<source network='internal'/></interface></devices></domain>")
        variables = dict(self.preflight["vars"], item={"item": receipt, "get_xml": xml})
        for condition in task["ansible.builtin.assert"]["that"]:
            self.assertTrue(self.render("{{ " + condition + " }}", variables), condition)
        variables["item"]["get_xml"] = xml.replace(receipt["uuid"],
                                                  "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee")
        self.assertFalse(self.render("{{ " + task["ansible.builtin.assert"]["that"][0] + " }}", variables))
        variables["item"]["get_xml"] = xml.replace("deployment-guest.qcow2", "different.qcow2")
        self.assertFalse(self.render("{{ " + task["ansible.builtin.assert"]["that"][1] + " }}", variables))

    def test_edited_guest_address_cannot_be_used_for_unregister(self):
        task = next(task for task in self.loader if task["name"] ==
                    "Require the selected guest connection to match its creation receipt")
        variables = {"item": {"name": "deployment-guest", "os": "rhel", "ip": "192.0.2.99"},
                     "usecase_vm_receipt": self.receipt()}
        checks = [self.render("{{ " + condition + " }}", variables)
                  for condition in task["ansible.builtin.assert"]["that"]]
        self.assertIn(False, checks)

    def test_changed_inventory_identity_is_refused(self):
        task = next(task for task in self.plays[0]["tasks"]
                    if task["name"] == "Verify the recorded AAP host still has the same inventory and name")
        item = {"receipt": self.receipt()["inventory_hosts"][0],
                "current": [{"id": 9, "inventory": 99, "name": "deployment-guest"}]}
        checks = [self.render("{{ " + condition + " }}", {"item": item})
                  for condition in task["ansible.builtin.assert"]["that"]]
        self.assertIn(False, checks)
        item["current"] = []
        self.assertTrue(all(self.render("{{ " + condition + " }}", {"item": item})
                            for condition in task["ansible.builtin.assert"]["that"]))

    def test_deployment_disk_cleanup_never_expands_a_filename_pattern(self):
        tasks = yaml.safe_load((PROJECT_ROOT / "playbooks/roles/libvirt_vm/tasks/retire.yml").read_text())
        deletion = next(task for task in tasks if task["name"] == "Delete the VM files")
        receipt_files = [{"path": "/opt/vms/deployment-guest.qcow2"}]
        selected = self.render(deletion["loop"], {"libvirt_vm_deployment_only": True,
                                                "libvirt_vm_receipt_files": receipt_files})
        self.assertEqual(selected, receipt_files)
        self.assertNotIn("runtime-tra.qcow2", str(selected))
        self.assertNotIn("deployment-guest-stage-1-OS-install.qcow2", str(selected))

    def native_preflight(self, changed_uuid=False, orphan=False, tagged=False,
                         verify_absent=False, fully_gone=False, nvram_mode='',
                         nvram_source=False, persistent_nvram_changed=False):
        runner = shutil.which("ansible-playbook")
        self.assertIsNotNone(runner, "The existing target Ansible runtime is required")
        with tempfile.TemporaryDirectory(prefix="deployment-retire-preflight-") as temporary:
            directory = Path(temporary)
            disk = directory / "deployment-guest.qcow2"
            disk.write_text("fixture")
            receipt = self.receipt()
            receipt["disks"] = [str(disk)]
            receipt["inventory_hosts"] = []
            nvram = directory / 'deployment-guest.nvram'
            nvram_xml = ''
            if nvram_mode:
                if nvram_mode == 'symlink':
                    target = directory / 'unrelated-firmware.fd'
                    target.write_text('unrelated fixture')
                    nvram.symlink_to(target)
                elif nvram_mode == 'directory':
                    nvram.mkdir()
                else:
                    nvram.write_text('firmware fixture')
                if nvram_mode != 'unrecorded':
                    receipt['nvram'] = str(nvram)
                selected_nvram = str(nvram) + '.changed' if nvram_mode == 'changed' else str(nvram)
                nvram_xml = ("<nvram type='file'><source file='" + selected_nvram + "'/></nvram>"
                             if nvram_source else '<nvram>' + selected_nvram + '</nvram>')
            uuid = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee" if changed_uuid else receipt["uuid"]
            xml = ("<domain><name>deployment-guest</name><uuid>" + uuid +
                   "</uuid><os>" + nvram_xml + "</os><devices><disk type='file' device='disk'><source file='" +
                   str(disk) + "'/></disk><interface type='network'>"
                   "<mac address='52:54:00:11:22:33'/><source network='internal'/>"
                   "</interface></devices></domain>")
            missing_domain = orphan or fully_gone or nvram_mode == "orphan"
            defined = [] if missing_domain else [receipt["name"]]
            persistent_xml = xml.replace(str(nvram), str(nvram) + ".persistent-changed") if persistent_nvram_changed else xml
            if fully_gone or nvram_mode == "orphan":
                disk.unlink()
            if fully_gone and nvram_mode:
                nvram.unlink()
            network_xml = ("<network><ip><dhcp>" + ("" if fully_gone or nvram_mode == "orphan" else
                           "<host mac='52:54:00:11:22:33' ip='192.0.2.10'/>") + "</dhcp></ip></network>")
            evidence = {
                "capabilities": "<capabilities><host><uuid>" + PROVIDER_UUID + "</uuid></host></capabilities>",
                "domains": {} if missing_domain else {receipt["name"]: {"live": xml, "persistent": persistent_xml}},
                # Explicit observations of no snapshots for each defined domain.
                "snapshots": {name: {} for name in defined},
                "chains": {}, "networks": {"internal": network_xml}, "calls": [],
            }
            fixture_file = directory / "provider-reads.json"
            fixture_file.write_text(json.dumps(evidence))
            fixture_file.chmod(0o600)
            modules = directory / "collections/ansible_collections/community/libvirt/plugins/modules"
            modules.mkdir(parents=True)
            for name in ("virt", "virt_net"):
                (modules / (name + ".py")).write_text(READ_MODULE.replace("NETWORK_MODULE", str(name == "virt_net")))
            tools = directory / "bin"
            tools.mkdir()
            for name in ("virsh", "qemu-img"):
                executable = tools / name
                executable.write_text("#!" + sys.executable + "\n" + READ_TOOLS)
                executable.chmod(0o700)
            role = directory / "roles/libvirt_vm/tasks"
            role.mkdir(parents=True)
            # Keep all imports and assertions intact, including native XML,
            # snapshot/storage proof and actual filesystem stat/find checks.
            for source in (PROJECT_ROOT / "playbooks/roles/libvirt_vm/tasks").glob("retire*.yml"):
                shutil.copyfile(source, role / source.name)
            variables = {"libvirt_vm_deployment_only": True,
                "libvirt_vm_retire_receipt": [receipt], "libvirt_vm_list": [{"name": receipt["name"]}],
                "usecase_retire_deployment_only": True, "usecase_retire_receipt": [receipt],
                "usecase_retire_verify_absent": verify_absent,
                "libvirt_vm_verify_absent": verify_absent,
                "aap_configuration_secure_logging": False}
            if tagged:
                preflight_play = copy.deepcopy(self.plays[1])
                preflight_play["hosts"] = "localhost"
                preflight_play["become"] = False
                preflight_play["connection"] = "local"
                preflight_play["vars"] = variables
                # The actual play passes receipt selection from localhost hostvars.
                variables["usecase_vms"] = [{"name": receipt["name"]}]
                preflight_play["pre_tasks"] = [{"name": "Publish loader selection as actual host facts",
                    "ansible.builtin.set_fact": {"usecase_vms": variables["usecase_vms"]}}]
                preflight_play["tasks"].append({"name": "Mark preflight completion",
                    "ansible.builtin.debug": {"msg": "DEPLOYMENT_PREFLIGHT_PASSED"}})
            else:
                preflight_play = {"name": "Validate before any guest changes", "hosts": "localhost",
                    "connection": "local", "gather_facts": False, "any_errors_fatal": True,
                    "vars": variables,
                    "tasks": [{"ansible.builtin.include_role": {"name": "libvirt_vm", "tasks_from": "retire-preflight"}},
                        {"name": "Mark preflight completion",
                         "ansible.builtin.debug": {"msg": "DEPLOYMENT_PREFLIGHT_PASSED"}}]}
            playbook = directory / "preflight.yml"
            playbook.write_text(yaml.safe_dump([preflight_play, {
                "name": "Represent the later guest mutation boundary", "hosts": "localhost",
                "connection": "local", "gather_facts": False,
                "tasks": [{"name": "Reject any mutation in tagged or failed preflight",
                    "ansible.builtin.debug": {"msg": "GUEST_MUTATION_BOUNDARY_ENTERED"}}],
            }], sort_keys=False))
            command = [runner, "-i", "localhost,", str(playbook)]
            if tagged:
                command += ["--tags", "usecase_retire_preflight"]
            collection_paths = str(directory / "collections") + os.pathsep + os.environ.get("ANSIBLE_COLLECTIONS_PATH", "")
            environment = dict(os.environ, ANSIBLE_NOCOLOR="1",
                               ANSIBLE_LOCAL_TEMP=str(directory / "local"),
                               ANSIBLE_REMOTE_TEMP=str(directory / "remote"),
                               ANSIBLE_COLLECTIONS_PATH=collection_paths,
                               ANSIBLE_COLLECTIONS_PATHS=collection_paths,
                               LIBVIRT_VM_READ_FIXTURE=str(fixture_file),
                               PATH=str(tools) + os.pathsep + os.environ["PATH"])
            result = subprocess.run(command, env=environment, capture_output=True,
                                    text=True, timeout=60)
            if result.returncode == 0:
                calls = json.loads(fixture_file.read_text())["calls"]
                self.assertIn({"tool": "virsh", "argv": ["--connect", "qemu:///system", "capabilities"]}, calls)
                for name in defined:
                    self.assertIn({"tool": "virsh", "argv": ["--connect", "qemu:///system", "dumpxml", "--inactive", name]}, calls)
                    self.assertIn({"tool": "virsh", "argv": ["--connect", "qemu:///system", "snapshot-list", "--name", name]}, calls)
            return result.returncode, result.stdout + result.stderr

    def test_exact_recorded_uefi_nvram_is_accepted_in_live_and_persistent_xml(self):
        code, output = self.native_preflight(tagged=True, nvram_mode='uefi')
        self.assertEqual(code, 0, output)
        self.assertIn('DEPLOYMENT_PREFLIGHT_PASSED', output)
        self.assertNotIn('GUEST_MUTATION_BOUNDARY_ENTERED', output)

    def test_file_backed_nvram_source_is_accepted(self):
        code, output = self.native_preflight(tagged=True, nvram_mode='uefi', nvram_source=True)
        self.assertEqual(code, 0, output)
        self.assertIn('DEPLOYMENT_PREFLIGHT_PASSED', output)

    def test_changed_or_unrecorded_nvram_paths_are_rejected(self):
        for mode in ['changed', 'unrecorded']:
            with self.subTest(mode=mode):
                code, output = self.native_preflight(nvram_mode=mode)
                self.assertNotEqual(code, 0, output)
                self.assertNotIn('GUEST_MUTATION_BOUNDARY_ENTERED', output)
                self.assertIn('NVRAM path differs', output)

    def test_persistent_nvram_change_cannot_hide_behind_matching_live_xml(self):
        code, output = self.native_preflight(nvram_mode='uefi', persistent_nvram_changed=True)
        self.assertNotEqual(code, 0, output)
        self.assertNotIn('GUEST_MUTATION_BOUNDARY_ENTERED', output)
        self.assertIn('NVRAM path differs', output)

    def test_symlink_or_directory_nvram_is_rejected(self):
        for mode in ['symlink', 'directory']:
            with self.subTest(mode=mode):
                code, output = self.native_preflight(nvram_mode=mode)
                self.assertNotEqual(code, 0, output)
                self.assertNotIn('GUEST_MUTATION_BOUNDARY_ENTERED', output)
                self.assertIn('NVRAM file is replaced', output)

    def test_orphan_nvram_cannot_be_claimed_retired(self):
        code, output = self.native_preflight(tagged=True, verify_absent=True, nvram_mode='orphan')
        self.assertNotEqual(code, 0, output)
        self.assertNotIn('DEPLOYMENT_PREFLIGHT_PASSED', output)
        self.assertIn('NVRAM file is replaced, missing or orphaned', output)

    def test_final_absence_requires_recorded_uefi_file_to_be_gone(self):
        code, output = self.native_preflight(tagged=True, verify_absent=True,
                                             fully_gone=True, nvram_mode='uefi')
        self.assertEqual(code, 0, output)
        self.assertIn('DEPLOYMENT_PREFLIGHT_PASSED', output)

    def test_non_file_backed_nvram_is_not_treated_as_a_recorded_file(self):
        task = next(task for task in self.preflight['block']
                    if task['name'] == 'Verify all current domain UUIDs and exact disk sets')
        receipt = dict(self.receipt(), nvram='/opt/vms/deployment-guest.nvram')
        xml_examples = [
            "<domain><os><nvram type='block'><source dev='/dev/foreign-device'/></nvram></os></domain>",
            "<domain><os><nvram type='block'>/opt/vms/deployment-guest.nvram</nvram></os></domain>",
        ]
        condition = task['ansible.builtin.assert']['that'][3]
        for xml in xml_examples:
            with self.subTest(xml=xml):
                self.assertFalse(self.render('{{ ' + condition + ' }}',
                    dict(self.preflight['vars'], item={'item': receipt, 'get_xml': xml})))

    def test_nvram_receipt_path_rejects_traversal_and_control_characters(self):
        task = next(task for task in self.preflight['block']
                    if task['name'] == 'Validate optional recorded NVRAM paths without guessing a firmware file')
        for path in ['relative.nvram', '/', '/opt/vms/../foreign.nvram', '/opt/vms/file\n.nvram']:
            with self.subTest(path=repr(path)):
                variables = {'item': dict(self.receipt(), nvram=path),
                             'libvirt_vm_retire_receipt': [self.receipt()]}
                checks = [self.render('{{ ' + condition + ' }}', variables)
                          for condition in task['ansible.builtin.assert']['that']]
                self.assertIn(False, checks)

    def test_nvram_is_removed_only_by_native_undefine_flag(self):
        tasks = yaml.safe_load((PROJECT_ROOT / 'playbooks/roles/libvirt_vm/tasks/retire.yml').read_text())
        undefine = next(task['community.libvirt.virt'] for task in tasks
                        if task.get('community.libvirt.virt', {}).get('command') == 'undefine')
        self.assertIn('nvram', undefine['flags'])
        file_selection = next(task for task in self.preflight['block']
                              if task['name'] == 'Keep only exact recorded disk paths for deletion')
        self.assertIn("map(attribute='disks')", file_selection['loop'])
        self.assertNotIn('nvram', file_selection['loop'])

    def test_changed_uuid_stops_before_later_guest_mutations(self):
        code, output = self.native_preflight(changed_uuid=True)
        self.assertNotEqual(code, 0, output)
        self.assertNotIn("GUEST_MUTATION_BOUNDARY_ENTERED", output)
        self.assertNotIn("DEPLOYMENT_PREFLIGHT_PASSED", output)
        self.assertIn("UUID differs", output)

    def test_orphan_disk_is_not_deleted_or_claimed_retired(self):
        code, output = self.native_preflight(orphan=True)
        self.assertNotEqual(code, 0, output)
        self.assertIn("explicit reconciliation is required", output)
        self.assertNotIn("GUEST_MUTATION_BOUNDARY_ENTERED", output)

    def test_final_absence_check_refuses_a_remaining_vm(self):
        code, output = self.native_preflight(tagged=True, verify_absent=True)
        self.assertNotEqual(code, 0, output)
        self.assertIn("retirement is not complete", output)
        self.assertNotIn("GUEST_MUTATION_BOUNDARY_ENTERED", output)

    def test_final_absence_check_accepts_a_fully_removed_vm(self):
        code, output = self.native_preflight(tagged=True, verify_absent=True, fully_gone=True)
        self.assertEqual(code, 0, output)
        self.assertIn("DEPLOYMENT_PREFLIGHT_PASSED", output)
        self.assertNotIn("GUEST_MUTATION_BOUNDARY_ENTERED", output)

    def test_tagged_preflight_verifies_identity_without_entering_mutations(self):
        code, output = self.native_preflight(tagged=True)
        self.assertEqual(code, 0, output)
        self.assertIn("DEPLOYMENT_PREFLIGHT_PASSED", output)
        self.assertNotIn("GUEST_MUTATION_BOUNDARY_ENTERED", output)


if __name__ == "__main__":
    unittest.main()
