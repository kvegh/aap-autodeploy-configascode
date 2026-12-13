"""Run the real native state tasks against an owned Git contents API fixture.

Python supplies only the HTTP fixture and assertions; Ansible performs all state
validation, Vault I/O and CAS. Justification: ../README.md#use-case-removal-state.
No AAP, Git repository or external service is contacted.
"""

import base64
import copy
import hashlib
import importlib.util
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
CANARY = "synthetic-state-secret-canary"
PASSWORD = "synthetic-state-vault-password"
API_TOKEN = "synthetic-state-api-token"
INSTANCE = "fixture-aap"
FILES = ("usecase-state-load.yml", "usecase-state-write.yml", "usecase-state-claim.yml")


def empty_state():
    return {"schema_version": 1, "instance_key": INSTANCE, "projects": {},
            "objects": {}, "operation": {}}


class StateIOTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runner = shutil.which("ansible-playbook")
        cls.vault = shutil.which("ansible-vault")
        if not cls.runner or not cls.vault:
            raise unittest.SkipTest("Existing native ansible-playbook and ansible-vault are required")

    def run_state(self, steps, initial=None, overrides=None, put_status=None, payload=None):
        """Use production tasks, replacing only the Git origin with loopback."""
        observations = {"requests": [], "writes": [], "ciphertext": None, "sha": ""}
        with tempfile.TemporaryDirectory(prefix="usecase-state-fixture-") as temporary:
            directory = Path(temporary)
            password = directory / "vault-password"
            password.write_text(PASSWORD)
            password.chmod(0o600)
            environment = dict(os.environ, ANSIBLE_NOCOLOR="1",
                               ANSIBLE_LOCAL_TEMP=str(directory / "ansible-local"),
                               ANSIBLE_REMOTE_TEMP=str(directory / "ansible-remote"),
                               USECASE_STATE_LITERAL_CANARY=CANARY)

            def vault(action, path):
                return subprocess.run([self.vault, action, "--vault-id", f"cac@{password}", str(path)],
                                      env=environment, capture_output=True, text=True, timeout=30)

            if initial is not None:
                source = directory / "initial.yml"
                source.write_text(yaml.safe_dump(initial))
                source.chmod(0o600)
                result = vault("encrypt", source)
                self.assertEqual(result.returncode, 0, result.stderr)
                observations["ciphertext"] = source.read_bytes()
                observations["sha"] = hashlib.sha1(source.read_bytes()).hexdigest()

            class Handler(BaseHTTPRequestHandler):
                def log_message(self, *_args):
                    pass

                def reply(self, status, data):
                    body = json.dumps(data).encode()
                    self.send_response(status)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)

                def do_GET(self):
                    observations["requests"].append(("GET", self.path))
                    if observations["ciphertext"] is None:
                        self.reply(404, {"message": "Not Found"})
                    else:
                        self.reply(200, {"type": "file", "encoding": "base64",
                                         "content": base64.b64encode(observations["ciphertext"]).decode(),
                                         "sha": observations["sha"]})

                def do_PUT(self):
                    observations["requests"].append(("PUT", self.path))
                    body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                    observations["writes"].append(body)
                    expected = observations["sha"]
                    if (expected and body.get("sha") != expected) or (not expected and "sha" in body):
                        self.reply(409, {"message": "SHA conflict"})
                        return
                    if put_status == 409:
                        self.reply(409, {"message": "Concurrent fixture update"})
                        return
                    existed = observations["ciphertext"] is not None
                    observations["ciphertext"] = base64.b64decode(body["content"])
                    observations["sha"] = hashlib.sha1(observations["ciphertext"]).hexdigest()
                    if put_status == 503:
                        self.reply(503, {"message": "Stored, but completion is uncertain"})
                        return
                    self.reply(200 if existed else 201,
                               {"content": {"type": "file", "sha": observations["sha"],
                                            "path": f"state/instances/{INSTANCE}.yml"}})

            server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                origin = f"http://127.0.0.1:{server.server_port}/"

                def replace_origin(value):
                    if isinstance(value, dict):
                        for key, child in value.items():
                            if key == "ansible.builtin.uri":
                                child["url"] = child["url"].replace("https://api.github.com/", origin)
                                child["use_proxy"] = False
                            else:
                                replace_origin(child)
                    elif isinstance(value, list):
                        for child in value:
                            replace_origin(child)

                for filename in FILES:
                    tasks = yaml.safe_load((ROOT / "playbooks/tasks" / filename).read_text())
                    replace_origin(tasks)
                    (directory / filename).write_text(yaml.safe_dump(tasks))

                variables = {"usecase_target_aap": INSTANCE, "cac_repository": "fixture/private",
                             "cac_repository_ref": "test-branch", "counter_git_username": "fixture",
                             "counter_git_token": API_TOKEN, "vaulted_cac_vault_password": PASSWORD,
                             "usecase_operation_token": "fixture-operation-1234",
                             "usecase_operation_action": "remove", "usecase_operation_project": "demo"}
                if payload is not None:
                    payload_file = directory / "observed-state.json"
                    payload_file.write_text(json.dumps(payload))
                    payload_file.chmod(0o600)
                    variables["state_fixture_payload_path"] = str(payload_file)
                    environment["ANSIBLE_FILTER_PLUGINS"] = str(ROOT / "playbooks/filter_plugins")
                variables.update(overrides or {})
                tasks = [({"name": f"Exercise {step}", "ansible.builtin.include_tasks": step}
                          if isinstance(step, str) else copy.deepcopy(step)) for step in steps]
                playbook = directory / "run.yml"
                playbook.write_text(yaml.safe_dump([{"hosts": "localhost", "connection": "local",
                                                    "gather_facts": False, "vars": variables,
                                                    "tasks": tasks}]))
                result = subprocess.run([self.runner, "-i", "localhost,", str(playbook), "-v"],
                                        env=environment, capture_output=True, text=True, timeout=90)
                output = result.stdout + result.stderr
                for protected in (CANARY, PASSWORD, API_TOKEN):
                    self.assertNotIn(protected, output)
                decoded = None
                if observations["ciphertext"] is not None:
                    saved = directory / "saved.yml"
                    saved.write_bytes(observations["ciphertext"])
                    saved.chmod(0o600)
                    viewed = vault("view", saved)
                    self.assertEqual(viewed.returncode, 0, viewed.stderr)
                    decoded = yaml.safe_load(viewed.stdout)
                    if payload is not None and observations["writes"]:
                        first = directory / "first-written.yml"
                        first.write_bytes(base64.b64decode(observations["writes"][0]["content"]))
                        first.chmod(0o600)
                        first_view = vault("view", first)
                        self.assertEqual(first_view.returncode, 0, first_view.stderr)
                        observations["first_written_state"] = yaml.safe_load(first_view.stdout)
                return result.returncode, output, observations, decoded
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=3)

    def test_missing_state_loads_empty_without_inventing_installation_or_writing(self):
        code, output, seen, _record = self.run_state([
            FILES[0], {"ansible.builtin.assert": {"that": [
                "usecase_instance_state.projects == {}", "usecase_instance_state.objects == {}",
                "usecase_instance_state.operation == {}", "not usecase_state_exists",
                "usecase_state_sha == ''"]}},
        ])
        self.assertEqual(code, 0, output)
        self.assertEqual([method for method, _path in seen["requests"]], ["GET"])

    def test_invalid_target_stops_before_api_access(self):
        for target in ("../other", "a/b", "target.yml?ref=other", "", "x" * 64):
            with self.subTest(target=target):
                code, _output, seen, _record = self.run_state([FILES[0]], overrides={"usecase_target_aap": target})
                self.assertNotEqual(code, 0)
                self.assertEqual(seen["requests"], [])

    def test_claim_creates_only_encrypted_state_and_publishes_new_sha(self):
        code, output, seen, record = self.run_state([
            FILES[0], FILES[2], {"ansible.builtin.assert": {"that": [
                "usecase_state_exists", "usecase_state_sha | length == 40",
                "usecase_state_claim_confirmed", "not usecase_state_write_uncertain"]}},
        ])
        self.assertEqual(code, 0, output)
        self.assertEqual(len(seen["writes"]), 1)
        self.assertNotIn("sha", seen["writes"][0])
        self.assertTrue(seen["ciphertext"].startswith(b"$ANSIBLE_VAULT;"))
        self.assertEqual(record["operation"], {"token": "fixture-operation-1234", "action": "remove",
                                                "project": "demo", "status": "in_progress"})

    def test_existing_record_is_decrypted_preserved_and_updated_with_observed_sha(self):
        state = empty_state()
        state["objects"] = {"fixture-object": {"protected_value": CANARY, "shared_by": ["demo", "other"]}}
        code, output, seen, record = self.run_state([FILES[0], FILES[2]], initial=state)
        self.assertEqual(code, 0, output)
        self.assertEqual(len(seen["writes"][0]["sha"]), 40)
        self.assertEqual(record["objects"], state["objects"])
        self.assertNotIn(CANARY.encode(), seen["ciphertext"])

    def test_native_write_read_roundtrip_preserves_literal_jinja_as_data(self):
        specification = importlib.util.spec_from_file_location('state_io_lifecycle',
            ROOT / 'playbooks/filter_plugins/usecase_lifecycle.py')
        lifecycle = importlib.util.module_from_spec(specification)
        specification.loader.exec_module(lifecycle)
        resources = lifecycle.usecase_lifecycle_compile({
            'controller_templates': [{'name': 'Fixture template',
                'description': 'Literal {{ 7 * 7 }} description',
                'extra_vars': {'literal': '{{ 7 * 7 }}', 'nested': [
                    "{{ lookup('env', 'USECASE_STATE_LITERAL_CANARY') }}", CANARY]}}],
            'controller_settings': {'EXAMPLE': '{% if true %}keep literal{% endif %}'},
        })
        before, after = {}, {}
        for index, descriptor in enumerate(resources):
            fields = {key: copy.deepcopy(value) for key, value in descriptor['definition'].items()
                      if key not in descriptor['control_fields']}
            observed = {'exists': True, 'id': str(index + 1), 'definition': fields}
            if descriptor['singleton']:
                observed['id'] = descriptor['endpoint']
            before[descriptor['key']] = copy.deepcopy(observed) if descriptor['singleton'] else {
                'exists': False, 'id': None, 'definition': {}}
            after[descriptor['key']] = observed
        seed = lifecycle.usecase_lifecycle_plan(empty_state(), INSTANCE, 'demo', 'present',
                                               resources, before, 'content')
        state = lifecycle.usecase_lifecycle_commit(seed, after)
        expected = lifecycle.usecase_lifecycle_commit(lifecycle.usecase_lifecycle_plan(
            state, INSTANCE, 'demo', 'present', [], {}, 'infra'), {})
        template_key = next(item['key'] for item in resources if not item['singleton'])
        settings_key = next(item['key'] for item in resources if item['singleton'])
        code, output, seen, record = self.run_state([
            FILES[0],
            # Native module output models observed API data; never put the
            # literal fields in trusted playbook variables before the writer.
            {'ansible.builtin.slurp': {'src': '{{ state_fixture_payload_path }}'},
             'register': 'state_fixture_observed', 'no_log': True},
            {'ansible.builtin.set_fact': {'usecase_instance_state':
                '{{ state_fixture_observed.content | b64decode | from_json }}'}, 'no_log': True},
            FILES[1], FILES[0],
            {'ansible.builtin.set_fact': {'state_fixture_plan':
                "{{ usecase_instance_state | usecase_lifecycle_plan(usecase_target_aap, 'demo', 'present', [], {}, 'infra') }}"},
             'no_log': True},
            {'ansible.builtin.set_fact': {'usecase_instance_state':
                '{{ state_fixture_plan | usecase_lifecycle_commit({}) }}'}, 'no_log': True},
            FILES[1],
        ], payload=state)
        self.assertEqual(code, 0, output)
        self.assertEqual(len(seen['writes']), 2)
        self.assertNotIn('sha', seen['writes'][0])
        self.assertEqual(len(seen['writes'][1]['sha']), 40)
        self.assertTrue(seen['first_written_state'] == state,
                        'Literal fields changed before or during the first native state write')
        reread = record['objects'][template_key]['managed']['definition']
        trace = {'first_write_preserved': seen['first_written_state'] == state,
                 'description_preserved': reread['description'] == after[template_key]['definition']['description'],
                 'arithmetic_became_49': reread['extra_vars']['literal'] in (49, '49'),
                 'fixture_lookup_evaluated': reread['extra_vars']['nested'][0] == CANARY,
                 'settings_block_evaluated': record['objects'][settings_key]['managed']['definition']['settings']['EXAMPLE'] == 'keep literal'}
        self.assertTrue(record == expected,
                        'Stored literals changed during native read, plan/commit and rewrite: ' + json.dumps(trace))
        self.assertEqual(record['projects']['demo']['phases']['infra']['resources'], [])
        self.assertNotIn(CANARY.encode(), seen['ciphertext'])

    def test_foreign_operation_cannot_be_claimed(self):
        state = empty_state()
        state["operation"] = {"token": "foreign-operation-1234", "action": "remove",
                              "project": "demo", "status": "in_progress"}
        code, _output, seen, record = self.run_state([FILES[0], FILES[2]], initial=state)
        self.assertNotEqual(code, 0)
        self.assertEqual(seen["writes"], [])
        self.assertEqual(record, state)

    def test_exact_continuation_can_resume_failed_operation_without_losing_other_state(self):
        state = empty_state()
        state["operation"] = {"token": "fixture-operation-1234", "action": "remove",
                              "project": "demo", "status": "failed", "completed_stages": ["plan"]}
        code, output, seen, record = self.run_state([FILES[0], FILES[2]], initial=state)
        self.assertEqual(code, 0, output)
        self.assertEqual(len(seen["writes"]), 1)
        self.assertEqual(record["operation"]["status"], "in_progress")
        self.assertEqual(record["operation"]["completed_stages"], ["plan"])

    def test_same_token_with_wrong_project_or_action_is_not_a_continuation(self):
        state = empty_state()
        state["operation"] = {"token": "fixture-operation-1234", "action": "deploy",
                              "project": "other", "status": "in_progress"}
        code, _output, seen, _record = self.run_state([FILES[0], FILES[2]], initial=state)
        self.assertNotEqual(code, 0)
        self.assertEqual(seen["writes"], [])

    def test_cas_conflict_and_uncertain_save_are_not_retried_or_released(self):
        for status in (409, 503):
            with self.subTest(status=status):
                code, output, seen, record = self.run_state([FILES[0], {
                    "block": [{"ansible.builtin.include_tasks": FILES[2]}],
                    "rescue": [
                        {"ansible.builtin.assert": {"that": ["usecase_state_write_uncertain",
                            "not usecase_state_claim_confirmed"]}, "no_log": True},
                        {"ansible.builtin.debug": {"msg": "UNCERTAIN_STATE_RETAINED"}},
                        {"ansible.builtin.include_tasks": FILES[1]},
                    ],
                }], put_status=status)
                self.assertNotEqual(code, 0)
                self.assertIn("UNCERTAIN_STATE_RETAINED", output)
                self.assertEqual(len(seen["writes"]), 1)
                if status == 503:
                    self.assertEqual(record["operation"]["status"], "in_progress")

    def test_only_explicit_completion_releases_the_claim(self):
        code, output, seen, record = self.run_state([
            FILES[0], FILES[2],
            {"ansible.builtin.set_fact": {"usecase_instance_state":
                "{{ usecase_instance_state | combine({'operation': {}}) }}"}, "no_log": True},
            FILES[1],
            {"ansible.builtin.assert": {"that": ["not usecase_state_claim_confirmed",
                "not usecase_state_write_uncertain"]}},
        ])
        self.assertEqual(code, 0, output)
        self.assertEqual(len(seen["writes"]), 2)
        self.assertEqual(record["operation"], {})

    def test_instance_mismatch_stops_before_any_write(self):
        state = empty_state()
        state["instance_key"] = "other-instance"
        code, _output, seen, _record = self.run_state([FILES[0], FILES[2]], initial=state)
        self.assertNotEqual(code, 0)
        self.assertEqual(seen["writes"], [])

    def test_production_requests_retain_tls_redirect_and_logging_protection(self):
        def verify(tasks, protected=False):
            for task in tasks:
                task_protected = task.get("no_log", protected)
                if "ansible.builtin.uri" in task:
                    request = task["ansible.builtin.uri"]
                    self.assertTrue(task_protected)
                    self.assertTrue(request["validate_certs"])
                    self.assertEqual(request["follow_redirects"], "none")
                    self.assertFalse(request["use_netrc"])
                    self.assertNotIn("until", task)
                    self.assertNotIn("retries", task)
                for key in ("block", "rescue", "always"):
                    verify(task.get(key, []), task_protected)
        for filename in FILES:
            verify(yaml.safe_load((ROOT / "playbooks/tasks" / filename).read_text()))


if __name__ == "__main__":
    unittest.main()
