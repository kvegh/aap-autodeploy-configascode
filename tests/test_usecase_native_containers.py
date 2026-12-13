"""Check native container cost without changing scalar trust or lifecycle rules.

The native fixture supplies synthetic JSON data, not API effects. Production
planning runs unchanged. Rationale: ../README.md#use-case-lifecycle-supporting-code.
"""

from copy import deepcopy
import hashlib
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
SPEC = importlib.util.spec_from_file_location('container_lifecycle', ROOT / 'playbooks/filter_plugins/usecase_lifecycle.py')
MODEL = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODEL)


class LazyMapping(dict):
    def __deepcopy__(self, _memo):
        raise AssertionError('The planner copied a lazy mapping context')


class LazySequence(list):
    def __deepcopy__(self, _memo):
        raise AssertionError('The planner copied a lazy sequence context')


def lazy(value):
    if isinstance(value, dict):
        return LazyMapping({key: lazy(item) for key, item in value.items()})
    if isinstance(value, list):
        return LazySequence(lazy(item) for item in value)
    return value


def fixture(count=1):
    resources = MODEL.usecase_lifecycle_compile({'controller_templates': [
        {'name': f'Fixture {index}', 'description': 'Literal {{ 7 * 7 }}',
         'extra_vars': {'group' + str(group): {'value' + str(value): 'synthetic value'
                        for value in range(5)} for group in range(8)}} for index in range(count)]})
    state = {'schema_version': 1, 'instance_key': 'fixture-aap', 'objects': {}, 'projects': {}, 'operation': {}}
    observed = {item['key']: {'exists': False, 'id': None, 'definition': {}} for item in resources}
    return state, resources, observed


class NativeContainerTests(unittest.TestCase):
    def test_planner_materializes_containers_before_copying_and_isolates_inputs(self):
        inputs = fixture()
        original = deepcopy(inputs)
        wrapped = tuple(lazy(value) for value in inputs)
        plan = MODEL.usecase_lifecycle_plan(wrapped[0], 'fixture-aap', 'fixture', 'present', wrapped[1], wrapped[2])
        self.assertEqual(wrapped, original)
        plan['apply'][0]['definition']['extra_vars']['group0']['value0'] = 'changed result'
        plan['pending_state']['projects']['new'] = {'status': 'fixture'}
        plan['result_state']['objects'].clear()
        plan['preconditions'].clear()
        self.assertEqual(wrapped, original)
        self.assertEqual(plan['apply'][0]['definition']['description'], 'Literal {{ 7 * 7 }}')

    def test_container_copy_retains_native_scalar_objects_and_safety_tags(self):
        try:
            from ansible.template import trust_as_template, is_trusted_as_template
        except ImportError:
            from ansible.utils.unsafe_proxy import wrap_var
            scalars = [wrap_var('Literal {{ 7 * 7 }}'),
                       wrap_var("{{ lookup('env', 'USECASE_STATE_LITERAL_CANARY') }}"), wrap_var(b'unsafe bytes')]
            check_tag = lambda value: bool(value.__UNSAFE__)
        else:
            scalars = [trust_as_template('Trusted {{ 7 * 7 }}'), 'Untrusted {{ 7 * 7 }}',
                       trust_as_template("{{ lookup('env', 'USECASE_STATE_LITERAL_CANARY') }}")]
            check_tag = is_trusted_as_template
        for scalar in scalars:
            with self.subTest(scalar_type=type(scalar).__name__):
                copied = MODEL._copy_containers(lazy({'nested': [scalar]}))
                self.assertIs(type(copied), dict)
                self.assertIs(type(copied['nested']), list)
                self.assertIs(copied['nested'][0], scalar)
                self.assertEqual(check_tag(copied['nested'][0]), check_tag(scalar))
                if isinstance(scalar, str):
                    state, resources, observed = fixture()
                    resources[0]['definition']['description'] = scalar
                    resources[0]['observe_definition']['description'] = scalar
                    plan = MODEL.usecase_lifecycle_plan(state, 'fixture-aap', 'fixture', 'present', resources, observed)
                    result = plan['apply'][0]['definition']['description']
                    self.assertEqual(result, scalar)
                    self.assertIs(type(result), type(scalar))
                    self.assertEqual(check_tag(result), check_tag(scalar))

    def test_native_forty_four_resource_plan_preserves_literals_and_completes(self):
        runner = shutil.which('ansible-playbook')
        if not runner:
            self.skipTest('Existing native ansible-playbook is required')
        with tempfile.TemporaryDirectory(prefix='native-container-plan-') as temporary:
            directory = Path(temporary)
            plugin = directory / 'probe.py'
            plugin.write_text('''import hashlib,importlib.util,json,time
from pathlib import Path
spec=importlib.util.spec_from_file_location("native_model",Path(__file__).with_name("usecase_lifecycle.py")); model=importlib.util.module_from_spec(spec); spec.loader.exec_module(model)
def probe(payload):
    types=[type(payload["state"]).__name__,type(payload["resources"]).__name__,type(payload["resources"][0]).__name__]
    started=time.perf_counter()
    plan=model.usecase_lifecycle_plan(payload["state"],"fixture-aap","fixture","present",payload["resources"],payload["observations"])
    elapsed=time.perf_counter()-started
    fingerprint=lambda value: hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    return {"seconds":elapsed,"input_types":types,"input_sha256":fingerprint(payload),"result_sha256":fingerprint(plan),"apply":len(plan["apply"]),"verify":len(plan["verify"]),"literals_preserved":all(item["definition"]["description"] == "Literal {{ 7 * 7 }}" for item in plan["apply"])}
class FilterModule:
    def filters(self): return {"native_container_probe":probe}
''')
            shutil.copyfile(ROOT / 'playbooks/filter_plugins/usecase_lifecycle.py', directory / 'usecase_lifecycle.py')
            state, resources, observed = fixture(44)
            payload = directory / 'payload.json'
            data = {'state': state, 'resources': resources, 'observations': observed}
            payload.write_text(json.dumps(data))
            payload.chmod(0o600)
            result_file = directory / 'metrics.json'
            play = [{'hosts': 'localhost', 'connection': 'local', 'gather_facts': False, 'tasks': [
                {'ansible.builtin.slurp': {'src': str(payload)}, 'register': 'fixture_raw', 'no_log': True},
                {'ansible.builtin.set_fact': {'fixture_payload': '{{ fixture_raw.content | b64decode | from_json }}'}, 'no_log': True},
                {'ansible.builtin.set_fact': {'fixture_metrics': '{{ fixture_payload | native_container_probe }}'}, 'no_log': True},
                {'ansible.builtin.copy': {'content': '{{ fixture_metrics | to_json }}', 'dest': str(result_file), 'mode': '0600'}, 'no_log': True},
            ]}]
            play_file = directory / 'run.yml'
            play_file.write_text(yaml.safe_dump(play))
            environment = dict(os.environ, ANSIBLE_NOCOLOR='1', ANSIBLE_FILTER_PLUGINS=str(directory),
                ANSIBLE_LOCAL_TEMP=str(directory / 'local'), ANSIBLE_REMOTE_TEMP=str(directory / 'remote'))
            result = subprocess.run([runner, '-i', 'localhost,', str(play_file)], env=environment,
                capture_output=True, text=True, timeout=40)
            self.assertEqual(result.returncode, 0, 'Native synthetic planning fixture failed')
            metrics = json.loads(result_file.read_text())
            self.assertEqual((metrics['apply'], metrics['verify']), (44, 44))
            self.assertTrue(metrics['literals_preserved'])
            fingerprint = lambda value: hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
            self.assertEqual(metrics['input_sha256'], fingerprint(data))
            direct = MODEL.usecase_lifecycle_plan(state, 'fixture-aap', 'fixture', 'present', resources, observed)
            self.assertEqual(metrics['result_sha256'], fingerprint(direct))
            self.assertLess(metrics['seconds'], 5.0, 'Pure planning retained costly native container contexts')
            print('NATIVE_CONTAINER_METRICS ' + json.dumps(metrics, sort_keys=True), flush=True)


if __name__ == '__main__':
    unittest.main()
