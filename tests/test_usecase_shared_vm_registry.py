"""Native global-claim orchestration and read-only VM-reference regressions.

Only Git/physical-provider read boundaries are replaced by private local data.
Real native claim wrappers, model filters, orchestration and XML checks execute.
No AAP, hypervisor or external provider is contacted.
"""

import copy
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
TASKS = ROOT / 'playbooks/tasks'
PROVIDER = '11111111-2222-3333-4444-555555555555'
DOMAIN = 'aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee'


def vm(created=True):
    return {'provider_uuid': PROVIDER, 'uuid': DOMAIN, 'name': 'shared-guest', 'os': 'rhel',
        'ip': '192.0.2.12', 'disks': ['/owned-vms/shared-guest.qcow2'],
        'nics': [{'network': 'fixture-network', 'mac': '52:54:00:11:22:33', 'ip': '192.0.2.12'}],
        'created_by_deploy_usecase': created,
        'inventory_hosts': [{'inventory_id': 17, 'host_id': 23, 'name': 'creator-aap-host'}] if created else []}


def receipt(created=True):
    return {'schema_version': 1, 'required': True, 'complete': True, 'effects_complete': True,
            'created_vms': [vm()] if created else [], 'referenced_vms': [vm(created)],
            'external_effects': [], 'hooks': {}}


class SharedVmRegistryNativeTests(unittest.TestCase):
    def run_orchestration(self, scenario):
        with tempfile.TemporaryDirectory(prefix='shared-vm-native-') as temporary:
            directory = Path(temporary)
            staged = directory / 'tasks'
            staged.mkdir()
            for path in TASKS.glob('usecase-shared-vm-*.yml'):
                (staged / path.name).write_text(path.read_text())
            for name in ['usecase-infra-lifecycle-plan.yml', 'usecase-infra-lifecycle-remove.yml',
                         'usecase-infra-lifecycle-verify.yml']:
                (staged / name).write_text((TASKS / name).read_text())
            (staged / 'usecase-state-load.yml').write_text(yaml.safe_dump([
                {'ansible.builtin.set_fact': {'usecase_shared_vm_state': '{{ fixture_global }}',
                    'usecase_shared_vm_sha': '{{ fixture_sha }}', 'usecase_shared_vm_exists': True,
                    'usecase_shared_vm_claim_confirmed': False, 'usecase_shared_vm_write_uncertain': False}}], sort_keys=False))
            (staged / 'usecase-state-write.yml').write_text(yaml.safe_dump([
                {'ansible.builtin.set_fact': {
                    'fixture_write_count': '{{ fixture_write_count | int + 1 }}',
                    'fixture_trace': "{{ fixture_trace + ['global-release' if usecase_shared_vm_state.operation | length == 0 else 'global-write'] }}"}},
                {'when': 'fixture_uncertain_at | default(-1) | int == fixture_write_count | int', 'block': [
                    {'ansible.builtin.set_fact': {'usecase_shared_vm_write_uncertain': True}},
                    {'ansible.builtin.fail': {'msg': 'Synthetic unresolved Git write; do not retry'}}]},
                {'ansible.builtin.set_fact': {'fixture_global': '{{ usecase_shared_vm_state }}',
                    'fixture_sha': "{{ fixture_write_count | string | hash('sha1') }}",
                    'usecase_shared_vm_sha': "{{ fixture_write_count | string | hash('sha1') }}",
                    'usecase_shared_vm_exists': True}}], sort_keys=False))
            # The separate reference-role test below proves actual provider/XML reads.
            (staged / 'usecase-infra-lifecycle-vms.yml').write_text(yaml.safe_dump([
                {'ansible.builtin.set_fact': {'usecase_infra_vms_reference_outcomes': {'complete': True, 'vms': []}}},
                {'ansible.builtin.set_fact': {'usecase_infra_vms_reference_outcomes':
                    "{{ usecase_infra_vms_reference_outcomes | combine({'vms': usecase_infra_vms_reference_outcomes.vms + [{'provider_uuid': item.provider_uuid, 'uuid': item.uuid, 'name': item.name, 'exists': true}]}) }}"},
                 'loop': '{{ usecase_infra_vms_reference_records | default([]) }}',
                 'when': 'usecase_infra_vms_reference_only | default(false) | bool'},
                {'ansible.builtin.set_fact': {'fixture_retirements':
                    "{{ fixture_retirements + usecase_infra_plan.created_vms }}"},
                 'when': ['not (usecase_infra_vms_reference_only | default(false) | bool)',
                          'not (usecase_infra_vms_preflight_only | default(true) | bool)']}], sort_keys=False))
            (staged / 'usecase-infra-lifecycle-hook.yml').write_text(yaml.safe_dump([
                {'ansible.builtin.fail': {'msg': 'Unexpected external hook in pure VM fixture'}}]))
            selected = scenario(directory, staged)
            output = directory / 'result.json'
            play = [{'hosts': 'localhost', 'connection': 'local', 'gather_facts': False,
                'no_log': True, 'vars': {'fixture_global': {'schema_version': 1, 'instance_key': 'shared-vm-registry',
                    'projects': {}, 'objects': {}, 'operation': {}}, 'fixture_sha': '',
                    'fixture_trace': [], 'fixture_write_count': 0, 'fixture_retirements': [],
                    'usecase_state_exists': True, 'usecase_state_sha': 'a' * 40,
                    'usecase_state_write_uncertain': False, 'usecase': {}, 'fixture_failed': False},
                'tasks': selected + [{'ansible.builtin.copy': {'dest': str(output), 'mode': '0600', 'content':
                    "{{ {'global': fixture_global, 'trace': fixture_trace, 'failed': fixture_failed, 'retirements': fixture_retirements, 'uncertain': usecase_shared_vm_write_uncertain | default(false)} | to_json }}"}}]}]
            path = directory / 'fixture.yml'
            path.write_text(yaml.safe_dump(play, sort_keys=False))
            environment = dict(os.environ, ANSIBLE_FILTER_PLUGINS=str(ROOT / 'playbooks/filter_plugins'),
                ANSIBLE_LOCAL_TEMP=str(directory / 'local'), ANSIBLE_REMOTE_TEMP=str(directory / 'remote'), ANSIBLE_NOCOLOR='1')
            result = subprocess.run(['ansible-playbook', '-i', 'localhost,', str(path)], env=environment,
                                    capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            return json.loads(output.read_text())

    @staticmethod
    def actor(aap, project='fixture', token='same-job-id', created=True):
        return {'ansible.builtin.set_fact': {'usecase_target_aap': aap,
            'usecase_operation_project': project, 'usecase_operation_token': token,
            'usecase_infra_deployment_receipt': receipt(created), 'usecase_remove_phase': 'plan',
            'usecase_instance_state': {'schema_version': 1, 'instance_key': aap, 'projects': {}, 'objects': {}, 'operation': {}}}}

    @staticmethod
    def include(staged, name):
        return {'ansible.builtin.include_tasks': str(staged / name)}

    def deploy(self, staged, aap, created=True):
        return [self.actor(aap, created=created), self.include(staged, 'usecase-shared-vm-present-begin.yml'),
            self.include(staged, 'usecase-shared-vm-present-persist.yml'),
            {'ansible.builtin.set_fact': {'fixture_trace': "{{ fixture_trace + ['instance-write'] }}"}},
            self.include(staged, 'usecase-shared-vm-present-finish.yml')]

    def remove(self, staged, aap, created=True):
        current = receipt(created)
        plan = {'required': True, 'complete': True, 'created_vms': current['created_vms'],
                'hooks': {}, 'record_sha256': ''}
        return [self.actor(aap, created=created), {'ansible.builtin.set_fact': {
            'usecase_infra_record': current, 'usecase_infra_plan': plan,
            'usecase_instance_state': {'schema_version': 1, 'instance_key': aap,
                'projects': {'fixture': {'infrastructure': current}}, 'objects': {}, 'operation': {}}}},
            {'ansible.builtin.set_fact': {'usecase_infra_plan':
                "{{ usecase_infra_plan | combine({'record_sha256': usecase_infra_record | to_json(sort_keys=true) | hash('sha256')}) }}"}},
            self.include(staged, 'usecase-shared-vm-remove-plan.yml'),
            self.include(staged, 'usecase-shared-vm-remove-confirm.yml'),
            self.include(staged, 'usecase-infra-lifecycle-remove.yml'),
            self.include(staged, 'usecase-shared-vm-remove-commit.yml'),
            {'ansible.builtin.set_fact': {'fixture_trace': "{{ fixture_trace + ['instance-write'] }}"}},
            self.include(staged, 'usecase-shared-vm-remove-finish.yml')]

    def test_two_aaps_release_only_the_last_consumer_using_original_creation_proof(self):
        def scenario(_directory, staged):
            return self.deploy(staged, 'aap-a') + self.deploy(staged, 'aap-b', False) + \
                self.remove(staged, 'aap-a') + self.remove(staged, 'aap-b', False)
        result = self.run_orchestration(scenario)
        self.assertEqual(result['global']['operation'], {})
        self.assertEqual(result['global']['objects'], {})
        self.assertEqual(len(result['retirements']), 1)
        self.assertTrue(result['retirements'][0]['created_by_deploy_usecase'])
        self.assertEqual(result['retirements'][0]['inventory_hosts'], [])
        for index, event in enumerate(result['trace']):
            if event == 'global-release':
                self.assertEqual(result['trace'][index - 1], 'instance-write')

    def test_same_token_from_another_aap_cannot_take_a_shared_claim(self):
        def scenario(_directory, staged):
            return [self.actor('aap-a'), self.include(staged, 'usecase-shared-vm-present-begin.yml'),
                self.actor('aap-b'), {'block': [self.include(staged, 'usecase-shared-vm-present-begin.yml'),
                    {'ansible.builtin.fail': {'msg': 'Foreign claim unexpectedly succeeded'}}],
                    'rescue': [{'ansible.builtin.set_fact': {'fixture_failed': True}}]}]
        result = self.run_orchestration(scenario)
        self.assertTrue(result['failed'])
        self.assertEqual(result['global']['operation']['aap_instance'], 'aap-a')
        self.assertEqual(result['global']['objects'], {})
        self.assertNotIn('global-release', result['trace'])

    def test_per_instance_commit_failure_keeps_durable_consumers_and_failed_global_claim(self):
        def scenario(_directory, staged):
            return [self.actor('aap-a'), self.include(staged, 'usecase-shared-vm-present-begin.yml'),
                {'block': [self.include(staged, 'usecase-shared-vm-present-persist.yml'),
                    {'ansible.builtin.fail': {'msg': 'Synthetic per-instance commit failure'}}],
                 'rescue': [self.include(staged, 'usecase-shared-vm-present-fail.yml'),
                            {'ansible.builtin.set_fact': {'fixture_failed': True}}]}]
        result = self.run_orchestration(scenario)
        self.assertTrue(result['failed'])
        self.assertEqual(result['global']['operation']['status'], 'failed')
        record = next(iter(result['global']['objects'].values()))
        self.assertEqual(record['shared_by'], [{'aap_instance': 'aap-a', 'project': 'fixture'}])
        self.assertNotIn('global-release', result['trace'])

    def test_partial_or_uncertain_deployment_never_commits_or_releases(self):
        for uncertain in (False, True):
            with self.subTest(uncertain=uncertain):
                def scenario(_directory, staged):
                    changed = receipt()
                    if not uncertain:
                        changed.update({'complete': False, 'effects_complete': False})
                    return [self.actor('aap-a'), self.include(staged, 'usecase-shared-vm-present-begin.yml'),
                        {'ansible.builtin.set_fact': {'usecase_infra_deployment_receipt': changed,
                            'fixture_uncertain_at': 2 if uncertain else -1}},
                        {'block': [self.include(staged, 'usecase-shared-vm-present-persist.yml')],
                         'rescue': [self.include(staged, 'usecase-shared-vm-present-fail.yml'),
                                    {'ansible.builtin.set_fact': {'fixture_failed': True}}]}]
                result = self.run_orchestration(scenario)
                self.assertTrue(result['failed'])
                self.assertTrue(result['global']['operation'])
                self.assertNotIn('global-release', result['trace'])
                if uncertain:
                    self.assertTrue(result['uncertain'])
                    self.assertEqual(len(result['trace']), 2)
                else:
                    self.assertFalse(result['global']['operation']['partial_receipt']['complete'])

    def test_external_sharing_hold_precedes_quiesce_and_preserves_every_consumer(self):
        def scenario(_directory, staged):
            tasks = self.deploy(staged, 'aap-a') + self.deploy(staged, 'aap-b', False)
            unsafe = receipt()
            unsafe['external_effects'] = [{'kind': 'dns', 'identity': 'fixture.example'}]
            return tasks + [self.actor('aap-a'), {'ansible.builtin.set_fact': {
                'usecase_infra_record': unsafe, 'usecase_infra_plan': {'required': True, 'complete': True, 'created_vms': [vm()]}}},
                {'block': [self.include(staged, 'usecase-shared-vm-remove-plan.yml'),
                    {'ansible.builtin.set_fact': {'fixture_trace': "{{ fixture_trace + ['unsafe-quiesce'] }}"}}],
                 'rescue': [self.include(staged, 'usecase-shared-vm-remove-fail.yml'),
                            {'ansible.builtin.set_fact': {'fixture_failed': True}}]}]
        result = self.run_orchestration(scenario)
        self.assertTrue(result['failed'])
        self.assertNotIn('unsafe-quiesce', result['trace'])
        self.assertEqual(result['global']['operation']['status'], 'failed')
        self.assertEqual(len(next(iter(result['global']['objects'].values()))['shared_by']), 2)

    def test_legacy_infrastructure_continuations_cannot_bypass_global_protection(self):
        for entrypoint in ['usecase-shared-vm-remove-confirm.yml', 'usecase-infra-lifecycle-remove.yml',
                           'usecase-infra-lifecycle-verify.yml']:
            with self.subTest(entrypoint=entrypoint):
                def scenario(_directory, staged):
                    current = receipt()
                    return [self.actor('aap-a'), {'ansible.builtin.set_fact': {
                        'usecase_infra_record': current,
                        'usecase_instance_state': {'schema_version': 1, 'instance_key': 'aap-a',
                            'projects': {'fixture': {'infrastructure': current}}},
                        'usecase_infra_plan': {'required': True, 'complete': True, 'created_vms': [vm()], 'hooks': {}}}},
                        {'ansible.builtin.set_fact': {'usecase_infra_plan':
                            "{{ usecase_infra_plan | combine({'record_sha256': usecase_infra_record | to_json(sort_keys=true) | hash('sha256')}) }}"}},
                        {'block': [self.include(staged, entrypoint)],
                         'rescue': [{'ansible.builtin.set_fact': {'fixture_failed': True}}]}]
                result = self.run_orchestration(scenario)
                self.assertTrue(result['failed'])
                self.assertEqual(result['retirements'], [])
                self.assertEqual(result['trace'], [])

    def test_late_publication_failures_preserve_claims_and_confirmed_instance_completion(self):
        for failure in ['global_commit', 'instance_commit', 'global_release']:
            with self.subTest(failure=failure):
                with tempfile.TemporaryDirectory(prefix='shared-late-failure-') as temporary:
                    directory = Path(temporary)
                    staged = directory / 'tasks'
                    staged.mkdir()
                    for source in TASKS.glob('usecase-shared-vm-*.yml'):
                        (staged / source.name).write_text(source.read_text())
                    (staged / 'usecase-remove-verify.yml').write_text((TASKS / 'usecase-remove-verify.yml').read_text())
                    (staged / 'usecase-resource-observe.yml').write_text(yaml.safe_dump([
                        {'ansible.builtin.set_fact': {'usecase_observations': {}}}]))
                    (staged / 'usecase-infra-lifecycle-verify.yml').write_text(yaml.safe_dump([
                        {'ansible.builtin.set_fact': {'usecase_shared_vm_remove_outcomes': {'complete': True, 'vms': []}}}]))
                    writer = [
                        {'ansible.builtin.set_fact': {'fixture_trace':
                            "{{ fixture_trace + ['global-release' if usecase_shared_vm_state.operation | length == 0 else 'global-write'] }}"},
                         'when': "usecase_state_scope | default('instance') == 'shared_vm_registry'"},
                        {'when': "usecase_state_scope | default('instance') == 'shared_vm_registry' and ((fixture_failure == 'global_commit') or (fixture_failure == 'global_release' and usecase_shared_vm_state.operation | length == 0))",
                         'block': [{'ansible.builtin.set_fact': {'usecase_shared_vm_write_uncertain': True}},
                                   {'ansible.builtin.fail': {'msg': 'Synthetic unresolved shared publication'}}]},
                        {'ansible.builtin.set_fact': {'fixture_instance_attempts': '{{ fixture_instance_attempts | int + 1 }}'},
                         'when': "usecase_state_scope | default('instance') == 'instance'"},
                        {'when': "usecase_state_scope | default('instance') == 'instance' and fixture_failure == 'instance_commit'",
                         'block': [{'ansible.builtin.set_fact': {'usecase_state_write_uncertain': True}},
                                   {'ansible.builtin.fail': {'msg': 'Synthetic unresolved instance publication'}}]},
                        {'ansible.builtin.set_fact': {'fixture_global': '{{ usecase_shared_vm_state }}'},
                         'when': "usecase_state_scope | default('instance') == 'shared_vm_registry'"},
                        {'ansible.builtin.set_fact': {'fixture_instance': '{{ usecase_instance_state }}'},
                         'when': "usecase_state_scope | default('instance') == 'instance'"}]
                    (staged / 'usecase-state-write.yml').write_text(yaml.safe_dump(writer, sort_keys=False))
                    root_play = yaml.safe_load((ROOT / 'playbooks/usecase-remove.yml').read_text())[0]
                    root_rescue = copy.deepcopy(next(task['rescue'] for task in root_play['tasks'] if 'rescue' in task))[:-1]
                    output = directory / 'result.json'
                    initial = {'schema_version': 1, 'instance_key': 'aap-a',
                        'projects': {'fixture': {'status': 'present', 'phases': {'content': {'resources': []}}}},
                        'objects': {}, 'operation': {}}
                    global_state = {'schema_version': 1, 'instance_key': 'shared-vm-registry', 'objects': {},
                        'projects': {'["aap-a","fixture"]': {'aap_instance': 'aap-a', 'project': 'fixture', 'status': 'present', 'vms': []}},
                        'operation': {'aap_instance': 'aap-a', 'project': 'fixture', 'action': 'remove', 'token': 'same-job-id', 'status': 'in_progress'}}
                    tasks = [
                        {'ansible.builtin.set_fact': {'fixture_aap_plan':
                            "{{ fixture_initial | usecase_lifecycle_plan('aap-a', 'fixture', 'absent', [], {}) }}"}},
                        {'ansible.builtin.set_fact': {'usecase_instance_state':
                            "{{ fixture_aap_plan.pending_state | combine({'operation': {'token': 'same-job-id', 'action': 'absent', 'project': 'fixture', 'status': 'in_progress', 'completed_stages': ['infra', 'content', 'config'], 'plan': fixture_aap_plan}}) }}"}},
                        {'ansible.builtin.set_fact': {'fixture_instance': '{{ usecase_instance_state }}',
                            'usecase_shared_vm_plan':
                            "{{ usecase_shared_vm_state | shared_vm_lifecycle_plan('aap-a', 'fixture', 'absent', [], [], 'same-job-id') }}"}},
                        {'block': [{'ansible.builtin.include_tasks': str(staged / 'usecase-remove-verify.yml')}],
                         'rescue': root_rescue + [{'ansible.builtin.set_fact': {'fixture_failed': True}}]},
                        {'ansible.builtin.copy': {'dest': str(output), 'mode': '0600', 'content':
                            "{{ {'failed': fixture_failed, 'instance': fixture_instance, 'global': fixture_global, 'instance_attempts': fixture_instance_attempts, 'confirmed': usecase_remove_instance_commit_confirmed | default(false), 'trace': fixture_trace} | to_json }}"}}]
                    play = [{'hosts': 'localhost', 'connection': 'local', 'gather_facts': False, 'no_log': True,
                        'vars': {'fixture_initial': initial, 'fixture_failure': failure, 'fixture_failed': False,
                            'fixture_trace': [], 'fixture_instance_attempts': 0, 'usecase_shared_vm_state': global_state,
                            'fixture_global': global_state, 'usecase_target_aap': 'aap-a', 'usecase_operation_project': 'fixture',
                            'usecase_operation_token': 'same-job-id', 'usecase_shared_vm_action': 'remove',
                            'usecase_shared_vm_claim_confirmed': True, 'usecase_shared_vm_write_uncertain': False,
                            'usecase_state_claim_confirmed': True, 'usecase_state_write_uncertain': False,
                            'usecase_state_exists': True, 'usecase_state_sha': 'a' * 40, 'usecase_remove_phase': 'verify',
                            'usecase_infra_plan': {'required': True, 'complete': True, 'shared_vm_required': True}},
                        'tasks': tasks}]
                    path = directory / 'failure.yml'
                    path.write_text(yaml.safe_dump(play, sort_keys=False))
                    environment = dict(os.environ, ANSIBLE_FILTER_PLUGINS=str(ROOT / 'playbooks/filter_plugins'),
                        ANSIBLE_LOCAL_TEMP=str(directory / 'local'), ANSIBLE_REMOTE_TEMP=str(directory / 'remote'), ANSIBLE_NOCOLOR='1')
                    result = subprocess.run(['ansible-playbook', '-i', 'localhost,', str(path)], env=environment,
                                            capture_output=True, text=True, timeout=60)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    evidence = json.loads(output.read_text())
                    self.assertTrue(evidence['failed'])
                    self.assertEqual(evidence['instance_attempts'], 1)
                    self.assertTrue(evidence['global']['operation'])
                    if failure == 'global_release':
                        self.assertTrue(evidence['confirmed'])
                        self.assertEqual(evidence['instance']['operation'], {})
                        self.assertEqual(evidence['instance']['projects']['fixture']['status'], 'absent')
                    else:
                        self.assertFalse(evidence['confirmed'])
                        self.assertEqual(evidence['instance']['operation']['token'], 'same-job-id')
                        self.assertIn('plan', evidence['instance']['operation'])
                        self.assertEqual(evidence['instance']['projects']['fixture']['status'], 'present')

    def test_infrastructure_present_rescue_keeps_partial_proof_and_confirmed_commits(self):
        for confirmed in (False, True):
            with self.subTest(confirmed=confirmed):
                with tempfile.TemporaryDirectory(prefix='infra-present-failure-') as temporary:
                    directory = Path(temporary)
                    staged = directory / 'tasks'
                    staged.mkdir()
                    for name in ['usecase-infra-lifecycle-receipt.yml', 'usecase-lifecycle-present-fail.yml',
                                 'usecase-shared-vm-present-fail.yml']:
                        (staged / name).write_text((TASKS / name).read_text())
                    (staged / 'usecase-state-write.yml').write_text(yaml.safe_dump([
                        {'ansible.builtin.set_fact': {'fixture_instance_attempts': '{{ fixture_instance_attempts | int + 1 }}',
                                                     'fixture_persisted': '{{ usecase_instance_state }}'}}], sort_keys=False))
                    (staged / 'usecase-shared-vm-state-write.yml').write_text(yaml.safe_dump([
                        {'ansible.builtin.fail': {'msg': 'Unexpected unconfirmed shared write'}}]))
                    root_play = yaml.safe_load((ROOT / 'playbooks/usecase-aap-infra.yml').read_text())[0]
                    rescue = copy.deepcopy(next(task['rescue'] for task in root_play['tasks'] if 'rescue' in task))
                    prior = {'schema_version': 1, 'instance_key': 'aap-a', 'objects': {},
                        'projects': {'fixture': {'status': 'present', 'phases': {'infra': {'resources': []}},
                            'infrastructure': {'created_vms': [], 'complete': True, 'effects_complete': True}}},
                        'operation': {'token': 'same-job-id', 'action': 'present', 'project': 'fixture',
                            'status': 'in_progress', 'plan': {'marker': 'original-proof'}}}
                    current = copy.deepcopy(prior)
                    current['operation'] = {}
                    current['projects']['fixture']['infrastructure'] = receipt()
                    partial = receipt()
                    partial.update({'complete': False, 'effects_complete': False})
                    (directory / 'infra-receipt.json').write_text(json.dumps(partial))
                    output = directory / 'result.json'
                    play = [{'hosts': 'localhost', 'connection': 'local', 'gather_facts': False, 'no_log': True,
                        'vars': {'fixture_prior': prior, 'usecase_instance_state': current, 'fixture_persisted': current,
                            'fixture_instance_attempts': 0, 'usecase_state_claim_confirmed': True,
                            'usecase_state_write_uncertain': False,
                            'usecase_lifecycle_present_instance_commit_confirmed': confirmed,
                            'usecase_public_scratch': {'path': str(directory)}, 'usecase': {'project_label': 'fixture'},
                            'usecase_target_aap': 'aap-a', 'usecase_lifecycle_project': 'fixture',
                            'usecase_operation_project': 'fixture', 'usecase_operation_action': 'present',
                            'usecase_operation_token': 'same-job-id', 'usecase_shared_vm_claim_confirmed': False,
                            'usecase_infra_deployment_receipt': receipt(),
                            'usecase_infra_source': {'repository': 'fixture/repository', 'revision': '1' * 40}},
                        'tasks': [
                            {'ansible.builtin.set_fact': {'usecase_lifecycle_present_precommit_state': '{{ fixture_prior }}'}},
                            {'block': rescue, 'rescue': [{'ansible.builtin.set_fact': {'fixture_handled': True}}]},
                            {'ansible.builtin.copy': {'dest': str(output), 'mode': '0600', 'content':
                                "{{ {'attempts': fixture_instance_attempts, 'state': fixture_persisted, 'handled': fixture_handled | default(false)} | to_json }}"}}]}]
                    path = directory / 'present-failure.yml'
                    path.write_text(yaml.safe_dump(play, sort_keys=False))
                    environment = dict(os.environ, ANSIBLE_LOCAL_TEMP=str(directory / 'local'),
                        ANSIBLE_REMOTE_TEMP=str(directory / 'remote'), ANSIBLE_NOCOLOR='1')
                    result = subprocess.run(['ansible-playbook', '-i', 'localhost,', str(path)],env=environment,
                                            capture_output=True,text=True,timeout=60)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    evidence = json.loads(output.read_text())
                    self.assertTrue(evidence['handled'])
                    if confirmed:
                        self.assertEqual(evidence['attempts'], 0)
                        self.assertEqual(evidence['state'], current)
                    else:
                        self.assertEqual(evidence['attempts'], 1)
                        self.assertEqual(evidence['state']['operation']['token'], 'same-job-id')
                        self.assertEqual(evidence['state']['operation']['plan']['marker'], 'original-proof')
                        actual = evidence['state']['projects']['fixture']['infrastructure']
                        self.assertFalse(actual['complete'])
                        self.assertEqual(actual['created_vms'][0]['uuid'], DOMAIN)

    def test_native_retained_preexisting_reference_checks_have_no_vm_mutation_path(self):
        for failure in [None, 'wrong_provider', 'zero_provider', 'zero_domain', 'missing_vm', 'changed_uuid']:
            with self.subTest(failure=failure):
                with tempfile.TemporaryDirectory(prefix='reference-proof-') as temporary:
                    directory = Path(temporary)
                    canary = directory / 'existing-guest-disk'
                    canary.write_text('preexisting-runtime-data')
                    reference = vm(False)
                    reference['disks'] = [str(canary)]
                    if failure == 'zero_domain':
                        reference['uuid'] = '00000000-0000-0000-0000-000000000000'
                    actual_provider = PROVIDER
                    if failure == 'wrong_provider':
                        actual_provider = '22222222-3333-4444-5555-666666666666'
                    if failure == 'zero_provider':
                        actual_provider = '00000000-0000-0000-0000-000000000000'
                    caps = directory / 'capabilities.xml'
                    caps.write_text('<capabilities><host><uuid>' + actual_provider + '</uuid></host></capabilities>')
                    provider = yaml.safe_load((ROOT / 'playbooks/roles/libvirt_vm/tasks/retire-provider.yml').read_text())
                    provider[0]['ansible.builtin.command']['argv'] = ['cat', str(caps)]
                    provider_path = directory / 'provider.yml'
                    provider_path.write_text(yaml.safe_dump(provider, sort_keys=False))
                    native = yaml.safe_load((ROOT / 'playbooks/roles/libvirt_vm/tasks/retire-reference.yml').read_text())
                    actual_uuid = '33333333-4444-5555-6666-777777777777' if failure == 'changed_uuid' else DOMAIN
                    xml = '<domain><name>shared-guest</name><uuid>' + actual_uuid + '</uuid></domain>'
                    for index, task in enumerate(native):
                        if task.get('ansible.builtin.import_tasks') == 'retire-provider.yml':
                            task['ansible.builtin.import_tasks'] = str(provider_path)
                        elif task['name'] == 'Read current domain names for exact reference existence checks':
                            native[index] = {'ansible.builtin.set_fact': {'libvirt_vm_reference_domains':
                                {'list_vms': [] if failure == 'missing_vm' else ['shared-guest']}}}
                        elif task['name'] == 'Read only the current referenced domain definitions':
                            native[index] = {'ansible.builtin.set_fact': {'libvirt_vm_reference_xml':
                                {'results': [{'item': reference, 'get_xml': xml}]}}}
                        elif task['name'] == 'Read only the persistent referenced domain definitions':
                            native[index] = {'ansible.builtin.set_fact': {'libvirt_vm_reference_config_xml':
                                {'results': [{'item': reference, 'stdout': xml}]}}}
                    output = directory / 'result.json'
                    play = [{'hosts': 'localhost', 'connection': 'local', 'gather_facts': False, 'no_log': True,
                        'vars': {'libvirt_vm_reference_receipt': [reference], 'fixture_failed': False},
                        'tasks': [{'block': native, 'rescue': [{'ansible.builtin.set_fact': {'fixture_failed': True}}]},
                            {'ansible.builtin.copy': {'dest': str(output), 'mode': '0600', 'content':
                                "{{ {'failed': fixture_failed, 'vms': libvirt_vm_reference_outcomes | default([]), 'creation': libvirt_vm_reference_receipt[0].created_by_deploy_usecase} | to_json }}"}}]}]
                    path = directory / 'reference.yml'
                    path.write_text(yaml.safe_dump(play, sort_keys=False))
                    environment = dict(os.environ, ANSIBLE_LOCAL_TEMP=str(directory / 'local'),
                        ANSIBLE_REMOTE_TEMP=str(directory / 'remote'), ANSIBLE_NOCOLOR='1')
                    result = subprocess.run(['ansible-playbook', '-i', 'localhost,', str(path)],env=environment,
                                            capture_output=True,text=True,timeout=60)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    evidence = json.loads(output.read_text())
                    self.assertEqual(evidence['failed'], failure is not None)
                    self.assertFalse(evidence['creation'])
                    self.assertEqual(canary.read_text(), 'preexisting-runtime-data')
                    if failure is None:
                        self.assertEqual(evidence['vms'], [{'provider_uuid': PROVIDER, 'uuid': DOMAIN,
                                                            'name': 'shared-guest', 'exists': True}])
        # The independent entrypoint never reaches any VM/guest/AAP deletion play.
        plays = yaml.safe_load((ROOT / 'playbooks/vm-verify-references.yml').read_text())
        self.assertEqual(len(plays), 3)
        roles = [task['ansible.builtin.include_role']['tasks_from'] for play in plays for task in play['tasks']
                 if 'ansible.builtin.include_role' in task]
        self.assertEqual(roles, ['retire-reference'])
        source = yaml.safe_load((ROOT / 'playbooks/roles/libvirt_vm/tasks/retire-reference.yml').read_text())
        allowed = {'ansible.builtin.import_tasks', 'community.libvirt.virt', 'ansible.builtin.assert',
                   'ansible.builtin.command', 'community.general.xml', 'ansible.builtin.set_fact'}
        imports = []
        for task in source:
            modules = {key for key in task if key.startswith(('ansible.', 'community.'))}
            self.assertEqual(len(modules), 1)
            self.assertTrue(modules <= allowed)
            if 'ansible.builtin.import_tasks' in task:
                imports.append(task['ansible.builtin.import_tasks'])
            if 'community.libvirt.virt' in task:
                self.assertIn(task['community.libvirt.virt']['command'], ['list_vms', 'get_xml'])
                self.assertTrue(set(task['community.libvirt.virt']) <= {'name', 'command'})
            if 'ansible.builtin.command' in task:
                self.assertEqual(task['ansible.builtin.command']['argv'],
                    ['virsh', '--connect', 'qemu:///system', 'dumpxml', '{{ item.name }}', '--inactive'])
            if 'community.general.xml' in task:
                self.assertEqual(set(task['community.general.xml']), {'xmlstring', 'xpath', 'content'})
        self.assertEqual(imports, ['retire-provider.yml'])

    def test_actual_flow_places_global_commits_and_confirmations_around_all_instance_jobs(self):
        infra = yaml.safe_load((ROOT / 'playbooks/usecase-aap-infra.yml').read_text())[0]['tasks']
        block = next(task['block'] for task in infra if task['name'] == "Run the use case's infra playbook from its source repository")
        names = [task['name'] for task in block]
        self.assertLess(names.index('Claim shared VM changes before any owning infrastructure effects'), names.index("Run the use case's infra playbook"))
        self.assertLess(names.index('Protect global VM consumers before committing per-instance deployment state'), names.index('Commit only the verified AAP effects and owning infrastructure receipt'))
        verify = yaml.safe_load((TASKS / 'usecase-remove-verify.yml').read_text())
        names = [task['name'] for task in verify]
        self.assertLess(names.index('Persist verified global VM memberships while retaining the shared claim'), names.index('Persist the verified outcome and release this operation'))
        self.assertLess(names.index('Persist the verified outcome and release this operation'), names.index('Release the global VM claim only after both final records are durable'))
        remove = yaml.safe_load((ROOT / 'playbooks/usecase-remove.yml').read_text())[0]['tasks']
        block = next(task['block'] for task in remove if 'block' in task)
        names = [task['name'] for task in block]
        self.assertLess(names.index('Confirm the same AAP-bound shared VM claim before each later stage'), names.index('Retire only deployment-recorded infrastructure'))
        self.assertEqual(next(task for task in block if task['name'].startswith('Confirm the same'))['when'], "usecase_remove_phase != 'plan'")


if __name__ == '__main__':
    unittest.main()
