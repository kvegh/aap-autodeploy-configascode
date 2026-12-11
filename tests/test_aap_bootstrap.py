"""Exercise the native standalone entrypoint and shared-stage input contract.

Only external platform/content application is replaced with local fixture
boundaries. Actual wrapper guards, imports and both shared plays' variables run.
No AAP, EE, navigator, network access or production helper is used.
Justification: ../README.md#standalone-aap-base-configuration-tests.
"""

import copy
import io
import tarfile
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
SECRET = "bootstrap-private-canary-92"


class AapBootstrapTests(unittest.TestCase):
    def run_entrypoint(self, changes=None, standalone=True):
        runner = shutil.which("ansible-playbook")
        if runner is None:
            self.skipTest("Existing native ansible-playbook is required")
        inputs = {
            "aap_base_user": "selected-admin", "aap_base_password": SECRET,
            "aap_base_ee": {"registry_url": "https://registry.example.invalid",
                            "repository": "automation/ee-aap-cac", "tag": "2.0.0",
                            "digest": "sha256:" + "a" * 64},
            "vaulted_aap_installer": {"gateway_admin_password": "shared-default-canary"},
        }
        if changes:
            inputs.update(changes)
        with tempfile.TemporaryDirectory(prefix="aap-bootstrap-test-") as temporary:
            directory = Path(temporary)
            plays = directory / "source/playbooks"
            plays.mkdir(parents=True)
            shutil.copyfile(ROOT / "playbooks/configure-aap-from-scratch.yml",
                            plays / "configure-aap-from-scratch.yml")
            marker = directory / "stages"
            inventory = directory / "inventory.yml"
            hosts = inputs.pop("fixture_inventory_hosts", {
                "aap27-v99": {"aap_api_fqdn": "aap27.v99.example.invalid"}})
            inventory.write_text(yaml.safe_dump({"aap_bootstrap": {"hosts": hosts}}))
            secret_file = directory / "vault-password"
            secret_file.write_text("  fixture-only-vault-password \n")
            secret_file.chmod(0o600)
            inputs["cac_repository_path"] = str(directory / "private")
            for index, name in enumerate(("60-aap-platform-config.yml", "70-aap-base-content-config.yml")):
                play = copy.deepcopy(yaml.safe_load((ROOT / "playbooks" / name).read_text())[0])
                # The actual variable bindings are retained. The API boundary
                # emits a local order marker instead of calling external APIs.
                play.pop("module_defaults", None)
                play["tasks"] = [{
                    "name": "Check selected shared-stage target and protected password",
                    "ansible.builtin.assert": {"that": [
                        "aap_hostname == 'https://aap27.v99.example.invalid'",
                        "aap_username == expected_user", "aap_password == expected_password",
                    ]}, "no_log": True,
                }, {
                    "name": "Record only the API boundary stage order",
                    "ansible.builtin.lineinfile": {"path": str(marker), "create": True,
                                                   "line": str(index), "mode": "0600"},
                }]
                (plays / name).write_text(yaml.safe_dump([play]))
            if standalone:
                entry = plays / "configure-aap-from-scratch.yml"
                inputs.update({"expected_user": "selected-admin", "expected_password": SECRET})
            else:
                entry = plays / "normal.yml"
                entry.write_text(yaml.safe_dump([
                    {"ansible.builtin.import_playbook": "60-aap-platform-config.yml"},
                    {"ansible.builtin.import_playbook": "70-aap-base-content-config.yml"},
                ]))
                inputs.pop("aap_base_password")
                inputs.update({"vm_name": "aap27-v99", "vm_fqdn": "aap27.v99.example.invalid",
                               "aap_base_user": "existing-admin", "expected_user": "existing-admin",
                               "expected_password": "shared-default-canary"})
            variables = directory / "inputs.json"
            variables.write_text(json.dumps(inputs))
            variables.chmod(0o600)
            environment = dict(os.environ, ANSIBLE_NOCOLOR="1", ANSIBLE_LOCAL_TEMP=str(directory / "local"),
                               ANSIBLE_VAULT_PASSWORD_FILE=str(secret_file))
            result = subprocess.run([runner, "-i", str(inventory), str(entry), "-e", "@" + str(variables)],
                                    env=environment, capture_output=True, text=True, timeout=30)
            output = result.stdout + result.stderr
            order = marker.read_text().splitlines() if marker.exists() else []
            return result.returncode, output, order

    def run_token_persistence(self, changed_local=False):
        runner = shutil.which("ansible-playbook")
        with tempfile.TemporaryDirectory(prefix="aap-bootstrap-tokens-") as temporary:
            directory = Path(temporary)
            private = directory / "private"
            vault = private / "usecases/autodeploy/env_variables.yml"
            vault.parent.mkdir(parents=True)
            initial = "vaulted_aap_instance_tokens: {}\n"
            vault.write_text(initial + ("# local work\n" if changed_local else ""))
            canonical = directory / "canonical.yml"
            canonical.write_text(initial)
            original_local = vault.read_bytes()
            password = directory / "vault-password"
            password.write_text("  fixture-vault-password \n")
            password.chmod(0o600)
            plays = []
            for name in ("60-aap-platform-config.yml", "70-aap-base-content-config.yml"):
                play = copy.deepcopy(yaml.safe_load((ROOT / "playbooks" / name).read_text())[0])
                play.pop("module_defaults", None)
                # Actual skipped registered modules still provide changed=false.
                # Preserve that native response shape at the API fixture boundary.
                play["vars"]["aap_platform_hub_token"] = {"changed": False}
                kept = [task for task in play["tasks"] if task["name"] in (
                    "Download the private repository", "Load the vault values",
                    "Create this AAP's tokens and store them in the vault",
                    "Retain this run's tokens for the following standalone base stage")]
                for task in kept:
                    if "ansible.builtin.import_tasks" in task:
                        task["ansible.builtin.import_tasks"] = str(ROOT / "playbooks/tasks/private-repository-download.yml")
                    for action in task.get("block", []):
                        if "ansible.platform.token" in action:
                            identity = action.pop("register")
                            del action["ansible.platform.token"]
                            action["ansible.builtin.set_fact"] = {
                                identity: {"changed": True, "token": "fixture-" + identity}}
                        elif "ansible.builtin.uri" in action:
                            definition = action.pop("ansible.builtin.uri")
                            if definition.get("method") == "PUT":
                                action["ansible.builtin.copy"] = {
                                    "content": "{{ aap_platform_vault_edited.content | b64decode }}",
                                    "dest": str(canonical), "mode": "0600"}
                            else:
                                action.pop("register")
                                action["ansible.builtin.set_fact"] = {
                                    "aap_platform_vault_file": {"json": {
                                        "content": "{{ lookup('ansible.builtin.file', fixture_canonical, rstrip=false) | b64encode }}",
                                        "sha": "fixture-current-sha"}}}
                if name.startswith("60-"):
                    bootstrap = yaml.safe_load((ROOT / "playbooks/configure-aap-from-scratch.yml").read_text())[0]
                    binding = next(task for task in bootstrap["tasks"]
                                   if task["name"] == "Supply the same external Vault secret to the existing token-encryption mechanism")
                    kept.insert(0, copy.deepcopy(binding))
                play["tasks"] = kept + [{
                    "name": "Verify both shared stages see the same effective tokens",
                    "ansible.builtin.assert": {"that": [
                        "aap_base_tokens.hub == 'fixture-aap_platform_hub_token'",
                        "aap_base_tokens.mcp == 'fixture-aap_platform_mcp_token'",
                    ]}, "no_log": True}]
                plays.append(play)
            inputs = {"vm_name": "aap27-v99", "vm_fqdn": "aap27.v99.example.invalid",
                      "aap_base_user": "admin", "cac_repository_path": str(private),
                      "cac_repository": "fixture/private", "cac_repository_ref": "main",
                      "cac_usecase": "autodeploy", "aap_config_cac_dir": "aap-config",
                      "counter_git_username": "fixture", "counter_git_token": SECRET,
                      "fixture_canonical": str(canonical)}
            variables = directory / "inputs.json"
            variables.write_text(json.dumps(inputs))
            variables.chmod(0o600)
            entry = directory / "fixture.yml"
            entry.write_text(yaml.safe_dump(plays))
            environment = dict(os.environ, ANSIBLE_NOCOLOR="1", ANSIBLE_LOCAL_TEMP=str(directory / "local"),
                               ANSIBLE_VAULT_PASSWORD_FILE=str(password))
            command = [runner, "-i", "localhost,", str(entry), "-e", "@" + str(variables), "-e", "@" + str(vault)]
            first = subprocess.run(command, env=environment, capture_output=True, text=True, timeout=30)
            output = first.stdout + first.stderr
            if changed_local:
                self.assertNotEqual(first.returncode, 0, output)
                self.assertEqual(vault.read_bytes(), original_local)
                self.assertEqual(canonical.read_text(), initial)
            else:
                self.assertEqual(first.returncode, 0, output)
                updated = vault.read_bytes()
                self.assertEqual(updated, canonical.read_bytes())
                self.assertIn(b"!vault", updated)
                second = subprocess.run(command, env=environment, capture_output=True, text=True, timeout=30)
                output += second.stdout + second.stderr
                self.assertEqual(second.returncode, 0, output)
                self.assertEqual(vault.read_bytes(), updated)
                self.assertEqual(canonical.read_bytes(), updated)
            self.assertNotIn(SECRET, output)
            self.assertTrue(private.exists())

    def test_first_apply_and_repeat_share_the_canonical_encrypted_token_registry(self):
        self.run_token_persistence()

    def test_stale_or_changed_local_vault_is_not_overwritten(self):
        self.run_token_persistence(changed_local=True)

    def test_normal_remote_checkout_uses_owned_scratch_and_preserves_input(self):
        runner = shutil.which("ansible-playbook")
        with tempfile.TemporaryDirectory(prefix="aap-bootstrap-download-") as temporary:
            directory = Path(temporary)
            archive = directory / "fixture.tar.gz"
            with tarfile.open(archive, "w:gz") as output:
                payload = b"fixture-source"
                info = tarfile.TarInfo("fixture-revision/marker")
                info.size = len(payload)
                output.addfile(info, io.BytesIO(payload))
            tasks = copy.deepcopy(yaml.safe_load((ROOT / "playbooks/tasks/private-repository-download.yml").read_text()))
            remote = next(task for task in tasks if "block" in task)
            download = next(task for task in remote["block"] if "ansible.builtin.get_url" in task)
            destination = download.pop("ansible.builtin.get_url")["dest"]
            download["ansible.builtin.copy"] = {"src": str(archive), "dest": destination, "mode": "0600"}
            play = [{"hosts": "localhost", "connection": "local", "gather_facts": False,
                     "tasks": tasks + [
                         {"ansible.builtin.slurp": {"src": "{{ cac_scratch.path }}/marker"}, "register": "fixture_read"},
                         {"ansible.builtin.assert": {"that": "fixture_read.content | b64decode == 'fixture-source'"}},
                         {"ansible.builtin.file": {"path": "{{ cac_scratch.path }}", "state": "absent"}},
                     ]}]
            entry = directory / "fixture.yml"
            entry.write_text(yaml.safe_dump(play))
            result = subprocess.run([runner, "-i", "localhost,", str(entry)],
                                    env=dict(os.environ, ANSIBLE_LOCAL_TEMP=str(directory / "local")),
                                    capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertTrue(archive.exists())

    def test_explicit_target_reuses_platform_then_base_without_leaking_password(self):
        code, output, order = self.run_entrypoint()
        self.assertEqual(code, 0, output)
        self.assertEqual(order, ["0", "1"])
        self.assertNotIn(SECRET, output)
        self.assertNotIn("shared-default-canary", output)

    def test_normal_deployment_keeps_existing_installer_password(self):
        code, output, order = self.run_entrypoint(standalone=False)
        self.assertEqual(code, 0, output)
        self.assertEqual(order, ["0", "1"])
        self.assertNotIn("shared-default-canary", output)

    def test_token_save_reports_only_status_and_preserves_failure(self):
        runner = shutil.which("ansible-playbook")
        if runner is None:
            self.skipTest("Existing native ansible-playbook is required")
        source = yaml.safe_load((ROOT / "playbooks/60-aap-platform-config.yml").read_text())[0]
        block = next(task["block"] for task in source["tasks"]
                     if task["name"] == "Create this AAP's tokens and store them in the vault")
        assertion = next(task for task in block if task["name"] == "Require the canonical token save to succeed")
        with tempfile.TemporaryDirectory(prefix="aap-token-status-test-") as temporary:
            directory = Path(temporary)
            for status in (200, 403, 409, -1):
                with self.subTest(status=status):
                    play = {"hosts": "localhost", "connection": "local", "gather_facts": False,
                            "vars": {"aap_platform_vault_save": {"status": status, "content": SECRET,
                                                                 "json": {"message": SECRET}}},
                            "tasks": [assertion]}
                    path = directory / "check.yml"
                    path.write_text(yaml.safe_dump([play]))
                    environment = dict(os.environ, ANSIBLE_NOCOLOR="1",
                                       ANSIBLE_LOCAL_TEMP=str(directory / "local"))
                    result = subprocess.run([runner, "-i", "localhost,", str(path)], env=environment,
                                            capture_output=True, text=True, timeout=30)
                    output = result.stdout + result.stderr
                    self.assertEqual(result.returncode == 0, status == 200, output)
                    self.assertNotIn(SECRET, output)
                    if status != 200:
                        self.assertIn("HTTP " + str(status), output)

    def test_absent_independent_image_stops_before_any_api_boundary(self):
        for value in (None, {}, {"registry_url": "https://registry.example.invalid"}):
            with self.subTest(value=value):
                code, output, order = self.run_entrypoint({"aap_base_ee": value})
                self.assertNotEqual(code, 0, output)
                self.assertEqual(order, [])
                self.assertNotIn(SECRET, output)

    def test_inventory_must_select_exactly_one_existing_aap(self):
        for hosts in ({}, {"aap27-v99": {"aap_api_fqdn": "aap27.v99.example.invalid"},
                           "aap27-v98": {"aap_api_fqdn": "aap27.v98.example.invalid"}}):
            with self.subTest(hosts=hosts):
                code, output, order = self.run_entrypoint({"fixture_inventory_hosts": hosts})
                self.assertNotEqual(code, 0, output)
                self.assertEqual(order, [])
                self.assertNotIn(SECRET, output)

    def test_conflicting_target_or_unpinned_image_stops_before_api_boundary(self):
        for change in ({"vm_fqdn": "different.example.invalid"},
                       {"aap_base_ee": {"registry_url": "https://aap27.v99.example.invalid",
                                        "repository": "ee", "tag": "2.0.0", "digest": "sha256:" + "a" * 64}}):
            with self.subTest(change=change):
                code, output, order = self.run_entrypoint(change)
                self.assertNotEqual(code, 0, output)
                self.assertEqual(order, [])


if __name__ == "__main__":
    unittest.main()
