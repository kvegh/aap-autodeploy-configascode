"""Native explicit-profile retirement routing guards; no provider is contacted."""

import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
CANARY = 'synthetic-current-protected-key-canary'
UUID = 'aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee'
MAC = '52:54:00:11:22:33'


def profile():
    return {
        'agentic_vm': {'name': 'fixture-guest', 'ip': '192.0.2.12', 'mac': MAC, 'vcpus': 2, 'memory_mib': 1024},
        'agentic_hypervisor_connection': {'ansible_host': '192.0.2.11', 'ansible_user': 'fixture', 'ansible_port': 2222},
        'agentic_guest_connection': {'ansible_host': '192.0.2.12', 'ansible_user': 'fixture',
            'ansible_ssh_common_args': '-o ProxyCommand="ssh -i {{ agentic_deployment_scratch.path }}/automation.key gateway"'},
        'agentic_ssh_private_key': CANARY, 'agentic_ssh_known_hosts': 'synthetic-current-trust',
        'rhel_vm_dir': '/owned-vms', 'rhel_vm_network': 'selected-network', 'rhel_vm_domain': 'example.invalid',
        'rhel_vm_user': 'fixture', 'rhel_vm_user_keys': ['ssh-ed25519 synthetic-fixture'],
        'vaulted_controller_credentials_red_hat_subscription_org_id': 'synthetic-org',
        'vaulted_controller_credentials_red_hat_subscription_activation_key': 'synthetic-activation',
    }


def route(selected=None):
    selected = selected or profile()
    fields = ['ansible_host', 'ansible_port', 'ansible_user', 'ansible_connection',
              'ansible_host_key_checking', 'ansible_ssh_host_key_checking', 'ansible_python_interpreter']
    output = {'kind': 'explicit_rhel', 'profile': 'agentic_vm',
        'dir': selected['rhel_vm_dir'], 'network': selected['rhel_vm_network'], 'domain': selected['rhel_vm_domain'],
        'ssh_arguments_sha256': {}, 'ssh_resolved_arguments_sha256': {}}
    for side in ['hypervisor', 'guest']:
        connection = selected['agentic_' + side + '_connection']
        output[side + '_connection'] = {key: value for key, value in connection.items()
            if key in fields and not (side == 'guest' and key == 'ansible_host')}
        arguments = {'common_args': connection.get('ansible_ssh_common_args', ''),
                     'extra_args': connection.get('ansible_ssh_extra_args', '')}
        output['ssh_arguments_sha256'][side] = hashlib.sha256(json.dumps(arguments, sort_keys=True).encode()).hexdigest()
        resolved = {key: value.replace('{{ agentic_deployment_scratch.path }}', '__agentic_runtime__')
                    .replace('{{ route_jump }}', selected.get('route_jump', '')) for key, value in arguments.items()}
        output['ssh_resolved_arguments_sha256'][side] = hashlib.sha256(json.dumps(resolved, sort_keys=True).encode()).hexdigest()
    return output


def receipt():
    return [{'created_by_deploy_usecase': True, 'name': 'fixture-guest', 'uuid': UUID,
        'os': 'rhel', 'ip': '192.0.2.12', 'disks': ['/owned-vms/fixture-guest.qcow2'],
        'nics': [{'network': 'selected-network', 'mac': MAC, 'ip': '192.0.2.12'}], 'inventory_hosts': []}]


class ExplicitRetirementTests(unittest.TestCase):
    def run_native(self, selected=None, saved=None, records=None, selector='agentic_vm'):
        selected = copy.deepcopy(profile() if selected is None else selected)
        saved = copy.deepcopy(route() if saved is None else saved)
        records = copy.deepcopy(receipt() if records is None else records)
        wrapper = yaml.safe_load((ROOT / 'playbooks/tasks/usecase-vms-explicit-retire-load.yml').read_text())
        source = []
        for task in wrapper:
            shared = task.get('ansible.builtin.import_tasks')
            if shared in ['usecase-vms-explicit-profile-read.yml', 'usecase-vms-explicit-profile-materialize.yml']:
                source.extend(yaml.safe_load((ROOT / 'playbooks/tasks' / shared).read_text()))
            else:
                source.append(task)
        with tempfile.TemporaryDirectory(prefix='explicit-retire-') as temporary:
            directory = Path(temporary)
            (directory / 'profile.yml').write_text(yaml.safe_dump(selected, sort_keys=False))
            downloaded = directory / 'existing-download.yml'
            downloaded.write_text(yaml.safe_dump([
                {'ansible.builtin.include_vars': {'file': str(directory / 'profile.yml')}},
                {'ansible.builtin.set_fact': {'usecase_scratch': {'path': str(directory)},
                    'usecase': {'secrets_file': 'profile.yml', 'vm_parameters_profile': selector}}}], sort_keys=False))
            bound = directory / 'before-binding'
            for task in source:
                if 'ansible.builtin.import_tasks' in task:
                    relative = task['ansible.builtin.import_tasks']
                    task['ansible.builtin.import_tasks'] = str(downloaded if relative == 'usecase-repository-download.yml'
                        else ROOT / 'playbooks/tasks' / relative)
                if task['name'] == 'Read the same generic role defaults used during explicit deployment':
                    task['ansible.builtin.include_vars']['file'] = str(ROOT / 'playbooks/roles/rhel_vm/defaults/main.yml')
            source.insert(-1, {'ansible.builtin.copy': {'dest': str(bound), 'content': 'validated', 'mode': '0600'}})
            output = directory / 'result.json'
            source.append({'ansible.builtin.copy': {'dest': str(output), 'mode': '0600', 'content':
                "{{ {'route': usecase_vm_current_route, 'host': hostvars['hypervisor'].ansible_host, 'guest': hostvars['fixture-guest'].ansible_host, 'key': hostvars['hypervisor'].ansible_ssh_private_key_file, 'args': hostvars['fixture-guest'].ansible_ssh_common_args} | to_json }}"}})
            plays = [{'hosts': 'localhost', 'connection': 'local', 'gather_facts': False, 'no_log': True,
                      'any_errors_fatal': True, 'vars': {'usecase_retire_deployment_only': True,
                          'usecase_retire_routing': saved, 'usecase_retire_receipt': records}, 'tasks': source}]
            playbook = directory / 'fixture.yml'
            playbook.write_text(yaml.safe_dump(plays, sort_keys=False))
            environment = dict(os.environ, ANSIBLE_LOCAL_TEMP=str(directory / 'ansible-local'),
                               ANSIBLE_NOCOLOR='1', TMPDIR=str(directory))
            result = subprocess.run(['ansible-playbook', '-i', 'localhost,', str(playbook)], env=environment,
                                    capture_output=True, text=True, timeout=40)
            self.assertNotIn(CANARY, result.stdout + result.stderr)
            evidence = json.loads(output.read_text()) if output.exists() else {}
            if evidence:
                self.assertEqual(Path(evidence['key']).read_text(), CANARY)
                self.assertIn(str(directory), evidence['key'])
                self.assertIn(str(directory), evidence['args'])
                self.assertNotIn('{{', evidence['args'])
            return result, bound.exists(), evidence

    def test_selected_protected_profile_and_raw_lazy_argument_hash_are_stable(self):
        first, bound, evidence = self.run_native()
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        self.assertTrue(bound)
        self.assertEqual(evidence['route'], route())
        self.assertEqual(evidence['host'], '192.0.2.11')
        self.assertEqual(evidence['guest'], '192.0.2.12')
        second, bound, again = self.run_native(saved=evidence['route'])
        self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
        self.assertEqual(again['route'], evidence['route'])
        self.assertNotEqual(again['key'], evidence['key'])

    def test_changed_hypervisor_or_ssh_route_stops_before_target_binding(self):
        for change in ['host', 'proxy', 'resolved_proxy']:
            selected = profile()
            if change == 'host':
                selected['agentic_hypervisor_connection']['ansible_host'] = '192.0.2.99'
            elif change == 'proxy':
                selected['agentic_guest_connection']['ansible_ssh_common_args'] = '-o ProxyJump=another-provider'
            else:
                selected['route_jump'] = 'old-provider'
                selected['agentic_guest_connection']['ansible_ssh_common_args'] = '-o ProxyJump={{ route_jump }}'
                saved = route(selected)
                selected['route_jump'] = 'new-provider'
                result, bound, _ = self.run_native(selected=selected, saved=saved)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(bound)
                continue
            result, bound, _ = self.run_native(selected=selected)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(bound)

    def test_missing_selector_or_routing_fails_without_catalog_fallback(self):
        for saved, selector in [({}, 'agentic_vm'), (route(), 'unknown')]:
            result, bound, _ = self.run_native(saved=saved, selector=selector)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(bound)

    def test_changed_recorded_vm_ip_disk_or_nic_fails_before_target_binding(self):
        for field in ['ip', 'disks', 'nics']:
            records = receipt()
            if field == 'ip': records[0]['ip'] = '192.0.2.99'
            elif field == 'disks': records[0]['disks'] = ['/unrelated/disk.qcow2']
            else: records[0]['nics'][0]['network'] = 'unrelated-network'
            result, bound, _ = self.run_native(records=records)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(bound)

    def test_empty_current_profile_cannot_take_credentials_or_targets_from_receipt(self):
        result, bound, _ = self.run_native(selected={})
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(bound)

    def test_native_outer_handoff_serializes_only_saved_routing_identity(self):
        from ansible.parsing.dataloader import DataLoader
        from ansible.template import Templar, trust_as_template
        tasks = yaml.safe_load((ROOT / 'playbooks/tasks/usecase-infra-lifecycle-vms.yml').read_text())
        block = next(task['block'] for task in tasks if 'block' in task)
        stage = next(task for task in block if task['name'] == 'Stage the existing credential and exact retirement receipt privately')
        expression = next(item['content'] for item in stage['loop'] if item['filename'] == 'inputs.yml')
        values = {key: 'fixture' for key in ['cac_repository', 'cac_repository_ref', 'cac_usecase',
            'counter_git_username', 'counter_git_token', 'usecase_catalog_file', 'usecase_name', 'usecase_target_aap']}
        values.update({'usecase_infra_plan': {'created_vms': receipt()},
                       'usecase_infra_record': {'vm_routing': route()},
                       'usecase_infra_vms_selected': receipt()})
        rendered = Templar(loader=DataLoader(), variables=values).template(trust_as_template(expression))
        supplied = yaml.safe_load(rendered)
        self.assertEqual(supplied['usecase_retire_routing'], route())
        self.assertEqual(supplied['usecase_retire_receipt'], receipt())
        self.assertNotIn('agentic_ssh_private_key', supplied)
        self.assertNotIn('rhel_vm_parameters', supplied)

    def test_existing_entrypoint_and_outer_handoff_preserve_catalog_mode(self):
        plays = yaml.safe_load((ROOT / 'playbooks/vm-retire.yml').read_text())
        legacy = plays[0]['tasks'][0]
        explicit = plays[0]['tasks'][1]
        self.assertEqual(legacy['ansible.builtin.import_tasks'], 'tasks/usecase-vms-load.yml')
        self.assertIn('rhel_vm_parameters is not defined', legacy['when'])
        self.assertIn('usecase_retire_routing', explicit['when'])
        outer = (ROOT / 'playbooks/tasks/usecase-infra-lifecycle-vms.yml').read_text()
        self.assertIn("'usecase_retire_routing': usecase_infra_record.vm_routing", outer)
        self.assertNotIn('agentic_ssh_private_key', outer)


if __name__ == '__main__':
    unittest.main()
