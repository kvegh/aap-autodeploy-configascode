"""Guard explicit saved-plan continuation using native provenance facts.

Effects remain in native Ansible/CoP. Synthetic evidence tests enforce the
metadata-only continuation contract; no live service or credential is needed.
Rationale: ../README.md#use-case-lifecycle-supporting-code.
"""

from copy import deepcopy
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('resume_lifecycle', ROOT / 'playbooks/filter_plugins/usecase_lifecycle.py')
MODEL = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODEL)
TOKEN = 'synthetic-original-operation'
SHA = 'a' * 40


def pending_fixture():
    empty = {'schema_version': 1, 'instance_key': 'fixture-aap', 'projects': {}, 'objects': {}, 'operation': {}}
    resources = MODEL.usecase_lifecycle_compile({'controller_templates': [{'name': 'Selected fixture', 'description': 'Original intent'}]})
    before = {item['key']: {'exists': False, 'id': None, 'definition': {}} for item in resources}
    plan = MODEL.usecase_lifecycle_plan(empty, 'fixture-aap', 'demo', 'present', resources, before)
    state = deepcopy(plan['pending_state'])
    state['operation'] = {'token': TOKEN, 'action': 'present', 'project': 'demo', 'status': 'failed', 'plan': plan}
    return state, resources, before


def request(state, resources, observations, **overrides):
    values = {'instance_key': 'fixture-aap', 'project': 'demo', 'phase': 'content', 'token': TOKEN,
              'observed_sha': SHA, 'expected_sha': SHA, 'source_job_id': 16}
    values.update(overrides)
    return MODEL.usecase_lifecycle_resume_request(state, values['instance_key'], values['project'], values['phase'],
        values['token'], values['observed_sha'], values['expected_sha'], resources, observations, values['source_job_id'])


def native_evidence(resources, observations):
    marker = {'id': 1, 'job': 16, 'counter': 10, 'event': 'playbook_on_task_start',
        'created': '2026-01-01T10:00:10Z', 'event_data': {'task': "Apply the use case's effective AAP content",
            'task_path': '/runner/project/playbooks/usecase-aap-content.yml:87'}}
    evidence = {'source_job': {'id': 16, 'status': 'failed', 'failed': True,
        'started': '2026-01-01T10:00:00Z', 'finished': '2026-01-01T10:05:00Z',
        'job_template': 14, 'playbook': 'playbooks/usecase-aap-content.yml',
        'extra_vars': {'usecase_name': 'Example', 'usecase_target_aap': 'fixture-aap'},
        'artifacts': {'usecase_operation_token': TOKEN},
        'summary_fields': {'created_by': {'id': 1}, 'job_template': {'id': 14, 'name': 'Deploy UseCase AAP content'}}},
        'apply_marker_events': [marker], 'job_events': [marker], 'activity_stream': [],
        'resource_metadata': [], 'active_jobs': [], 'inventory_children': [], 'inventory_sources': [],
        'inventory_updates': [], 'project_updates': []}
    for index, descriptor in enumerate(resources):
        key = descriptor['key']
        current = observations[key]
        if not current['exists']:
            continue
        subject, label, noun, module = MODEL._RESUME_CONTROLLER_PROOF[descriptor['variable']]
        task = f"Create/Update {label} {descriptor['identity']['name']} | Wait for finish the {noun} creation"
        evidence['job_events'] += [
            {'id': 10 + index * 3, 'job': 16, 'counter': 20 + index * 3, 'event': 'playbook_on_task_start',
             'created': '2026-01-01T10:01:00Z', 'event_data': {'role': descriptor['role'],
                'task_action': 'ansible.controller.' + module}},
            {'id': 11 + index * 3, 'job': 16, 'counter': 21 + index * 3, 'event': 'runner_on_start',
             'created': '2026-01-01T10:02:30Z', 'event_data': {'task': task, 'task_uuid': 'wait-' + str(index)}},
            {'id': 12 + index * 3, 'job': 16, 'counter': 22 + index * 3, 'event': 'runner_on_ok', 'changed': False,
             'created': '2026-01-01T10:03:00Z', 'event_data': {'task': task, 'task_uuid': 'wait-' + str(index),
                'role': 'collect_async_status', 'resolved_action': 'ansible.builtin.async_status'}}]
        evidence['resource_metadata'].append({'key': key, 'id': int(current['id']), 'name': descriptor['identity']['name'],
            'created': '2026-01-01T10:01:10Z', 'modified': current['version']})
        evidence['activity_stream'].append({'id': 50 + index, 'operation': 'create',
            'timestamp': '2026-01-01T10:01:11Z', 'summary_fields': {'actor': {'id': 1},
                subject: [{'id': int(current['id']), 'name': descriptor['identity']['name']}]}})
        if descriptor['variable'] in MODEL._RESUME_ACTIVE:
            evidence['active_jobs'].append({'key': key, 'count': 0, 'has_next': False, 'results': []})
    return evidence


def resume(state, resources, observations, evidence, **overrides):
    values = {'instance_key': 'fixture-aap', 'project': 'demo', 'phase': 'content', 'token': TOKEN,
              'observed_sha': SHA, 'expected_sha': SHA, 'source_job_id': 16, 'usecase_name': 'Example'}
    values.update(overrides)
    return MODEL.usecase_lifecycle_resume(state, values['instance_key'], values['project'], values['phase'],
        values['token'], values['observed_sha'], values['expected_sha'], resources, observations,
        values['source_job_id'], values['usecase_name'], evidence)


def applied_fixture():
    state, resources, observations = pending_fixture()
    descriptor = state['operation']['plan']['verify'][0]
    observations[descriptor['key']] = {'exists': True, 'id': 31,
        'definition': {key: value for key, value in descriptor['definition'].items() if key not in descriptor['control_fields']},
        'version': '2026-01-01T10:01:10Z', 'children': [], 'children_complete': True}
    return state, resources, observations, native_evidence(resources, observations)


def generated_children_fixture():
    empty = {'schema_version': 1, 'instance_key': 'fixture-aap', 'projects': {}, 'objects': {}, 'operation': {}}
    resources = MODEL.usecase_lifecycle_compile({
        'controller_projects': [{'name': 'Import code', 'scm_type': 'git', 'scm_url': 'https://example.invalid/repo.git',
                                 'wait': True, 'update_project': True}],
        'controller_inventories': [{'name': 'Imported inventory'}],
        'controller_inventory_sources': [{'name': 'Imported source', 'inventory': 'Imported inventory', 'source': 'scm',
            'source_project': 'Import code', 'source_path': 'inventory/hosts.yml', 'wait': True, 'update_on_launch': True}]})
    before = {item['key']: {'exists': False, 'id': None, 'definition': {}} for item in resources}
    plan = MODEL.usecase_lifecycle_plan(empty, 'fixture-aap', 'demo', 'present', resources, before)
    state = deepcopy(plan['pending_state'])
    state['operation'] = {'token': TOKEN, 'action': 'present', 'project': 'demo', 'status': 'failed', 'plan': plan}
    observations = {}
    for index, item in enumerate(plan['verify']):
        observations[item['key']] = {'exists': True, 'id': 31 + index, 'version': '2026-01-01T10:01:10Z',
            'definition': {key: value for key, value in item['definition'].items() if key not in item['control_fields']},
            'children': [], 'children_complete': True}
    project = next(item for item in resources if item['variable'] == 'controller_projects')
    inventory = next(item for item in resources if item['variable'] == 'controller_inventories')
    source = next(item for item in resources if item['variable'] == 'controller_inventory_sources')
    project_id, inventory_id, source_id = [observations[item['key']]['id'] for item in (project, inventory, source)]
    evidence = native_evidence(resources, observations)
    next(row for row in evidence['resource_metadata'] if row['key'] == project['key'])['scm_revision'] = 'original-revision'
    evidence['project_updates'] = [{'id': 70, 'project': project_id, 'started': '2026-01-01T10:01:30Z',
        'finished': '2026-01-01T10:02:00Z', 'status': 'successful', 'failed': False, 'scm_revision': 'original-revision'}]
    evidence['inventory_updates'] = [{'id': 71, 'inventory_source': source_id, 'source_project': project_id,
        'source_project_update': 70, 'started': '2026-01-01T10:02:01Z', 'finished': '2026-01-01T10:02:30Z',
        'status': 'successful', 'failed': False}]
    evidence['inventory_sources'] = [{'id': source_id, 'inventory': inventory_id, 'source_project': project_id,
        'source': 'scm', 'source_path': 'inventory/hosts.yml'}]
    child = {'kind': 'controller_hosts', 'id': 61, 'modified': '2026-01-01T10:02:11Z'}
    observations[inventory['key']]['children'] = [child]
    evidence['inventory_children'] = [{'kind': 'hosts', 'id': 61, 'inventory_key': inventory['key'], 'inventory': inventory_id,
        'source_ids': [source_id], 'created': '2026-01-01T10:02:10Z', 'modified': child['modified']}]
    return state, resources, observations, evidence


class PresentResumeTests(unittest.TestCase):
    def test_generated_children_require_exact_original_source_and_successful_sync_lineage(self):
        state, resources, observations, evidence = generated_children_fixture()
        plan = resume(state, resources, observations, evidence)
        self.assertEqual(plan['apply'], [])
        self.assertEqual(plan['result_state'], state['operation']['plan']['result_state'])
        selected = request(state, resources, observations)
        self.assertEqual(selected['inventory_children'][0]['kind'], 'hosts')

    def test_foreign_changed_or_unlinked_generated_children_are_refused(self):
        for mutation in ['foreign_source', 'path', 'project', 'failed_update', 'linked_update', 'late_child']:
            state, resources, observations, evidence = generated_children_fixture()
            if mutation == 'foreign_source': evidence['inventory_children'][0]['source_ids'] = [999]
            elif mutation == 'path': evidence['inventory_sources'][0]['source_path'] = 'different.yml'
            elif mutation == 'project': evidence['inventory_sources'][0]['source_project'] = 999
            elif mutation == 'failed_update': evidence['inventory_updates'][0]['failed'] = True
            elif mutation == 'linked_update': evidence['inventory_updates'][0]['source_project_update'] = 999
            else:
                evidence['inventory_children'][0]['created'] = '2026-01-01T10:04:00Z'
                evidence['inventory_children'][0]['modified'] = '2026-01-01T10:04:00Z'
                inventory = next(item for item in resources if item['variable'] == 'controller_inventories')
                observations[inventory['key']]['children'][0]['modified'] = '2026-01-01T10:04:00Z'
            with self.subTest(mutation=mutation):
                with self.assertRaises(MODEL.LifecycleError): resume(state, resources, observations, evidence)

    def test_originally_absent_optional_references_remain_unselected_and_cannot_be_adopted(self):
        empty = {'schema_version': 1, 'instance_key': 'fixture-aap', 'projects': {}, 'objects': {}, 'operation': {}}
        resources = MODEL.usecase_lifecycle_compile({'controller_labels': [{'name': 'Consumer label'}],
            'usecase_shared_resources': [{'variable': 'controller_templates', 'identity': {'name': 'Optional runtime'},
                'shared_object': True, 'shared_by': ['demo', 'provider']}]}, empty, project='demo')
        before = {item['key']: {'exists': False, 'id': None, 'definition': {}} for item in resources}
        plan = MODEL.usecase_lifecycle_plan(empty, 'fixture-aap', 'demo', 'present', resources, before)
        state = deepcopy(plan['pending_state'])
        state['operation'] = {'token': TOKEN, 'action': 'present', 'project': 'demo', 'status': 'failed', 'plan': plan}
        omitted = set(before) - {item['key'] for item in plan['verify']}
        self.assertEqual(len(omitted), 1)
        self.assertEqual(request(state, resources, before)['resources'], [])
        before[next(iter(omitted))] = {'exists': True, 'id': 99, 'definition': {'name': 'Optional runtime'}}
        with self.assertRaises(MODEL.LifecycleError): request(state, resources, before)

    def test_proven_already_applied_object_preserves_original_baseline_and_claim(self):
        state, resources, observations, evidence = applied_fixture()
        original = deepcopy((state, resources, observations, evidence))
        plan = resume(state, resources, observations, evidence)
        self.assertEqual(plan['apply'], [])
        self.assertEqual(plan['verify'][0]['expected_id'], 31)
        self.assertEqual(plan['result_state'], state['operation']['plan']['result_state'])
        self.assertEqual(plan['pending_state']['operation']['plan'], state['operation']['plan'])
        self.assertEqual(plan['pending_state']['operation']['token'], TOKEN)
        self.assertEqual(plan['pending_state']['operation']['resume']['receipts'][resources[0]['key']]['audit_ids'], [50])
        self.assertEqual((state, resources, observations, evidence), original)
        self.assertFalse(plan['result_state']['objects'][resources[0]['key']]['baseline']['exists'])

    def test_original_missing_effect_remains_without_adopting_any_current_identity(self):
        state, resources, observations = pending_fixture()
        plan = resume(state, resources, observations, native_evidence(resources, observations))
        self.assertEqual(plan['apply'], state['operation']['plan']['apply'])
        self.assertEqual(plan['pending_state']['operation']['resume']['receipts'], {})

    def test_missing_foreign_or_unfinished_native_proof_is_refused(self):
        for mutation in ['artifact', 'template', 'target', 'actor', 'audit', 'wait', 'uuid', 'launch', 'version', 'active']:
            state, resources, observations, evidence = applied_fixture()
            if mutation == 'artifact': evidence['source_job']['artifacts']['usecase_operation_token'] = 'another'
            elif mutation == 'template': evidence['source_job']['playbook'] = 'other.yml'
            elif mutation == 'target': evidence['source_job']['extra_vars']['usecase_target_aap'] = 'other'
            elif mutation == 'actor': evidence['activity_stream'][0]['summary_fields']['actor']['id'] = 2
            elif mutation == 'audit': evidence['activity_stream'] = []
            elif mutation == 'wait': evidence['job_events'][-1]['event'] = 'runner_on_failed'
            elif mutation == 'uuid': evidence['job_events'][-1]['event_data']['task_uuid'] = 'unrelated'
            elif mutation == 'launch': evidence['job_events'][1]['created'] = '2026-01-01T10:02:00Z'
            elif mutation == 'version': evidence['resource_metadata'][0]['modified'] = '2026-01-01T10:06:00Z'
            else: evidence['active_jobs'][0].update({'count': 1, 'results': [{'id': 99, 'status': 'running'}]})
            with self.subTest(mutation=mutation):
                with self.assertRaises(MODEL.LifecycleError): resume(state, resources, observations, evidence)

    def test_later_modification_and_untracked_child_are_refused(self):
        for mutation in ['later', 'foreign_child']:
            state, resources, observations, evidence = applied_fixture()
            if mutation == 'later':
                observations[resources[0]['key']]['version'] = '2026-01-01T10:06:00Z'
                evidence['resource_metadata'][0]['modified'] = '2026-01-01T10:06:00Z'
            else:
                observations[resources[0]['key']]['children'] = [{'kind': 'controller_schedules', 'id': 88,
                                                               'modified': '2026-01-01T10:01:10Z'}]
            with self.subTest(mutation=mutation):
                with self.assertRaises(MODEL.LifecycleError): resume(state, resources, observations, evidence)

    def test_proven_partial_configuration_retains_only_original_remaining_effect(self):
        state, resources, observations, evidence = applied_fixture()
        observations[resources[0]['key']]['definition']['description'] = 'Original unfinished value'
        plan = resume(state, resources, observations, evidence)
        self.assertEqual(len(plan['apply']), 1)
        self.assertEqual(plan['apply'][0]['expected_id'], 31)
        self.assertEqual(plan['apply'][0]['definition']['description'], 'Original intent')
        self.assertFalse(plan['result_state']['objects'][resources[0]['key']]['baseline']['exists'])

    def test_native_metadata_projection_drops_results_inputs_and_audit_changes(self):
        event = {'id': 8, 'job': 16, 'event': 'runner_on_ok', 'created': '2026-01-01T10:01:00Z',
                 'event_data': {'task': 'selected wait', 'task_uuid': 'fixture-uuid',
                     'res': {'password': 'synthetic-sensitive'}, 'task_args': 'synthetic-sensitive'}}
        projected = MODEL.usecase_lifecycle_resume_project(event, 'events')
        self.assertEqual(projected['event_data'], {'task': 'selected wait', 'task_uuid': 'fixture-uuid'})
        audit = {'id': 9, 'operation': 'create', 'changes': 'synthetic-sensitive',
                 'summary_fields': {'actor': {'id': 1, 'username': 'private actor'},
                     'credential': [{'id': 5, 'name': 'Selected fixture', 'inputs': 'synthetic-sensitive'}]}}
        projected = MODEL.usecase_lifecycle_resume_project(audit, 'audits')
        self.assertEqual(projected, {'id': 9, 'operation': 'create',
            'summary_fields': {'actor': {'id': 1}, 'credential': [{'id': 5, 'name': 'Selected fixture'}]}})
        resource = MODEL.usecase_lifecycle_resume_project({'id': 1, 'inputs': 'synthetic-sensitive',
            'variables': 'synthetic-sensitive', 'modified': 'version'}, 'resources')
        self.assertEqual(resource, {'id': 1, 'modified': 'version'})

    def test_source_job_projection_keeps_only_inert_selectors_and_operation_artifact(self):
        job = {'id': 16, 'extra_vars': '{"usecase_name":"Example","usecase_target_aap":"fixture-aap","password":"synthetic-sensitive"}',
               'artifacts': {'usecase_operation_token': TOKEN, 'password': 'synthetic-sensitive'},
               'summary_fields': {'created_by': {'id': 1, 'username': 'private actor'}}}
        projected = MODEL.usecase_lifecycle_resume_project(job, 'job')
        self.assertEqual(projected['extra_vars'], {'usecase_name': 'Example', 'usecase_target_aap': 'fixture-aap'})
        self.assertEqual(projected['artifacts'], {'usecase_operation_token': TOKEN})
        self.assertEqual(projected['summary_fields'], {'created_by': {'id': 1}})
        job['extra_vars'] = '{"usecase_name":"{{ 7 * 7 }}"}'
        with self.assertRaises(MODEL.LifecycleError):
            MODEL.usecase_lifecycle_resume_project(job, 'job')

    def test_native_page_projection_retains_count_without_response_url(self):
        raw = {'count': 2, 'next': 'https://unrelated.invalid/', 'results': [{'id': 1, 'status': 'running'}]}
        projected = MODEL.usecase_lifecycle_resume_project(raw, 'active_jobs')
        self.assertEqual(projected, {'count': 2, 'has_next': True, 'results': [{'id': 1, 'status': 'running'}]})
        for malformed in [{'count': True, 'results': []}, {'count': 0, 'results': [{'id': 1}]}]:
            with self.assertRaises(MODEL.LifecycleError):
                MODEL.usecase_lifecycle_resume_project(malformed, 'active_jobs')

    def test_exact_failed_claim_selects_no_unobserved_metadata_or_mutations(self):
        state, resources, observations = pending_fixture()
        original = deepcopy((state, resources, observations))
        selected = request(state, resources, observations)
        self.assertEqual(selected, {'source_job_id': 16, 'resources': [], 'inventory_children': [], 'inventory_sources': []})
        self.assertEqual((state, resources, observations), original)
        self.assertEqual(state['operation']['plan']['preconditions'], observations)

    def test_wrong_instance_project_phase_token_blob_or_source_job_is_refused(self):
        state, resources, observations = pending_fixture()
        for overrides in [{'instance_key': 'another-aap'}, {'project': 'another'}, {'phase': 'config'},
                          {'token': 'another'}, {'observed_sha': 'b' * 40}, {'expected_sha': ''},
                          {'expected_sha': 'x' * 40}, {'source_job_id': 0}, {'source_job_id': True}]:
            with self.subTest(fields=list(overrides)):
                with self.assertRaises(MODEL.LifecycleError):
                    request(state, resources, observations, **overrides)

    def test_active_or_uncertain_claim_and_missing_original_plan_are_refused(self):
        for field, value in [('status', 'in_progress'), ('status', 'uncertain'), ('action', 'remove'), ('plan', {})]:
            state, resources, observations = pending_fixture()
            state['operation'][field] = value
            with self.subTest(field=field, value=value):
                with self.assertRaises(MODEL.LifecycleError):
                    request(state, resources, observations)

    def test_changed_source_intent_or_sharing_and_missing_observation_are_refused(self):
        for mutation in ['definition', 'sharing', 'key', 'observation']:
            state, resources, observations = pending_fixture()
            if mutation == 'definition':
                resources[0]['definition']['description'] = 'Different intent'
            elif mutation == 'sharing':
                resources[0]['declared_shared_by'] = ['unrelated']
            elif mutation == 'key':
                resources[0]['key'] = 'another'
            else:
                observations = {}
            with self.subTest(mutation=mutation):
                with self.assertRaises(MODEL.LifecycleError):
                    request(state, resources, observations)

    def test_current_native_ids_are_selectors_not_adoption_receipts(self):
        state, resources, observations = pending_fixture()
        key = resources[0]['key']
        observations[key] = {'exists': True, 'id': '31', 'definition': {'name': 'Selected fixture'},
                             'version': '2026-01-01T10:01:00Z'}
        selected = request(state, resources, observations)
        self.assertEqual(selected['resources'], [{'key': key, 'variable': 'controller_templates', 'id': 31, 'expected_version': '2026-01-01T10:01:00Z'}])
        self.assertEqual(state['objects'], {})
        self.assertEqual(state['operation']['plan']['preconditions'][key]['exists'], False)


if __name__ == '__main__':
    unittest.main()
