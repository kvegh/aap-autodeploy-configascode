"""Native storage-guard/cleanup fixtures, with libvirt and qemu read boundaries.

Actual role YAML, XML parsing, stat/find, file deletion and refusal checks run.
Fixture modules/tools operate only on an owned JSON model and temporary files;
they reject unexpected commands and never contact libvirt or a live guest.
"""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
TASKS = ROOT / "playbooks/roles/libvirt_vm/tasks"
UUID = "11111111-2222-4333-8444-555555555555"
PROVIDER = "aaaaaaaa-1111-4222-8333-444444444444"
CANARY = "private-snapshot-xml-canary-793e91"

MODULE = r'''
from ansible.module_utils.basic import AnsibleModule
import json, os
from pathlib import Path
m = AnsibleModule(argument_spec=dict(name=dict(type='str'), command=dict(type='str'),
    state=dict(type='str'), flags=dict(type='list',elements='str')))
p = Path(os.environ['LIBVIRT_VM_FIXTURE'])
d = json.loads(p.read_text())
name, command, state = m.params['name'], m.params['command'], m.params['state']
network_module = os.environ.get('_ANSIBLE_FIXTURE_NET') == 'yes'
if __file__.endswith('virt_net.py') or 'virt_net' in __file__:
    network_module = True
if network_module:
    if command == 'list_nets': m.exit_json(changed=False,list_nets=['internal'])
    if command == 'get_xml':
        rows = ''.join('<host mac="%s" ip="%s"/>' % (x['mac'],x['ip']) for x in d['network'])
        m.exit_json(changed=False,get_xml='<network><ip><dhcp>'+rows+'</dhcp></ip></network>')
else:
    if command == 'list_vms': m.exit_json(changed=False,list_vms=list(d['domains']))
    if command == 'get_xml': m.exit_json(changed=False,get_xml=d['domains'][name]['xml'])
    if name != d['selected']: m.fail_json(msg='Fixture refused unselected mutation')
    if state == 'destroyed':
        d['events'].append('destroy:'+name)
        if d.get('change_after_stop'):
            d['domains'][name]['xml'] = d['domains'][name]['xml'].replace(d['top'],d['neighbor'])
            d['domains'][name]['persistent'] = d['domains'][name]['xml']
    elif command == 'undefine':
        d['events'].append('undefine:'+name)
        d['domains'].pop(name)
        d['snapshots'].pop(name,None)
        if d.get('nvram') and 'nvram' in (m.params['flags'] or []):
            Path(d['nvram']).unlink(missing_ok=True)
    else: m.fail_json(msg='Unexpected fixture libvirt operation')
    p.write_text(json.dumps(d))
    m.exit_json(changed=True)
m.fail_json(msg='Unexpected fixture module operation')
'''

TOOLS = r'''
import json, os, sys, xml.etree.ElementTree as ET
from pathlib import Path
p = Path(os.environ['LIBVIRT_VM_FIXTURE'])
d = json.loads(p.read_text())
a = sys.argv[1:]
if Path(sys.argv[0]).name == 'qemu-img':
    if a[:4] != ['info','--output=json','--backing-chain','--force-share']:
        raise SystemExit('Fixture refused non-read-only qemu operation')
    print(json.dumps(d['chains'][a[4]]))
else:
    if a[:2] == ['--connect','qemu:///system']: a=a[2:]
    if a[0] == 'capabilities': print('<capabilities><host><uuid>'+d['provider_uuid']+'</uuid></host></capabilities>')
    elif a[0] == 'dumpxml': print(d['domains'][a[2]]['persistent'])
    elif a[0] == 'snapshot-list': print('\n'.join(d['snapshots'].get(a[2],{})))
    elif a[0] == 'snapshot-dumpxml': print(d['snapshots'][a[1]][a[2]])
    elif a[0] == 'net-update':
        if a[1:4] != ['internal','delete','ip-dhcp-host']:
            raise SystemExit('Fixture refused unexpected network mutation')
        mac = ET.fromstring(a[4]).attrib['mac']
        if mac != d['selected_mac']: raise SystemExit('Unselected DHCP mutation')
        d['network']=[row for row in d['network'] if row['mac'] != mac]
        d['events'].append('dhcp:'+mac)
        p.write_text(json.dumps(d))
    else: raise SystemExit('Unexpected fixture virsh operation')
'''


class SnapshotRetirementTests(unittest.TestCase):
    def run_fixture(self, *, internal=False, reverted=False, variant=None, retire=True):
        runner = shutil.which("ansible-playbook")
        if not runner:
            self.skipTest("Existing ansible-playbook is required")
        with tempfile.TemporaryDirectory(prefix="vm-snapshot-proof-") as temporary:
            directory = Path(temporary)
            disks = directory / "vms"
            disks.mkdir()
            images = directory / "images"
            images.mkdir()
            original = disks / "deployment-guest.qcow2"
            base = images / "shared-base.qcow2"
            neighbor = disks / "neighbor.qcow2"
            unrelated = disks / "deployment-guest-other.qcow2"
            nvram = disks / "deployment-guest.nvram"
            overlays = [disks / ("deployment-guest-" + name + ".qcow2")
                        for name in ("stage-1-OS-install", "stage-2-basics-repos")]
            copies = [path.with_suffix(".nvram") for path in overlays]
            files = [original, base, neighbor, unrelated]
            if not internal:
                files += [nvram] + copies + ([] if reverted else overlays)
            for path in files:
                path.write_text("owned fixture bytes")
            top = original if internal or reverted else overlays[-1]

            def domain(name, uuid, disk, firmware=None, extra=""):
                mac = "52:54:00:00:00:99" if name == "neighbor" else "52:54:00:11:22:33"
                return (f'<domain><name>{name}</name><uuid>{uuid}</uuid><os>' +
                    (f'<nvram>{firmware}</nvram>' if firmware else '') + '</os><devices>' +
                    f'<disk type="file" device="disk"><source file="{disk}"/><target dev="sda"/></disk>' +
                    f'<interface type="network"><mac address="{mac}"/>' +
                    '<source network="internal"/></interface>' + extra + '</devices></domain>')

            current_xml = domain("deployment-guest", UUID, top, None if internal else nvram)
            snapshots = {}
            names = ["post_install", "final"] if internal else ["stage-1-OS-install", "stage-2-basics-repos"]
            for index, name in enumerate(names):
                before = original if internal or index == 0 else overlays[index - 1]
                declaration = (f'<disk name="sda" snapshot="internal"/>' if internal else
                    f'<disk name="sda" snapshot="external"><source file="{overlays[index]}"/></disk>')
                snapshots[name] = (f'<domainsnapshot><name>{name}</name><description>{CANARY}</description>' +
                    '<memory snapshot="no"/><disks>' + declaration + '</disks>' +
                    domain("deployment-guest", UUID, before, None if internal else nvram) + '</domainsnapshot>')

            def chain(paths):
                return [{"filename": str(path), "format": "qcow2"} for path in paths]

            chains = {str(original): chain([original, base]),
                      str(neighbor): chain([neighbor, base]),
                      str(overlays[0]): chain([overlays[0], original, base]),
                      str(overlays[1]): chain([overlays[1], overlays[0], original, base])}
            data = {"selected": "deployment-guest", "selected_mac": "52:54:00:11:22:33", "provider_uuid": PROVIDER,
                "domains": {"deployment-guest": {"xml": current_xml, "persistent": current_xml}},
                "snapshots": {"deployment-guest": snapshots}, "chains": chains, "events": [],
                "network": [{"mac": "52:54:00:11:22:33", "ip": "192.0.2.10"},
                            {"mac": "52:54:00:00:00:99", "ip": "192.0.2.99"}],
                "nvram": None if internal else str(nvram), "neighbor": str(neighbor), "top": str(top)}
            if variant == "metadata_uuid":
                data["snapshots"]["deployment-guest"][names[0]] = snapshots[names[0]].replace(UUID, "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee")
            elif variant == "missing_metadata":
                data["snapshots"]["deployment-guest"] = {}
            elif variant == "unrelated_chain":
                data["chains"][str(top)] = chain([top, neighbor, original, base])
            elif variant == "unknown_artifact":
                (disks / "deployment-guest-stage-3-unproven.qcow2").write_text("unproven")
            elif variant == "symlink":
                overlays[0].unlink()
                overlays[0].symlink_to(neighbor)
            elif variant in ("foreign_domain", "foreign_snapshot", "foreign_hidden_backing", "foreign_alias", "neighbor_preserved"):
                other = domain("neighbor", "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee",
                               top if variant == "foreign_domain" else neighbor)
                data["domains"]["neighbor"] = {"xml": other, "persistent": other}
                data["snapshots"]["neighbor"] = {}
                if variant == "foreign_snapshot":
                    data["snapshots"]["neighbor"]["retained"] = '<domainsnapshot>' + domain(
                        "neighbor", "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee", original) + '</domainsnapshot>'
                elif variant == "foreign_hidden_backing":
                    data["chains"][str(neighbor)] = chain([neighbor, original, base])
                elif variant == "foreign_alias":
                    alias = images / "backing-alias.qcow2"
                    alias.symlink_to(original)
                    data["chains"][str(neighbor)] = chain([neighbor, alias, base])
            elif variant == "extra_disk":
                changed = current_xml.replace('</devices>', f'<disk type="file" device="disk"><source file="{neighbor}"/></disk></devices>')
                data["domains"]["deployment-guest"] = {"xml": changed, "persistent": changed}
            elif variant == "block_primary":
                changed = current_xml.replace('<disk type="file" device="disk"><source file=',
                    '<disk type="block" device="disk"><source dev="/dev/fixture"/><backingStore><source file=').replace(
                    '<target dev="sda"/></disk>', '</backingStore><target dev="sda"/></disk>')
                data["domains"]["deployment-guest"] = {"xml": changed, "persistent": changed}
            elif variant == "changed_after_stop":
                data["change_after_stop"] = True
            elif variant == "zero_domain_uuid":
                for value in data["domains"].values():
                    value["xml"] = value["xml"].replace(UUID, "00000000-0000-0000-0000-000000000000")
                    value["persistent"] = value["persistent"].replace(UUID, "00000000-0000-0000-0000-000000000000")
                data["snapshots"]["deployment-guest"] = {key: value.replace(UUID, "00000000-0000-0000-0000-000000000000")
                    for key, value in data["snapshots"]["deployment-guest"].items()}
            state = directory / "fixture.json"
            state.write_text(json.dumps(data))
            state.chmod(0o600)
            collection = directory / "collections/ansible_collections/community/libvirt/plugins/modules"
            collection.mkdir(parents=True)
            for name in ("virt", "virt_net"):
                (collection / (name + ".py")).write_text(MODULE.replace(
                    "network_module = os.environ.get('_ANSIBLE_FIXTURE_NET') == 'yes'",
                    "network_module = " + str(name == "virt_net")))
            commands = directory / "bin"
            commands.mkdir()
            for name in ("virsh", "qemu-img"):
                path = commands / name
                path.write_text("#!" + sys.executable + "\n" + TOOLS)
                path.chmod(0o700)
            role = directory / "roles/libvirt_vm/tasks"
            role.mkdir(parents=True)
            for name in ("retire.yml", "retire-preflight.yml", "retire-storage.yml", "retire-provider.yml"):
                shutil.copyfile(TASKS / name, role / name)
            receipt = {"created_by_deploy_usecase": True, "name": "deployment-guest",
                "os": "rhel" if internal else "windows", "ip": "192.0.2.10", "uuid": UUID, "provider_uuid": PROVIDER,
                "disks": [str(original)], "nics": [{"network": "internal",
                    "mac": "52:54:00:11:22:33", "ip": "192.0.2.10"}]}
            if not internal:
                receipt["nvram"] = str(nvram)
            if variant == "zero_domain_uuid":
                receipt["uuid"] = "00000000-0000-0000-0000-000000000000"
            variables = {"libvirt_vm_deployment_only": True, "libvirt_vm_retire_receipt": [receipt],
                "libvirt_vm_list": [receipt], "libvirt_vm_dir": str(disks), "aap_configuration_secure_logging": True}
            play = directory / "play.yml"
            steps = [{"ansible.builtin.include_role": {"name": "libvirt_vm",
                      "tasks_from": "retire" if retire else "retire-preflight"}},
                     {"ansible.builtin.debug": {"msg": "VERIFIED_STORAGE_BOUNDARY_COMPLETED"}}]
            play.write_text(yaml.safe_dump([{"hosts": "localhost", "connection": "local",
                "gather_facts": False, "any_errors_fatal": True, "vars": variables, "tasks": steps}]))
            environment = dict(os.environ, ANSIBLE_NOCOLOR="1", ANSIBLE_LOCAL_TEMP=str(directory / "local"),
                ANSIBLE_REMOTE_TEMP=str(directory / "remote"), ANSIBLE_ROLES_PATH=str(directory / "roles"),
                ANSIBLE_COLLECTIONS_PATH=str(directory / "collections") + os.pathsep + os.environ.get("ANSIBLE_COLLECTIONS_PATH", ""),
                LIBVIRT_VM_FIXTURE=str(state), PATH=str(commands) + os.pathsep + os.environ.get("PATH", ""))
            result = subprocess.run([runner, "-i", "localhost,", str(play)], env=environment,
                                    capture_output=True, text=True, timeout=180)
            output = result.stdout + result.stderr
            self.assertNotIn(CANARY, output)
            state_data = json.loads(state.read_text())
            return result.returncode, output, {"files": {p.name for p in directory.rglob('*') if p.is_file()},
                "events": state_data["events"], "domains": list(state_data["domains"]), "network": state_data["network"]}

    def assert_held(self, variant):
        code, output, result = self.run_fixture(variant=variant)
        self.assertNotEqual(code, 0, output)
        self.assertEqual(result["events"], [])
        self.assertIn("deployment-guest.qcow2", result["files"])
        self.assertIn("neighbor.qcow2", result["files"])

    def test_windows_external_chain_and_firmware_copies_retire_but_shared_files_survive(self):
        code, output, result = self.run_fixture()
        self.assertEqual(code, 0, output)
        self.assertNotIn("deployment-guest", result["domains"])
        self.assertFalse(any(name.startswith("deployment-guest-stage-") for name in result["files"]))
        self.assertNotIn("deployment-guest.qcow2", result["files"])
        self.assertNotIn("deployment-guest.nvram", result["files"])
        self.assertTrue({"shared-base.qcow2", "neighbor.qcow2", "deployment-guest-other.qcow2"} <= result["files"])
        self.assertEqual(len(result["network"]), 1)

    def test_reverted_missing_overlays_still_remove_proven_firmware_stage_copies(self):
        code, output, result = self.run_fixture(reverted=True)
        self.assertEqual(code, 0, output)
        self.assertFalse(any(name.startswith("deployment-guest-stage-") for name in result["files"]))
        self.assertIn("shared-base.qcow2", result["files"])

    def test_sniper_internal_snapshots_retire_as_part_of_original_disk(self):
        code, output, result = self.run_fixture(internal=True)
        self.assertEqual(code, 0, output)
        self.assertNotIn("deployment-guest.qcow2", result["files"])
        self.assertIn("shared-base.qcow2", result["files"])

    def test_other_domain_or_its_detached_snapshot_keeps_shared_files_protected(self):
        for variant in ("foreign_domain", "foreign_snapshot", "foreign_hidden_backing", "foreign_alias"):
            with self.subTest(variant=variant):
                self.assert_held(variant)

    def test_unrelated_defined_neighbor_and_shared_backing_image_survive(self):
        code, output, result = self.run_fixture(variant="neighbor_preserved")
        self.assertEqual(code, 0, output)
        self.assertEqual(result["domains"], ["neighbor"])
        self.assertTrue({"shared-base.qcow2", "neighbor.qcow2", "deployment-guest-other.qcow2"} <= result["files"])

    def test_metadata_uuid_missing_provenance_and_unrelated_ancestry_are_refused(self):
        for variant in ("metadata_uuid", "missing_metadata", "unrelated_chain"):
            with self.subTest(variant=variant):
                self.assert_held(variant)

    def test_filename_prefix_and_symbolic_link_never_prove_ownership(self):
        for variant in ("unknown_artifact", "symlink"):
            with self.subTest(variant=variant):
                self.assert_held(variant)

    def test_extra_attached_disk_or_primary_block_disk_cannot_borrow_identity(self):
        for variant in ("extra_disk", "block_primary"):
            with self.subTest(variant=variant):
                self.assert_held(variant)

    def test_storage_change_after_poweroff_stops_before_undefine_or_file_deletion(self):
        code, output, result = self.run_fixture(variant="changed_after_stop")
        self.assertNotEqual(code, 0, output)
        self.assertEqual(result["events"], ["destroy:deployment-guest"])
        self.assertIn("deployment-guest.qcow2", result["files"])
        self.assertIn("deployment-guest", result["domains"])

    def test_zero_domain_identity_cannot_authorize_retirement_even_if_xml_matches(self):
        self.assert_held("zero_domain_uuid")


if __name__ == "__main__":
    unittest.main()
