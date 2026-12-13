"""Exercise the actual label preflight before an owned claim/apply sentinel.

Native local Ansible reads only fixture observations. No AAP, scheduling, label
or repository operations run, and canaries verify protected failures stay quiet.
"""

import copy
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
CANARY = "label-preflight-protected-canary-72f310"


def resource(kind="controller_templates"):
    return {"key": "selected", "variable": kind,
            "definition": {"name": CANARY, "labels": [CANARY]}}


class UseCaseLifecycleLabelTests(unittest.TestCase):
    def run_guard(self, descriptor, observation):
        runner = shutil.which("ansible-playbook")
        if not runner:
            self.skipTest("Existing ansible-playbook is required")
        with tempfile.TemporaryDirectory(prefix="usecase-label-guard-") as temporary:
            directory = Path(temporary)
            play = directory / "play.yml"
            play.write_text(yaml.safe_dump([{
                "hosts": "localhost", "connection": "local", "gather_facts": False,
                "vars": {"usecase_lifecycle_resources": [descriptor],
                         "usecase_observations": {} if observation is None else {"selected": observation}},
                "tasks": [{"ansible.builtin.include_tasks": str(
                    ROOT / "playbooks/tasks/usecase-lifecycle-labels-preflight.yml")},
                          {"ansible.builtin.debug": {"msg": "CLAIM_AND_APPLY_BOUNDARY_REACHED"}}],
            }]))
            environment = dict(os.environ, ANSIBLE_NOCOLOR="1",
                               ANSIBLE_LOCAL_TEMP=str(directory / "local"),
                               ANSIBLE_REMOTE_TEMP=str(directory / "remote"))
            result = subprocess.run([runner, "-i", "localhost,", str(play)],
                                    env=environment, capture_output=True, text=True, timeout=30)
            return result.returncode, result.stdout + result.stderr

    def assert_allowed(self, descriptor, observation):
        code, output = self.run_guard(descriptor, observation)
        self.assertEqual(code, 0, output)
        self.assertIn("CLAIM_AND_APPLY_BOUNDARY_REACHED", output)
        self.assertNotIn(CANARY, output)

    def assert_held(self, descriptor, observation):
        code, output = self.run_guard(descriptor, observation)
        self.assertNotEqual(code, 0, output)
        self.assertNotIn("CLAIM_AND_APPLY_BOUNDARY_REACHED", output)
        self.assertNotIn(CANARY, output)

    def test_existing_job_and_workflow_with_complete_empty_schedule_evidence_pass(self):
        for kind in ("controller_templates", "controller_workflows"):
            with self.subTest(kind=kind):
                self.assert_allowed(resource(kind), {
                    "exists": True, "children_complete": True, "children": []})

    def test_new_template_does_not_need_existing_schedule_evidence(self):
        self.assert_allowed(resource(), {"exists": False})

    def test_definition_without_label_field_is_unaffected(self):
        descriptor = resource()
        del descriptor["definition"]["labels"]
        self.assert_allowed(descriptor, None)

    def test_absence_tombstone_is_unaffected(self):
        descriptor = resource()
        descriptor["definition"]["state"] = "absent"
        self.assert_allowed(descriptor, None)

    def test_other_resource_kinds_are_unaffected(self):
        self.assert_allowed(resource("controller_inventories"), None)

    def test_existing_schedule_stops_before_claim_or_apply(self):
        for kind in ("controller_templates", "controller_workflows"):
            with self.subTest(kind=kind):
                self.assert_held(resource(kind), {
                    "exists": True, "children_complete": True,
                    "children": [{"kind": "controller_schedules", "id": 71,
                                  "modified": "2026-01-01T10:00:00Z"}]})

    def test_empty_labels_still_require_schedule_safety(self):
        descriptor = resource()
        descriptor["definition"]["labels"] = []
        self.assert_held(descriptor, {"exists": True, "children_complete": False, "children": []})

    def test_missing_or_incomplete_observation_stops_before_claim_or_apply(self):
        for observation in (None, {}, {"exists": True},
                            {"exists": True, "children_complete": False, "children": []},
                            {"exists": True, "children_complete": True},
                            {"exists": True, "children_complete": True, "children": {}},
                            {"exists": True, "children_complete": True, "children": "unreadable"}):
            with self.subTest(observation=observation):
                self.assert_held(resource(), copy.deepcopy(observation))


if __name__ == "__main__":
    unittest.main()
