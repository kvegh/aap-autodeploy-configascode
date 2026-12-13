"""Exercise the real present lifecycle tasks with native Ansible boundaries.

Only Git storage, AAP observations and CoP effects are local fixtures. Production
planning, claim sequencing, variable replacement, failure handling and commit
checks run unchanged. See ../README.md#use-case-lifecycle-supporting-code.
"""

import base64
import json
import hashlib
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import yaml

import test_usecase_state_io as state_io


ROOT = Path(__file__).resolve().parents[1]
INSTANCE = "fixture-aap"
CANARY = "synthetic-present-secret-canary"
PRESENT_TASKS = (
    "usecase-lifecycle-present-begin.yml",
    "usecase-lifecycle-present-finish.yml",
    "usecase-lifecycle-present-fail.yml",
    "usecase-lifecycle-labels-preflight.yml",
    "usecase-state-claim.yml",
)


class PresentLifecycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runner = shutil.which("ansible-playbook")
        if not cls.runner:
            raise unittest.SkipTest("Existing native ansible-playbook is required")

    def run_present(self, phase="content", scenario="success", token=True, hub=False):
        with tempfile.TemporaryDirectory(prefix="usecase-present-fixture-") as temporary:
            directory = Path(temporary)
            private = directory / "private"
            tree = directory / "usecase/aap-content"
            private.mkdir()
            tree.mkdir(parents=True)
            (private / "lifecycle.yml").write_text(yaml.safe_dump({"usecase_shared_resources": []}))
            resources = {"controller_projects": [{"name": "Example", "organization": "Default",
                                                   "scm_type": "git", "scm_url": "https://example.invalid/repo.git",
                                                   "description": CANARY}]}
            if hub:
                requirements = tree / "requirements.yml"
                requirements.write_text(yaml.safe_dump({"collections": [
                    {"name": "example.content", "version": "1.2.3"}]}))
                resources["hub_collection_remotes"] = [{
                    "name": "example-source", "url": "https://example.invalid/api/",
                    "requirements_file": str(requirements)}]
            if scenario == "unsupported":
                resources["gateway_unknown_fixture_objects"] = [{"name": "untracked"}]
            metadata = [{"var": name} for name in resources]
            for filename in PRESENT_TASKS:
                shutil.copyfile(ROOT / "playbooks/tasks" / filename, directory / filename)

            load = [{"name": "Load only the owned local state fixture",
                     "ansible.builtin.set_fact": {
                         "usecase_instance_state": "{{ fixture_saved_state | default(fixture_empty_state) }}",
                         "usecase_state_sha": "a" * 40, "usecase_state_exists": True,
                         "usecase_state_write_uncertain": False,
                         "usecase_state_claim_confirmed": False}, "no_log": True}]
            write = [
                {"name": "Count the actual native state write boundary",
                 "ansible.builtin.set_fact": {"fixture_write_attempts": "{{ (fixture_write_attempts | default(0) | int) + 1 }}"},
                 "no_log": True},
                {"name": "Keep opaque original progress on the last confirmed pending claim",
                 "ansible.builtin.set_fact": {"usecase_instance_state":
                     "{{ usecase_instance_state | combine({'operation': usecase_instance_state.operation | combine({'plan': {'fixture': 'original-confirmed-plan'}, 'completed_stages': ['fixture-plan']})}) }}"},
                 "when": ["fixture_scenario in ['final_pre_put', 'final_uncertain', 'after_completion']",
                          "fixture_write_attempts | int == 2"], "no_log": True},
                {"name": "Fail the final writer before any Git submission",
                 "ansible.builtin.fail": {"msg": "Fixture failed before PUT"},
                 "when": ["fixture_scenario == 'final_pre_put'", "fixture_write_attempts | int == 3"],
                 "no_log": True},
                {"name": "Save only this fixture's selected state",
                 "ansible.builtin.set_fact": {"fixture_saved_state": "{{ usecase_instance_state }}"}, "no_log": True},
                {"name": "Mark a stored but unacknowledged pending write uncertain",
                 "ansible.builtin.set_fact": {"usecase_state_write_uncertain": True},
                 "when": "(fixture_scenario == 'uncertain' and usecase_instance_state.lifecycle_pending is defined) or (fixture_scenario == 'final_uncertain' and fixture_write_attempts | int == 3)",
                 "no_log": True},
                {"name": "Refuse an uncertain write completion",
                 "ansible.builtin.fail": {"msg": "Fixture stored the state without a confirmed response"},
                 "when": "usecase_state_write_uncertain | bool", "no_log": True},
                {"name": "Publish fixture completion identity only after a known save",
                 "ansible.builtin.set_fact": {"usecase_state_sha": "b" * 40, "usecase_state_exists": True,
                                             "usecase_state_claim_confirmed": "{{ usecase_state_claim_confirmed if usecase_instance_state.operation | length else false }}"},
                 "no_log": True},
            ]
            observe = [
                {"name": "Reset only this fixture observation batch",
                 "ansible.builtin.set_fact": {"usecase_observations": {},
                                             "fixture_observation_batches": "{{ (fixture_observation_batches | default(0) | int) + 1 }}"},
                 "no_log": True},
                # Factory/reference objects exist before this deployment; only
                # the selected owned objects appear at the CoP-effect boundary.
                {"name": "Observe the selected native fixture identities",
                 "ansible.builtin.set_fact": {"usecase_observations": "{{ usecase_observations | combine({item.key: {'exists': (fixture_applied | default(false) or item.reference_only | default(false)), 'id': ('101-' ~ (loop_index | string)) if (fixture_applied | default(false) or item.reference_only | default(false)) else none, 'definition': (item.observe_definition | combine({'scm_url': 'https://example.invalid/later.git'}) if fixture_scenario == 'verification' and fixture_applied | default(false) and item.variable == 'controller_projects' else item.observe_definition) if (fixture_applied | default(false) or item.reference_only | default(false)) else {}}}) }}"},
                 "loop": "{{ usecase_observation_resources }}",
                 "loop_control": {"index_var": "loop_index"}, "no_log": True},
                {"name": "Model exporter facts that must not become apply inputs",
                 "ansible.builtin.set_fact": {"controller_projects": [{"name": "UNPLANNED_EXPORT_FACT"}]},
                 "no_log": True},
            ]
            for filename, tasks in (("usecase-state-load.yml", load), ("usecase-state-write.yml", write),
                                    ("usecase-resource-observe.yml", observe)):
                (directory / filename).write_text(yaml.safe_dump(tasks))
            variables = dict(resources)
            variables.update({"fixture_empty_state": {"schema_version": 1, "instance_key": INSTANCE,
                                                        "projects": {}, "objects": {}, "operation": {}},
                              "fixture_scenario": scenario, "usecase_target_aap": INSTANCE,
                              "usecase_name": "Example", "usecase_catalog": {"Example": {"project_label": "example"}},
                              "usecase_lifecycle_phase": phase, "usecase_lifecycle_file": "lifecycle.yml",
                              "cac_scratch": {"path": str(private)}, "usecase_tree": str(tree),
                              "controller_configuration_filetree_read_tasks": metadata,
                              # This real play/runtime variable is deliberately not resource input.
                              "aap_configuration_dispatcher_exclude_roles": ["gateway_role_team_assignments"]})
            if token:
                variables["usecase_operation_token"] = "fixture-operation"
            if phase == "infra":
                variables["usecase_infra_deployment_receipt"] = {"complete": True, "created_vms": [], "reversals": []}
            apply = [
                {"name": "Check that effective planned resources replace exporter facts",
                 "ansible.builtin.assert": {"that": ["controller_projects | length == 1",
                                                      "controller_projects[0].name == 'Example'",
                                                      "controller_projects[0].scm_url == 'https://example.invalid/repo.git'",
                                                      "aap_organizations | default([]) | length == 0",
                                                      "fixture_saved_state.operation.token == usecase_operation_token",
                                                      "fixture_saved_state.lifecycle_pending is defined"]}, "no_log": True},
                {"name": "Check native Hub requirements are materialized before CoP",
                 "ansible.builtin.assert": {"that": ["hub_collection_remotes[0].requirements_file is not defined",
                                                      "hub_collection_remotes[0].requirements | map('from_json') | list == [{'name': 'example.content', 'version': '1.2.3'}]"]},
                 "when": "fixture_hub | bool", "no_log": True},
                {"name": "Exercise an actual native CoP-effect failure boundary",
                 "ansible.builtin.fail": {"msg": "Fixture CoP apply failed"},
                 "when": "fixture_scenario == 'apply_failure'", "no_log": True},
                {"name": "Mark only the fixture objects applied",
                 "ansible.builtin.set_fact": {"fixture_applied": True}, "no_log": True},
            ]
            variables["fixture_hub"] = hub
            block = [{"ansible.builtin.include_tasks": "usecase-lifecycle-present-begin.yml"}] + apply + [
                {"ansible.builtin.include_tasks": "usecase-lifecycle-present-finish.yml"},
                {"name": "Fail a later global-release boundary after confirmed instance completion",
                 "ansible.builtin.fail": {"msg": "Fixture later global release failed"},
                 "when": "fixture_scenario == 'after_completion'", "no_log": True},
                {"ansible.builtin.debug": {"msg": "VERIFIED_PRESENT_PHASE"}},
            ]
            always = [{"name": "Return only owned fixture evidence to Python",
                       "ansible.builtin.copy": {
                           "content": "{{ {'state': fixture_saved_state | default({}), 'write_attempts': fixture_write_attempts | default(0), 'observation_batches': fixture_observation_batches | default(0), 'uncertain': usecase_state_write_uncertain | default(false), 'claim_confirmed': usecase_state_claim_confirmed | default(false), 'instance_commit_confirmed': usecase_lifecycle_present_instance_commit_confirmed | default(false)} | to_json }}",
                           "dest": str(directory / "result.json"), "mode": "0600"}, "no_log": True}]
            play = [{"hosts": "localhost", "connection": "local", "gather_facts": False,
                     "vars": variables, "tasks": [{"block": block,
                       "rescue": [{"ansible.builtin.include_tasks": "usecase-lifecycle-present-fail.yml"}],
                       "always": always}]}]
            (directory / "run.yml").write_text(yaml.safe_dump(play))
            environment = dict(os.environ, ANSIBLE_NOCOLOR="1",
                               ANSIBLE_LOCAL_TEMP=str(directory / "local"),
                               ANSIBLE_REMOTE_TEMP=str(directory / "remote"),
                               ANSIBLE_FILTER_PLUGINS=str(ROOT / "playbooks/filter_plugins"))
            result = subprocess.run([self.runner, "-i", "localhost,", str(directory / "run.yml")],
                                    env=environment, capture_output=True, text=True, timeout=60)
            output = result.stdout + result.stderr
            self.assertNotIn(CANARY, output)
            evidence = json.loads((directory / "result.json").read_text()) if (directory / "result.json").exists() else {}
            return result.returncode, output, evidence

    def run_durable_present_failure(self, uncertain=False):
        """Use actual native Vault/Git I/O; only AAP observations/effects are owned fixtures."""
        native = state_io.StateIOTests()
        native.runner, native.vault = self.runner, shutil.which('ansible-vault')
        if not native.vault:
            self.skipTest('Existing native Vault executable is required')
        specification = importlib.util.spec_from_file_location('durable_present_lifecycle',
            ROOT / 'playbooks/filter_plugins/usecase_lifecycle.py')
        lifecycle = importlib.util.module_from_spec(specification)
        specification.loader.exec_module(lifecycle)
        desired = {'controller_settings': {'EXAMPLE': 'managed'}}
        descriptor = lifecycle.usecase_lifecycle_compile(desired)[0]
        key = descriptor['key']
        original = "Original {{ 7 * 7 }} {{ lookup('env', 'USECASE_STATE_LITERAL_CANARY') }}"
        observed = {key: {'exists': True, 'id': descriptor['endpoint'],
                         'definition': {'settings': {'EXAMPLE': original}}}}
        with tempfile.TemporaryDirectory(prefix='durable-present-plan-') as temporary:
            directory = Path(temporary)
            private, tree = directory / 'private', directory / 'content'
            private.mkdir()
            tree.mkdir()
            (private / 'lifecycle.yml').write_text('usecase_shared_resources: []\n')
            sources = []
            for name in ['usecase-lifecycle-present-begin.yml', 'usecase-lifecycle-present-fail.yml',
                         'usecase-lifecycle-labels-preflight.yml']:
                target = directory / name
                shutil.copyfile(ROOT / 'playbooks/tasks' / name, target)
                sources.append(str(target))
            observer = directory / 'usecase-resource-observe.yml'
            observer.write_text(yaml.safe_dump([
                {'ansible.builtin.slurp': {'src': '{{ state_fixture_payload_path }}'},
                 'register': 'fixture_api_data', 'no_log': True},
                {'ansible.builtin.set_fact': {'usecase_observations':
                    '{{ fixture_api_data.content | b64decode | from_json }}'}, 'no_log': True},
            ]))
            sources.append(str(observer))
            effect = directory / 'owned-apply-boundary'
            variables = dict(desired, usecase_name='Example', usecase_lifecycle_phase='config',
                usecase_catalog={'Example': {'project_label': 'demo'}}, usecase_lifecycle_file='lifecycle.yml',
                cac_scratch={'path': str(private)}, usecase_tree=str(tree),
                controller_configuration_filetree_read_tasks=[{'var': 'controller_settings'}])
            actions = [
                {'ansible.builtin.copy': {'src': '{{ item }}',
                    'dest': '{{ playbook_dir }}/{{ item | basename }}', 'mode': '0600', 'decrypt': False},
                 'loop': sources, 'no_log': True},
                {'block': [
                    {'ansible.builtin.include_tasks': 'usecase-lifecycle-present-begin.yml'},
                    {'ansible.builtin.copy': {'content': 'owned effect', 'dest': str(effect), 'mode': '0600'}},
                    {'ansible.builtin.fail': {'msg': 'Owned native apply failure'}, 'no_log': True}],
                 'rescue': [{'ansible.builtin.include_tasks': 'usecase-lifecycle-present-fail.yml'}],
                 'always': [
                    {'ansible.builtin.stat': {'path': '{{ usecase_state_write_scratch.path }}'},
                     'register': 'fixture_final_write_scratch', 'no_log': True,
                     'when': 'usecase_state_write_scratch.path is defined'},
                    {'ansible.builtin.assert': {'that':
                        'not (fixture_final_write_scratch.stat.exists | default(false))'},
                     'no_log': True},
                    {'ansible.builtin.debug': {'msg': 'VERIFIED_NATIVE_WRITE_SCRATCH_CLEAN'}}]},
            ]
            code, output, seen, record = native.run_state(actions, payload=observed,
                overrides=variables, put_status=503 if uncertain else None)
            self.assertNotEqual(code, 0)
            self.assertIn('VERIFIED_NATIVE_WRITE_SCRATCH_CLEAN', output)
            if uncertain:
                self.assertFalse(effect.exists(), 'Uncertain claim reached the apply boundary')
                self.assertEqual(len(seen['writes']), 1)
                return
            self.assertTrue(effect.exists(), 'The real pending write did not precede the owned apply boundary')
            self.assertEqual(len(seen['writes']), 3, 'Expected acknowledged claim, pending, and failure writes')
            self.assertTrue('plan' in record['operation'], 'First-seen before-state plan was not durably stored')
            # Inspect the acknowledged pending PUT itself, before the owned
            # effect and failure handler could supply later evidence.
            pending_file, password_file = directory / 'pending.yml', directory / 'fixture-vault-password'
            pending_file.write_bytes(base64.b64decode(seen['writes'][1]['content']))
            pending_file.chmod(0o600)
            password_file.write_text(state_io.PASSWORD)
            password_file.chmod(0o600)
            pending_view = subprocess.run([native.vault, 'view', '--vault-id', f'cac@{password_file}',
                str(pending_file)], capture_output=True, text=True, timeout=30)
            self.assertEqual(pending_view.returncode, 0, 'Synthetic pending Vault snapshot did not decode')
            pending = yaml.safe_load(pending_view.stdout)
            self.assertEqual(pending['operation']['status'], 'in_progress')
            self.assertTrue('lifecycle_pending' in pending)
            saved = pending['operation']['plan']
            self.assertTrue(record['operation']['plan'] == saved,
                            'Failure publication changed the original durable plan')
            self.assertTrue(saved['preconditions'][key]['definition']['settings']['EXAMPLE'] == original,
                            'Stored native precondition lost its original literal value')
            self.assertTrue(saved['result_state']['objects'][key]['baseline']['definition']['settings']['EXAMPLE'] == original,
                            'Stored first-seen object baseline changed')
            self.assertEqual(saved['apply'][0]['definition']['settings']['EXAMPLE'], 'managed')
            self.assertTrue(saved['verify'])
            self.assertEqual(saved['pending_state']['operation'], {})
            self.assertEqual(saved['result_state']['operation'], {})
            digest = hashlib.sha256(original.encode()).hexdigest()
            fresh = [state_io.FILES[0], {'ansible.builtin.assert': {'that': [
                'usecase_instance_state.lifecycle_pending is defined',
                "usecase_instance_state.operation.status == 'failed'",
                "usecase_instance_state.operation.plan.operation.phase == 'config'",
                "usecase_instance_state.operation.plan.preconditions[fixture_object_key].definition.settings.EXAMPLE | hash('sha256') == fixture_expected_digest",
                "usecase_instance_state.operation.plan.result_state.objects[fixture_object_key].baseline.definition.settings.EXAMPLE | hash('sha256') == fixture_expected_digest"]},
                'no_log': True},
                {'block': [{'ansible.builtin.set_fact': {'fixture_unsupported_replan':
                    "{{ usecase_instance_state | usecase_lifecycle_plan(usecase_target_aap, 'demo', 'present', [], {}, phase='config') }}"},
                    'no_log': True}], 'rescue': [{'ansible.builtin.set_fact': {'fixture_replan_refused': True}}]},
                {'ansible.builtin.assert': {'that': 'fixture_replan_refused | default(false)'}, 'no_log': True}]
            new_code, new_output, new_seen, reloaded = native.run_state(fresh, initial=record, payload={},
                overrides={'fixture_object_key': key, 'fixture_expected_digest': digest})
            self.assertEqual(new_code, 0, new_output)
            self.assertEqual(new_seen['writes'], [])
            self.assertTrue(reloaded == record, 'A fresh job changed the stored pending operation')

    def test_first_seen_before_state_survives_failed_apply_and_fresh_job(self):
        self.run_durable_present_failure()

    def test_uncertain_real_claim_cannot_reach_native_apply_boundary(self):
        self.run_durable_present_failure(uncertain=True)

    def test_real_cop_dispatch_excludes_empty_settings_and_preserves_native_order(self):
        source = yaml.safe_load((ROOT / "playbooks/usecase-aap-content.yml").read_text())[0]
        native_roles = "(gateway_configuration_dispatcher_roles + hub_configuration_dispatcher_roles + controller_configuration_dispatcher_roles + eda_configuration_dispatcher_roles)"
        with tempfile.TemporaryDirectory(prefix="usecase-present-cop-") as temporary:
            directory = Path(temporary)
            variables = {
                "gateway_settings": {}, "controller_projects": [],
                "usecase_lifecycle_effective_variables": {},
                "usecase_lifecycle_dispatch_exclude_roles": ["gateway_role_team_assignments"],
                "aap_configuration_dispatcher_exclude_roles": source["vars"]["aap_configuration_dispatcher_exclude_roles"],
            }
            tasks = [
                {"name": "Run actual CoP dispatch with no planned object roles",
                 "ansible.builtin.include_role": {"name": "infra.aap_configuration.dispatch", "public": True}},
                {"name": "Verify no empty Gateway settings role was invoked",
                 "ansible.builtin.assert": {"that": ["aap_configuration_dispatcher_roles | length == 0"]}},
                {"name": "Select existing role definitions without invoking effects",
                 "ansible.builtin.set_fact": {"usecase_lifecycle_effective_variables": {
                     "controller_projects": [{"name": "fixture"}],
                     "gateway_settings": {"FIXTURE": True},
                     "gateway_role_team_assignments": [{"name": "fixture"}],
                     "hub_collection_repositories": [{"name": "fixture"}],
                     "controller_inventory_sources": [{"name": "fixture"}]}}},
                {"name": "Verify selection preserves the real native role order and exclusions",
                 "ansible.builtin.assert": {"that": [
                     "aap_configuration_dispatcher_roles | map(attribute='role') | list == (" + native_roles + " | selectattr('var', 'in', usecase_lifecycle_effective_variables | list) | rejectattr('role', 'in', usecase_lifecycle_dispatch_exclude_roles) | map(attribute='role') | list)",
                     "aap_configuration_dispatcher_roles | map(attribute='role') | list == ['gateway_settings', 'hub_collection_repository', 'hub_collection_repository_sync', 'controller_projects', 'controller_inventory_sources', 'controller_inventory_source_update']"]}},
                {"ansible.builtin.debug": {"msg": "NATIVE_DISPATCH_SELECTION_VERIFIED"}},
            ]
            playbook = directory / "run.yml"
            playbook.write_text(yaml.safe_dump([{"hosts": "localhost", "connection": "local",
                                                "gather_facts": False, "vars": variables, "tasks": tasks}]))
            environment = dict(os.environ, ANSIBLE_NOCOLOR="1",
                               ANSIBLE_LOCAL_TEMP=str(directory / "local"),
                               ANSIBLE_REMOTE_TEMP=str(directory / "remote"))
            result = subprocess.run([self.runner, "-i", "localhost,", str(playbook)], env=environment,
                                    capture_output=True, text=True, timeout=60)
            output = result.stdout + result.stderr
            if "the role 'infra.aap_configuration.dispatch' was not found" in output:
                self.skipTest("Existing pinned CoP collection is required for native dispatcher selection")
            self.assertEqual(result.returncode, 0, output)
            self.assertIn("NATIVE_DISPATCH_SELECTION_VERIFIED", output)

    def test_native_phase_persists_before_apply_and_releases_only_after_verification(self):
        code, output, evidence = self.run_present()
        self.assertEqual(code, 0, output)
        self.assertIn("VERIFIED_PRESENT_PHASE", output)
        self.assertEqual(evidence["state"]["operation"], {})
        self.assertNotIn("lifecycle_pending", evidence["state"])
        self.assertIn("content", evidence["state"]["projects"]["example"]["phases"])
        self.assertEqual(int(evidence["observation_batches"]), 2)
        self.assertEqual(int(evidence["write_attempts"]), 3)

    def test_native_hub_requirements_materialization_preserves_collection_version(self):
        code, output, evidence = self.run_present(hub=True)
        self.assertEqual(code, 0, output)
        objects = list(evidence["state"]["objects"].values())
        owned = [record for record in objects if not record["descriptor"].get("reference_only")]
        self.assertEqual(len(owned), 2)
        references = [record for record in objects if record["descriptor"].get("reference_only")]
        self.assertEqual(len(references), 1)
        self.assertEqual(references[0]["descriptor"]["identity"], {"name": "Default"})
        self.assertTrue(references[0]["baseline"]["exists"])
        self.assertEqual(references[0]["managed"]["id"], references[0]["baseline"]["id"])

    def test_failure_retains_the_claim_and_pending_state(self):
        code, output, evidence = self.run_present(scenario="apply_failure")
        self.assertNotEqual(code, 0)
        self.assertNotIn("VERIFIED_PRESENT_PHASE", output)
        self.assertEqual(evidence["state"]["operation"]["status"], "failed")
        self.assertIn("lifecycle_pending", evidence["state"])
        self.assertEqual(int(evidence["observation_batches"]), 1)

    def test_verification_failure_never_commits_completion(self):
        code, output, evidence = self.run_present(scenario="verification")
        self.assertNotEqual(code, 0)
        self.assertNotIn("VERIFIED_PRESENT_PHASE", output)
        self.assertEqual(evidence["state"]["operation"]["status"], "failed")
        self.assertIn("lifecycle_pending", evidence["state"])

    def test_uncertain_pending_write_is_not_retried_by_failure_handler(self):
        code, output, evidence = self.run_present(scenario="uncertain")
        self.assertNotEqual(code, 0)
        self.assertNotIn("VERIFIED_PRESENT_PHASE", output)
        self.assertTrue(evidence["uncertain"])
        self.assertEqual(int(evidence["write_attempts"]), 2)
        self.assertEqual(evidence["state"]["operation"]["status"], "in_progress")

    def test_known_pre_put_failure_preserves_original_confirmed_claim_and_pending_plan(self):
        code, output, evidence = self.run_present(scenario='final_pre_put')
        self.assertNotEqual(code, 0)
        self.assertNotIn('VERIFIED_PRESENT_PHASE', output)
        self.assertFalse(evidence['uncertain'])
        self.assertFalse(evidence['instance_commit_confirmed'])
        self.assertEqual(int(evidence['write_attempts']), 4)
        self.assertTrue('lifecycle_pending' in evidence['state'], 'Original pending plan was lost')
        self.assertEqual(evidence['state']['operation']['status'], 'failed')
        self.assertEqual(evidence['state']['operation'].get('plan'), {'fixture': 'original-confirmed-plan'})
        self.assertEqual(evidence['state']['operation'].get('completed_stages'), ['fixture-plan'])

    def test_uncertain_final_write_is_not_restored_or_retried(self):
        code, output, evidence = self.run_present(scenario='final_uncertain')
        self.assertNotEqual(code, 0)
        self.assertNotIn('VERIFIED_PRESENT_PHASE', output)
        self.assertTrue(evidence['uncertain'])
        self.assertFalse(evidence['instance_commit_confirmed'])
        self.assertEqual(int(evidence['write_attempts']), 3)
        self.assertEqual(evidence['state']['operation'], {})
        self.assertTrue('content' in evidence['state']['projects']['example']['phases'])

    def test_failure_after_confirmed_completion_does_not_rewrite_instance_state(self):
        code, output, evidence = self.run_present(scenario='after_completion')
        self.assertNotEqual(code, 0)
        self.assertNotIn('VERIFIED_PRESENT_PHASE', output)
        self.assertTrue(evidence['instance_commit_confirmed'])
        self.assertFalse(evidence['uncertain'])
        self.assertEqual(int(evidence['write_attempts']), 3)
        self.assertEqual(evidence['state']['operation'], {})
        self.assertTrue('content' in evidence['state']['projects']['example']['phases'])

    def test_cli_requires_explicit_operation_token_before_state_mutation(self):
        code, output, evidence = self.run_present(token=False)
        self.assertNotEqual(code, 0)
        self.assertEqual(int(evidence["write_attempts"]), 0)
        self.assertNotIn("VERIFIED_PRESENT_PHASE", output)

    def test_unknown_actual_cop_kind_is_refused_before_claim(self):
        code, output, evidence = self.run_present(scenario="unsupported")
        self.assertNotEqual(code, 0)
        self.assertEqual(int(evidence["write_attempts"]), 0)
        self.assertNotIn("VERIFIED_PRESENT_PHASE", output)

    def test_infrastructure_phase_retains_its_separate_deployment_receipt(self):
        code, output, evidence = self.run_present(phase="infra")
        self.assertEqual(code, 0, output)
        self.assertEqual(evidence["state"]["projects"]["example"]["infrastructure"],
                         {"complete": True, "created_vms": [], "reversals": []})


if __name__ == "__main__":
    unittest.main()
