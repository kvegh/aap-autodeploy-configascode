"""Exercise the native observation tasks and pinned CoP template exporter.

Only the Platform API lookup is replaced by local fixture data. The actual CoP
exporter and native task guards run; no live AAP or new dependency is required.
The small fixture filter checks the adapter boundary, not lifecycle plan logic.
Justification: ../README.md#use-case-lifecycle-supporting-code.
"""

import copy
import json
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
COLLECTION_ROOTS = [Path(value) for value in os.environ.get(
    "ANSIBLE_COLLECTIONS_PATH", os.environ.get("ANSIBLE_COLLECTIONS_PATHS", "")
).split(os.pathsep) if value]
COLLECTION_ROOTS += [Path.home() / ".ansible/collections", Path("/usr/share/ansible/collections")]
COLLECTIONS = next((path for path in COLLECTION_ROOTS if
                    (path / "ansible_collections/infra/aap_configuration_extended").is_dir()), None)

LOOKUP = r'''from ansible.plugins.lookup import LookupBase
from ansible.errors import AnsibleError
import copy
class LookupModule(LookupBase):
    def run(self, terms, variables=None, **kwargs):
        if kwargs.get('verify_ssl') is not True:
            raise AnsibleError('TLS verification was disabled')
        endpoint = terms[0].strip('/')
        if endpoint == 'api/gateway/v1/ping':
            return [{'version': '2.7.0'}]
        if kwargs.get('oauth_token') != 'fixture-only':
            raise AnsibleError('Unexpected fixture authentication')
        parameters = kwargs.get('query_params', {})
        if 'id' in parameters and int(parameters['id']) != 17:
            raise AnsibleError('Exporter widened selected identity')
        if endpoint.endswith(('role_team_assignments', 'role_user_assignments')) and not parameters:
            raise AnsibleError('Unfiltered assignment read')
        if 'project' in parameters and int(parameters['project']) != 17:
            raise AnsibleError('Project child query widened parent identity')
        data = variables['fixture_api'].get(endpoint)
        if data is None:
            raise AnsibleError('Unexpected API read: ' + endpoint)
        return copy.deepcopy(data if isinstance(data, list) else [data])
'''

FILTER = r'''from ansible.errors import AnsibleFilterError
class FilterModule:
    def filters(self):
        return {'usecase_lifecycle_observe': self.observe}
    @staticmethod
    def observe(descriptor, response):
        if descriptor.get('singleton'):
            if not isinstance(response, dict):
                raise AnsibleFilterError('Settings were not passed as a mapping')
            return {'exists': True, 'id': None, 'definition': {'settings': response}}
        if not response:
            return {'exists': False, 'id': None, 'definition': {}}
        item = response[0]
        if 'name' in descriptor['identity'] and item.get('name') != descriptor['identity']['name']:
            raise AnsibleFilterError('Identity mismatch')
        definition = item.get('lifecycle_definition', item)
        for field in descriptor.get('related_required', []):
            if field not in definition:
                raise AnsibleFilterError('Missing actual related capture: ' + field)
        return {'exists': True, 'id': item.get('id', item.get('pulp_href')), 'definition': definition,
                'children': item.get('lifecycle_children', []),
                'children_complete': item.get('lifecycle_children_complete', False),
                'capture_complete': item.get('lifecycle_capture_complete', False),
                'components': item.get('lifecycle_components', {})}
'''


def template(kind):
    """A representative Controller response with the exporter-required fields."""
    item = {
        'id': 17, 'name': 'Selected template', 'description': 'Original description',
        'organization': 3, 'inventory': 8, 'project': 5, 'execution_environment': 6,
        'summary_fields': {'organization': {'id': 3, 'name': 'Example'},
                           'inventory': {'id': 8, 'name': 'Example inventory'},
                           'project': {'id': 5, 'name': 'Example project'},
                           'execution_environment': {'id': 6, 'name': 'Example EE'},
                           'credentials': [{'id': 9, 'name': 'Example credential'}]},
        'extra_vars': 'message: fixture', 'job_type': 'run', 'playbook': 'fixture.yml',
        'scm_branch': '', 'limit': '', 'job_tags': '', 'skip_tags': '',
        'start_at_task': '', 'host_config_key': '', 'webhook_service': '',
        'webhook_credential': None, 'survey_enabled': True,
        'related': {},
    }
    for key in ['ask_variables_on_launch', 'ask_tags_on_launch', 'ask_skip_tags_on_launch',
                'ask_inventory_on_launch', 'ask_scm_branch_on_launch', 'ask_limit_on_launch',
                'ask_verbosity_on_launch', 'ask_credentials_on_launch', 'ask_credential_on_launch',
                'ask_execution_environment_on_launch', 'ask_forks_on_launch',
                'ask_instance_groups_on_launch', 'ask_job_slice_count_on_launch',
                'ask_job_type_on_launch', 'ask_labels_on_launch', 'ask_timeout_on_launch',
                'ask_diff_mode_on_launch', 'become_enabled', 'diff_mode', 'allow_simultaneous',
                'use_fact_cache', 'force_handlers', 'prevent_instance_group_fallback']:
        item[key] = False
    for key in ['forks', 'job_slice_count', 'timeout', 'verbosity']:
        item[key] = 0
    path = 'api/controller/v2/' + kind + '/17/'
    for relation in ['labels', 'notification_templates_error', 'notification_templates_started',
                     'notification_templates_success', 'notification_templates_approvals',
                     'instance_groups', 'survey_spec', 'schedules']:
        item['related'][relation] = '/' + path + relation + '/'
    return item


def group():
    return {'id': 17, 'name': 'Selected group', 'description': 'Original group', 'inventory': 8, 'variables': '{}',
            'summary_fields': {'inventory': {'id': 8, 'name': 'Example inventory'}},
            'related': {'hosts': '/api/controller/v2/groups/17/hosts/',
                        'children': '/api/controller/v2/groups/17/children/'}}


def parent(variable):
    kind = {'controller_inventories': 'inventories', 'controller_projects': 'projects',
            'aap_organizations': 'organizations'}[variable]
    prefix = 'api/gateway/v1/' if variable == 'aap_organizations' else 'api/controller/v2/'
    relations = {'controller_inventories': ['hosts', 'groups', 'inventory_sources', 'job_templates'],
                 'controller_projects': ['job_templates', 'scm_inventory_sources', 'schedules'],
                 'aap_organizations': ['teams', 'inventories', 'projects', 'credentials',
                                       'workflow_job_templates', 'notification_templates',
                                       'execution_environments']}[variable]
    return {'id': 17, 'name': 'Selected parent', 'organization': 3,
            'summary_fields': {'organization': {'id': 3, 'name': 'Example'}},
            'related': {field: '/' + prefix + kind + '/17/' + field + '/' for field in relations}}


class ResourceObservationTests(unittest.TestCase):
    def run_observer(self, variable='controller_workflows', records=None, singleton=False, password=False, child_changes=None, capture_full=False, descriptor_changes=None, actual_filter=False):
        runner = shutil.which('ansible-playbook')
        if not runner:
            self.skipTest('Existing ansible-playbook is required')
        if COLLECTIONS is None:
            self.skipTest('Existing pinned CoP collection is required')
        parent_kind = {'controller_inventories': 'inventories', 'controller_projects': 'projects',
                       'aap_organizations': 'organizations'}.get(variable)
        prefix = 'api/controller/v2/'
        related_required = []
        managed_fields = []
        if variable == 'hub_collection_repositories':
            kind = 'repositories/ansible/ansible'
            prefix = 'api/galaxy/pulp/api/v3/'
            current = {'pulp_href': '/api/galaxy/pulp/api/v3/repositories/ansible/ansible/repository-id/',
                       'name': 'Selected repository', 'description': 'Original repository', 'related': {},
                       'private': False, 'retain_repo_versions': None, 'remote': None}
            identity = {'name': current['name']}
            related_required = ['distribution']
        elif parent_kind:
            kind = parent_kind
            current = parent(variable)
            identity = {'name': 'Selected parent', 'organization': 'Example'}
            if variable == 'aap_organizations':
                prefix = 'api/gateway/v1/'
                identity = {'name': 'Selected parent'}
        elif variable in ['gateway_role_team_assignments', 'gateway_role_user_assignments']:
            kind = 'role_team_assignments' if variable == 'gateway_role_team_assignments' else 'role_user_assignments'
            actor = 'team' if variable == 'gateway_role_team_assignments' else 'user'
            prefix = 'api/gateway/v1/'
            current = {'id': 17, actor: 21, 'role_definition': 22, 'object_id': 23, 'related': {}}
            identity = {actor: 'Example actor', 'role_definition': 'Example role',
                        'assignment_objects': [{'name': 'Example target', 'type': 'awx.inventory', 'organization': 'Example'}]}
        elif variable == 'organization_galaxy_credentials':
            kind = 'organizations'
            current = {'id': 17, 'name': 'Selected organization', 'related': {
                'galaxy_credentials': '/api/controller/v2/organizations/17/galaxy_credentials/'}}
            identity = {'name': current['name']}
            related_required = ['galaxy_credentials']
        elif variable == 'controller_groups':
            kind = 'groups'
            current = group()
            identity = {'name': 'Selected group', 'inventory': 'Example inventory'}
            related_required = ['hosts', 'children']
            managed_fields = ['hosts', 'children']
        elif variable in ['controller_hosts', 'controller_credentials']:
            kind = 'hosts' if variable == 'controller_hosts' else 'credentials'
            current = {'id': 17, 'name': 'Selected object', 'description': 'Original object',
                       'organization': 3, 'inventory': 8, 'has_inventory_sources': False,
                       'enabled': False, 'managed': False, 'variables': 'message: original',
                       'inputs': {'username': 'fixture', 'password': '$encrypted$'},
                       'summary_fields': {'organization': {'id': 3, 'name': 'Example'},
                                          'inventory': {'id': 8, 'name': 'Example inventory'},
                                          'credential_type': {'name': 'Machine'}},
                       'related': {}}
            if variable == 'controller_hosts':
                current['related']['groups'] = '/api/controller/v2/hosts/17/groups/'
                identity = {'name': current['name'], 'inventory': 'Example inventory'}
            else:
                current['related']['input_sources'] = '/api/controller/v2/credentials/17/input_sources/'
                identity = {'name': current['name'], 'organization': 'Example'}
        else:
            kind = 'job_templates' if variable == 'controller_templates' else 'workflow_job_templates'
            current = template(kind)
            identity = {'name': 'Selected template', 'organization': 'Example'}
            related_required = ['survey_spec']
            if variable == 'controller_workflows':
                related_required.append('simplified_workflow_nodes')
        if capture_full and variable == 'controller_inventories':
            current.update(description='Original inventory', kind='', variables='message: original',
                           total_inventory_sources=0, total_groups=0, has_inventory_sources=False)
            current['related']['labels'] = '/api/controller/v2/inventories/17/labels/'
        if capture_full and variable == 'controller_groups':
            current['related']['parents'] = '/api/controller/v2/groups/17/parents/'
        endpoint = prefix + kind + '/'
        query = {key if key == 'name' else key + '__name': value for key, value in identity.items()}
        if singleton:
            endpoint = 'api/controller/v2/settings/all/'
            identity = {'setting': 'SAMPLE_SETTING'}
            query = {}
            related_required = []
        rows = [current] if records is None else copy.deepcopy(records)
        api = {endpoint.strip('/'): {'SAMPLE_SETTING': False} if singleton else rows}
        for relation, path in current['related'].items():
            api[path.strip('/')] = ({'name': 'Example survey', 'description': '', 'spec': [{
                'question_name': 'Choose', 'question_description': '', 'required': False,
                'type': 'password' if password else 'text', 'variable': 'choice',
                'default': '$encrypted$' if password else 'literal value',
                'min': 0, 'max': 100, 'choices': ''}]} if relation == 'survey_spec' else [])
        if parent_kind:
            first_relation = next(iter(current['related']))
            api[current['related'][first_relation].strip('/')] = [{
                'id': 51, 'name': 'Deployment child', 'modified': '2026-01-01T10:00:00Z',
                'inputs': {'token': 'fixture-secret-marker'}}]
        if variable == 'controller_groups':
            api['api/controller/v2/groups/17/hosts'] = [
                {'id': 25, 'name': 'second host', 'inventory': 8},
                {'id': 24, 'name': 'first host', 'inventory': 8}]
            api['api/controller/v2/groups/17/children'] = [
                {'id': 21, 'name': 'child group', 'inventory': 8}]
        api['api/controller/v2/workflow_job_template_nodes'] = [{
            'id': 44, 'identifier': 'first', 'summary_fields': {
                'unified_job_template': {'id': 17, 'name': 'Selected template',
                                         'unified_job_type': 'job'}},
            'verbosity': 0, 'limit': '', 'job_type': 'run', 'all_parents_must_converge': False,
            'extra_data': {}, 'success_nodes': [], 'always_nodes': [], 'failure_nodes': [],
            'related': {}}]
        api['api/controller/v2/job_templates'] = [template('job_templates')]
        descriptor = {'key': 'selected', 'composite': variable if variable == 'organization_galaxy_credentials' else '', 'variable': variable, 'identity': identity,
                      'endpoint': endpoint, 'query': query, 'singleton': singleton,
                      'definition': {}, 'managed_fields': managed_fields,
                      'related_required': related_required, 'capture_full': capture_full}
        if variable in ['gateway_role_team_assignments', 'gateway_role_user_assignments']:
            actor = 'team' if variable == 'gateway_role_team_assignments' else 'user'
            actor_field = 'name' if actor == 'team' else 'username'
            actor_endpoint = 'api/gateway/v1/' + ('teams/' if actor == 'team' else 'users/')
            descriptor.update(composite='gateway_role_assignment', query=None, definition=dict(identity, state='present'), selectors={
                'actor': {'endpoint': actor_endpoint, 'query': {actor_field: 'Example actor'},
                          'identity': {actor_field: 'Example actor'}},
                'role_definition': {'endpoint': 'api/gateway/v1/role_definitions/', 'query': {'name': 'Example role'},
                                    'identity': {'name': 'Example role'}},
                'target': {'endpoint': 'api/controller/v2/inventories/',
                           'query': {'name': 'Example target', 'organization__name': 'Example'},
                           'identity': {'name': 'Example target', 'organization': 'Example'},
                           'content_type': 'awx.inventory'}})
            api[actor_endpoint.strip('/')] = [{'id': 21, actor_field: 'Example actor'}]
            api['api/gateway/v1/role_definitions'] = [{'id': 22, 'name': 'Example role', 'content_type': 'awx.inventory'}]
            api['api/controller/v2/inventories'] = [{'id': 23, 'name': 'Example target',
                'summary_fields': {'organization': {'name': 'Example'}}}]
        if variable == 'hub_collection_repositories':
            descriptor['definition'] = {'name': identity['name'], 'distribution': {'name': 'Selected distribution', 'state': 'present'}}
            api['api/galaxy/pulp/api/v3/distributions/ansible/ansible'] = [{
                'pulp_href': '/api/galaxy/pulp/api/v3/distributions/ansible/ansible/distribution-id/',
                'name': 'Selected distribution', 'base_path': 'Selected distribution', 'repository': current['pulp_href'],
                'pulp_last_updated': '2026-01-01T10:00:00Z'}]
        descriptor.update(descriptor_changes or {})
        for path, value in (child_changes or {}).items():
            api[path.strip('/')] = value
        with tempfile.TemporaryDirectory(prefix='usecase-observe-test-') as temporary:
            directory = Path(temporary)
            plugin = directory / 'collections/ansible_collections/ansible/platform/plugins/lookup/gateway_api.py'
            plugin.parent.mkdir(parents=True)
            plugin.write_text(LOOKUP)
            filters = directory / 'filter_plugins'
            filters.mkdir()
            (filters / 'fixture.py').write_text(
                (ROOT / 'playbooks/filter_plugins/usecase_lifecycle.py').read_text() if actual_filter else FILTER)
            result_file = directory / 'result.json'
            play = [{'name': 'Exercise selected observation', 'hosts': 'localhost',
                     'connection': 'local', 'gather_facts': False,
                     'vars': {'aap_hostname': 'https://aap.example.invalid', 'aap_token': 'fixture-only',
                              'aap_validate_certs': True, 'fixture_api': api,
                              'usecase_observation_resources': [descriptor]},
                     'tasks': [{'ansible.builtin.include_tasks': str(ROOT / 'playbooks/tasks/usecase-resource-observe.yml')},
                               {'ansible.builtin.copy': {'content': '{{ usecase_observations | to_json }}',
                                                        'dest': str(result_file), 'mode': '0600'}}]}]
            playbook = directory / 'fixture.yml'
            playbook.write_text(yaml.safe_dump(play))
            environment = dict(os.environ, ANSIBLE_NOCOLOR='1',
                               ANSIBLE_LOCAL_TEMP=str(directory / 'local'),
                               ANSIBLE_REMOTE_TEMP=str(directory / 'remote'),
                               ANSIBLE_COLLECTIONS_PATH=str(directory / 'collections') + os.pathsep + str(COLLECTIONS),
                               ANSIBLE_FILTER_PLUGINS=str(filters))
            process = subprocess.run([runner, '-i', 'localhost,', str(playbook)], env=environment,
                                     capture_output=True, text=True, timeout=60)
            result = json.loads(result_file.read_text()) if result_file.exists() else None
            return process.returncode, process.stdout + process.stderr, result

    def test_native_cop_export_preserves_selected_workflow_nodes_and_survey(self):
        code, output, observed = self.run_observer()
        self.assertEqual(code, 0, output)
        definition = observed['selected']['definition']
        self.assertEqual(observed['selected']['id'], 17)
        self.assertEqual(definition['simplified_workflow_nodes'][0]['identifier'], 'first')
        self.assertEqual(definition['simplified_workflow_nodes'][0]['unified_job_template'], 'Selected template')
        self.assertEqual(definition['survey_spec']['spec'][0]['variable'], 'choice')

    def test_native_cop_export_preserves_selected_job_survey_and_credentials(self):
        code, output, observed = self.run_observer(variable='controller_templates')
        self.assertEqual(code, 0, output)
        self.assertEqual(observed['selected']['id'], 17)
        self.assertEqual(observed['selected']['definition']['survey_spec']['spec'][0]['variable'], 'choice')
        self.assertEqual(observed['selected']['definition']['credentials'], ['Example credential'])

    def test_masked_survey_default_remains_unknown_instead_of_becoming_empty(self):
        code, output, observed = self.run_observer(variable='controller_templates', password=True)
        self.assertEqual(code, 0, output)
        default = observed['selected']['definition']['survey_spec']['spec'][0]['default']
        self.assertEqual(default, '$encrypted$')

    def test_group_membership_uses_only_the_verified_group_and_inventory(self):
        code, output, observed = self.run_observer(variable='controller_groups')
        self.assertEqual(code, 0, output)
        definition = observed['selected']['definition']
        self.assertEqual(observed['selected']['id'], 17)
        self.assertEqual(definition['hosts'], ['first host', 'second host'])
        self.assertEqual(definition['children'], ['child group'])

    def test_group_in_other_inventory_is_rejected_before_related_reads(self):
        wrong = group()
        wrong['summary_fields']['inventory']['name'] = 'Unrelated inventory'
        code, output, observed = self.run_observer(variable='controller_groups', records=[wrong])
        self.assertNotEqual(code, 0, output)
        self.assertIsNone(observed)
        self.assertNotIn("Read only this group's selected membership relationships", output)

    def test_group_related_url_cannot_switch_to_another_group(self):
        wrong = group()
        wrong['related']['hosts'] = '/api/controller/v2/groups/99/hosts/'
        code, output, observed = self.run_observer(variable='controller_groups', records=[wrong])
        self.assertNotEqual(code, 0, output)
        self.assertIsNone(observed)
        self.assertNotIn("Read only this group's selected membership relationships", output)

    def test_parent_children_are_scoped_identity_evidence_without_secret_fields(self):
        for variable in ['controller_inventories', 'controller_projects', 'aap_organizations']:
            with self.subTest(variable=variable):
                code, output, observed = self.run_observer(variable=variable)
                self.assertEqual(code, 0, output)
                selected = observed['selected']
                self.assertTrue(selected['children_complete'])
                self.assertEqual(len(selected['children']), 1)
                self.assertEqual(selected['children'][0]['id'], 51)
                self.assertEqual(selected['children'][0]['modified'], '2026-01-01T10:00:00Z')
                self.assertNotIn('fixture-secret-marker', json.dumps(observed))

    def test_project_without_template_backlink_uses_verified_project_filter(self):
        selected = parent('controller_projects')
        del selected['related']['job_templates']
        changes = {'api/controller/v2/job_templates': [{
            'id': 51, 'name': 'Project child', 'project': 17,
            'modified': '2026-01-01T10:00:00Z'}]}
        code, output, observed = self.run_observer(variable='controller_projects', records=[selected],
                                                  child_changes=changes)
        self.assertEqual(code, 0, output)
        self.assertTrue(observed['selected']['children_complete'])
        self.assertEqual(observed['selected']['children'][0]['kind'], 'controller_templates')
        self.assertEqual(observed['selected']['children'][0]['id'], 51)

    def test_project_filter_response_cannot_include_another_projects_template(self):
        selected = parent('controller_projects')
        del selected['related']['job_templates']
        changes = {'api/controller/v2/job_templates': [{
            'id': 51, 'name': 'Unrelated child', 'project': 99,
            'modified': '2026-01-01T10:00:00Z'}]}
        code, output, observed = self.run_observer(variable='controller_projects', records=[selected],
                                                  child_changes=changes)
        self.assertNotEqual(code, 0, output)
        self.assertIsNone(observed)

    def test_parent_missing_child_endpoint_remains_explicitly_incomplete(self):
        selected = parent('controller_inventories')
        del selected['related']['inventory_sources']
        code, output, observed = self.run_observer(variable='controller_inventories', records=[selected])
        self.assertEqual(code, 0, output)
        self.assertFalse(observed['selected']['children_complete'])

    def test_parent_child_without_modification_evidence_is_incomplete(self):
        changes = {'api/controller/v2/inventories/17/hosts': [{'id': 51, 'name': 'Unknown age child'}]}
        code, output, observed = self.run_observer(variable='controller_inventories', child_changes=changes)
        self.assertEqual(code, 0, output)
        self.assertFalse(observed['selected']['children_complete'])
        self.assertIsNone(observed['selected']['children'][0]['modified'])

    def test_parent_related_url_cannot_switch_to_another_parent(self):
        selected = parent('controller_inventories')
        selected['related']['hosts'] = '/api/controller/v2/inventories/99/hosts/'
        code, output, observed = self.run_observer(variable='controller_inventories', records=[selected])
        self.assertNotEqual(code, 0, output)
        self.assertIsNone(observed)
        self.assertNotIn('Read identity metadata only through the verified child endpoints', output)

    def test_ambiguous_names_fail_before_capture(self):
        first = template('workflow_job_templates')
        second = dict(first, id=18)
        code, output, result = self.run_observer(records=[first, second])
        self.assertNotEqual(code, 0, output)
        self.assertIsNone(result)
        self.assertNotIn('Export only the verified workflow template', output)

    def test_wrong_organization_fails_before_capture(self):
        wrong = template('workflow_job_templates')
        wrong['summary_fields']['organization']['name'] = 'Unrelated'
        code, output, result = self.run_observer(records=[wrong])
        self.assertNotEqual(code, 0, output)
        self.assertIsNone(result)
        self.assertNotIn('Export only the verified workflow template', output)

    def test_missing_object_does_not_export_other_templates(self):
        code, output, observed = self.run_observer(records=[])
        self.assertEqual(code, 0, output)
        self.assertFalse(observed['selected']['exists'])

    def test_hub_distribution_state_and_repository_children_use_native_identities(self):
        code, output, observed = self.run_observer(variable='hub_collection_repositories')
        self.assertEqual(code, 0, output)
        selected = observed['selected']
        self.assertEqual(selected['definition']['distribution'], {'name': 'Selected distribution', 'state': 'present'})
        self.assertTrue(selected['children_complete'])
        self.assertEqual(selected['components']['distribution'], {
            'exists': True, 'id': '/api/galaxy/pulp/api/v3/distributions/ansible/ansible/distribution-id/',
            'modified': '2026-01-01T10:00:00Z', 'name': 'Selected distribution'})
        self.assertEqual(selected['children'], [{'kind': 'hub_collection_distributions',
            'id': '/api/galaxy/pulp/api/v3/distributions/ansible/ansible/distribution-id/',
            'modified': '2026-01-01T10:00:00Z'}])

    def test_hub_missing_managed_distribution_is_observed_absent(self):
        code, output, observed = self.run_observer(variable='hub_collection_repositories',
            child_changes={'api/galaxy/pulp/api/v3/distributions/ansible/ansible': []})
        self.assertEqual(code, 0, output)
        self.assertEqual(observed['selected']['definition']['distribution']['state'], 'absent')
        self.assertEqual(observed['selected']['components']['distribution'], {
            'exists': False, 'id': None, 'modified': None, 'name': 'Selected distribution'})
        self.assertTrue(observed['selected']['children_complete'])

    def test_hub_distribution_cannot_be_rebound_from_another_repository(self):
        code, output, observed = self.run_observer(variable='hub_collection_repositories', child_changes={
            'api/galaxy/pulp/api/v3/distributions/ansible/ansible': [{
                'name': 'Selected distribution', 'pulp_href': '/distribution-id/', 'repository': '/another-repository/'}]})
        self.assertNotEqual(code, 0, output)
        self.assertIsNone(observed)

    def test_hub_distribution_noncanonical_or_unknown_base_path_blocks_before_capture(self):
        for base_path in ['different-existing-path', None]:
            with self.subTest(base_path=base_path):
                record = {'name': 'Selected distribution', 'pulp_href': '/distribution-id/',
                          'repository': '/api/galaxy/pulp/api/v3/repositories/ansible/ansible/repository-id/',
                          'pulp_last_updated': '2026-01-01T10:00:00Z'}
                if base_path is not None:
                    record['base_path'] = base_path
                code, output, observed = self.run_observer(variable='hub_collection_repositories', child_changes={
                    'api/galaxy/pulp/api/v3/distributions/ansible/ansible': [record]})
                self.assertNotEqual(code, 0, output)
                self.assertIsNone(observed)
                self.assertIn('Require a reversible native Hub distribution base path before mutation', output)
                self.assertNotIn('Read distribution children only through the verified repository foreign key', output)

    def test_hub_existing_distribution_without_selected_repository_is_rejected(self):
        code, output, observed = self.run_observer(variable='hub_collection_repositories', records=[])
        self.assertNotEqual(code, 0, output)
        self.assertIsNone(observed)

    def test_hub_child_without_modification_evidence_is_explicitly_incomplete(self):
        code, output, observed = self.run_observer(variable='hub_collection_repositories', child_changes={
            'api/galaxy/pulp/api/v3/distributions/ansible/ansible': [{
                'name': 'Selected distribution', 'base_path': 'Selected distribution', 'pulp_href': '/distribution-id/',
                'repository': '/api/galaxy/pulp/api/v3/repositories/ansible/ansible/repository-id/'}]})
        self.assertEqual(code, 0, output)
        self.assertFalse(observed['selected']['children_complete'])

    def test_gateway_role_assignments_resolve_native_components_before_scoped_read(self):
        for variable in ['gateway_role_team_assignments', 'gateway_role_user_assignments']:
            with self.subTest(variable=variable):
                code, output, observed = self.run_observer(variable=variable)
                self.assertEqual(code, 0, output)
                self.assertEqual(observed['selected']['id'], 17)
                self.assertTrue(observed['selected']['capture_complete'])
                self.assertEqual(observed['selected']['definition']['assignment_objects'][0]['name'], 'Example target')

    def test_gateway_assignment_missing_target_is_absent_without_unfiltered_read(self):
        code, output, observed = self.run_observer(variable='gateway_role_team_assignments',
            child_changes={'api/controller/v2/inventories': []})
        self.assertEqual(code, 0, output)
        self.assertFalse(observed['selected']['exists'])

    def test_gateway_assignment_foreign_key_mismatch_is_rejected(self):
        code, output, observed = self.run_observer(variable='gateway_role_team_assignments',
            records=[{'id': 17, 'team': 99, 'role_definition': 22, 'object_id': 23}])
        self.assertNotEqual(code, 0, output)
        self.assertIsNone(observed)

    def test_gateway_assignment_ambiguous_actor_is_rejected(self):
        code, output, observed = self.run_observer(variable='gateway_role_team_assignments', child_changes={
            'api/gateway/v1/teams': [{'id': 21, 'name': 'Example actor'}, {'id': 24, 'name': 'Example actor'}]})
        self.assertNotEqual(code, 0, output)
        self.assertIsNone(observed)

    def test_gateway_assignment_saved_id_proves_absence_after_target_removed(self):
        code, output, observed = self.run_observer(variable='gateway_role_team_assignments',
            descriptor_changes={'expected_id': 17}, child_changes={
                'api/controller/v2/inventories': [], 'api/gateway/v1/role_team_assignments': []})
        self.assertEqual(code, 0, output)
        self.assertFalse(observed['selected']['exists'])

    def test_gateway_assignment_saved_id_cannot_hide_a_surviving_assignment(self):
        code, output, observed = self.run_observer(variable='gateway_role_team_assignments',
            descriptor_changes={'expected_id': 17}, child_changes={'api/controller/v2/inventories': []})
        self.assertNotEqual(code, 0, output)
        self.assertIsNone(observed)

    def test_gateway_assignment_wrong_role_target_type_is_rejected(self):
        code, output, observed = self.run_observer(variable='gateway_role_team_assignments',
            child_changes={'api/gateway/v1/role_definitions': [{'id': 22, 'name': 'Example role', 'content_type': 'awx.project'}]})
        self.assertNotEqual(code, 0, output)
        self.assertIsNone(observed)

    def test_template_schedule_children_are_captured_as_identity_evidence(self):
        for variable, kind in [('controller_templates', 'job_templates'), ('controller_workflows', 'workflow_job_templates')]:
            with self.subTest(variable=variable):
                code, output, observed = self.run_observer(variable=variable, child_changes={
                    'api/controller/v2/' + kind + '/17/schedules': [{'id': 52, 'modified': '2026-01-01T10:00:00Z',
                                                                  'extra_data': {'secret': 'fixture-secret-marker'}}]})
                self.assertEqual(code, 0, output)
                self.assertTrue(observed['selected']['children_complete'])
                self.assertEqual(observed['selected']['children'], [{
                    'id': 52, 'kind': 'controller_schedules', 'modified': '2026-01-01T10:00:00Z'}])
                self.assertNotIn('fixture-secret-marker', json.dumps(observed))

    def test_controller_organization_galaxy_credentials_are_named_without_secret_inputs(self):
        code, output, observed = self.run_observer(variable='organization_galaxy_credentials',
            child_changes={'api/controller/v2/organizations/17/galaxy_credentials': [
                {'id': 33, 'name': 'Z priority Galaxy', 'inputs': {'token': 'fixture-secret-marker'}},
                {'id': 34, 'name': 'A fallback Galaxy'}]})
        self.assertEqual(code, 0, output)
        self.assertEqual(observed['selected']['id'], 17)
        self.assertEqual(observed['selected']['definition'], {
            'name': 'Selected organization', 'galaxy_credentials': ['Z priority Galaxy', 'A fallback Galaxy']})
        self.assertNotIn('fixture-secret-marker', json.dumps(observed))

    def test_controller_organization_galaxy_endpoint_cannot_switch_organization(self):
        selected = {'id': 17, 'name': 'Selected organization', 'related': {
            'galaxy_credentials': '/api/controller/v2/organizations/99/galaxy_credentials/'}}
        code, output, observed = self.run_observer(variable='organization_galaxy_credentials', records=[selected])
        self.assertNotEqual(code, 0, output)
        self.assertIsNone(observed)
        self.assertNotIn("Read only the verified Controller organization's Galaxy credentials", output)

    def test_native_full_capture_for_empty_inventory_retains_scalar_baseline(self):
        code, output, observed = self.run_observer(variable='controller_inventories', capture_full=True)
        self.assertEqual(code, 0, output)
        self.assertTrue(observed['selected']['capture_complete'])
        definition = observed['selected']['definition']
        self.assertEqual(definition['name'], 'Selected parent')
        self.assertEqual(definition['variables'], {'message': 'original'})

    def test_full_inventory_labels_are_captured_but_marked_incomplete_for_restore(self):
        code, output, observed = self.run_observer(variable='controller_inventories', capture_full=True,
            child_changes={'api/controller/v2/inventories/17/labels': [{'id': 42, 'name': 'shared'}]})
        self.assertEqual(code, 0, output)
        self.assertFalse(observed['selected']['capture_complete'])
        self.assertEqual(observed['selected']['definition']['labels'], ['shared'])

    def test_native_full_capture_preserves_credential_mask_evidence(self):
        code, output, observed = self.run_observer(variable='controller_credentials', capture_full=True)
        self.assertEqual(code, 0, output)
        self.assertTrue(observed['selected']['capture_complete'])
        self.assertEqual(observed['selected']['definition']['inputs']['password'], '$encrypted$')

    def test_native_full_capture_for_unlinked_host_retains_disabled_state(self):
        code, output, observed = self.run_observer(variable='controller_hosts', capture_full=True)
        self.assertEqual(code, 0, output)
        self.assertTrue(observed['selected']['capture_complete'])
        self.assertIs(observed['selected']['definition']['enabled'], False)

    def test_full_host_with_incoming_group_is_explicitly_incomplete(self):
        code, output, observed = self.run_observer(variable='controller_hosts', capture_full=True,
            child_changes={'api/controller/v2/hosts/17/groups': [{'id': 33, 'name': 'Parent group'}]})
        self.assertEqual(code, 0, output)
        self.assertFalse(observed['selected']['capture_complete'])

    def test_native_full_capture_for_group_preserves_outgoing_memberships(self):
        code, output, observed = self.run_observer(variable='controller_groups', capture_full=True)
        self.assertEqual(code, 0, output)
        self.assertTrue(observed['selected']['capture_complete'])
        self.assertEqual(observed['selected']['definition']['children'], ['child group'])

    def test_actual_lifecycle_compiler_and_normalizer_accept_native_composite_captures(self):
        specification = importlib.util.spec_from_file_location('observer_actual_lifecycle',
            ROOT / 'playbooks/filter_plugins/usecase_lifecycle.py')
        lifecycle = importlib.util.module_from_spec(specification)
        specification.loader.exec_module(lifecycle)
        samples = [
            ('gateway_role_team_assignments', {'gateway_role_team_assignments': [{
                'team': 'Example actor', 'role_definition': 'Example role', 'assignment_objects': [{
                    'name': 'Example target', 'type': 'awx.inventory', 'organization': 'Example'}]}]},
                'gateway_role_assignment'),
            ('organization_galaxy_credentials', {'aap_organizations': [{
                'name': 'Selected organization', 'galaxy_credentials': []}]}, 'organization_galaxy_credentials'),
            ('hub_collection_repositories', {'hub_collection_repositories': [{
                'name': 'Selected repository', 'distribution': {'name': 'Selected distribution'}}]}, None),
        ]
        for variable, data, composite in samples:
            with self.subTest(variable=variable):
                descriptors = lifecycle.usecase_lifecycle_compile(data)
                descriptor = next(item for item in descriptors if item.get('composite') == composite) if composite else descriptors[0]
                descriptor['key'] = 'selected'
                code, output, observed = self.run_observer(variable=variable, descriptor_changes=descriptor, actual_filter=True)
                self.assertEqual(code, 0, output)
                self.assertTrue(observed['selected']['exists'])
                if composite == 'gateway_role_assignment':
                    self.assertEqual(observed['selected']['definition']['assignment_objects'][0]['type'], 'awx.inventory')

    def test_singleton_settings_preserve_false_values(self):
        code, output, observed = self.run_observer(singleton=True)
        self.assertEqual(code, 0, output)
        self.assertIs(observed['selected']['definition']['settings']['SAMPLE_SETTING'], False)


if __name__ == '__main__':
    unittest.main()
