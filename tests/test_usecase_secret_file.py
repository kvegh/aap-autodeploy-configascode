"""Drive native Ansible/Vault fixtures and assert protected input outcomes.

The CLI needs subprocess/temporary-file assertions; no production helper is added.
Rationale: ../README.md#use-case-input-loading-checks.
"""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
CANARY = "synthetic-usecase-input-canary"


class UseCaseSecretFileTests(unittest.TestCase):
    def run_loader(self, encrypted=False, supply_key=False, selected_path=None, create_inputs=True):
        runner = shutil.which("ansible-playbook")
        vault = shutil.which("ansible-vault")
        if not runner or not vault:
            self.skipTest("Existing ansible-playbook and ansible-vault are required")
        source = yaml.safe_load((ROOT / "playbooks/tasks/usecase-repository-download.yml").read_text())
        names = {"Keep the selected input file inside the downloaded use case repository",
                 "Load the vault values of the use case"}
        load_tasks = [task for task in source if task["name"] in names]
        self.assertEqual(len(load_tasks), 2)
        with tempfile.TemporaryDirectory(prefix="usecase-input-test-") as temporary:
            directory = Path(temporary)
            relative = selected_path or ("environments/example/inputs.vault.yml" if encrypted else "env_variables.yml")
            inputs = directory / relative
            if create_inputs:
                inputs.parent.mkdir(parents=True, exist_ok=True)
                inputs.write_text(yaml.safe_dump({"fixture_value": CANARY}))
                inputs.chmod(0o600)
            if selected_path is not None:
                # A missing explicit path must not silently use the legacy file.
                (directory / "env_variables.yml").write_text(yaml.safe_dump({"fixture_value": CANARY}))
            password = directory / "fixture-vault-password"
            password.write_text("synthetic-fixture-only-password\n")
            password.chmod(0o600)
            if encrypted:
                subprocess.run([vault, "encrypt", "--vault-id", f"fixture@{password}", str(inputs)],
                               check=True, capture_output=True, text=True, timeout=30)
                self.assertTrue(inputs.read_text().startswith("$ANSIBLE_VAULT;"))
            playbook = directory / "load.yml"
            playbook.write_text(yaml.safe_dump([{
                "hosts": "localhost", "connection": "local", "gather_facts": False,
                "vars": {"usecase_scratch": {"path": str(directory)},
                         "usecase": {"secrets_file": relative} if encrypted or selected_path is not None else {}},
                "tasks": load_tasks + [{
                    "ansible.builtin.assert": {"that": ["fixture_value == expected_value"]},
                    "vars": {"expected_value": CANARY}, "no_log": True,
                }, {"ansible.builtin.debug": {"msg": "POST_LOAD_REACHED"}}],
            }]))
            environment = dict(os.environ, ANSIBLE_NOCOLOR="1",
                               ANSIBLE_LOCAL_TEMP=str(directory / "local"))
            command = [runner, "-i", "localhost,", str(playbook), "-v"]
            if supply_key:
                command += ["--vault-id", f"fixture@{password}"]
            result = subprocess.run(command, env=environment, capture_output=True, text=True, timeout=30)
            output = result.stdout + result.stderr
            self.assertNotIn(CANARY, output)
            return result.returncode, output

    def test_existing_default_input_path_is_unchanged(self):
        code, output = self.run_loader()
        self.assertEqual(code, 0, output)
        self.assertIn("POST_LOAD_REACHED", output)

    def test_catalog_can_select_a_whole_file_vault_input(self):
        code, output = self.run_loader(encrypted=True, supply_key=True)
        self.assertEqual(code, 0, output)
        self.assertIn("POST_LOAD_REACHED", output)

    def test_encrypted_input_without_its_key_stops_before_following_tasks(self):
        code, output = self.run_loader(encrypted=True)
        self.assertNotEqual(code, 0)
        self.assertNotIn("POST_LOAD_REACHED", output)

    def test_missing_explicit_file_does_not_fall_back_to_existing_legacy_file(self):
        code, output = self.run_loader(selected_path="environments/missing.vault.yml", create_inputs=False)
        self.assertNotEqual(code, 0)
        self.assertNotIn("POST_LOAD_REACHED", output)

    def test_absolute_or_escaping_paths_are_rejected(self):
        for path in ("/absolute-input.yml", "../outside-input.yml"):
            with self.subTest(path=path):
                code, output = self.run_loader(selected_path=path, create_inputs=False)
                self.assertNotEqual(code, 0)
                self.assertNotIn("POST_LOAD_REACHED", output)


if __name__ == "__main__":
    unittest.main()
