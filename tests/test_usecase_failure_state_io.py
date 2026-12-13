"""Exercise shared failure handlers through actual native Vault/CAS writes.

Only Git HTTP is a scoped loopback fixture. Production claim/failure/writer tasks
run unchanged; cleanup targets come only from this run's registered native
scratch paths. No real credentials or infrastructure are used.
Justification: ../README.md#use-case-removal-state.
"""

import base64
from copy import deepcopy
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

import yaml
import test_shared_vm_lifecycle as shared_fixture


ROOT = Path(__file__).resolve().parents[1]
PASSWORD = "synthetic-failure-vault-password"
TOKEN = "synthetic-failure-git-token"
CANARY = "synthetic-failure-private-progress"
PATH = "state/infrastructure/vms.yml"
FILES = ("usecase-state-write.yml", "usecase-shared-vm-state-claim.yml",
         "usecase-shared-vm-state-write.yml", "usecase-shared-vm-state-validate-claim.yml",
         "usecase-shared-vm-present-fail.yml", "usecase-shared-vm-remove-fail.yml")


class FailureStateIOTests(unittest.TestCase):
    def run_failure(self, action, uncertain=False, already_uncertain=False):
        runner, vault = shutil.which("ansible-playbook"), shutil.which("ansible-vault")
        self.assertTrue(runner and vault, "Use the existing project Ansible/Vault runtime")
        initial = shared_fixture.deploy()
        initial["operation"] = {"aap_instance": "aap_a", "project": "example", "action": action,
            "token": "failure-fixture", "status": "in_progress", "plan": {"proof": CANARY},
            "completed_stages": ["plan"]}
        initial_objects, initial_projects = deepcopy(initial["objects"]), deepcopy(initial["projects"])
        seen = {"writes": [], "ciphertext": None, "sha": ""}
        with tempfile.TemporaryDirectory(prefix="shared-failure-state-") as temporary:
            directory = Path(temporary)
            password = directory / "vault-password"
            password.write_text(PASSWORD)
            password.chmod(0o600)
            env = dict(os.environ, ANSIBLE_NOCOLOR="1", ANSIBLE_LOCAL_TEMP=str(directory / "local"),
                       ANSIBLE_REMOTE_TEMP=str(directory / "remote"))

            def vault_command(command, path):
                result = subprocess.run([vault, command, "--vault-id", "cac@" + str(password), str(path)],
                    capture_output=True, text=True, timeout=30, env=env)
                self.assertEqual(result.returncode, 0, "Synthetic native Vault operation failed")
                return result.stdout

            payload = directory / "initial.yml"
            payload.write_text(yaml.safe_dump(initial))
            payload.chmod(0o600)
            vault_command("encrypt", payload)
            seen["ciphertext"] = payload.read_bytes()
            seen["sha"] = hashlib.sha1(seen["ciphertext"]).hexdigest()

            class Handler(BaseHTTPRequestHandler):
                def log_message(self, *_args):
                    pass

                def do_PUT(self):
                    body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                    seen["writes"].append(body)
                    status = 200
                    if self.path != "/repos/fixture/private/contents/" + PATH or body.get("sha") != seen["sha"]:
                        status = 409
                    else:
                        seen["ciphertext"] = base64.b64decode(body["content"])
                        seen["sha"] = hashlib.sha1(seen["ciphertext"]).hexdigest()
                        if uncertain and len(seen["writes"]) == 2:
                            status = 503
                    response = json.dumps({"content": {"type": "file", "path": PATH,
                                                       "sha": seen["sha"]}}).encode()
                    self.send_response(status)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(response)))
                    self.end_headers()
                    self.wfile.write(response)

            server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                for filename in FILES:
                    content = (ROOT / "playbooks/tasks" / filename).read_text()
                    content = content.replace("https://api.github.com/", "http://127.0.0.1:" + str(server.server_port) + "/")
                    (directory / filename).write_text(content)
                fail = "usecase-shared-vm-present-fail.yml" if action == "deploy" else "usecase-shared-vm-remove-fail.yml"
                variables = {"usecase_target_aap": "aap_a", "usecase_operation_project": "example",
                    "usecase_operation_token": "failure-fixture", "usecase_shared_vm_action": action,
                    "usecase_shared_vm_state": initial, "usecase_shared_vm_exists": True,
                    "usecase_shared_vm_sha": seen["sha"], "usecase_shared_vm_claim_confirmed": already_uncertain,
                    "usecase_shared_vm_write_uncertain": already_uncertain,
                    "cac_repository": "fixture/private", "cac_repository_ref": "fixture",
                    "counter_git_username": "fixture", "counter_git_token": TOKEN,
                    "vaulted_cac_vault_password": PASSWORD, "usecase_remove_phase": "infra",
                    "usecase_infra_record": {"proof": CANARY}, "usecase_infra_deployment_receipt": {"proof": CANARY}}
                steps = [] if already_uncertain else [
                    {"ansible.builtin.include_tasks": "usecase-shared-vm-state-claim.yml"},
                    {"ansible.builtin.set_fact": {"fixture_claim_scratch": "{{ usecase_state_write_scratch.path }}"}}]
                steps += [{"ansible.builtin.include_tasks": fail}]
                if uncertain or already_uncertain:
                    steps += [{"ansible.builtin.include_tasks": fail}]
                steps += [{"ansible.builtin.stat": {"path": "{{ item }}", "follow": False},
                           "loop": "{{ [fixture_claim_scratch | default(''), usecase_state_write_scratch.path | default('')] | reject('equalto', '') | unique | list }}",
                           "register": "fixture_scratch_stats"},
                          {"ansible.builtin.assert": {"that": "not item.stat.exists"},
                           "loop": "{{ fixture_scratch_stats.results }}"}]
                evidence = directory / "evidence.json"
                final = [{"ansible.builtin.copy": {"content": "{{ {'uncertain':usecase_shared_vm_write_uncertain, 'confirmed':usecase_shared_vm_claim_confirmed, 'scratch':fixture_scratch_stats.results | default([]) | map(attribute='item') | list, 'current_scratch':usecase_state_write_scratch.path | default('')} | to_json }}",
                          "dest": str(evidence), "mode": "0600"}},
                         {"name": "Clean only this synthetic run's exact registered write scratch",
                          "ansible.builtin.file": {"path": "{{ usecase_state_write_scratch.path }}", "state": "absent"},
                          "when": ["usecase_state_write_scratch.path is defined",
                                   "usecase_state_write_scratch.path.endswith('.usecase-state-write')"]}]
                fixture = directory / "run.yml"
                fixture.write_text(yaml.safe_dump([{"hosts": "localhost", "connection": "local", "gather_facts": False,
                    "no_log": True, "vars": variables, "tasks": [{"block": steps, "always": final}]}]))
                result = subprocess.run([runner, "-i", "localhost,", str(fixture)], env=env,
                    capture_output=True, text=True, timeout=90)
                output = result.stdout + result.stderr
                for protected in (PASSWORD, TOKEN, CANARY):
                    self.assertNotIn(protected, output)
                facts = json.loads(evidence.read_text())
                for path in facts["scratch"] + [facts["current_scratch"]]:
                    if path:
                        self.assertFalse(Path(path).exists(), "Synthetic registered scratch survived fixture cleanup")
                self.assertEqual(result.returncode, 0, output)
                expected_writes = 0 if already_uncertain else 2
                self.assertEqual(len(seen["writes"]), expected_writes)
                self.assertEqual(facts["uncertain"], uncertain or already_uncertain)
                saved = directory / "saved.yml"
                saved.write_bytes(seen["ciphertext"])
                decoded = yaml.safe_load(vault_command("view", saved))
                self.assertEqual(decoded["objects"], initial_objects)
                self.assertEqual(decoded["projects"], initial_projects)
                self.assertEqual(decoded["operation"]["plan"], initial["operation"]["plan"])
                self.assertEqual(decoded["operation"]["completed_stages"], ["plan"])
                self.assertEqual(decoded["operation"]["status"], "in_progress" if already_uncertain else "failed")
                if not already_uncertain:
                    field = "partial_receipt" if action == "deploy" else "infrastructure_receipt"
                    self.assertEqual(decoded["operation"][field], {"proof": CANARY})
                    self.assertTrue(all(base64.b64decode(item["content"]).startswith(b"$ANSIBLE_VAULT;") for item in seen["writes"]))
                if action == "remove" and not already_uncertain:
                    self.assertEqual(decoded["operation"]["failed_stage"], "infra")
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=3)

    def test_failed_global_present_is_written_and_native_scratch_is_cleaned(self):
        self.run_failure("deploy")

    def test_failed_global_removal_is_written_and_native_scratch_is_cleaned(self):
        self.run_failure("remove")

    def test_uncertain_failure_write_is_not_retried_and_cleans_private_scratch(self):
        for action in ("deploy", "remove"):
            with self.subTest(action=action):
                self.run_failure(action, uncertain=True)

    def test_existing_uncertainty_never_attempts_failure_publication(self):
        for action in ("deploy", "remove"):
            with self.subTest(action=action):
                self.run_failure(action, already_uncertain=True)


if __name__ == "__main__":
    unittest.main()
