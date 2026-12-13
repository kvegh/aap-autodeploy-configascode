"""Exercise real pinned CoP workflow tasks through native planned handoffs.

Only Controller effects are isolated recording modules. The pinned task/default
files are unchanged; network-facing metadata dependencies are outside this fixture.
Rationale: ../README.md#use-case-lifecycle-supporting-code.
"""

from copy import deepcopy
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('workflow_handoff', ROOT / 'playbooks/filter_plugins/usecase_lifecycle.py')
MODEL = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODEL)

RECORD_MODULE = '''from ansible.module_utils.basic import AnsibleModule, _load_params
import json,os
from pathlib import Path
arguments=_load_params()
module=AnsibleModule(argument_spec={key:{"type":"raw"} for key in arguments if not key.startswith("_ansible_")},supports_check_mode=True)
if not module.check_mode:
    module.fail_json(msg="This recording fixture requires native check mode")
path=Path(os.environ["WORKFLOW_HANDOFF_FIXTURE"])
record=json.loads(path.read_text())
kind="MODULE_KIND"
state=module.params.get("state","present")
if kind=="parent":
    name=module.params["name"]
    record["calls"].append({"kind":kind,"name":name,"state":state})
    if state=="absent":
        record["parents"]=[value for value in record["parents"] if value!=name]
    elif name not in record["parents"]:
        record["parents"].append(name)
else:
    parent=module.params.get("workflow") or module.params.get("workflow_job_template")
    record["calls"].append({"kind":kind,"parent":parent,"identifier":module.params["identifier"],"state":state})
    if state=="present" and parent not in record["parents"]:
        path.write_text(json.dumps(record))
        module.fail_json(msg="The planned node has no previously selected parent")
path.write_text(json.dumps(record))
module.exit_json(changed=False,id=1)
'''


def descriptor(name, state='present', node='planned_node'):
    return {'variable': 'controller_workflows', 'role': 'controller_workflow_job_templates',
            'definition': {'name': name, 'organization': 'Default', 'state': state,
                           'simplified_workflow_nodes': [{'identifier': node,
                               'unified_job_template': 'Selected fixture job', 'lookup_organization': 'Default'}]}}


class WorkflowHandoffTests(unittest.TestCase):
    def run_handoff(self, selections, present=False, parents=()):
        runner = shutil.which('ansible-playbook')
        if not runner:
            self.skipTest('Existing native ansible-playbook is required')
        search = [Path(value) for value in os.environ.get('ANSIBLE_COLLECTIONS_PATH', '').split(os.pathsep) if value]
        search += [Path('/tmp/autodeploy-collection-packages-sdl8r55q/offline-installed')]
        source = next((base / 'ansible_collections/infra/aap_configuration/roles'
                       for base in search if (base / 'ansible_collections/infra/aap_configuration/roles/controller_workflow_job_templates/tasks/main.yml').exists()), None)
        if source is None:
            self.skipTest('Existing pinned CoP workflow role is required')
        with tempfile.TemporaryDirectory(prefix='workflow-handoff-') as temporary:
            directory = Path(temporary)
            modules = directory / 'collections/ansible_collections/ansible/controller/plugins/modules'
            modules.mkdir(parents=True)
            for name, kind in [('workflow_job_template', 'parent'), ('workflow_job_template_node', 'node')]:
                (modules / (name + '.py')).write_text(RECORD_MODULE.replace('MODULE_KIND', kind))
            role = directory / 'roles/pinned_workflows'
            # Keep actual role control flow/defaults byte-for-byte; omit metadata
            # dependencies because they perform an unrelated live gateway ping.
            for part in ['tasks', 'defaults']:
                shutil.copytree(source / 'controller_workflow_job_templates' / part, role / part)
            saved = directory / 'fixture.json'
            saved.write_text(json.dumps({'parents': list(parents), 'calls': []}))
            saved.chmod(0o600)
            if present:
                tasks = yaml.safe_load((ROOT / 'playbooks/tasks/usecase-lifecycle-present-begin.yml').read_text())
                handoff = [next(task for task in tasks if task.get('name') == name) for name in
                    ['Clear unplanned CoP resource aliases', 'Apply only the effective planned CoP variable values']]
                steps = [{'ansible.builtin.set_fact': {'usecase_lifecycle_effective_variables':
                    '{{ fixture_selected | usecase_lifecycle_variables }}'}}] + handoff + [
                    {'ansible.builtin.include_role': {'name': 'pinned_workflows'}}]
            else:
                tasks = yaml.safe_load((ROOT / 'playbooks/tasks/usecase-remove-object.yml').read_text())
                handoff = [next(task for task in tasks if task.get('name') == name) for name in
                    ["Build the selected role's native CoP variable shape", 'Set only the selected native CoP role input']]
                steps = []
                for selected in selections:
                    steps += [{'ansible.builtin.set_fact': {'usecase_removal_object': selected}}] + deepcopy(handoff) + [
                        {'ansible.builtin.include_role': {'name': 'pinned_workflows'}}]
            variables = yaml.safe_load((source / 'global_vars/defaults/main.yml').read_text())
            variables.update({'fixture_selected': selections, 'controller_configuration_filetree_read_tasks': [],
                'workflow_job_templates': [{'name': 'Unplanned stale alias', 'organization': 'Default', 'state': 'present'}],
                'controller_workflows': [{'name': 'Unplanned original tree', 'organization': 'Default', 'state': 'present'}],
                'aap_configuration_apply_object_roles': False, 'aap_configuration_autocreate_labels': False,
                'aap_configuration_secure_logging': True, 'aap_configuration_loop_delay': 0})
            play = [{'hosts': 'localhost', 'connection': 'local', 'gather_facts': False,
                     'check_mode': True, 'vars': variables, 'tasks': steps}]
            play_file = directory / 'run.yml'
            play_file.write_text(yaml.safe_dump(play))
            environment = dict(os.environ, ANSIBLE_NOCOLOR='1', ANSIBLE_LOCAL_TEMP=str(directory / 'local'),
                ANSIBLE_REMOTE_TEMP=str(directory / 'remote'), ANSIBLE_COLLECTIONS_PATH=str(directory / 'collections'),
                ANSIBLE_FILTER_PLUGINS=str(ROOT / 'playbooks/filter_plugins'), WORKFLOW_HANDOFF_FIXTURE=str(saved))
            result = subprocess.run([runner, '--check', '-i', 'localhost,', str(play_file)], env=environment,
                capture_output=True, text=True, timeout=60)
            output = result.stdout + result.stderr
            self.assertNotIn('DEPRECATION WARNING', output)
            self.assertEqual(result.returncode, 0, output[-6000:])
            return json.loads(saved.read_text())

    def test_present_creates_selected_parent_before_selected_nodes(self):
        record = self.run_handoff([descriptor('Selected new workflow')], present=True)
        self.assertEqual(record['calls'], [
            {'kind': 'parent', 'name': 'Selected new workflow', 'state': 'present'},
            {'kind': 'node', 'parent': 'Selected new workflow', 'identifier': 'planned_node', 'state': 'present'}])

    def test_restore_uses_only_recorded_parent_and_original_nodes(self):
        record = self.run_handoff([descriptor('Restored workflow', node='recorded_original_node')], parents=['Restored workflow'])
        self.assertEqual(record['calls'], [
            {'kind': 'parent', 'name': 'Restored workflow', 'state': 'present'},
            {'kind': 'node', 'parent': 'Restored workflow', 'identifier': 'recorded_original_node', 'state': 'present'}])

    def test_consecutive_absent_selections_replace_stale_and_previous_aliases(self):
        record = self.run_handoff([descriptor('First selected', 'absent'), descriptor('Second selected', 'absent')],
            parents=['First selected', 'Second selected', 'Unrelated preserved'])
        self.assertEqual(record['calls'], [
            {'kind': 'parent', 'name': 'First selected', 'state': 'absent'},
            {'kind': 'parent', 'name': 'Second selected', 'state': 'absent'}])
        self.assertEqual(record['parents'], ['Unrelated preserved'])

    def test_variables_alias_is_planned_only_and_absent_for_reference_only(self):
        selected = descriptor('Selected workflow')
        variables = MODEL.usecase_lifecycle_variables([selected])
        self.assertEqual(variables['workflow_job_templates'], variables['controller_workflows'])
        variables['workflow_job_templates'][0]['name'] = 'Changed output'
        self.assertEqual(selected['definition']['name'], 'Selected workflow')
        self.assertEqual(MODEL.usecase_lifecycle_variables([{**selected, 'reference_only': True}]), {})
        self.assertNotIn('workflow_job_templates', MODEL.usecase_lifecycle_variables([]))


if __name__ == '__main__':
    unittest.main()
