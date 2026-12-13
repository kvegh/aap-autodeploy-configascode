"""Run the shipped five-stage remover against private native Ansible fixtures.

Only remote storage/observations and CoP API effects are fixture boundaries;
planning, cross-job state, role selection, drift guards and commit run unchanged.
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
INSTANCE = "fixture-aap"
TOKEN = "fixture-operation"
CANARY = "synthetic-removal-canary"


def observation(descriptor, identifier):
    return {"exists": True, "id": str(identifier),
            "definition": deepcopy(descriptor["observe_definition"]),
            "version": "2026-01-01T00:00:00Z", "children": [], "children_complete": True}


def starting_state(runtime=False, restore=False):
    state = {"schema_version": 1, "instance_key": INSTANCE, "projects": {}, "objects": {}, "operation": {}}
    api = {}
    def apply(project, phase, variables, before=None):
        nonlocal state
        descriptors = MODEL.usecase_lifecycle_compile(variables, state)
        seen = {d["key"]: deepcopy(api.get(d["key"], {"exists": False, "id": None, "definition": {}})) for d in descriptors}
        if before:
            seen.update(before)
        plan = MODEL.usecase_lifecycle_plan(state, INSTANCE, project, "present", descriptors, seen, phase=phase)
        after = {d["key"]: ({"exists": False, "id": None, "definition": {}}
                           if d["definition"].get("state") == "absent" else
                           observation(d, seen[d["key"]]["id"] if seen[d["key"]]["exists"] else 101 + i))
                 for i, d in enumerate(plan["verify"])}
        api.update(after)
        state = MODEL.usecase_lifecycle_commit(plan, after)
    shared = {"controller_projects": [{"name": "Shared fixture", "scm_type": "manual", "description": CANARY}]}
    apply("example", "content", shared)
    apply("retained", "content", shared)
    if runtime:
        workload = {
            "controller_projects": shared["controller_projects"] + [{"name": "Exclusive fixture", "scm_type": "manual"}],
            "controller_templates": [{"name": "Fixture job", "project": "Exclusive fixture", "playbook": "fixture.yml"}],
            "controller_workflows": [{"name": "Fixture workflow"}, {"name": "Retained workflow"}],
            "controller_schedules": [
                {"name": "Exclusive schedule", "unified_job_template": "Fixture job", "rrule": "DTSTART:20270101T000000Z RRULE:FREQ=DAILY", "enabled": True},
                {"name": "Retained schedule", "unified_job_template": "Retained workflow", "rrule": "DTSTART:20270101T000000Z RRULE:FREQ=DAILY", "enabled": True}],
            "eda_projects": [{"name": "Fixture rules", "url": "https://example.invalid/rules.git"}],
            "eda_decision_environments": [{"name": "Fixture decision environment", "image_url": "example.invalid/fixture:1"}],
            "eda_rulebook_activations": [{"name": "Exclusive activation", "project": "Fixture rules", "decision_environment": "Fixture decision environment", "rulebook": "fixture.yml", "enabled": True}],
        }
        before = None
        if restore:
            # Deployment deliberately removed this preexisting fixture. Removal
            # must recreate its prior definition and persist the new native ID.
            definition = {"name": "Restored fixture", "scm_type": "manual"}
            descriptor = MODEL.usecase_lifecycle_compile({"controller_projects": [definition]})[0]
            before = {descriptor["key"]: observation(descriptor, 51)}
            workload["controller_projects"].append({**definition, "state": "absent"})
        apply("example", "content", workload, before)
        apply("retained", "content", {"controller_projects": shared["controller_projects"], "controller_schedules": [workload["controller_schedules"][1]],
              "controller_workflows": [workload["controller_workflows"][1]]})
    settings = {"controller_settings": {"FIXTURE_SETTING": "during"}}
    descriptor = MODEL.usecase_lifecycle_compile(settings)[0]
    prior = observation(descriptor, "settings")
    prior["definition"] = {"settings": {"FIXTURE_SETTING": "before"}}
    apply("example", "config", settings, {descriptor["key"]: prior})
    return state, api


class RemoveUsecaseTests(unittest.TestCase):
    def test_cac_has_all_three_cleanup_areas(self):
        paths = [ROOT / "playbooks/tasks" / name for name in (
            "usecase-remove-infra.yml", "usecase-remove-content.yml", "usecase-remove-config.yml")]
        for path in paths:
            self.assertTrue(path.is_file(), path)
            self.assertIsInstance(yaml.safe_load(path.read_text()), list)
        play = yaml.safe_load((ROOT / "playbooks/usecase-remove.yml").read_text())[0]
        self.assertIn("config", json.dumps(play))

    def run_workflow(self, scenario="success"):
        runner = shutil.which("ansible-playbook")
        if not runner:
            self.skipTest("Existing native ansible-playbook is required")
        with tempfile.TemporaryDirectory(prefix="usecase-remove-fixture-") as temporary:
            directory = Path(temporary)
            tasks = directory / "tasks"
            tasks.mkdir()
            for source in (ROOT / "playbooks/tasks").glob("usecase-remove-*.yml"):
                shutil.copyfile(source, tasks / source.name)
            shutil.copyfile(ROOT / "playbooks/tasks/usecase-state-claim.yml", tasks / "usecase-state-claim.yml")
            # Run the real no-infrastructure registry guards. Only the global
            # state boundary is instrumented to refuse any attempted access.
            for source in (ROOT / "playbooks/tasks").glob("usecase-shared-vm-*.yml"):
                shutil.copyfile(source, tasks / source.name)
            runtime = scenario in ("runtime", "active_job", "active_workflow", "retry_content", "replacement_after_receipt")
            state, api = starting_state(runtime=runtime, restore=scenario in ("retry_content", "replacement_after_receipt"))
            state_file, api_file = directory / "state.json", directory / "api.json"
            events_file, lookup_file = directory / "events.json", directory / "lookups.json"
            control_file = directory / "control.json"
            shared_io_file = directory / "shared-io.json"
            shared_io_file.write_text("[]")
            events_file.write_text("[]"); lookup_file.write_text("[]")
            control_file.write_text(json.dumps({"fail_project": scenario in ("retry_content", "replacement_after_receipt")}))
            state_file.write_text(json.dumps(state)); api_file.write_text(json.dumps(api))
            state_file.chmod(0o600); api_file.chmod(0o600)
            def write_tasks(name, content):
                (tasks / name).write_text(yaml.safe_dump(content, sort_keys=False))
            for source in (ROOT / "playbooks/tasks").glob("usecase-shared-vm-state-*.yml"):
                trap = [
                    {"name": "Record forbidden NoInfra global state access",
                     "ansible.builtin.copy": {"dest": "{{ fixture_shared_io_file }}", "mode": "0600",
                         "content": "{{ ((lookup('ansible.builtin.file', fixture_shared_io_file) | from_json) + ['" + source.name + "']) | to_json }}"}, "no_log": True},
                    {"name": "Refuse global I/O before any provider or storage effect",
                     "ansible.builtin.fail": {"msg": "NoInfra fixture reached a global VM state boundary"}, "no_log": True},
                ]
                write_tasks(source.name, trap + yaml.safe_load(source.read_text()))
            write_tasks("usecase-repository-download.yml", [{"ansible.builtin.set_fact": {
                "usecase_catalog": {"Example": {"project_label": "example"}},
                "usecase_target_aap_fqdn": "example.invalid",
                "vaulted_aap_instance_tokens": {INSTANCE: {"mcp": CANARY}}}}])
            write_tasks("usecase-state-load.yml", [{"ansible.builtin.set_fact": {
                "usecase_instance_state": "{{ lookup('ansible.builtin.file', fixture_state_file) | from_json }}",
                "usecase_state_exists": True, "usecase_state_sha": "a" * 40,
                "usecase_state_claim_confirmed": False, "usecase_state_write_uncertain": False}, "no_log": True}])
            write_tasks("usecase-state-write.yml", [{"ansible.builtin.copy": {
                "content": "{{ usecase_instance_state | to_json }}", "dest": "{{ fixture_state_file }}", "mode": "0600"}, "no_log": True}])
            write_tasks("usecase-resource-observe.yml", [{"ansible.builtin.set_fact": {
                "usecase_observations": "{{ lookup('ansible.builtin.file', fixture_api_file) | from_json }}"}, "no_log": True}])
            write_tasks("usecase-infra-lifecycle-plan.yml", [
                {"ansible.builtin.set_fact": {"usecase_infra_plan": {"required": False, "complete": True}}},
                {"ansible.builtin.include_tasks": "usecase-shared-vm-remove-plan.yml"}])
            write_tasks("usecase-infra-lifecycle-remove.yml", [
                {"ansible.builtin.assert": {"that": ["usecase_infra_plan.complete", "not usecase_infra_plan.required"]}},
                {"ansible.builtin.copy": {"content": "{{ ((lookup('ansible.builtin.file', fixture_events_file) | from_json) + [{'stage': 'infra', 'api': lookup('ansible.builtin.file', fixture_api_file) | from_json}]) | to_json }}", "dest": "{{ fixture_events_file }}", "mode": "0600"}, "no_log": True}])
            write_tasks("usecase-infra-lifecycle-verify.yml", [
                {"ansible.builtin.assert": {"that": "usecase_infra_plan.complete"}},
                {"ansible.builtin.include_tasks": "usecase-shared-vm-verify-retained.yml"}])
            role_tasks = [
                {"ansible.builtin.assert": {"that": "not ((lookup('ansible.builtin.file', fixture_control_file) | from_json).fail_project and usecase_removal_object.identity.name | default('') == 'Exclusive fixture')", "quiet": True}, "no_log": True},
                {"ansible.builtin.set_fact": {"fixture_api_state": "{{ lookup('ansible.builtin.file', fixture_api_file) | from_json }}"}, "no_log": True},
                {"ansible.builtin.set_fact": {"fixture_result": "{{ {'exists': false, 'id': none, 'definition': {}} if usecase_removal_object.definition.state | default('present') == 'absent' else {'exists': true, 'id': fixture_api_state[usecase_removal_object.key].id | default('7001', true), 'definition': usecase_removal_object.observe_definition, 'version': '2026-01-01T00:00:00Z', 'children': [], 'children_complete': true} }}"}, "no_log": True},
                {"ansible.builtin.copy": {"content": "{{ fixture_api_state | combine({usecase_removal_object.key: fixture_result}) | to_json }}", "dest": "{{ fixture_api_file }}", "mode": "0600"}, "no_log": True},
                {"ansible.builtin.copy": {"content": "{{ ((lookup('ansible.builtin.file', fixture_events_file) | from_json) + [{'stage': usecase_remove_phase, 'key': usecase_removal_object.key, 'definition': usecase_removal_object.definition}]) | to_json }}", "dest": "{{ fixture_events_file }}", "mode": "0600"}, "no_log": True},
            ]
            for role in ("controller_projects", "controller_settings", "controller_job_templates", "controller_workflow_job_templates", "controller_schedules", "eda_rulebook_activations", "eda_projects", "eda_decision_environments"):
                path = directory / "collections/ansible_collections/infra/aap_configuration/roles" / role / "tasks"
                path.mkdir(parents=True)
                (path / "main.yml").write_text(yaml.safe_dump(role_tasks, sort_keys=False))
            # Exercise the shipped active-run lookup without a network or AAP.
            # This boundary records native endpoint/query selection and returns
            # only the selected template's synthetic current runs.
            lookup_path = directory / "collections/ansible_collections/ansible/platform/plugins/lookup"
            lookup_path.mkdir(parents=True)
            (lookup_path / "gateway_api.py").write_text("""from ansible.plugins.lookup import LookupBase
import json
from pathlib import Path
class LookupModule(LookupBase):
    def run(self, terms, variables=None, **kwargs):
        path = Path(variables['fixture_lookup_file'])
        calls = json.loads(path.read_text())
        calls.append({'terms': terms, 'query_params': kwargs['query_params'], 'verify_ssl': kwargs['verify_ssl'], 'return_objects': kwargs['return_objects'], 'return_all': kwargs['return_all'], 'max_objects': kwargs['max_objects']})
        path.write_text(json.dumps(calls))
        selected = variables['fixture_active_endpoint']
        return [{'id': 987, 'status': 'running'}] if selected and selected in terms[0] else []
""")
            variables = {"usecase_name": "Example", "usecase_target_aap": INSTANCE,
                         "usecase_operation_token": TOKEN, "desired_state": "absent",
                         "fixture_state_file": str(state_file), "fixture_api_file": str(api_file),
                         "fixture_events_file": str(events_file), "fixture_lookup_file": str(lookup_file),
                         "fixture_control_file": str(control_file), "fixture_shared_io_file": str(shared_io_file),
                         "fixture_active_endpoint": "/job_templates/" if scenario == "active_job" else
                             ("/workflow_job_templates/" if scenario == "active_workflow" else "")}
            environment = dict(os.environ, ANSIBLE_NOCOLOR="1",
                ANSIBLE_LOCAL_TEMP=str(directory / "local"), ANSIBLE_REMOTE_TEMP=str(directory / "remote"),
                ANSIBLE_FILTER_PLUGINS=str(ROOT / "playbooks/filter_plugins"),
                ANSIBLE_COLLECTIONS_PATH=str(directory / "collections"),
                ANSIBLE_COLLECTIONS_PATHS=str(directory / "collections"))
            output = ""
            phase_results = []
            phases = ["plan", "infra", "content", "config", "verify"]
            if scenario in ("retry_content", "replacement_after_receipt"):
                phases.insert(3, "content")
            for index, phase in enumerate(phases):
                variables["usecase_remove_phase"] = phase
                play = yaml.safe_load((ROOT / "playbooks/usecase-remove.yml").read_text())
                play[0]["vars"].update(variables)
                play[0]["tasks"].append({"name": "Require NoInfra to leave global VM state untouched",
                    "ansible.builtin.assert": {"that": ["usecase_shared_vm_state is not defined",
                        "not (usecase_shared_vm_claim_confirmed | default(false) | bool)",
                        "not (usecase_shared_vm_release_verified | default(false) | bool)"]}, "no_log": True})
                (directory / "remove.yml").write_text(yaml.safe_dump(play, sort_keys=False))
                if phase == "config" and scenario == "later_change":
                    changed = json.loads(api_file.read_text())
                    for value in changed.values():
                        if "settings" in value.get("definition", {}):
                            value["definition"]["settings"]["FIXTURE_SETTING"] = "later-valid-change"
                    api_file.write_text(json.dumps(changed))
                if scenario in ("retry_content", "replacement_after_receipt") and index == 3:
                    control_file.write_text(json.dumps({"fail_project": False}))
                    if scenario == "replacement_after_receipt":
                        changed = json.loads(api_file.read_text())
                        key = next(key for key, value in changed.items()
                                   if value.get("definition", {}).get("name") == "Restored fixture")
                        changed[key]["id"] = "9999"
                        api_file.write_text(json.dumps(changed))
                result = subprocess.run([runner, "-i", "localhost,", str(directory / "remove.yml")],
                                        env=environment, capture_output=True, text=True, timeout=90)
                output += result.stdout + result.stderr
                self.assertNotIn(CANARY, result.stdout + result.stderr)
                phase_results.append({"phase": phase, "code": result.returncode,
                                      "state": json.loads(state_file.read_text())})
                if result.returncode and not (scenario in ("retry_content", "replacement_after_receipt") and index == 2):
                    break
            else:
                phase = "verify"
            evidence = {"events": json.loads(events_file.read_text()),
                        "lookups": json.loads(lookup_file.read_text()), "phases": phase_results,
                        "shared_vm_io": json.loads(shared_io_file.read_text())}
            self.evidence = evidence
            return result.returncode, json.loads(state_file.read_text()), json.loads(api_file.read_text()), output, phase

    def test_five_separate_jobs_preserve_shared_project_and_restore_configuration(self):
        code, state, api, output, phase = self.run_workflow()
        self.assertEqual(code, 0, output[-5000:])
        self.assertEqual(phase, "verify")
        self.assertEqual(self.evidence["shared_vm_io"], [])
        self.assertEqual(state["projects"]["example"]["status"], "absent")
        self.assertEqual(state["operation"], {})
        shared = next(v for v in state["objects"].values() if v["descriptor"]["identity"].get("name") == "Shared fixture")
        self.assertEqual(shared["shared_by"], ["retained"])
        self.assertTrue(any(v.get("definition", {}).get("settings") == {"FIXTURE_SETTING": "before"} for v in api.values()))

    def test_later_configuration_change_blocks_reversal_and_keeps_consumers(self):
        code, state, api, output, phase = self.run_workflow("later_change")
        self.assertNotEqual(code, 0, output[-5000:])
        self.assertEqual(phase, "config", output[-5000:])
        self.assertEqual(state["operation"]["status"], "failed")
        self.assertNotEqual(state["projects"]["example"].get("status"), "absent")
        self.assertTrue(any(v.get("definition", {}).get("settings") == {"FIXTURE_SETTING": "later-valid-change"} for v in api.values()))

    def test_exclusive_triggers_are_quiesced_before_infra_and_shared_trigger_is_retained(self):
        code, state, api, output, phase = self.run_workflow("runtime")
        self.assertEqual(code, 0, output[-6000:])
        self.assertEqual(self.evidence["shared_vm_io"], [])
        infra = next(event for event in self.evidence["events"] if event["stage"] == "infra")
        definitions = {value["definition"].get("name"): value["definition"] for value in infra["api"].values() if value["exists"]}
        self.assertFalse(definitions["Exclusive schedule"]["enabled"])
        self.assertFalse(definitions["Exclusive activation"]["enabled"])
        self.assertTrue(definitions["Retained schedule"]["enabled"])
        changed = [event for event in self.evidence["events"] if event["stage"] == "plan"]
        self.assertEqual({event["definition"]["name"] for event in changed}, {"Exclusive schedule", "Exclusive activation"})
        self.assertEqual({event["definition"]["state"] for event in changed}, {"present", "disabled"})
        retained = next(value for value in state["objects"].values() if value["descriptor"]["identity"].get("name") == "Retained schedule")
        self.assertEqual(retained["shared_by"], ["retained"])
        self.assertTrue(api[retained["descriptor"]["key"]]["definition"]["enabled"])
        self.assertEqual(len(self.evidence["lookups"]), 2)
        self.assertTrue(any("/jobs/" in call["terms"][0] for call in self.evidence["lookups"]))
        self.assertTrue(any("/workflow_jobs/" in call["terms"][0] for call in self.evidence["lookups"]))
        for call in self.evidence["lookups"]:
            self.assertEqual(call["query_params"], {"status__in": "new,pending,waiting,running"})
            self.assertTrue(call["verify_ssl"])
            self.assertTrue(call["return_objects"])
            self.assertTrue(call["return_all"])
            self.assertEqual(call["max_objects"], 1)

    def test_selected_job_and_workflow_active_runs_refuse_infra_cleanup(self):
        for scenario in ("active_job", "active_workflow"):
            with self.subTest(scenario=scenario):
                code, state, api, output, phase = self.run_workflow(scenario)
                self.assertNotEqual(code, 0, output[-6000:])
                self.assertEqual(phase, "infra", output[-6000:])
                self.assertEqual(state["operation"]["status"], "failed")
                self.assertIn("quiesce", state["operation"]["completed_stages"])
                self.assertNotIn("infra", state["operation"]["completed_stages"])
                self.assertFalse(any(event["stage"] == "infra" for event in self.evidence["events"]))
                self.assertTrue(self.evidence["lookups"])
                templates = {record["descriptor"]["identity"].get("name"): record for record in state["objects"].values()
                             if record["descriptor"]["variable"] in ("controller_templates", "controller_workflows")}
                retained = templates["Retained workflow"]
                retained_endpoint = retained["descriptor"]["endpoint"] + retained["managed"]["id"] + "/workflow_jobs/"
                self.assertNotIn(retained_endpoint, [call["terms"][0] for call in self.evidence["lookups"]])
                selected = templates["Fixture job" if scenario == "active_job" else "Fixture workflow"]
                suffix = "/jobs/" if scenario == "active_job" else "/workflow_jobs/"
                expected = selected["descriptor"]["endpoint"] + selected["managed"]["id"] + suffix
                self.assertIn(expected, [call["terms"][0] for call in self.evidence["lookups"]])

    def test_partial_content_retry_uses_saved_receipts_and_completes(self):
        code, state, api, output, phase = self.run_workflow("retry_content")
        self.assertEqual(code, 0, output[-6000:])
        failed = self.evidence["phases"][2]
        self.assertEqual(failed["phase"], "content")
        self.assertNotEqual(failed["code"], 0)
        partial_plan = failed["state"]["operation"]["plan"]
        restored_key = next(key for key, value in partial_plan["step_receipts"].items()
                            if value.get("definition", {}).get("name") == "Restored fixture")
        self.assertFalse(partial_plan["preconditions"][restored_key]["exists"])
        self.assertEqual(partial_plan["step_receipts"][restored_key]["id"], "7001")
        self.assertEqual(api[restored_key]["id"], "7001")
        self.assertEqual(self.evidence["phases"][3]["code"], 0)
        self.assertEqual(state["operation"], {})
        self.assertEqual(state["projects"]["example"]["status"], "absent")

    def test_replacement_after_partial_content_receipt_is_not_accepted(self):
        code, state, api, output, phase = self.run_workflow("replacement_after_receipt")
        self.assertNotEqual(code, 0, output[-6000:])
        self.assertEqual(phase, "content", output[-6000:])
        self.assertNotEqual(self.evidence["phases"][2]["code"], 0)
        self.assertEqual(state["operation"]["status"], "failed")
        self.assertNotEqual(state["projects"]["example"].get("status"), "absent")
        changed = next(value for value in api.values() if value.get("definition", {}).get("name") == "Restored fixture")
        self.assertEqual(changed["id"], "9999")


if __name__ == "__main__":
    unittest.main()
