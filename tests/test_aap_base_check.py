"""Run the actual base checker with owned local API-response fixtures.

Only API reads and the local CaC reader boundary are substituted. Native task
control flow, assertions, surveys and graph comparisons run unchanged. No
service, source controller or deployed target is contacted. Rationale:
../README.md#deployed-aap-base-checks.
"""

import copy
import importlib
import types
from unittest import mock
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parents[1]
DIGEST = "sha256:" + "a" * 64
CANARY = "synthetic-base-check-secret-canary"
SURVEY = [{"variable": "usecase_names", "type": "multiselect", "required": True,
           "choices": ["Example", "Other"]}]


def expected_objects(image_free=False):
    objects = {
        "controller_execution_environments": [{"name": "fixture-ee", "image": "aap.example.invalid/fixture-ee@" + DIGEST}],
        "controller_projects": [{"name": "fixture-project", "scm_url": "https://example.invalid/source.git"}],
        "controller_credentials": [{"name": "fixture-own-api"}],
        "hub_collection_repositories": [{"name": "fixture-repository", "distribution": {"name": "fixture-distribution"}}],
        "hub_ee_repositories": [{"name": "fixture-ee"}],
        "controller_inventories": [{"name": "fixture-inventory"}],
        "controller_templates": [{"name": "fixture-template", "project": "fixture-project", "inventory": "fixture-inventory",
                                  "execution_environment": "fixture-ee", "playbook": "fixture.yml",
                                  "credentials": ["fixture-own-api"], "survey_enabled": True, "survey_spec": {"spec": SURVEY}}],
        "controller_workflows": [{"name": "fixture-workflow", "extra_vars": {"usecase_name": "Example"},
                                  "simplified_workflow_nodes": [
                                      {"identifier": "first", "unified_job_template": "fixture-template", "success_nodes": ["last"]},
                                      {"identifier": "last", "unified_job_template": "fixture-template"}]}],
    }
    if image_free:
        objects["controller_execution_environments"] = []
        objects["hub_ee_repositories"] = []
    return objects


def responses():
    install = "Fetch galaxy collections from collections/requirements.(yml/yaml)"
    nodes = [{"identifier": name, "all_parents_must_converge": False,
              "summary_fields": {"unified_job_template": {"name": "fixture-template"}},
              "related": {"success_nodes": "/api/controller/v2/fixture/"}} for name in ["first", "last"]]
    return {
        "aap_check_ee": {"id": 11, "image": "aap.example.invalid/fixture-ee@" + DIGEST},
        "aap_check_settings": {"DEFAULT_EXECUTION_ENVIRONMENT": 11},
        "aap_check_project": {"id": 12, "organization": 13, "default_environment": 11,
                              "status": "successful", "scm_revision": "b" * 40,
                              "scm_url": "https://example.invalid/source.git", "related": {"last_update": "/api/controller/v2/project_updates/14/"}},
        "aap_check_api_credential": {"inputs": {"host": "https://aap.example.invalid", "verify_ssl": True, "oauth_token": CANARY}},
        "aap_check_repository": {"remote": "/api/galaxy/remote/1/", "pulp_href": "/api/galaxy/repository/1/",
                                 "latest_version_href": "/api/galaxy/version/1/", "last_synced_metadata_time": "2099-01-01T12:00:00Z"},
        "aap_check_distribution": {"repository": "/api/galaxy/repository/1/", "base_path": "fixture-distribution"},
        "aap_check_galaxy_credentials": [{"inputs": {"url": "https://aap.example.invalid/api/galaxy/content/fixture-distribution/"}}],
        "aap_check_repository_version": {"content_summary": {"present": {"ansible.collection_version": {"count": 2}}}},
        "aap_check_ee_images": {"meta": {"count": 1}, "links": {"next": None}, "data": [{"digest": DIGEST}]},
        "aap_check_templates": [{"name": "fixture-template", "playbook": "fixture.yml", "survey_enabled": True,
                                 "summary_fields": {"project": {"name": "fixture-project"}, "inventory": {"name": "fixture-inventory"},
                                                    "execution_environment": {"name": "fixture-ee"}},
                                 "related": {"credentials": "/api/controller/v2/credentials/", "survey_spec": "/api/controller/v2/survey/"}}],
        "aap_check_template_credentials": [{"name": "fixture-own-api"}],
        "aap_check_survey": {"spec": [dict(SURVEY[0], choices="Example\nOther", default="", min=0, max=1024)]},
        "aap_check_workflows": [{"name": "fixture-workflow", "extra_vars": "usecase_name: Example\n",
                                 "related": {"workflow_nodes": "/api/controller/v2/nodes/"}}],
        "aap_check_nodes": nodes,
        "success_nodes": {"first": [{"identifier": "last"}], "last": []},
        "aap_check_project_update": {"project": 12, "status": "successful", "failed": False, "scm_revision": "b" * 40,
                                     "finished": "2099-01-01T12:00:00Z", "related": {"events": "/api/controller/v2/project_updates/14/events/"}},
        "aap_check_project_events": [{"failed": False, "event_data": {"task": install, "res": {"rc": 0}}}],
        "aap_check_stage70_job": {"status": "successful", "failed": False, "playbook": "playbooks/70-aap-base-content-config.yml",
                                  "extra_vars": "autodeploy_deployment_version: v99\n"},
        "aap_check_stage70_events": [
            {"event_data": {"task": "Sync the EE repositories from their registries",
                            "res": {"results": [{"name": "fixture-ee", "sync_status": "Complete"}]}}},
            {"event_data": {"task": "Sync the collection repositories from their remotes",
                            "res": {"results": [{"name": "fixture-repository", "sync_status": "Complete"}]}}},
        ],
    }


def substitute_boundaries(value, image_free=False):
    if isinstance(value, list):
        return [substitute_boundaries(item, image_free) for item in value]
    if not isinstance(value, dict):
        return value
    task = copy.deepcopy(value)
    if "ansible.builtin.include_role" in task:
        return {"name": task["name"], "ansible.builtin.set_fact": expected_objects(image_free), "no_log": True}
    if "ansible.builtin.set_fact" in task:
        for name, expression in task["ansible.builtin.set_fact"].items():
            if "ansible.platform.gateway_api" in str(expression):
                task["ansible.builtin.set_fact"][name] = (
                    "{{ fixture_api.success_nodes[aap_check_node_expected.identifier] }}"
                    if name == "aap_check_success_nodes" else "{{ fixture_api['" + name + "'] }}")
    return {key: substitute_boundaries(item, image_free) for key, item in task.items()}


class AapBaseCheckTests(unittest.TestCase):
    def run_native(self, api=None, image_free=False):
        runner = shutil.which("ansible-playbook")
        self.assertIsNotNone(runner, "The existing target Ansible runtime is required")
        with tempfile.TemporaryDirectory(prefix="aap-base-check-") as temporary:
            directory = Path(temporary)
            (directory / "tasks").mkdir()
            for source in (ROOT / "playbooks/tasks").glob("aap-base-check-*.yml"):
                content = substitute_boundaries(yaml.safe_load(source.read_text()), image_free)
                (directory / "tasks" / source.name).write_text(yaml.safe_dump(content))
            plays = substitute_boundaries(yaml.safe_load((ROOT / "playbooks/check-aap-base.yml").read_text()), image_free)
            plays[0]["vars"].update({"aap_hostname": "https://aap.example.invalid", "aap_password": CANARY,
                                     "aap_base_check_cac_dir": str(directory), "fixture_api": api or responses(),
                                     "aap_base_check_stage70_job_id": 15, "autodeploy_deployment_version": "v99"})
            if image_free:
                plays[0]["vars"].update({"aap_bootstrap_image_free": True,
                                         "aap_bootstrap_job_environment": "fixture-ee"})
            playbook = directory / "check.yml"
            playbook.write_text(yaml.safe_dump(plays))
            environment = dict(os.environ, ANSIBLE_NOCOLOR="1", ANSIBLE_LOCAL_TEMP=str(directory / "local"))
            result = subprocess.run([runner, "-i", "localhost,", str(playbook)], env=environment,
                                    capture_output=True, text=True, timeout=90)
            output = result.stdout + result.stderr
            self.assertNotIn(CANARY, output)
            self.assertNotIn("couldn't resolve module/action", output)
            return result.returncode, output

    def test_actual_local_cac_reader_loads_owned_canonical_expectations(self):
        runner = shutil.which("ansible-playbook")
        self.assertIsNotNone(runner)
        with tempfile.TemporaryDirectory(prefix="aap-base-cac-") as temporary:
            directory = Path(temporary)
            expected = expected_objects()
            base_keys = {"controller_execution_environments", "controller_credentials",
                         "hub_collection_repositories", "hub_ee_repositories"}
            for subtree, keys in [("base", base_keys), ("usecase-deployer", set(expected) - base_keys)]:
                destination = directory / "aap-content" / subtree
                destination.mkdir(parents=True)
                (destination / "owned.yml").write_text(yaml.safe_dump({key: expected[key] for key in keys}))
            plays = yaml.safe_load((ROOT / "playbooks/check-aap-base.yml").read_text())
            source_tasks = plays[0]["tasks"][0]["block"]
            plays[0]["tasks"] = [copy.deepcopy(task) for task in source_tasks
                                 if "ansible.builtin.include_role" in task or task["name"] == "Require nonempty canonical expectations"]
            plays[0]["tasks"].append({"ansible.builtin.debug": {"msg": "CANONICAL_EXPECTATIONS_LOADED"}})
            plays[0]["vars"]["aap_base_check_cac_dir"] = str(directory)
            playbook = directory / "reader.yml"
            playbook.write_text(yaml.safe_dump(plays))
            result = subprocess.run([runner, "-i", "localhost,", str(playbook)], capture_output=True,
                                    text=True, timeout=90, env=dict(os.environ, ANSIBLE_NOCOLOR="1"))
            output = result.stdout + result.stderr
            self.assertEqual(result.returncode, 0, output)
            self.assertIn("CANONICAL_EXPECTATIONS_LOADED", output)

    def test_selected_gateway_lookup_shapes_controller_pulp_and_galaxy_responses(self):
        # Exercise the installed selected lookup's response shaping. Only its
        # API client is mocked; no collection is copied into production source.
        from ansible.plugins.loader import init_plugin_loader
        init_plugin_loader()
        selected = importlib.import_module("ansible_collections.ansible.platform.plugins.lookup.gateway_api")
        process_module = "ansible_collections.ansible.platform.plugins.plugin_utils.manager.process_manager"
        client = mock.Mock()
        process_manager = types.SimpleNamespace(terminate_manager_process=lambda process: None)
        fake_module = types.SimpleNamespace(spawn_ephemeral_client=lambda variables, config: (client, {}),
                                            ProcessManager=process_manager)
        for payload, flags, shaped in [
            ({"results": [{"id": 11}], "count": 1}, {"expect_one": True}, [{"id": 11}]),
            ({"results": [{"pulp_href": "/api/galaxy/owned/"}], "count": 1},
             {"expect_one": True}, [{"pulp_href": "/api/galaxy/owned/"}]),
            ({"meta": {"count": 1}, "links": {"next": None}, "data": [{"digest": DIGEST}]}, {},
             [{"meta": {"count": 1}, "links": {"next": None}, "data": [{"digest": DIGEST}]}]),
            ({"results": [{"id": 1}, {"id": 2}], "count": 2},
             {"return_all": True}, [{"id": 1}, {"id": 2}]),
        ]:
            with self.subTest(payload=payload):
                options = {"host": "https://aap.example.invalid", "username": "", "password": "", "oauth_token": "fixture",
                           "verify_ssl": True, "request_timeout": 30, "query_params": {}, "return_all": False,
                           "max_objects": 100, "expect_objects": False, "expect_one": False,
                           "return_ids": False, "return_objects": True}
                options.update(flags)
                plugin = selected.LookupModule()
                plugin.set_options = lambda direct: None
                plugin.get_option = options.get
                client.search_api.return_value = copy.deepcopy(payload)
                with mock.patch.dict("sys.modules", {process_module: fake_module}):
                    result = plugin.run(["/api/galaxy/owned/"])
                self.assertEqual(result, shaped)
                client.search_api.assert_called_with(endpoint="/api/galaxy/owned/", query_params={},
                                                     return_all=options["return_all"], max_objects=100)

    def test_complete_native_check_accepts_owned_successful_api_outcomes(self):
        code, output = self.run_native()
        self.assertEqual(code, 0, output)
        self.assertIn("PASS: named base/deployer", output)

    def test_image_free_check_accepts_existing_vendor_binding_without_custom_image_or_global_default(self):
        api = responses()
        api["aap_check_ee"]["image"] = "registry.example.invalid/vendor-ee:provided"
        api["aap_check_settings"]["DEFAULT_EXECUTION_ENVIRONMENT"] = None
        api["aap_check_ee_images"] = {}
        api["aap_check_stage70_events"] = api["aap_check_stage70_events"][1:]
        code, output = self.run_native(api, image_free=True)
        self.assertEqual(code, 0, output)
        self.assertIn("PASS: named base/deployer", output)
        self.assertIn("not applicable in image-free mode", output)

    def test_image_free_check_still_rejects_the_wrong_project_environment(self):
        api = responses()
        api["aap_check_project"]["default_environment"] = 999
        code, output = self.run_native(api, image_free=True)
        self.assertNotEqual(code, 0, output)
        self.assertNotIn("PASS: named base/deployer", output)

    def test_wrong_own_api_host_or_disabled_tls_is_rejected(self):
        for field, value in [("host", "https://unrelated.example.invalid"), ("verify_ssl", False)]:
            with self.subTest(field=field):
                api = responses()
                api["aap_check_api_credential"]["inputs"][field] = value
                code, output = self.run_native(api)
                self.assertNotEqual(code, 0, output)
                self.assertIn("TASK [Require the own-Hub default image and own-AAP API credential]", output)
                self.assertNotIn("PASS: named base/deployer", output)

    def test_healthy_project_without_actual_dependency_install_is_rejected(self):
        api = responses()
        api["aap_check_project_events"] = []
        code, output = self.run_native(api)
        self.assertNotEqual(code, 0, output)
        self.assertIn("TASK [Require a completed native collection installation rather than a skipped or cached task]", output)
        self.assertNotIn("PASS: named base/deployer", output)

    def test_started_sync_is_not_completion(self):
        api = responses()
        api["aap_check_stage70_events"][0]["event_data"]["res"]["results"][0]["sync_status"] = "Started"
        code, output = self.run_native(api)
        self.assertNotEqual(code, 0, output)
        self.assertIn("TASK [Require actual completed EE and collection sync results from that run]", output)
        self.assertNotIn("PASS: named base/deployer", output)

    def test_wrong_graph_edge_is_rejected(self):
        api = responses()
        api["success_nodes"]["first"] = []
        code, output = self.run_native(api)
        self.assertNotEqual(code, 0, output)
        self.assertIn("TASK [Require the canonical template and success ordering]", output)
        self.assertNotIn("PASS: named base/deployer", output)

    def test_repository_without_collection_content_is_rejected(self):
        api = responses()
        api["aap_check_repository_version"]["content_summary"]["present"]["ansible.collection_version"]["count"] = 0
        code, output = self.run_native(api)
        self.assertNotEqual(code, 0, output)
        self.assertIn("TASK [Require actual collection versions in the repository]", output)
        self.assertNotIn("PASS: named base/deployer", output)


if __name__ == "__main__":
    unittest.main()
