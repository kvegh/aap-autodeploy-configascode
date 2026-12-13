"""Exercise native infrastructure lifecycle boundaries with owned local fixtures.

Ansible runs the real plan/order/guard tasks. Local includes replace only effect
boundaries so the tests never contact AAP, a hypervisor, DNS or other targets.
Rationale: ../README.md#use-case-removal-state.
"""

import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
TASKS = ROOT / "playbooks/tasks"
UUID = "00000000-0000-4000-8000-000000000001"


def receipt():
    return {
        "schema_version": 1, "instance_key": "fixture_aap", "project_label": "fixture_case",
        "required": True, "complete": True, "effects_complete": True,
        "created_vms": [{"created_by_deploy_usecase": True, "name": "deployment_guest",
                         "uuid": UUID, "os": "rhel", "ip": "192.0.2.10",
                         "disks": ["/fixture/deployment_guest.qcow2"],
                         "nics": [{"network": "fixture", "mac": "52:54:00:00:00:01", "ip": "192.0.2.10"}],
                         "inventory_hosts": []}],
        "external_effects": [], "hooks": {},
    }


class InfraLifecycleTests(unittest.TestCase):
    def run_plan(self, record, infra=True, stages=True, tamper=False):
        runner = shutil.which("ansible-playbook")
        if not runner:
            self.skipTest("Existing ansible-playbook is required")
        with tempfile.TemporaryDirectory(prefix="infra-lifecycle-test-") as temporary:
            directory = Path(temporary)
            for filename in ["plan", "remove", "verify"]:
                shutil.copyfile(TASKS / f"usecase-infra-lifecycle-{filename}.yml",
                                directory / f"usecase-infra-lifecycle-{filename}.yml")
            (directory / "usecase-infra-lifecycle-hook.yml").write_text(yaml.safe_dump([{
                "name": "Observe only the selected hook boundary",
                "ansible.builtin.set_fact": {
                    "fixture_trace": "{{ fixture_trace + [('check:' if usecase_infra_hook_validate_only | default(true) | bool else 'run:') ~ usecase_infra_hook_name] }}"
                }
            }]))
            (directory / "usecase-infra-lifecycle-vms.yml").write_text(yaml.safe_dump([{
                "name": "Observe only the selected VM effect boundary",
                "ansible.builtin.set_fact": {
                    "fixture_trace": "{{ fixture_trace + [('verify:' if usecase_infra_vms_verify_absent | default(false) | bool else ('preflight:' if usecase_infra_vms_preflight_only | default(true) | bool else 'retire:')) ~ (usecase_infra_plan.created_vms | map(attribute='name') | join(','))] }}"
                }
            }]))
            usecase = {"infra_repository": "example/source"}
            if infra:
                usecase["infra_playbook"] = "playbooks/infra.yml"
            project = {} if record is None else {"infrastructure": record}
            variables = {
                "usecase": usecase, "usecase_target_aap": "fixture_aap",
                "usecase_operation_project": "fixture_case", "fixture_trace": [],
                "usecase_instance_state": {"projects": {"fixture_case": project}},
            }
            steps = [{"ansible.builtin.include_tasks": "usecase-infra-lifecycle-plan.yml"}]
            if stages:
                if tamper:
                    changed = copy.deepcopy(record)
                    changed["changed_after_plan"] = True
                    steps += [{"ansible.builtin.set_fact": {"usecase_instance_state": {
                        "projects": {"fixture_case": {"infrastructure": changed}}}}}]
                # Separate AAP workflow jobs do not share transient registered
                # facts. The task files must reload the saved receipt each time.
                steps += [{"ansible.builtin.set_fact": {"usecase_infra_record": {}}},
                          {"ansible.builtin.include_tasks": "usecase-infra-lifecycle-remove.yml"},
                          {"ansible.builtin.set_fact": {"usecase_infra_record": {}}},
                          {"ansible.builtin.include_tasks": "usecase-infra-lifecycle-verify.yml"}]
            steps += [{"ansible.builtin.copy": {
                "content": "{{ {'trace': fixture_trace, 'plan': usecase_infra_plan} | to_json }}",
                "dest": str(directory / "result.json"), "mode": "0600"}}]
            play = directory / "play.yml"
            play.write_text(yaml.safe_dump([{"hosts": "localhost", "connection": "local",
                                            "gather_facts": False, "vars": variables,
                                            "tasks": steps}]))
            environment = dict(os.environ, ANSIBLE_NOCOLOR="1", ANSIBLE_LOCAL_TEMP=str(directory / "local"),
                               ANSIBLE_REMOTE_TEMP=str(directory / "remote"))
            result = subprocess.run([runner, "-i", "localhost,", str(play)], env=environment,
                                    capture_output=True, text=True, timeout=60)
            output = result.stdout + result.stderr
            artifact = directory / "result.json"
            return result.returncode, output, json.loads(artifact.read_text()) if artifact.exists() else None

    def test_no_infrastructure_is_an_explicit_empty_plan(self):
        code, output, result = self.run_plan(None, infra=False)
        self.assertEqual(code, 0, output)
        self.assertFalse(result["plan"]["required"])
        self.assertTrue(result["plan"]["complete"])
        self.assertEqual(result["trace"], [])

    def test_missing_or_incomplete_deployment_evidence_stops_before_effects(self):
        for record in [None, {}, dict(receipt(), complete=False), dict(receipt(), effects_complete=False)]:
            with self.subTest(record=record):
                code, _output, result = self.run_plan(record)
                self.assertNotEqual(code, 0)
                self.assertIsNone(result)

    def test_only_the_recorded_deployment_guest_is_selected(self):
        code, output, result = self.run_plan(receipt())
        self.assertEqual(code, 0, output)
        self.assertEqual(result["trace"], ["preflight:deployment_guest", "retire:deployment_guest",
                                          "verify:deployment_guest", "verify:deployment_guest"])
        self.assertNotIn("runtime_tra", json.dumps(result))
        self.assertNotIn("preexisting_guest", json.dumps(result))

    def test_preexisting_runtime_or_cross_instance_receipt_is_rejected(self):
        for mutate in [lambda x: x.update(instance_key="other_aap"),
                       lambda x: x.update(project_label="other_case"),
                       lambda x: x["created_vms"][0].update(created_by_deploy_usecase=False),
                       lambda x: x["created_vms"][0].pop("ip")]:
            record = receipt()
            mutate(record)
            code, _output, result = self.run_plan(record)
            self.assertNotEqual(code, 0)
            self.assertIsNone(result)

    def test_changed_receipt_stops_continuation_after_plan(self):
        code, _output, result = self.run_plan(receipt(), tamper=True)
        self.assertNotEqual(code, 0)
        self.assertIsNone(result)

    def test_recorded_effects_remain_required_after_catalog_infra_is_removed(self):
        record = receipt()
        record["required"] = False
        code, output, result = self.run_plan(record, infra=False)
        self.assertEqual(code, 0, output)
        self.assertTrue(result["plan"]["required"])
        self.assertIn("retire:deployment_guest", result["trace"])

    def test_external_effects_require_complete_reversal_and_verification_hooks(self):
        record = receipt()
        record["external_effects"] = [{"kind": "fixture_file"}]
        code, _output, result = self.run_plan(record)
        self.assertNotEqual(code, 0)
        self.assertIsNone(result)

    def test_reversal_hooks_preflight_then_run_in_dependency_order(self):
        record = receipt()
        record["external_effects"] = [{"kind": "fixture_file"}]
        record["source"] = {"repository": "example/source", "revision": "a" * 40}
        record["hooks"] = {key: {"playbook": f"playbooks/{key}.yml", "sha256": "b" * 64}
                           for key in ["preflight", "before_retire", "after_retire", "verify"]}
        code, output, result = self.run_plan(record)
        self.assertEqual(code, 0, output)
        self.assertCountEqual(result["trace"][:4], ["check:preflight", "check:before_retire", "check:after_retire", "check:verify"])
        self.assertEqual(result["trace"][4:], ["preflight:deployment_guest", "run:preflight", "run:before_retire",
                                          "retire:deployment_guest", "run:after_retire",
                                          "verify:deployment_guest", "run:verify",
                                          "verify:deployment_guest", "run:verify"])
        record["source"]["revision"] = "main"
        code, _output, result = self.run_plan(record)
        self.assertNotEqual(code, 0)
        self.assertIsNone(result)

    def test_catalog_infrastructure_cannot_be_disabled_by_a_receipt_flag(self):
        record = receipt()
        record.update(required=False, complete=False)
        code, _output, result = self.run_plan(record)
        self.assertNotEqual(code, 0)
        self.assertIsNone(result)

    def test_hook_and_vm_runner_keep_credentials_out_of_command_arguments(self):
        for filename in ["usecase-infra-lifecycle-hook.yml", "usecase-infra-lifecycle-vms.yml"]:
            tasks = yaml.safe_load((TASKS / filename).read_text())
            protected = next(task for task in tasks if "block" in task)
            self.assertIs(protected["no_log"], True)
            commands = [task["ansible.builtin.command"] for task in protected["block"]
                        if "ansible.builtin.command" in task]
            self.assertTrue(commands)
            for command in commands:
                self.assertNotIn("counter_git_token", str(command))
                self.assertNotIn("vaulted_cac_vault_password", str(command))
            cleanup = protected["always"][-1]["ansible.builtin.file"]
            self.assertEqual(cleanup["state"], "absent")

    def run_receipt(self, payload, failed=False, malformed=False):
        runner = shutil.which("ansible-playbook")
        if not runner:
            self.skipTest("Existing ansible-playbook is required")
        with tempfile.TemporaryDirectory(prefix="infra-receipt-test-") as temporary:
            directory = Path(temporary)
            (directory / "infra-receipt.json").write_text("invalid JSON" if malformed else json.dumps(payload))
            previous = receipt()
            previous["external_effects"] = [{"kind": "fixture", "before": "synthetic-receipt-private-canary"}]
            variables = {
                "usecase_public_scratch": {"path": str(directory)},
                "usecase_infra_deployment_receipt": previous,
                "usecase_target_aap": "fixture_aap", "usecase": {"project_label": "fixture_case"},
                "usecase_infra_source": {"repository": "example/source", "revision": "a" * 40},
                "usecase_infra_receipt_failed": failed, "usecase_state_claim_confirmed": True,
            }
            helper = directory / "usecase-infra-lifecycle-receipt.yml"
            shutil.copyfile(TASKS / "usecase-infra-lifecycle-receipt.yml", helper)
            if malformed:
                source = yaml.safe_load((ROOT / "playbooks/usecase-aap-infra.yml").read_text())
                outer = next(task for task in source[0]["tasks"] if "rescue" in task)
                steps = copy.deepcopy(outer["rescue"][:2])
                steps[1]["block"][0]["ansible.builtin.include_tasks"] = str(helper)
            else:
                steps = [{"ansible.builtin.include_tasks": str(helper)}]
            steps += [{"ansible.builtin.copy": {
                "content": "{{ usecase_infra_deployment_receipt | to_json }}",
                "dest": str(directory / "result.json"), "mode": "0600"}, "no_log": True}]
            play = directory / "play.yml"
            play.write_text(yaml.safe_dump([{"hosts": "localhost", "connection": "local",
                                            "gather_facts": False, "vars": variables, "tasks": steps}]))
            environment = dict(os.environ, ANSIBLE_NOCOLOR="1", ANSIBLE_LOCAL_TEMP=str(directory / "local"),
                               ANSIBLE_REMOTE_TEMP=str(directory / "remote"))
            result = subprocess.run([runner, "-i", "localhost,", str(play)], env=environment,
                                    capture_output=True, text=True, timeout=60)
            output = result.stdout + result.stderr
            self.assertNotIn("synthetic-receipt-private-canary", output)
            artifact = directory / "result.json"
            return result.returncode, output, json.loads(artifact.read_text()) if artifact.exists() else None

    def test_partial_receipt_preserves_prior_creation_and_cannot_claim_success(self):
        code, output, result = self.run_receipt({"complete": True, "effects_complete": True}, failed=True)
        self.assertEqual(code, 0, output)
        self.assertFalse(result["complete"])
        self.assertFalse(result["effects_complete"])
        self.assertEqual(result["created_vms"][0]["uuid"], UUID)
        self.assertEqual(result["external_effects"][0]["before"], "synthetic-receipt-private-canary")

    def test_owning_rerun_cannot_forget_a_previous_deployment_created_vm(self):
        code, output, result = self.run_receipt({"complete": True, "effects_complete": True, "created_vms": []})
        self.assertEqual(code, 0, output)
        self.assertEqual([vm["uuid"] for vm in result["created_vms"]], [UUID])

    def test_receipt_scope_and_source_come_from_the_actual_outer_deployment(self):
        code, output, result = self.run_receipt({"instance_key": "wrong", "project_label": "wrong",
                                                "source": {"repository": "wrong/source"}, "required": False})
        self.assertEqual(code, 0, output)
        self.assertEqual(result["instance_key"], "fixture_aap")
        self.assertEqual(result["project_label"], "fixture_case")
        self.assertEqual(result["source"], {"repository": "example/source", "revision": "a" * 40})
        self.assertTrue(result["required"])

    def test_malformed_partial_receipt_retains_earlier_evidence_and_incomplete_status(self):
        code, output, result = self.run_receipt({}, malformed=True)
        self.assertEqual(code, 0, output)
        self.assertFalse(result["complete"])
        self.assertFalse(result["effects_complete"])
        self.assertEqual(result["created_vms"][0]["uuid"], UUID)
        self.assertEqual(result["receipt_error"], "invalid owning receipt")

    def run_owning_hook(self, validate_only=True, wrong_digest=False, escaped=False):
        runner = shutil.which("ansible-playbook")
        if not runner:
            self.skipTest("Existing ansible-playbook is required")
        with tempfile.TemporaryDirectory(prefix="infra-hook-test-") as temporary:
            directory = Path(temporary)
            marker = directory / "hook-ran"
            source = directory / "fixture-source"
            source.mkdir()
            hook = source / "hook.yml"
            hook.write_text(yaml.safe_dump([{
                "hosts": "localhost", "connection": "local", "gather_facts": False,
                "tasks": [{"ansible.builtin.copy": {"content": "fixture hook ran", "dest": str(marker), "mode": "0600"}}],
            }]))
            tasks = copy.deepcopy(yaml.safe_load((TASKS / "usecase-infra-lifecycle-hook.yml").read_text()))
            protected = next(task for task in tasks if "block" in task)
            # Replace only source retrieval with an owned local fixture. Native
            # path/digest checks, syntax-check, execution and cleanup stay real.
            for index, task in enumerate(protected["block"]):
                if task["name"] == "Clone the recorded public owning source revision":
                    protected["block"][index] = {
                        "name": "Stage only the owned source fixture",
                        "ansible.builtin.copy": {"src": str(source) + "/", "dest": "{{ usecase_infra_hook_scratch.path }}/source/", "mode": "preserve"},
                    }
            protected["block"] = [task for task in protected["block"]
                                    if task["name"] != "Download the recorded private owning source without a credential URL"]
            variables = {
                "usecase": {"infra_repository": "example/source"},
                "usecase_infra_plan": {"source": {"repository": "example/source", "revision": "a" * 40}},
                "usecase_infra_record": {"protected_marker": "synthetic-owning-hook-canary"},
                "usecase_infra_hook": {"playbook": "../hook.yml" if escaped else "hook.yml",
                                        "sha256": "0" * 64 if wrong_digest else hashlib.sha256(hook.read_bytes()).hexdigest()},
                "usecase_infra_hook_name": "before_retire",
                "usecase_infra_hook_validate_only": validate_only,
                "usecase_target_aap": "fixture_aap", "usecase_operation_project": "fixture_case",
                "usecase_scratch": {"path": str(directory)}, "cac_scratch": {"path": str(directory)},
                "vaulted_cac_vault_password": "synthetic-hook-vault-password",
            }
            play = directory / "play.yml"
            play.write_text(yaml.safe_dump([{"hosts": "localhost", "connection": "local",
                                            "gather_facts": False, "vars": variables, "tasks": tasks}]))
            environment = dict(os.environ, ANSIBLE_NOCOLOR="1", ANSIBLE_LOCAL_TEMP=str(directory / "local"),
                               ANSIBLE_REMOTE_TEMP=str(directory / "remote"))
            result = subprocess.run([runner, "-i", "localhost,", str(play)], env=environment,
                                    capture_output=True, text=True, timeout=60)
            output = result.stdout + result.stderr
            self.assertNotIn("synthetic-owning-hook-canary", output)
            self.assertNotIn("synthetic-hook-vault-password", output)
            return result.returncode, output, marker.exists()

    def test_hook_validation_does_not_run_the_reversal_and_execution_is_explicit(self):
        code, output, ran = self.run_owning_hook(validate_only=True)
        self.assertEqual(code, 0, output)
        self.assertFalse(ran)
        code, output, ran = self.run_owning_hook(validate_only=False)
        self.assertEqual(code, 0, output)
        self.assertTrue(ran)

    def test_changed_or_escaping_hook_cannot_execute(self):
        for options in [{"wrong_digest": True}, {"escaped": True}]:
            code, _output, ran = self.run_owning_hook(validate_only=False, **options)
            self.assertNotEqual(code, 0)
            self.assertFalse(ran)

    def test_runner_forwards_only_a_private_receipt_path_and_does_not_infer_completion(self):
        source = yaml.safe_load((ROOT / "playbooks/usecase-aap-infra.yml").read_text())
        outer = next(task for task in source[0]["tasks"] if "block" in task)
        command = next(task["ansible.builtin.command"] for task in outer["block"]
                       if task["name"] == "Run the use case's infra playbook")
        self.assertIn("usecase_infra_receipt_file={{ usecase_public_scratch.path }}/infra-receipt.json", command["argv"])
        initial = next(task["ansible.builtin.set_fact"]["usecase_infra_deployment_receipt"]
                       for task in outer["block"] if task["name"] == "Keep only Hub definitions in the infrastructure phase contribution")
        self.assertIs(initial["complete"], False)
        self.assertIs(initial["effects_complete"], False)
        self.assertEqual(initial["created_vms"], [])


if __name__ == "__main__":
    unittest.main()
