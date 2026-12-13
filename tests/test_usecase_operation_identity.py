"""Exercise actual native claim identity tasks without storage or API effects.

Each call starts a separate Ansible process. Reusing the synthetic AAP job ID
therefore models a rebuilt controller's counter without reusing process facts.
Only private temporary fixture files are written; tokens remain under NoLog.
"""

from copy import deepcopy
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
CANARY = "Continue_KEEP_7-Az"
JOB_ID = 401


def named_task(path, name, play=False):
    data = yaml.safe_load((ROOT / path).read_text())
    selected = data[0]["tasks"] if play else data
    return deepcopy(next(task for task in selected if task.get("name") == name))


class OperationIdentityTests(unittest.TestCase):
    def run_identity(self, action, supplied=None, job_id=JOB_ID, previous=None):
        runner = shutil.which("ansible-playbook")
        self.assertIsNotNone(runner, "Use the existing project Ansible runtime")
        state = {"instance_key": "fixture-aap", "operation": previous or {}}
        variables = {"usecase_catalog": {"Example": {"project_label": "example"}},
                     "usecase_name": "Example", "usecase": {"project_label": "example"},
                     "usecase_lifecycle_phase": "content", "desired_state": action,
                     "usecase_target_aap": "fixture-aap", "usecase_instance_state": state}
        if supplied is not None:
            variables["usecase_operation_token"] = supplied
        if job_id is not None:
            variables["awx_job_id"] = job_id
        if action == "present":
            identity = named_task("playbooks/tasks/usecase-lifecycle-present-begin.yml",
                                  "Set one canonical consumer and workflow operation identity")
            steps = [named_task("playbooks/tasks/usecase-lifecycle-present-begin.yml",
                                "Require the selected use case and a present operation"), identity]
        else:
            identity = named_task("playbooks/usecase-remove.yml",
                                  "Identify the recorded project and this operation", play=True)
            steps = [identity]
        self.assertIs(identity.get("no_log"), True)
        steps += [named_task("playbooks/tasks/usecase-state-claim.yml",
                             "Require one explicit operation identity for the selected instance"),
                  named_task("playbooks/tasks/usecase-state-claim.yml",
                             "Refuse another operation or a mismatched continuation")]
        with tempfile.TemporaryDirectory(prefix="usecase-operation-identity-") as temporary:
            directory = Path(temporary)
            observed = directory / "observed.json"
            steps += [{"name": "Retain the protected fixture result without printing its token",
                       "ansible.builtin.copy": {
                           "content": "{{ {'token':usecase_operation_token, 'action':usecase_operation_action, 'project':usecase_operation_project} | to_json }}",
                           "dest": str(observed), "mode": "0600"}, "no_log": True, "diff": False}]
            fixture = directory / "fixture.yml"
            fixture.write_text(yaml.safe_dump([{"hosts": "localhost", "connection": "local",
                "gather_facts": False, "no_log": True, "vars": variables, "tasks": steps}]))
            result = subprocess.run([runner, "-i", "localhost,", str(fixture)], capture_output=True,
                text=True, timeout=30, env=dict(os.environ, ANSIBLE_NOCOLOR="1",
                    ANSIBLE_LOCAL_TEMP=str(directory / "local"), ANSIBLE_REMOTE_TEMP=str(directory / "remote")))
            output = result.stdout + result.stderr
            self.assertNotIn(CANARY, output)
            return result.returncode, output, json.loads(observed.read_text()) if observed.exists() else None

    def test_same_aap_job_number_generates_distinct_valid_tokens_in_separate_processes(self):
        for action in ("present", "absent"):
            with self.subTest(action=action):
                results = [self.run_identity(action) for _ in range(2)]
                for code, output, observed in results:
                    self.assertEqual(code, 0, output)
                    self.assertRegex(observed["token"], r"^job-401-[a-z0-9]{32}$")
                    self.assertLessEqual(len(observed["token"]), 128)
                    self.assertEqual(observed["action"], action)
                    self.assertEqual(observed["project"], "example")
                    self.assertNotIn(observed["token"], output)
                self.assertNotEqual(results[0][2]["token"], results[1][2]["token"])

    def test_supplied_continuation_token_remains_exact_with_or_without_aap_job_id(self):
        for action in ("present", "absent"):
            for job_id in (JOB_ID, None):
                with self.subTest(action=action, job_id=job_id):
                    previous = {"token": CANARY, "action": action, "project": "example", "status": "in_progress"}
                    code, output, observed = self.run_identity(action, supplied=CANARY, job_id=job_id, previous=previous)
                    self.assertEqual(code, 0, output)
                    self.assertEqual(observed["token"], CANARY)

    def test_cli_missing_or_empty_operation_token_is_rejected_by_existing_guards(self):
        for action in ("present", "absent"):
            for supplied in (None, ""):
                with self.subTest(action=action, supplied=supplied):
                    code, _output, observed = self.run_identity(action, supplied=supplied, job_id=None)
                    self.assertNotEqual(code, 0)
                    self.assertIsNone(observed)

    def test_rebuilt_aap_job_number_cannot_resume_an_earlier_claim_automatically(self):
        for action in ("present", "absent"):
            with self.subTest(action=action):
                code, output, original = self.run_identity(action)
                self.assertEqual(code, 0, output)
                previous = dict(original, status="in_progress")
                code, output, observed = self.run_identity(action, previous=previous)
                self.assertNotEqual(code, 0)
                self.assertIsNone(observed)
                self.assertIn("Refuse another operation or a mismatched continuation", output)
                self.assertNotIn(original["token"], output)


if __name__ == "__main__":
    unittest.main()
