"""Exercise the shipped certified association task through native Ansible.

Only remote observation and the certified module's API effect are replaced by
private fixture boundaries. No arbitrary module dispatcher, live API or new
dependency is used. Supporting-code justification:
../README.md#use-case-lifecycle-supporting-code.
"""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
CANARY = "synthetic-association-secret-canary"
KEY = "fixture-organization-galaxy-credentials"
MODULE = r'''from ansible.module_utils.basic import AnsibleModule
import json
import os

def main():
    module = AnsibleModule(argument_spec={
        'name': {'type': 'str', 'required': True},
        'galaxy_credentials': {'type': 'list', 'elements': 'str', 'required': True},
        'state': {'type': 'str', 'choices': ['present', 'absent'], 'required': True},
        'controller_host': {'type': 'str', 'required': True},
        'controller_oauthtoken': {'type': 'str', 'required': True, 'no_log': True},
        'validate_certs': {'type': 'bool', 'required': True},
    })
    if module.params['controller_host'] != 'https://example.invalid':
        module.fail_json(msg='Unexpected fixture target')
    if module.params['controller_oauthtoken'] != 'synthetic-association-secret-canary':
        module.fail_json(msg='Unexpected fixture authentication')
    if module.params['state'] != 'present' or module.params['validate_certs'] is not True:
        module.fail_json(msg='Unsafe association arguments')
    # Inspect the exact module argument value, not a coerced truthy/default form.
    recorded = {key: module.params[key] for key in ['name', 'galaxy_credentials', 'state', 'validate_certs']}
    destination = os.environ['FIXTURE_ASSOCIATION_CALL']
    descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, 'w') as stream:
        json.dump(recorded, stream)
    module.exit_json(changed=True)

if __name__ == '__main__':
    main()
'''


class NativeAssociationTests(unittest.TestCase):
    def run_association(self, *, exists=True, credentials=None, allow_missing=False,
                        native_module="ansible.controller.organization",
                        composite="organization_galaxy_credentials", state="present", name="Example organization"):
        runner = shutil.which("ansible-playbook")
        if not runner:
            self.skipTest("Existing native ansible-playbook is required")
        with tempfile.TemporaryDirectory(prefix="usecase-association-fixture-") as temporary:
            directory = Path(temporary)
            tasks = directory / "tasks"
            tasks.mkdir()
            shutil.copyfile(ROOT / "playbooks/tasks/usecase-lifecycle-native-association.yml",
                            tasks / "usecase-lifecycle-native-association.yml")
            observer = [
                {"name": "Require the exact selected association observation", "ansible.builtin.assert": {
                    "that": ["usecase_observation_resources | length == 1",
                             "usecase_observation_resources[0].key == fixture_key"]}, "no_log": True},
                {"ansible.builtin.set_fact": {"usecase_observations": {
                    KEY: {"exists": exists, "id": "19" if exists else None, "definition": {}}}}, "no_log": True},
            ]
            (tasks / "usecase-resource-observe.yml").write_text(yaml.safe_dump(observer, sort_keys=False))
            module_path = directory / "collections/ansible_collections/ansible/controller/plugins/modules"
            module_path.mkdir(parents=True)
            (module_path / "organization.py").write_text(MODULE)
            capture = directory / "module-call.json"
            association = {
                "key": KEY, "composite": composite, "native_module": native_module,
                "identity": {"name": "Example organization"},
                "definition": {"name": name, "galaxy_credentials": [] if credentials is None else credentials, "state": state},
                "allow_missing_container": allow_missing,
            }
            play = [{
                "name": "Run the shipped selected association task", "hosts": "localhost", "connection": "local",
                "gather_facts": False, "become": False,
                "vars": {"aap_hostname": "https://example.invalid", "aap_token": CANARY,
                         "usecase_native_association": association, "fixture_key": KEY},
                "tasks": [{"ansible.builtin.include_tasks": "tasks/usecase-lifecycle-native-association.yml", "no_log": True}],
            }]
            play_path = directory / "association.yml"
            play_path.write_text(yaml.safe_dump(play, sort_keys=False))
            environment = dict(os.environ, ANSIBLE_NOCOLOR="1",
                ANSIBLE_LOCAL_TEMP=str(directory / "local"), ANSIBLE_REMOTE_TEMP=str(directory / "remote"),
                ANSIBLE_COLLECTIONS_PATH=str(directory / "collections"),
                ANSIBLE_COLLECTIONS_PATHS=str(directory / "collections"),
                FIXTURE_ASSOCIATION_CALL=str(capture))
            result = subprocess.run([runner, "-i", "localhost,", str(play_path)],
                                    env=environment, capture_output=True, text=True, timeout=90)
            output = result.stdout + result.stderr
            self.assertNotIn(CANARY, output)
            recorded = json.loads(capture.read_text()) if capture.exists() else None
            return result.returncode, recorded, output

    def test_explicit_empty_list_reaches_native_module_with_tls_and_present_state(self):
        code, recorded, output = self.run_association()
        self.assertEqual(code, 0, output[-5000:])
        self.assertEqual(recorded, {"name": "Example organization", "galaxy_credentials": [],
                                    "state": "present", "validate_certs": True})

    def test_nonempty_list_reaches_native_module_unchanged(self):
        code, recorded, output = self.run_association(credentials=["Example community", "Example certified"])
        self.assertEqual(code, 0, output[-5000:])
        self.assertEqual(recorded["galaxy_credentials"], ["Example community", "Example certified"])

    def test_missing_allowed_container_with_empty_list_skips_without_creating_organization(self):
        code, recorded, output = self.run_association(exists=False, allow_missing=True)
        self.assertEqual(code, 0, output[-5000:])
        self.assertIsNone(recorded)

    def test_missing_container_without_explicit_allowance_fails(self):
        code, recorded, output = self.run_association(exists=False)
        self.assertNotEqual(code, 0, output[-5000:])
        self.assertIsNone(recorded)

    def test_nonempty_missing_container_cannot_be_created_even_with_allowance(self):
        code, recorded, output = self.run_association(exists=False, allow_missing=True, credentials=["Example credential"])
        self.assertNotEqual(code, 0, output[-5000:])
        self.assertIsNone(recorded)

    def test_arbitrary_native_module_is_rejected(self):
        code, recorded, output = self.run_association(native_module="ansible.builtin.command")
        self.assertNotEqual(code, 0, output[-5000:])
        self.assertIsNone(recorded)

    def test_arbitrary_composite_is_rejected(self):
        code, recorded, output = self.run_association(composite="unscoped_organization")
        self.assertNotEqual(code, 0, output[-5000:])
        self.assertIsNone(recorded)

    def test_absent_organization_state_is_rejected(self):
        code, recorded, output = self.run_association(state="absent")
        self.assertNotEqual(code, 0, output[-5000:])
        self.assertIsNone(recorded)

    def test_different_organization_name_is_rejected(self):
        code, recorded, output = self.run_association(name="Different organization")
        self.assertNotEqual(code, 0, output[-5000:])
        self.assertIsNone(recorded)


if __name__ == "__main__":
    unittest.main()
