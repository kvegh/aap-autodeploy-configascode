"""Exercise native Lightspeed task files against owned synthetic configurations.

Python provides subprocess/byte-preservation assertions, not a production helper.
Rationale: ../README.md#lightspeed-model-registration-checks.
"""

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
CANARY = "synthetic-lightspeed-api-key-canary"
PROVIDER = "openai"
MODEL = "example-model"


def configuration():
    return {
        "providers": {"inference": [{"provider_id": PROVIDER,
            "provider_type": "remote::openai", "config": {"api_key": CANARY}}]},
        "registered_resources": {"models": [{"model_id": "example-embedding",
            "provider_id": "embedding", "model_type": "embedding",
            "metadata": {"embedding_dimension": 768}}], "shields": []},
        "unrelated": {"literal": "${env.EXAMPLE}", "keep": [1, 2, 3]},
    }


class LightspeedTests(unittest.TestCase):
    def run_native(self, config=None, check=False, restart=False, profile=None,
                   selected="sample", expected=None, source_profile=False):
        runner = shutil.which("ansible-playbook")
        if not runner:
            self.skipTest("Existing ansible-playbook is required")
        with tempfile.TemporaryDirectory(prefix="lightspeed-fixture-") as temporary:
            directory = Path(temporary)
            target = directory / "chatbot.yml"
            if config is not None:
                target.write_text("# preserve existing bytes when valid\n" + yaml.safe_dump(config))
                target.chmod(0o640)
            before = target.read_bytes() if target.exists() else None
            variables = {
                "ansible_python_interpreter": sys.executable,
                "autodeploy_deployment_version": selected,
                "aap_installer_lightspeed_chatbot_default_provider": PROVIDER,
                "aap_installer_lightspeed_chatbot_model_url": "https://default.invalid/v1",
                "aap_installer_lightspeed_chatbot_model_id": MODEL,
                "aap_installer_lightspeed_mcp_controller_enabled": False,
                "aap_installer_lightspeed_mcp_lightspeed_enabled": False,
                "vaulted_aap_installer": {"lightspeed_chatbot_model_api_key": CANARY},
                "synthetic_profile_api_key": CANARY,
            }
            tasks = []
            if source_profile:
                # Stage 52 loads this existing trusted private input directly.
                # Resolve the selected protected reference after include_vars.
                source = directory / "private-profile.yml"
                source.write_text(yaml.safe_dump({
                    "synthetic_profile_api_key": CANARY,
                    "aap_installer_lightspeed_by_deployment": {"sample": {
                        "lightspeed_chatbot_default_provider": PROVIDER,
                        "lightspeed_chatbot_model_url": "https://profile.invalid/v1/",
                        "lightspeed_chatbot_model_id": "profile-model",
                        "lightspeed_chatbot_model_api_key": "{{ synthetic_profile_api_key }}",
                        "lightspeed_mcp_controller_enabled": True,
                        "lightspeed_mcp_lightspeed_enabled": True,
                    }},
                }))
                variables.pop("synthetic_profile_api_key")
                tasks.append({"ansible.builtin.include_vars": {"file": str(source)},
                              "no_log": True})
            elif profile is not None:
                variables["aap_installer_lightspeed_by_deployment"] = profile
            tasks.append({"ansible.builtin.import_tasks": str(ROOT / "playbooks/tasks/aap-lightspeed-profile.yml")})
            if expected:
                tasks.append({"ansible.builtin.assert": {"that": [
                    "_aap_installer_lightspeed.lightspeed_chatbot_model_id == expected_model",
                    "_aap_installer_lightspeed.lightspeed_chatbot_model_api_key == expected_key",
                ]}, "vars": {"expected_model": expected, "expected_key": CANARY}, "no_log": True})
            if config is not None:
                variables["_aap_installer_lightspeed_config_path"] = str(target)
                tasks += [{"ansible.builtin.import_tasks": str(ROOT / "playbooks/tasks/aap-lightspeed-registration.yml")},
                          {"ansible.builtin.meta": "flush_handlers"},
                          {"ansible.builtin.assert": {"that": [
                              "_fixture_restart_seen | default(false) == expected_restart"]},
                           "vars": {"expected_restart": restart}, "no_log": True}]
            tasks.append({"ansible.builtin.debug": {"msg": "FIXTURE_FINISHED"}})
            playbook = directory / "play.yml"
            playbook.write_text(yaml.safe_dump([{
                "hosts": "localhost", "connection": "local", "gather_facts": False,
                "vars": variables, "tasks": tasks,
                "handlers": [{"name": "Restart repaired Lightspeed chatbot",
                              "ansible.builtin.set_fact": {"_fixture_restart_seen": True},
                              "no_log": True}],
            }]))
            environment = dict(os.environ, ANSIBLE_NOCOLOR="1",
                               ANSIBLE_LOCAL_TEMP=str(directory / "local"))
            command = [runner, "-i", "localhost,", str(playbook)]
            if check:
                command.append("--check")
            result = subprocess.run(command, env=environment, capture_output=True,
                                    text=True, timeout=40)
            output = result.stdout + result.stderr
            self.assertNotIn(CANARY, output)
            after = target.read_bytes() if target.exists() else None
            return result.returncode, output, before, after

    def test_missing_model_is_added_and_unrelated_configuration_is_preserved(self):
        original = configuration()
        code, output, before, after = self.run_native(original, restart=True)
        self.assertEqual(code, 0, output)
        actual = yaml.safe_load(after)
        self.assertEqual(actual["providers"], original["providers"])
        self.assertEqual(actual["unrelated"], original["unrelated"])
        self.assertEqual(actual["registered_resources"]["models"][:-1],
                         original["registered_resources"]["models"])
        model = actual["registered_resources"]["models"][-1]
        self.assertEqual(model["model_id"], "openai/example-model")
        self.assertEqual(model["provider_model_id"], MODEL)
        self.assertEqual(model["model_type"], "llm")
        code, output, before, after = self.run_native(actual)
        self.assertEqual(code, 0, output)
        self.assertEqual(before, after)

    def test_valid_literal_and_environment_registrations_preserve_bytes(self):
        for model_id, provider_model_id in (("openai/example-model", MODEL),
                ("openai/${env.INFERENCE_MODEL}", "${env.INFERENCE_MODEL}")):
            with self.subTest(model_id=model_id):
                config = configuration()
                config["registered_resources"]["models"].append({
                    "model_id": model_id, "provider_model_id": provider_model_id,
                    "provider_id": PROVIDER, "model_type": "llm"})
                code, output, before, after = self.run_native(config)
                self.assertEqual(code, 0, output)
                self.assertEqual(before, after)

    def test_conflicting_registration_is_refused_without_writing(self):
        config = configuration()
        config["registered_resources"]["models"].append({
            "model_id": "openai/example-model", "provider_id": PROVIDER,
            "provider_model_id": "different-model", "model_type": "llm"})
        code, output, before, after = self.run_native(config)
        self.assertNotEqual(code, 0)
        self.assertNotIn("FIXTURE_FINISHED", output)
        self.assertEqual(before, after)

    def test_bare_model_identifier_is_refused_without_writing(self):
        config = configuration()
        config["registered_resources"]["models"].append({
            "model_id": MODEL, "provider_id": PROVIDER,
            "provider_model_id": MODEL, "model_type": "llm"})
        code, output, before, after = self.run_native(config)
        self.assertNotEqual(code, 0)
        self.assertNotIn("FIXTURE_FINISHED", output)
        self.assertEqual(before, after)

    def test_wrong_provider_shape_is_refused_without_writing(self):
        config = configuration()
        config["providers"]["inference"][0]["provider_type"] = "remote::different"
        code, output, before, after = self.run_native(config)
        self.assertNotEqual(code, 0)
        self.assertNotIn("FIXTURE_FINISHED", output)
        self.assertEqual(before, after)

    def test_check_mode_predicts_repair_without_writing(self):
        code, output, before, after = self.run_native(configuration(), check=True, restart=True)
        self.assertEqual(code, 0, output)
        self.assertEqual(before, after)

    def test_selected_cac_profile_resolves_its_protected_reference(self):
        code, output, _, _ = self.run_native(source_profile=True, expected="profile-model")
        self.assertEqual(code, 0, output)

    def test_unselected_profile_preserves_shared_defaults(self):
        profile = {"another-deployment": {"lightspeed_chatbot_model_id": "other-model"}}
        code, output, _, _ = self.run_native(profile=profile, expected=MODEL)
        self.assertEqual(code, 0, output)

    def test_unknown_profile_key_is_refused(self):
        code, output, _, _ = self.run_native(profile={"sample": {"unknown_input": True}})
        self.assertNotEqual(code, 0)
        self.assertNotIn("FIXTURE_FINISHED", output)


if __name__ == "__main__":
    unittest.main()
