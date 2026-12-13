"""Exercise the runner's source tasks through native Ansible with local fixtures.

Python provides owned HTTP/Git fixtures and checks output/redirect observations;
Ansible performs the actual selection, download, extraction and public clone.
Rationale: ../README.md#private-infra-source-checks.
"""

import base64
import copy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import threading
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
TOKEN = "synthetic-infra-source-canary"
BASIC = "Basic " + base64.b64encode(("fixture:" + TOKEN).encode()).decode()
PAYLOAD = b"source fixture\n"


class InfraSourceTests(unittest.TestCase):
    def run_source(self, private=True, supplied_token=TOKEN):
        runner = shutil.which("ansible-playbook")
        if not runner or not shutil.which("git"):
            self.skipTest("Existing ansible-playbook and git are required")
        source = yaml.safe_load((ROOT / "playbooks/usecase-aap-infra.yml").read_text())
        parent = next(task for task in source[0]["tasks"] if "block" in task)
        wanted = {"Clone the public repository at its ref", "Download the private infra repository"}
        tasks = [copy.deepcopy(task) for task in parent["block"] if task["name"] in wanted]
        self.assertEqual(len(tasks), 2)
        observations = []
        archive = io.BytesIO()
        with tarfile.open(fileobj=archive, mode="w:gz") as fixture:
            info = tarfile.TarInfo("fixture-revision/source.txt")
            info.size = len(PAYLOAD)
            fixture.addfile(info, io.BytesIO(PAYLOAD))
        content = archive.getvalue()

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                observations.append((self.path, self.headers.get("Authorization")))
                if self.path == "/commit":
                    if self.headers.get("Authorization") != BASIC:
                        self.send_response(401)
                        self.end_headers()
                        return
                    body = json.dumps({"sha": "a" * 40}).encode()
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                if self.path == "/repository":
                    if self.headers.get("Authorization") != BASIC:
                        self.send_response(401)
                        self.end_headers()
                        return
                    self.send_response(302)
                    self.send_header("Location", f"http://127.0.0.1:{self.server.server_port}/archive")
                    self.end_headers()
                elif self.path == "/archive":
                    self.send_response(200)
                    self.send_header("Content-Length", str(len(content)))
                    self.end_headers()
                    self.wfile.write(content)
                else:
                    self.send_response(404)
                    self.end_headers()

            def log_message(self, *_args):
                pass

        with tempfile.TemporaryDirectory(prefix="infra-source-test-") as temporary:
            directory = Path(temporary)
            server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                private_task = tasks[1]
                download = next(task["ansible.builtin.get_url"] for task in private_task["block"]
                                if "ansible.builtin.get_url" in task)
                # Redirect only the actual task's destination to this owned fixture.
                download["url"] = f"http://127.0.0.1:{server.server_port}/repository"
                download["use_proxy"] = False
                resolve = next(task["ansible.builtin.uri"] for task in private_task["block"]
                               if "ansible.builtin.uri" in task)
                resolve["url"] = f"http://127.0.0.1:{server.server_port}/commit"
                resolve["use_proxy"] = False
                usecase = {"infra_repository": "example/source", "infra_ref": "main"}
                variables = {"usecase": usecase, "counter_git_username": "fixture",
                             "usecase_public_dir": str(directory / "repository"),
                             "usecase_public_scratch": {"path": str(directory)}}
                if private:
                    usecase["infra_token_variable"] = "fixture_source_token"
                    if supplied_token is not None:
                        variables["fixture_source_token"] = supplied_token
                environment = dict(os.environ, ANSIBLE_NOCOLOR="1",
                                   ANSIBLE_LOCAL_TEMP=str(directory / "local"),
                                   ANSIBLE_REMOTE_TEMP=str(directory / "remote"),
                                   GIT_CONFIG_GLOBAL=str(directory / "gitconfig"), GIT_CONFIG_NOSYSTEM="1")
                if not private:
                    repository = directory / "public-source"
                    subprocess.run(["git", "init", "--initial-branch=main", str(repository)],
                                   check=True, capture_output=True)
                    (repository / "source.txt").write_bytes(PAYLOAD)
                    subprocess.run(["git", "-C", str(repository), "add", "source.txt"],
                                   check=True, capture_output=True)
                    subprocess.run(["git", "-C", str(repository), "-c", "user.name=Fixture",
                                    "-c", "user.email=fixture@example.invalid", "commit", "-m", "Fixture"],
                                   check=True, capture_output=True)
                    # Keep the real public task unchanged; Git resolves only this
                    # exact fixture repository to local owned data instead of HTTPS.
                    (directory / "gitconfig").write_text(
                        f'[url "{repository.as_uri()}"]\n'
                        '    insteadOf = https://github.com/example/source.git\n')
                playbook = directory / "source.yml"
                playbook.write_text(yaml.safe_dump([{
                    "hosts": "localhost", "connection": "local", "gather_facts": False,
                    "vars": variables,
                    "tasks": tasks + [{"ansible.builtin.debug": {"msg": "SOURCE_READY"}}],
                }]))
                result = subprocess.run([runner, "-i", "localhost,", str(playbook), "-v"],
                                        env=environment, capture_output=True, text=True, timeout=45)
                output = result.stdout + result.stderr
                self.assertNotIn(TOKEN, output)
                self.assertNotIn(BASIC, output)
                target = directory / "repository/source.txt"
                return result.returncode, output, observations, target.read_bytes() if target.exists() else None
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=3)

    def test_private_source_downloads_and_strips_authentication_on_redirect(self):
        code, output, requests, payload = self.run_source()
        self.assertEqual(code, 0, output)
        self.assertEqual(requests, [("/commit", BASIC), ("/repository", BASIC), ("/archive", None)])
        self.assertEqual(payload, PAYLOAD)
        self.assertIn("SOURCE_READY", output)

    def test_missing_or_empty_named_token_stops_before_any_download(self):
        for value in (None, ""):
            with self.subTest(value=value):
                code, output, requests, payload = self.run_source(supplied_token=value)
                self.assertNotEqual(code, 0)
                self.assertEqual(requests, [])
                self.assertIsNone(payload)
                self.assertNotIn("SOURCE_READY", output)

    def test_rejected_authentication_does_not_fall_back_to_public_clone(self):
        code, output, requests, payload = self.run_source(supplied_token="synthetic-rejected-token")
        self.assertNotEqual(code, 0)
        self.assertEqual([path for path, _auth in requests], ["/commit"])
        self.assertIsNone(payload)
        self.assertNotIn("SOURCE_READY", output)

    def test_nested_metadata_reuses_selected_inputs_and_vault_file_without_auto_loading(self):
        runner = shutil.which("ansible-playbook")
        vault = shutil.which("ansible-vault")
        if not runner or not vault:
            self.skipTest("Existing ansible-playbook and ansible-vault are required")
        source = yaml.safe_load((ROOT / "playbooks/usecase-aap-infra.yml").read_text())
        outer = next(task for task in source[0]["tasks"] if "block" in task)
        command = next(copy.deepcopy(task) for task in outer["block"]
                       if task["name"] == "Run the use case's infra playbook")
        canary = "synthetic-metadata-input-canary"
        for selected in (None, "environments/example/inputs.vault.yml"):
            with self.subTest(selected=selected), tempfile.TemporaryDirectory(prefix="infra-metadata-test-") as temporary:
                directory = Path(temporary)
                relative = selected or "env_variables.yml"
                private = directory / "inputs"
                inputs = private / relative
                inputs.parent.mkdir(parents=True)
                inputs.write_text(yaml.safe_dump({"fixture_metadata_value": canary}))
                inputs.chmod(0o600)
                password = directory / "vault-password"
                password.write_text("synthetic-metadata-only-password\n")
                password.chmod(0o600)
                subprocess.run([vault, "encrypt", "--vault-id", f"cac@{password}", str(inputs)],
                               check=True, capture_output=True, text=True, timeout=30)
                (directory / "inventory").write_text("localhost ansible_connection=local\n")
                nested = directory / "infra.yml"
                nested.write_text(yaml.safe_dump([{
                    "hosts": "localhost", "connection": "local", "gather_facts": False,
                    "vars": {"expected_input": relative, "expected_password_file": str(password),
                             "expected_source_dir": str(directory / ".."),
                             "expected_receipt_file": str(directory / "infra-receipt.json"),
                             "expected_previous_receipt_file": str(directory / "infra-previous-receipt.json")},
                    "tasks": [{"ansible.builtin.assert": {"that": [
                        "fixture_metadata_value is not defined",
                        "usecase_input_file == expected_input",
                        "usecase_vault_password_file == expected_password_file",
                        "autodeploy_source_dir == expected_source_dir",
                        "usecase_infra_receipt_file == expected_receipt_file",
                        "usecase_infra_previous_receipt_file == expected_previous_receipt_file",
                    ]}}, {"ansible.builtin.include_vars": {
                        "file": "{{ usecase_secrets_dir }}/{{ usecase_input_file }}"}, "no_log": True},
                        {"ansible.builtin.assert": {"that": ["fixture_metadata_value == expected_value"]},
                         "vars": {"expected_value": canary}, "no_log": True},
                        {"ansible.builtin.debug": {"msg": "SOURCE_METADATA_READY"}}],
                }]))
                usecase = {"infra_playbook": "infra.yml"}
                if selected is not None:
                    usecase["secrets_file"] = selected
                playbook = directory / "outer.yml"
                playbook.write_text(yaml.safe_dump([{
                    "hosts": "localhost", "connection": "local", "gather_facts": False,
                    "vars": {"usecase": usecase, "usecase_target_aap": "fixture-aap",
                             "usecase_public_dir": str(directory),
                             "usecase_public_scratch": {"path": str(directory)},
                             "usecase_scratch": {"path": str(private)},
                             "cac_scratch": {"path": str(directory / "autodeploy")}},
                    "tasks": [command],
                }]))
                environment = dict(os.environ, ANSIBLE_NOCOLOR="1",
                                   ANSIBLE_LOCAL_TEMP=str(directory / "local"),
                                   ANSIBLE_REMOTE_TEMP=str(directory / "remote"))
                result = subprocess.run([runner, "-i", "localhost,", str(playbook), "-v"],
                                        env=environment, capture_output=True, text=True, timeout=45)
                output = result.stdout + result.stderr
                self.assertEqual(result.returncode, 0, output)
                self.assertIn("SOURCE_METADATA_READY", output)
                self.assertNotIn(canary, output)

    def test_infra_content_root_defaults_and_rejects_repository_escape(self):
        runner = shutil.which("ansible-playbook")
        if not runner:
            self.skipTest("Existing ansible-playbook is required")
        source = yaml.safe_load((ROOT / "playbooks/usecase-aap-infra.yml").read_text())
        outer = next(task for task in source[0]["tasks"] if "block" in task)
        validation = next(copy.deepcopy(task) for task in outer["block"]
                          if task["name"] == "Keep the selected infra content tree inside its repository")
        with tempfile.TemporaryDirectory(prefix="infra-content-root-") as temporary:
            directory = Path(temporary)
            repository = directory / "repository"
            repository.mkdir()
            (repository / "aap-content").mkdir()
            (repository / "usecases/example/aap-content").mkdir(parents=True)
            outside = directory / "outside"
            outside.mkdir()
            (repository / "outside-link").symlink_to(outside, target_is_directory=True)
            cases = [(None, True), ("usecases/example/aap-content", True),
                     (str(outside), False), ("../outside", False), ("outside-link", False)]
            for selected, valid in cases:
                with self.subTest(selected=selected):
                    usecase = {} if selected is None else {"content_dir": selected}
                    playbook = directory / "content.yml"
                    playbook.write_text(yaml.safe_dump([{
                        "hosts": "localhost", "connection": "local", "gather_facts": False,
                        "vars": {"usecase": usecase, "usecase_scratch": {"path": str(repository)},
                                 "usecase_tree": source[0]["vars"]["usecase_tree"]},
                        "tasks": [validation, {"ansible.builtin.assert": {"that": [
                            "usecase_tree == expected_tree"]}, "vars": {
                                "expected_tree": str(repository / (selected or "aap-content"))}},
                            {"ansible.builtin.debug": {"msg": "CONTENT_ROOT_READY"}}],
                    }]))
                    environment = dict(os.environ, ANSIBLE_NOCOLOR="1",
                                       ANSIBLE_LOCAL_TEMP=str(directory / "local"),
                                   ANSIBLE_REMOTE_TEMP=str(directory / "remote"))
                    result = subprocess.run([runner, "-i", "localhost,", str(playbook)], env=environment,
                                            capture_output=True, text=True, timeout=30)
                    output = result.stdout + result.stderr
                    self.assertEqual(result.returncode == 0, valid, output)
                    self.assertEqual("CONTENT_ROOT_READY" in output, valid, output)

    def test_public_source_keeps_the_existing_clone_path_without_private_token(self):
        code, output, requests, payload = self.run_source(private=False)
        self.assertEqual(code, 0, output)
        self.assertEqual(requests, [])
        self.assertEqual(payload, PAYLOAD)
        self.assertIn("SOURCE_READY", output)


if __name__ == "__main__":
    unittest.main()
