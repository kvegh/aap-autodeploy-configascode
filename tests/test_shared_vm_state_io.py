"""Exercise both fixed native Vault/CAS contexts against owned loopback files.

The fixture replaces only Git transport. Production loader, writer and shared
claim/release tasks execute unchanged; no Git repository or AAP is contacted.
"""

import base64
import copy
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import unittest
from urllib.parse import urlsplit

import yaml

ROOT = Path(__file__).resolve().parents[1]
INSTANCE = 'fixture-aap'
SHARED_PATH = 'state/infrastructure/vms.yml'
INSTANCE_PATH = f'state/instances/{INSTANCE}.yml'
CANARY = 'synthetic-shared-vm-state-canary'
PASSWORD = 'synthetic-shared-vm-vault-password'
TOKEN = 'synthetic-shared-vm-api-token'
LOAD = 'usecase-shared-vm-state-load.yml'
CLAIM = 'usecase-shared-vm-state-claim.yml'
WRITE = 'usecase-shared-vm-state-write.yml'
RELEASE = 'usecase-shared-vm-state-release.yml'
FILES = ['usecase-state-load.yml', 'usecase-state-write.yml', 'usecase-state-claim.yml',
         LOAD, CLAIM, WRITE, RELEASE, 'usecase-shared-vm-state-validate-claim.yml']


def state(key='shared-vm-registry'):
    return {'schema_version': 1, 'instance_key': key, 'projects': {}, 'objects': {}, 'operation': {}}


def operation(aap=INSTANCE):
    return {'aap_instance': aap, 'project': 'demo', 'action': 'deploy',
            'token': 'same-native-job-42', 'status': 'in_progress'}


def check(conditions):
    return {'ansible.builtin.assert': {'that': conditions}, 'no_log': True}


def snapshot():
    return {'ansible.builtin.set_fact': {'fixture_instance_context': {
        'state': '{{ usecase_instance_state }}', 'sha': '{{ usecase_state_sha }}',
        'exists': '{{ usecase_state_exists }}', 'uncertain': '{{ usecase_state_write_uncertain }}',
        'confirmed': '{{ usecase_state_claim_confirmed }}'}}, 'no_log': True}


def unchanged():
    return check(['usecase_instance_state == fixture_instance_context.state',
                  'usecase_state_sha == fixture_instance_context.sha',
                  'usecase_state_exists == fixture_instance_context.exists',
                  'usecase_state_write_uncertain == fixture_instance_context.uncertain',
                  'usecase_state_claim_confirmed == fixture_instance_context.confirmed'])


class SharedVMStateIOTests(unittest.TestCase):
    def run_native(self, steps, initial_shared=None, payload=None, overrides=None,
                   shared_put_status=None, concurrent=False):
        runner, vault_binary = shutil.which('ansible-playbook'), shutil.which('ansible-vault')
        if not runner or not vault_binary:
            self.skipTest('Existing native Ansible and Vault executables are required')
        seen = {'requests': [], 'writes': [], 'records': {}}
        blobs, shas, counts = {}, {}, {}
        with tempfile.TemporaryDirectory(prefix='shared-vm-state-fixture-') as temporary:
            directory = Path(temporary)
            password = directory / 'vault-password'
            password.write_text(PASSWORD)
            password.chmod(0o600)
            environment = dict(os.environ, ANSIBLE_NOCOLOR='1',
                ANSIBLE_LOCAL_TEMP=str(directory / 'local'), ANSIBLE_REMOTE_TEMP=str(directory / 'remote'),
                USECASE_SHARED_STATE_CANARY=CANARY)

            def vault(action, path):
                result = subprocess.run([vault_binary, action, '--vault-id', f'cac@{password}', str(path)],
                    env=environment, capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 0, result.stderr)
                return result.stdout

            def encrypted(value, filename):
                path = directory / filename
                path.write_text(yaml.safe_dump(value))
                path.chmod(0o600)
                vault('encrypt', path)
                return path.read_bytes()

            if initial_shared is not None:
                blobs[SHARED_PATH] = encrypted(initial_shared, 'initial-shared.yml')
                shas[SHARED_PATH] = hashlib.sha1(blobs[SHARED_PATH]).hexdigest()
            advanced = None
            if concurrent:
                advanced_state = state()
                advanced_state['operation'] = operation('another-aap')
                advanced = encrypted(advanced_state, 'concurrent-shared.yml')
            lock = threading.Lock()

            class Handler(BaseHTTPRequestHandler):
                def log_message(self, *_args):
                    pass

                def reply(self, status, value):
                    body = json.dumps(value).encode()
                    self.send_response(status)
                    self.send_header('Content-Type', 'application/json')
                    self.send_header('Content-Length', str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)

                def key(self):
                    return urlsplit(self.path).path.split('/contents/', 1)[-1]

                def do_GET(self):
                    key = self.key()
                    with lock:
                        seen['requests'].append(('GET', key))
                        if key not in (SHARED_PATH, INSTANCE_PATH):
                            self.reply(422, {'message': 'Unexpected fixture path'})
                        elif key not in blobs:
                            self.reply(404, {'message': 'Not Found'})
                        else:
                            self.reply(200, {'type': 'file', 'encoding': 'base64', 'sha': shas[key],
                                'content': base64.b64encode(blobs[key]).decode()})
                            if concurrent and key == SHARED_PATH and counts.get('advanced', 0) == 0:
                                blobs[key] = advanced
                                shas[key] = hashlib.sha1(advanced).hexdigest()
                                counts['advanced'] = 1

                def do_PUT(self):
                    key = self.key()
                    body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                    with lock:
                        seen['requests'].append(('PUT', key))
                        seen['writes'].append((key, body))
                        counts[key] = counts.get(key, 0) + 1
                        if key not in (SHARED_PATH, INSTANCE_PATH):
                            self.reply(422, {'message': 'Unexpected fixture path'})
                            return
                        if (key in shas and body.get('sha') != shas[key]) or (key not in shas and 'sha' in body):
                            self.reply(409, {'message': 'Concurrent fixture SHA changed'})
                            return
                        status = (shared_put_status or {}).get(counts[key]) if key == SHARED_PATH else None
                        if status == 409:
                            self.reply(409, {'message': 'Concurrent fixture update'})
                            return
                        existed = key in blobs
                        blobs[key] = base64.b64decode(body['content'])
                        shas[key] = hashlib.sha1(blobs[key]).hexdigest()
                        if status == 503:
                            self.reply(503, {'message': 'Stored but response uncertain'})
                            return
                        self.reply(200 if existed else 201,
                            {'content': {'type': 'file', 'sha': shas[key], 'path': key}})

            server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                origin = f'http://127.0.0.1:{server.server_port}/'

                def transport(value):
                    if isinstance(value, dict):
                        for key, child in value.items():
                            if key == 'ansible.builtin.uri':
                                child['url'] = child['url'].replace('https://api.github.com/', origin)
                                child['use_proxy'] = False
                            else:
                                transport(child)
                    elif isinstance(value, list):
                        for child in value:
                            transport(child)

                for name in FILES:
                    tasks = yaml.safe_load((ROOT / 'playbooks/tasks' / name).read_text())
                    transport(tasks)
                    (directory / name).write_text(yaml.safe_dump(tasks))
                variables = {'usecase_target_aap': INSTANCE, 'cac_repository': 'fixture/private',
                    'cac_repository_ref': 'test-branch', 'counter_git_username': 'fixture',
                    'counter_git_token': TOKEN, 'vaulted_cac_vault_password': PASSWORD,
                    'usecase_operation_token': 'same-native-job-42', 'usecase_operation_project': 'demo',
                    'usecase_operation_action': 'present', 'usecase_shared_vm_action': 'deploy'}
                variables.update(overrides or {})
                if payload is not None:
                    source = directory / 'observed.json'
                    source.write_text(json.dumps(payload))
                    source.chmod(0o600)
                    variables['fixture_payload_path'] = str(source)
                actions = [({'ansible.builtin.include_tasks': step} if isinstance(step, str) else copy.deepcopy(step))
                           for step in steps]
                playbook = directory / 'fixture.yml'
                playbook.write_text(yaml.safe_dump([{'hosts': 'localhost', 'connection': 'local',
                    'gather_facts': False, 'vars': variables, 'tasks': actions}]))
                result = subprocess.run([runner, '-i', 'localhost,', str(playbook), '-v'],
                    env=environment, capture_output=True, text=True, timeout=120)
                output = result.stdout + result.stderr
                for protected in (CANARY, PASSWORD, TOKEN):
                    self.assertNotIn(protected, output)
                for index, (key, ciphertext) in enumerate(blobs.items()):
                    self.assertTrue(ciphertext.startswith(b'$ANSIBLE_VAULT;'))
                    self.assertNotIn(CANARY.encode(), ciphertext)
                    path = directory / f'record-{index}.yml'
                    path.write_bytes(ciphertext)
                    path.chmod(0o600)
                    seen['records'][key] = yaml.safe_load(vault('view', path))
                return result.returncode, output, seen
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=3)

    def test_shared_load_does_not_create_or_change_instance_facts(self):
        code, output, seen = self.run_native([LOAD, check([
            'usecase_instance_state is not defined', 'usecase_state_sha is not defined',
            'usecase_state_exists is not defined', 'usecase_state_write_uncertain is not defined',
            'usecase_state_claim_confirmed is not defined',
            "usecase_shared_vm_state.instance_key == 'shared-vm-registry'", 'not usecase_shared_vm_exists'])])
        self.assertEqual(code, 0, output)
        self.assertEqual(seen['requests'], [('GET', SHARED_PATH)])

    def test_shared_load_preserves_existing_instance_uncertainty(self):
        code, output, seen = self.run_native([snapshot(), LOAD, unchanged()], overrides={
            'usecase_instance_state': state(INSTANCE), 'usecase_state_sha': 'a' * 40,
            'usecase_state_exists': True, 'usecase_state_claim_confirmed': True,
            'usecase_state_write_uncertain': True})
        self.assertEqual(code, 0, output)
        self.assertEqual(seen['requests'], [('GET', SHARED_PATH)])

    def test_two_contexts_keep_distinct_claims_shas_and_literal_data(self):
        payload = {'literal': '{{ 7 * 7 }}', 'nested': ["{{ lookup('env', 'USECASE_SHARED_STATE_CANARY') }}", CANARY]}
        code, output, seen = self.run_native(['usecase-state-load.yml', 'usecase-state-claim.yml', snapshot(),
            LOAD, CLAIM, unchanged(),
            {'ansible.builtin.slurp': {'src': '{{ fixture_payload_path }}'}, 'register': 'fixture_payload', 'no_log': True},
            {'ansible.builtin.set_fact': {'usecase_shared_vm_state':
                "{{ usecase_shared_vm_state | combine({'objects': fixture_payload.content | b64decode | from_json}) }}"}, 'no_log': True},
            WRITE, unchanged(), LOAD, CLAIM, unchanged(),
            check(['usecase_state_sha != usecase_shared_vm_sha', 'usecase_operation_action == "present"'])],
            payload=payload, overrides={'usecase_state_path': 'state/not-allowed.yml'})
        self.assertEqual(code, 0, output)
        self.assertTrue(seen['records'][SHARED_PATH]['objects'] == payload, 'Stored literal registry data changed')
        self.assertEqual(seen['records'][SHARED_PATH]['operation'], operation())
        self.assertEqual(seen['records'][INSTANCE_PATH]['operation']['action'], 'present')
        self.assertEqual({key for _method, key in seen['requests']}, {INSTANCE_PATH, SHARED_PATH})

    def test_same_token_from_another_aap_cannot_claim_shared_registry(self):
        initial = state()
        initial['operation'] = operation('another-aap')
        code, _output, seen = self.run_native([LOAD, CLAIM], initial_shared=initial)
        self.assertNotEqual(code, 0)
        self.assertEqual(seen['writes'], [])
        self.assertEqual(seen['records'][SHARED_PATH], initial)

    def test_concurrent_registry_claim_uses_exact_sha_without_retry(self):
        code, output, seen = self.run_native([LOAD, CLAIM,
            {'ansible.builtin.debug': {'msg': 'UNSAFE_SHARED_EFFECT_ENTERED'}}], initial_shared=state(), concurrent=True)
        self.assertNotEqual(code, 0)
        self.assertEqual(len(seen['writes']), 1)
        self.assertEqual(seen['records'][SHARED_PATH]['operation'], operation('another-aap'))
        self.assertNotIn('UNSAFE_SHARED_EFFECT_ENTERED', output)

    def test_uncertain_consumer_write_retains_claim_and_blocks_retry(self):
        expected_failure = {'block': [{'ansible.builtin.include_tasks': WRITE}], 'rescue': [
            check(['usecase_shared_vm_write_uncertain', 'usecase_shared_vm_claim_confirmed',
                   'usecase_shared_vm_state.operation.aap_instance == usecase_target_aap']),
            {'block': [{'ansible.builtin.include_tasks': WRITE}], 'rescue': [{'ansible.builtin.debug': {'msg': 'SHARED_RETRY_BLOCKED'}}]},
        ]}
        code, output, seen = self.run_native([LOAD, CLAIM, expected_failure], shared_put_status={2: 503})
        self.assertEqual(code, 0, output)
        self.assertIn('SHARED_RETRY_BLOCKED', output)
        self.assertEqual(len(seen['writes']), 2)
        self.assertEqual(seen['records'][SHARED_PATH]['operation'], operation())

    def test_release_requires_a_confirmed_instance_commit(self):
        code, _output, seen = self.run_native(['usecase-state-load.yml', LOAD, CLAIM, RELEASE],
            overrides={'usecase_shared_vm_release_verified': True})
        self.assertNotEqual(code, 0)
        self.assertEqual(len(seen['writes']), 1)
        self.assertEqual(seen['records'][SHARED_PATH]['operation'], operation())

    def test_release_cannot_borrow_another_aap_instance_commit(self):
        code, _output, seen = self.run_native([LOAD, CLAIM, RELEASE], overrides={
            'usecase_shared_vm_release_verified': True,
            'usecase_instance_state': state('another-aap'), 'usecase_state_sha': 'a' * 40,
            'usecase_state_exists': True, 'usecase_state_write_uncertain': False})
        self.assertNotEqual(code, 0)
        self.assertEqual(len(seen['writes']), 1)
        self.assertEqual(seen['records'][SHARED_PATH]['operation'], operation())

    def test_only_verified_release_after_both_writes_clears_global_claim(self):
        code, output, seen = self.run_native(['usecase-state-load.yml', LOAD, CLAIM, WRITE,
            'usecase-state-claim.yml',
            {'ansible.builtin.set_fact': {'usecase_instance_state':
                "{{ usecase_instance_state | combine({'operation': {}}) }}"}, 'no_log': True},
            'usecase-state-write.yml', snapshot(), RELEASE, unchanged(),
            check(['not usecase_shared_vm_claim_confirmed', 'not usecase_shared_vm_write_uncertain'])],
            overrides={'usecase_shared_vm_release_verified': True})
        self.assertEqual(code, 0, output)
        self.assertEqual(seen['records'][SHARED_PATH]['operation'], {})
        self.assertEqual(seen['records'][INSTANCE_PATH]['operation'], {})
        self.assertEqual(sum(key == SHARED_PATH for key, _body in seen['writes']), 3)

    def test_uncertain_release_retains_local_protection_without_retry(self):
        release = {'block': [{'ansible.builtin.include_tasks': RELEASE}], 'rescue': [
            check(['usecase_shared_vm_write_uncertain', 'not usecase_shared_vm_claim_confirmed',
                   'usecase_shared_vm_state.operation.aap_instance == usecase_target_aap',
                   'not usecase_state_write_uncertain']),
            {'block': [{'ansible.builtin.include_tasks': CLAIM}], 'rescue': [
                {'ansible.builtin.debug': {'msg': 'UNCONFIRMED_SHARED_RELEASE_RETAINED'}}]},
        ]}
        code, output, seen = self.run_native(['usecase-state-load.yml', LOAD, CLAIM, WRITE,
            'usecase-state-write.yml', release], shared_put_status={3: 503},
            overrides={'usecase_shared_vm_release_verified': True})
        self.assertEqual(code, 0, output)
        self.assertIn('UNCONFIRMED_SHARED_RELEASE_RETAINED', output)
        self.assertEqual(sum(key == SHARED_PATH for key, _body in seen['writes']), 3)

    def test_unknown_scope_is_refused_before_any_git_request(self):
        code, _output, seen = self.run_native([LOAD], overrides={'usecase_state_scope': 'arbitrary-path'})
        self.assertNotEqual(code, 0)
        self.assertEqual(seen['requests'], [])


if __name__ == '__main__':
    unittest.main()
