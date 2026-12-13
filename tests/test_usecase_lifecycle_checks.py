"""Run the shipped read-only deployed checker with private fixture API reads.

The fixture replaces only repository/state/observation transports. The actual
checker, compiler and goal validation run in native Ansible. No live AAP, state
write or new dependency is required. Supporting-code justification:
../README.md#use-case-lifecycle-supporting-code.
"""

from copy import deepcopy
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
SPEC = importlib.util.spec_from_file_location("lifecycle", ROOT / "playbooks/filter_plugins/usecase_lifecycle.py")
MODEL = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODEL)
CANARY = "synthetic-checker-secret-canary"


def fixture():
    expected = {
        "controller_projects": [{"name": "Shared fixture", "scm_type": "manual"}],
        "controller_templates": [{"name": "Removed fixture", "state": "absent"}],
        "controller_settings": {"FIXTURE_SETTING": "before"},
    }
    descriptors = MODEL.usecase_lifecycle_compile(expected)
    observed = {}
    for descriptor in descriptors:
        absent = descriptor["definition"].get("state") == "absent"
        observed[descriptor["key"]] = {
            "exists": not absent, "id": None if absent else "17",
            "definition": {} if absent else deepcopy(descriptor["observe_definition"]),
            "version": "2026-01-01T00:00:00Z", "children": [], "children_complete": True,
        }
    # Produce real provenance through the same planner/commit contract as a
    # completed install, rather than inventing a partial state-record shape.
    empty = {"schema_version": 1, "instance_key": "fixture-aap", "operation": {},
             "projects": {}, "objects": {}}
    retained = MODEL.usecase_lifecycle_compile({"controller_projects": expected["controller_projects"]})
    before = {item["key"]: {"exists": False, "id": None, "definition": {}} for item in retained}
    plan = MODEL.usecase_lifecycle_plan(empty, "fixture-aap", "retained", "present", retained, before)
    state = MODEL.usecase_lifecycle_commit(plan, {item["key"]: observed[item["key"]] for item in plan["verify"]})
    state["projects"]["example"] = {"status": "absent", "phases": {}}
    checks = [
        {"variable": "controller_projects", "identity": {"name": "Shared fixture"},
         "shared_by": ["retained"], "id": "17"},
        {"variable": "controller_templates", "identity": {"name": "Removed fixture"}, "shared_by": []},
    ]
    return expected, state, observed, checks


class LifecycleCheckTests(unittest.TestCase):
    def run_checker(self, scenario="success", source_mode=None):
        runner = shutil.which("ansible-playbook")
        if not runner:
            self.skipTest("Existing native ansible-playbook is required")
        with tempfile.TemporaryDirectory(prefix="usecase-check-fixture-") as temporary:
            directory = Path(temporary)
            tasks = directory / "tasks"
            tasks.mkdir()
            expected, state, observed, checks = fixture()
            if scenario == "still_exists":
                item = next(value for key, value in observed.items() if key.startswith("controller_templates:"))
                item.update({"exists": True, "id": "29", "definition": {"name": "Removed fixture"}})
            elif scenario == "setting_drift":
                item = next(value for key, value in observed.items() if key.startswith("controller_settings:"))
                item["definition"]["settings"]["FIXTURE_SETTING"] = "later"
            elif scenario == "wrong_consumer":
                next(iter(state["objects"].values()))["shared_by"] = ["unexpected"]
            elif scenario == "replaced_identity":
                next(value for key, value in observed.items() if key.startswith("controller_projects:"))["id"] = "18"
            elif scenario == "unfinished_operation":
                state["operation"] = {"token": "another-operation", "status": "failed"}
            elif scenario == "empty_expectations":
                expected = {}
            elif scenario == "unknown_object_check":
                checks[0]["identity"] = {"name": "Unselected fixture"}
            elif scenario != "success":
                raise AssertionError("Unknown scenario")
            state_file, api_file = directory / "state.json", directory / "api.json"
            state_file.write_text(json.dumps(state)); api_file.write_text(json.dumps(observed))
            state_file.chmod(0o600); api_file.chmod(0o600)
            before = (state_file.read_bytes(), api_file.read_bytes())
            scratch = directory / "downloaded-source"
            scratch.mkdir(mode=0o700)
            (scratch / "protected-fixture").write_text(CANARY)
            def write_tasks(name, content):
                (tasks / name).write_text(yaml.safe_dump(content, sort_keys=False))
            repository_tasks = [{"ansible.builtin.set_fact": {
                "usecase_catalog": {"Example": {"project_label": "example"}},
                "usecase_target_aap_fqdn": "example.invalid",
                "vaulted_aap_instance_tokens": {"fixture-aap": {"mcp": CANARY}},
                "usecase_scratch": {"path": str(scratch)}}}]
            local_cac, selection_file = directory / "caller-owned-cac", directory / "selected-source.json"
            if source_mode:
                self.assertIn(source_mode, ["local", "downloaded"])
                local_cac.mkdir(mode=0o700)
                (local_cac / "caller-sentinel").write_text(CANARY)
                # Preserve native source selection/tempfile registration; only
                # download/unpack transport effects are owned local fixtures.
                private_download = yaml.safe_load((ROOT / "playbooks/tasks/private-repository-download.yml").read_text())
                private_download[0]["block"] = [private_download[0]["block"][0], {
                    "name": "Stage only a synthetic downloaded source sentinel",
                    "ansible.builtin.copy": {"content": CANARY,
                        "dest": "{{ cac_downloaded_scratch.path }}/downloaded-sentinel", "mode": "0600"},
                    "no_log": True}]
                write_tasks("private-repository-download.yml", private_download)
                repository_tasks = [{"ansible.builtin.include_tasks": "private-repository-download.yml"}] + repository_tasks + [{
                    "ansible.builtin.copy": {"content": "{{ {'path': cac_scratch.path} | to_json }}",
                        "dest": str(selection_file), "mode": "0600"}, "no_log": True}]
            write_tasks("usecase-repository-download.yml", repository_tasks)
            write_tasks("usecase-state-load.yml", [{"ansible.builtin.set_fact": {
                "usecase_instance_state": "{{ lookup('ansible.builtin.file', fixture_state_file) | from_json }}",
                "usecase_state_exists": True}, "no_log": True}])
            write_tasks("usecase-resource-observe.yml", [{"ansible.builtin.set_fact": {
                "usecase_observations": "{{ lookup('ansible.builtin.file', fixture_api_file) | from_json }}"}, "no_log": True}])
            play = yaml.safe_load((ROOT / "playbooks/check-usecase-lifecycle.yml").read_text())
            play[0]["vars"].update({
                "usecase_name": "Example", "usecase_target_aap": "fixture-aap",
                "usecase_check_expected_project_state": "absent",
                "usecase_check_resources": expected, "usecase_check_objects": checks,
                "fixture_state_file": str(state_file), "fixture_api_file": str(api_file),
            })
            if source_mode == "local":
                play[0]["vars"]["cac_repository_path"] = str(local_cac)
            play_path = directory / "check.yml"
            play_path.write_text(yaml.safe_dump(play, sort_keys=False))
            environment = dict(os.environ, ANSIBLE_NOCOLOR="1",
                ANSIBLE_LOCAL_TEMP=str(directory / "local"), ANSIBLE_REMOTE_TEMP=str(directory / "remote"),
                ANSIBLE_FILTER_PLUGINS=str(ROOT / "playbooks/filter_plugins"))
            result = subprocess.run([runner, "-i", "localhost,", str(play_path)],
                                    env=environment, capture_output=True, text=True, timeout=90)
            output = result.stdout + result.stderr
            self.assertNotIn(CANARY, output)
            self.assertEqual(before, (state_file.read_bytes(), api_file.read_bytes()), "Checker changed recorded/API state")
            # Input rejection happens before the download; otherwise always cleanup
            # must remove only the registered private scratch, even after failure.
            if scenario != "empty_expectations":
                self.assertFalse(scratch.exists(), output[-4000:])
            if source_mode:
                self.assertTrue(local_cac.is_dir(), "Checker deleted caller-owned CaC directory")
                self.assertEqual((local_cac / "caller-sentinel").read_text(), CANARY)
                selected = Path(json.loads(selection_file.read_text())["path"])
                if source_mode == "local":
                    self.assertEqual(selected, local_cac)
                else:
                    self.assertNotEqual(selected, local_cac)
                    self.assertFalse(selected.exists(), "Checker retained its native downloaded CaC scratch")
            return result.returncode, output

    def test_caller_selected_cac_survives_success_and_failure(self):
        for scenario in ["success", "still_exists"]:
            with self.subTest(scenario=scenario):
                code, output = self.run_checker(scenario, source_mode="local")
                self.assertEqual(code == 0, scenario == "success", output[-5000:])

    def test_native_downloaded_cac_is_cleaned_on_success_and_failure(self):
        for scenario in ["success", "still_exists"]:
            with self.subTest(scenario=scenario):
                code, output = self.run_checker(scenario, source_mode="downloaded")
                self.assertEqual(code == 0, scenario == "success", output[-5000:])

    def test_completed_removal_checks_real_goals_and_retained_consumer_identity(self):
        code, output = self.run_checker()
        self.assertEqual(code, 0, output[-5000:])
        self.assertIn("Selected lifecycle state, resource outcomes and declared preservation checks passed", output)
        self.assertIn("changed=1", output)  # Only private scratch cleanup, never AAP.

    def test_recorded_absence_cannot_hide_a_remaining_api_object(self):
        code, output = self.run_checker("still_exists")
        self.assertNotEqual(code, 0, output[-5000:])

    def test_restored_configuration_must_match_the_independent_expectation(self):
        code, output = self.run_checker("setting_drift")
        self.assertNotEqual(code, 0, output[-5000:])

    def test_wrong_consumer_set_fails(self):
        code, output = self.run_checker("wrong_consumer")
        self.assertNotEqual(code, 0, output[-5000:])

    def test_same_name_replacement_fails_preserved_identity_check(self):
        code, output = self.run_checker("replaced_identity")
        self.assertNotEqual(code, 0, output[-5000:])

    def test_unfinished_operation_fails(self):
        code, output = self.run_checker("unfinished_operation")
        self.assertNotEqual(code, 0, output[-5000:])

    def test_empty_expectations_cannot_pass_with_only_a_state_marker(self):
        code, output = self.run_checker("empty_expectations")
        self.assertNotEqual(code, 0, output[-5000:])

    def test_metadata_cannot_select_an_unobserved_object(self):
        code, output = self.run_checker("unknown_object_check")
        self.assertNotEqual(code, 0, output[-5000:])


if __name__ == "__main__":
    unittest.main()
