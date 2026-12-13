"""Native encrypted-state reads across GitHub's inline/metadata representation.

Only Git HTTP is a loopback fixture; the real Vault writer/reader and both fixed
contexts run. No protected data or external Git repository is read. Justification:
../README.md#use-case-removal-state.
"""

import base64
import copy
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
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
INSTANCE = "fixture-aap"
PASSWORD = "synthetic-large-state-vault-password"
TOKEN = "synthetic-large-state-api-token"
CANARY = "synthetic-large-state-private-canary"
MIB = 1024 * 1024


def blob_sha(content):
    return hashlib.sha1(b"blob " + str(len(content)).encode() + b"\x00" + content).hexdigest()


def representative_state():
    spec = importlib.util.spec_from_file_location("large_state_model", ROOT / "playbooks/filter_plugins/usecase_lifecycle.py")
    model = importlib.util.module_from_spec(spec); spec.loader.exec_module(model)
    empty = {"schema_version": 1, "instance_key": INSTANCE, "projects": {}, "objects": {}, "operation": {}}
    resources = model.usecase_lifecycle_compile({"controller_projects": [
        {"name": "fixture-project-" + str(index), "scm_type": "manual",
         "description": CANARY + ("x" * 4096)} for index in range(12)]})
    missing = {item["key"]: {"exists": False, "id": None, "definition": {}} for item in resources}
    seen = {item["key"]: {"exists": True, "id": str(index + 1),
        "definition": copy.deepcopy(item["observe_definition"]), "children": [], "children_complete": True,
        "version": "2026-01-01T00:00:00Z"} for index, item in enumerate(resources)}
    installed = model.usecase_lifecycle_commit(model.usecase_lifecycle_plan(
        empty, INSTANCE, "example", "present", resources, missing), seen)
    saved = model.usecase_lifecycle_compile({}, installed, project="example", desired_state="absent")
    removal = model.usecase_lifecycle_plan(installed, INSTANCE, "example", "absent", saved, seen)
    installed["operation"] = {"token": "fixture-operation", "project": "example", "action": "absent",
        "status": "in_progress", "completed_stages": ["plan"], "plan": removal,
        "literal": "{{ 7 * 7 }}"}
    return installed


class LargeStateIOTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runner, cls.vault = shutil.which("ansible-playbook"), shutil.which("ansible-vault")
        if not cls.runner or not cls.vault:
            raise unittest.SkipTest("Existing native ansible-playbook and ansible-vault are required")
        cls.payload = representative_state()
        cls.storage = tempfile.TemporaryDirectory(prefix="large-state-synthetic-")
        directory = Path(cls.storage.name)
        password = directory / "password"; password.write_text(PASSWORD); password.chmod(0o600)
        cls.ciphertexts = {}
        for name, state in (("large", cls.payload), ("small", {
                "schema_version": 1, "instance_key": INSTANCE, "projects": {}, "objects": {}, "operation": {}})):
            path = directory / (name + ".yml"); path.write_text(yaml.safe_dump(state)); path.chmod(0o600)
            result = subprocess.run([cls.vault, "encrypt", "--vault-id", "cac@" + str(password), str(path)],
                                    capture_output=True, text=True, timeout=30)
            if result.returncode:
                raise AssertionError("Synthetic Vault encryption failed")
            cls.ciphertexts[name] = path.read_bytes()
        cls.plaintext_size = len(yaml.safe_dump(cls.payload).encode())
        cls.ciphertext_size = len(cls.ciphertexts["large"])
        if not MIB < cls.ciphertext_size < 8 * MIB:
            raise AssertionError("Representative encrypted fixture must be bounded and exceed the inline limit")
        print("SYNTHETIC_STATE_BYTES", cls.plaintext_size, "VAULT_BYTES", cls.ciphertext_size, flush=True)

    @classmethod
    def tearDownClass(cls):
        cls.storage.cleanup()

    def run_engine(self, *, shared=False, roundtrip=False, response="large", fault=None):
        observed = {"requests": [], "writes": [], "ciphertext": None if roundtrip else self.ciphertexts[response]}
        with tempfile.TemporaryDirectory(prefix="state-large-native-") as temporary:
            directory = Path(temporary)
            canonical = "state/infrastructure/vms.yml" if shared else "state/instances/" + INSTANCE + ".yml"
            contents_path = "/repos/fixture/private/contents/" + canonical
            payload = copy.deepcopy(self.payload)
            if shared:
                payload["instance_key"] = "shared-vm-registry"
            payload_path = directory / "observed.json"; payload_path.write_text(json.dumps(payload)); payload_path.chmod(0o600)
            state_name = "usecase_shared_vm_state" if shared else "usecase_instance_state"
            sha_name = "usecase_shared_vm_sha" if shared else "usecase_state_sha"
            exists_name = "usecase_shared_vm_exists" if shared else "usecase_state_exists"

            class Handler(BaseHTTPRequestHandler):
                def log_message(self, *_args):
                    pass

                def reply(self, status, value):
                    body = json.dumps(value).encode()
                    self.send_response(status); self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

                def do_GET(self):
                    observed["requests"].append(("GET", self.path, self.headers.get("Accept")))
                    cipher = observed["ciphertext"]
                    sha = blob_sha(cipher) if cipher is not None else ""
                    if self.path == contents_path + "?ref=fixture-ref":
                        if cipher is None:
                            self.reply(404, {"message": "Not Found"}); return
                        inline = response == "small"
                        self.reply(200, {"type": "file", "sha": sha, "size": len(cipher),
                            "encoding": "rot13" if fault == "contents_encoding" else ("base64" if inline else "none"),
                            "content": base64.b64encode(cipher).decode() if inline else "",
                            "download_url": "http://127.0.0.1:" + str(self.server.server_port) + "/must-not-use",
                            "git_url": "http://127.0.0.1:" + str(self.server.server_port) + "/must-not-use"})
                    elif self.path == "/repos/fixture/private/git/blobs/" + sha:
                        self.reply(200, {"sha": "f" * 40 if fault == "blob_sha" else sha,
                            "size": len(cipher) + (1 if fault == "blob_size" else 0),
                            "encoding": "utf-8" if fault == "blob_encoding" else "base64",
                            "content": base64.b64encode(cipher).decode()})
                    else:
                        self.reply(418, {"message": "Unexpected or response-provided URL"})

                def do_PUT(self):
                    observed["requests"].append(("PUT", self.path, self.headers.get("Accept")))
                    body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                    cipher = observed["ciphertext"]
                    if self.path != contents_path or (cipher is not None and body.get("sha") != blob_sha(cipher)):
                        self.reply(409, {"message": "Wrong canonical path or CAS SHA"}); return
                    if cipher is None and "sha" in body:
                        self.reply(409, {"message": "Invented initial CAS SHA"}); return
                    observed["writes"].append(body)
                    observed["ciphertext"] = base64.b64decode(body["content"])
                    self.reply(200 if cipher is not None else 201,
                        {"content": {"type": "file", "path": canonical, "sha": blob_sha(observed["ciphertext"])}})

            server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
            worker = threading.Thread(target=server.serve_forever, daemon=True); worker.start()
            try:
                origin = "http://127.0.0.1:" + str(server.server_port) + "/"
                def local_origin(value):
                    if isinstance(value, dict):
                        for key, child in value.items():
                            if key == "ansible.builtin.uri":
                                child["url"] = child["url"].replace("https://api.github.com/", origin)
                                child["use_proxy"] = False
                            else:
                                local_origin(child)
                    elif isinstance(value, list):
                        for child in value:
                            local_origin(child)
                for name in ("usecase-state-load.yml", "usecase-state-write.yml"):
                    tasks = yaml.safe_load((ROOT / "playbooks/tasks" / name).read_text()); local_origin(tasks)
                    (directory / name).write_text(yaml.safe_dump(tasks))
                variables = {"usecase_target_aap": INSTANCE, "cac_repository": "fixture/private",
                    "cac_repository_ref": "fixture-ref", "counter_git_username": "fixture",
                    "counter_git_token": TOKEN, "vaulted_cac_vault_password": PASSWORD,
                    "usecase_state_scope": "shared_vm_registry" if shared else "instance"}
                steps = [{"ansible.builtin.include_tasks": "usecase-state-load.yml"}]
                if roundtrip:
                    steps += [
                        {"ansible.builtin.slurp": {"src": str(payload_path)}, "register": "fixture_payload", "no_log": True},
                        {"ansible.builtin.set_fact": {state_name: "{{ fixture_payload.content | b64decode | from_json }}"}, "no_log": True},
                        {"ansible.builtin.include_tasks": "usecase-state-write.yml"},
                        {"ansible.builtin.include_tasks": "usecase-state-load.yml"},
                        {"ansible.builtin.include_tasks": "usecase-state-write.yml"},
                        {"ansible.builtin.include_tasks": "usecase-state-load.yml"},
                    ]
                result_path = directory / "loaded.json"
                steps.append({"ansible.builtin.copy": {"dest": str(result_path), "mode": "0600",
                    "content": "{{ {'state': " + state_name + ", 'sha': " + sha_name + ", 'exists': " + exists_name + "} | to_json }}"}, "no_log": True})
                play = [{"hosts": "localhost", "connection": "local", "gather_facts": False,
                         "vars": variables, "tasks": steps}]
                play_path = directory / "run.yml"; play_path.write_text(yaml.safe_dump(play))
                environment = dict(os.environ, ANSIBLE_NOCOLOR="1", ANSIBLE_LOCAL_TEMP=str(directory / "local"),
                                   ANSIBLE_REMOTE_TEMP=str(directory / "remote"))
                result = subprocess.run([self.runner, "-i", "localhost,", str(play_path)],
                    env=environment, capture_output=True, text=True, timeout=180)
                output = result.stdout + result.stderr
                for protected in (PASSWORD, TOKEN, CANARY):
                    self.assertNotIn(protected, output)
                decoded = json.loads(result_path.read_text()) if result_path.exists() else None
                return result.returncode, output, observed, decoded, payload
            finally:
                server.shutdown(); server.server_close(); worker.join(timeout=3)

    def assert_roundtrip(self, shared):
        code, output, seen, decoded, payload = self.run_engine(shared=shared, roundtrip=True)
        self.assertEqual(code, 0, output[-6000:])
        self.assertTrue(decoded["state"] == payload, "Native large-state read/write changed stored data")
        self.assertEqual(decoded["sha"], blob_sha(seen["ciphertext"]))
        self.assertTrue(decoded["exists"])
        self.assertEqual(len(seen["writes"]), 2)
        self.assertNotIn("sha", seen["writes"][0])
        first = base64.b64decode(seen["writes"][0]["content"])
        self.assertEqual(seen["writes"][1]["sha"], blob_sha(first))
        self.assertGreater(len(first), MIB)
        self.assertTrue(all("/must-not-use" not in path for _, path, _ in seen["requests"]))
        blobs = [path for method, path, _ in seen["requests"] if method == "GET" and "/git/blobs/" in path]
        self.assertEqual(len(blobs), 2)

    def test_large_instance_round_trip_preserves_data_and_contents_cas_sha(self):
        self.assert_roundtrip(False)

    def test_large_shared_context_round_trip_uses_same_engine(self):
        self.assert_roundtrip(True)

    def test_small_inline_state_keeps_one_get_fast_path(self):
        code, output, seen, decoded, _payload = self.run_engine(response="small")
        self.assertEqual(code, 0, output[-4000:])
        self.assertEqual([method for method, _path, _accept in seen["requests"]], ["GET"])
        self.assertEqual(decoded["sha"], blob_sha(self.ciphertexts["small"]))
        self.assertEqual(decoded["state"]["objects"], {})

    def test_blob_sha_size_and_encoding_mismatch_stop_before_vault(self):
        for fault in ("blob_sha", "blob_size", "blob_encoding"):
            with self.subTest(fault=fault):
                code, output, seen, decoded, _payload = self.run_engine(fault=fault)
                self.assertNotEqual(code, 0)
                self.assertIsNone(decoded)
                self.assertEqual(len(seen["requests"]), 2)
                self.assertNotIn("TASK [Decrypt the selected instance record", output)
                self.assertEqual(seen["writes"], [])

    def test_unknown_contents_encoding_stops_without_a_blob_request(self):
        code, output, seen, decoded, _payload = self.run_engine(fault="contents_encoding")
        self.assertNotEqual(code, 0)
        self.assertEqual(len(seen["requests"]), 1)
        self.assertIsNone(decoded)
        self.assertNotIn("TASK [Decrypt the selected instance record", output)


if __name__ == "__main__":
    unittest.main()
