"""Exercise the native standalone entrypoint and shared-stage input contract.

Only external platform/content application is replaced with local fixture
boundaries. Actual wrapper guards, imports and both shared plays' variables run.
No AAP, EE, navigator, network access or production helper is used.
Justification: ../README.md#standalone-aap-base-configuration-tests.
"""

import copy
import io
import importlib
import tarfile
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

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
            "aap_bootstrap_job_environment": "Default execution environment",
            "vaulted_aap_installer": {"gateway_admin_password": "shared-default-canary"},
        }
        if changes:
            inputs.update(changes)
        with tempfile.TemporaryDirectory(prefix="aap-bootstrap-test-") as temporary:
            directory = Path(temporary)
            plays = directory / "source/playbooks"
            plays.mkdir(parents=True)
            bootstrap = yaml.safe_load((ROOT / "playbooks/configure-aap-from-scratch.yml").read_text())
            # Substitute only the read-only API lookup. Its real field values
            # still render; native target, local-input and mode guards run.
            lookup = next(task for task in bootstrap[0]["tasks"]
                          if "ansible.controller.execution_environment" in task)
            request = lookup.pop("ansible.controller.execution_environment")
            self.assertEqual(request["state"], "exists")
            self.assertTrue(request["validate_certs"])
            ee_marker = directory / "existing-ee"
            bootstrap[0].setdefault("vars", {})["fixture_existing_ee_request"] = request
            lookup["ansible.builtin.copy"] = {
                "content": "{{ fixture_existing_ee_request.name }}",
                "dest": str(ee_marker), "mode": "0600"}
            marker = directory / "stages"
            inventory = directory / "inventory.yml"
            hosts = inputs.pop("fixture_inventory_hosts", {
                "aap27-v99": {"aap_api_fqdn": "aap27.v99.example.invalid"}})
            inventory.write_text(yaml.safe_dump({"aap_bootstrap": {"hosts": hosts}}))
            private = directory / "private"
            if not inputs.pop("fixture_private_missing", False):
                private.mkdir()
            location = inputs.pop("fixture_vpf_inside", "external")
            secret_file = ((private if location == "private" else plays.parent)
                           if location in {"private", "public"} else directory) / "vault-password"
            secret_file.write_text("  fixture-only-vault-password \n")
            secret_file.chmod(0o600)
            if inputs.pop("fixture_vpf_symlink", False):
                link = directory / "vault-password-link"
                link.symlink_to(secret_file)
                secret_file = link
            mode = inputs.pop("fixture_vpf_mode", None)
            if mode:
                # Native Ansible already read the safe regular file at startup.
                # Change its metadata only inside this owned local fixture;
                # the production in-play guard must refuse it before the API.
                bootstrap[0]["tasks"].insert(0, {
                    "name": "Change only the owned VPF metadata after native startup",
                    "ansible.builtin.file": {"path": str(secret_file), "mode": mode}})
            (plays / "configure-aap-from-scratch.yml").write_text(yaml.safe_dump(bootstrap))
            inputs["cac_repository_path"] = str(private)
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
                        "(aap_bootstrap_image_free | default(false) | bool) == expected_image_free",
                    ]}, "no_log": True,
                }, {
                    "name": "Record only the API boundary stage order",
                    "ansible.builtin.lineinfile": {"path": str(marker), "create": True,
                                                   "line": str(index), "mode": "0600"},
                }]
                (plays / name).write_text(yaml.safe_dump([play]))
            if standalone:
                entry = plays / "configure-aap-from-scratch.yml"
                inputs.update({"expected_user": "selected-admin", "expected_password": SECRET,
                               "expected_image_free": True})
            else:
                entry = plays / "normal.yml"
                entry.write_text(yaml.safe_dump([
                    {"ansible.builtin.import_playbook": "60-aap-platform-config.yml"},
                    {"ansible.builtin.import_playbook": "70-aap-base-content-config.yml"},
                ]))
                inputs.pop("aap_base_password")
                inputs.update({"vm_name": "aap27-v99", "vm_fqdn": "aap27.v99.example.invalid",
                               "aap_base_user": "existing-admin", "expected_user": "existing-admin",
                               "expected_password": "shared-default-canary", "expected_image_free": False})
            variables = directory / "inputs.json"
            variables.write_text(json.dumps(inputs))
            variables.chmod(0o600)
            environment = dict(os.environ, ANSIBLE_NOCOLOR="1", ANSIBLE_LOCAL_TEMP=str(directory / "local"),
                               ANSIBLE_VAULT_PASSWORD_FILE=str(secret_file))
            result = subprocess.run([runner, "-i", str(inventory), str(entry), "-e", "@" + str(variables)],
                                    env=environment, capture_output=True, text=True, timeout=30)
            output = result.stdout + result.stderr
            order = marker.read_text().splitlines() if marker.exists() else []
            if result.returncode == 0 and standalone:
                self.assertEqual(ee_marker.read_text(), inputs["aap_bootstrap_job_environment"])
                self.assertTrue(private.is_dir())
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
                    actions = task.get("block", [])
                    for index, action in enumerate(actions):
                        if action.get("name") == "Write the tokens into the vault file":
                            # Successful copy models Git PUT, including its HTTP
                            # status. A failed copy still stops before this fact.
                            actions.insert(index + 1, {
                                "name": "Return HTTP success from the completed local API fixture",
                                "ansible.builtin.set_fact": {
                                    "aap_platform_vault_save": "{{ aap_platform_vault_save | combine({'status': 200}) }}"},
                                "no_log": True})
                            break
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

    def test_image_free_entrypoint_reuses_shared_stages_without_image_input_or_secret_output(self):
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

    def test_missing_or_control_plane_job_environment_stops_before_api_boundary(self):
        for value in (None, "", "control-plane-ee", "Control Plane Execution Environment"):
            with self.subTest(value=value):
                code, output, order = self.run_entrypoint({"aap_bootstrap_job_environment": value})
                self.assertNotEqual(code, 0, output)
                self.assertEqual(order, [])
                self.assertNotIn(SECRET, output)

    def test_unprotected_or_internal_vpf_and_missing_checkout_stop_before_api_boundary(self):
        changes = ({"fixture_vpf_mode": "0644"}, {"fixture_vpf_mode": "0700"},
                   {"fixture_vpf_symlink": True}, {"fixture_vpf_inside": "private"},
                   {"fixture_vpf_inside": "public"}, {"fixture_private_missing": True})
        for change in changes:
            with self.subTest(change=change):
                code, output, order = self.run_entrypoint(change)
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

    def test_conflicting_target_stops_before_api_boundary(self):
        for change in ({"vm_fqdn": "different.example.invalid"}, {"vm_name": "aap27-v98"}):
            with self.subTest(change=change):
                code, output, order = self.run_entrypoint(change)
                self.assertNotEqual(code, 0, output)
                self.assertEqual(order, [])

    def test_image_free_guards_refuse_stale_private_images_and_bindings(self):
        runner = shutil.which("ansible-playbook")
        if runner is None:
            self.skipTest("Existing native ansible-playbook is required")
        names = {"Require image-free platform data without an origin image registry",
                 "Require image-free base data without custom image definitions",
                 "Require image-free deployer bindings to use the selected existing environment"}
        guards = []
        for name in ("60-aap-platform-config.yml", "70-aap-base-content-config.yml"):
            source = yaml.safe_load((ROOT / "playbooks" / name).read_text())[0]
            guards.extend(copy.deepcopy(task) for task in source["tasks"] if task["name"] in names)
        self.assertEqual(len(guards), 3)
        valid = {"aap_bootstrap_image_free": True, "aap_bootstrap_job_environment": "vendor-ee",
                 "hub_ee_registries": [], "hub_ee_repositories": [], "controller_execution_environments": [],
                 "controller_credentials": [{"name": "existing-api"}],
                 "controller_projects": [{"default_environment": "vendor-ee"}],
                 "controller_templates": [{"execution_environment": "vendor-ee"}]}
        cases = [({}, True), ({"hub_ee_registries": [{"name": "old-origin"}]}, False),
                 ({"controller_execution_environments": [{"name": "old-custom-ee"}]}, False),
                 ({"controller_templates": [{"execution_environment": "old-custom-ee"}]}, False),
                 ({"aap_bootstrap_image_free": False,
                   "controller_execution_environments": [{"name": "normal-custom-ee"}],
                   "controller_templates": [{"execution_environment": "normal-custom-ee"}]}, True)]
        for changes, expected in cases:
            with self.subTest(changes=changes), tempfile.TemporaryDirectory(prefix="aap-image-contract-") as temporary:
                directory = Path(temporary)
                play = {"hosts": "localhost", "connection": "local", "gather_facts": False,
                        "vars": {**valid, **changes},
                        "tasks": guards + [{"ansible.builtin.debug": {"msg": "IMAGE_INPUT_CONTRACT_PASSED"}}]}
                path = directory / "fixture.yml"
                path.write_text(yaml.safe_dump([play]))
                result = subprocess.run([runner, "-i", "localhost,", str(path)],
                                        env=dict(os.environ, ANSIBLE_LOCAL_TEMP=str(directory / "local")),
                                        capture_output=True, text=True, timeout=30)
                output = result.stdout + result.stderr
                self.assertEqual(result.returncode == 0, expected, output)
                self.assertEqual("IMAGE_INPUT_CONTRACT_PASSED" in output, expected, output)

    def test_actual_private_project_first_repeat_complete_with_native_async_status(self):
        # Optional paired-source regression: only the selected plain project
        # definition is read. Python substitutes API I/O, retaining certified
        # project/main, lifecycle callbacks and native async completion checks.
        private = os.environ.get("AUTODEPLOY_TEST_PRIVATE_CHECKOUT")
        runner = shutil.which("ansible-playbook")
        if not private or not runner:
            self.skipTest("Existing native Ansible and AUTODEPLOY_TEST_PRIVATE_CHECKOUT are required")
        definition = Path(private) / "aap-content/usecase-deployer/Default/controller_projects.d/AutoDeploy.yaml"
        roots = os.environ.get("ANSIBLE_COLLECTIONS_PATH", "").split(os.pathsep)
        collection_root = next((Path(root) for root in roots if root and
                                (Path(root) / "ansible_collections/ansible/controller/plugins/modules/project.py").is_file()), None)
        if collection_root is None:
            self.skipTest("Existing certified controller collection is required")
        sys.path.insert(0, str(collection_root))
        try:
            project = importlib.import_module("ansible_collections.ansible.controller.plugins.modules.project")
        finally:
            sys.path.pop(0)
        api_class = project.ControllerAPIModule
        with tempfile.TemporaryDirectory(prefix="aap-project-repeat-") as temporary:
            directory = Path(temporary)
            variables = yaml.safe_load(definition.read_text())
            variables["aap_bootstrap_job_environment"] = "fixture-vendor-ee"
            render = {"hosts": "localhost", "connection": "local", "gather_facts": False,
                      "vars": variables, "tasks": []}
            for mode in (False, True):
                render["tasks"].append({"name": "Render actual paired project definition",
                    "ansible.builtin.copy": {"content": "{{ controller_projects[0] | to_json }}",
                                             "dest": str(directory / (str(mode) + ".json")), "mode": "0600"},
                    "vars": {"aap_bootstrap_image_free": mode}})
            path = directory / "render.yml"
            path.write_text(yaml.safe_dump([render]))
            env = dict(os.environ, ANSIBLE_LOCAL_TEMP=str(directory / "local"))
            rendered = subprocess.run([runner, "-i", "localhost,", str(path)], env=env,
                                      capture_output=True, text=True, timeout=30)
            self.assertEqual(rendered.returncode, 0, rendered.stdout + rendered.stderr)
            normal = json.loads((directory / "False.json").read_text())
            native = json.loads((directory / "True.json").read_text())
            self.assertTrue(native["wait"])
            self.assertFalse(native["update_project"])
            self.assertTrue(normal["update_project"])
            record = {}
            requests = []
            update = {"id": 9, "status": "successful", "failed": False, "elapsed": 1,
                      "started": "2026-01-01T00:00:00Z", "finished": "2026-01-01T00:00:01Z",
                      "scm_revision": "fixture-revision"}

            class Completed(Exception):
                def __init__(self, value):
                    self.value = value

            def post(endpoint, **kwargs):
                requests.append(endpoint)
                if endpoint == "projects":
                    record.update(kwargs["data"], id=1, url="/projects/1/", type="project",
                                  scm_revision="fixture-revision", summary_fields={"current_update": {"id": 9}},
                                  related={"update": "/projects/1/update/"})
                    return {"status_code": 201, "json": copy.deepcopy(record)}
                return {"status_code": 202, "json": {"url": "/project_updates/9/"}}

            def run_project(values):
                reads = []
                def factory(argument_spec):
                    module = object.__new__(api_class)
                    module.argument_spec = argument_spec
                    module.params = {key: copy.deepcopy(spec.get("default")) for key, spec in argument_spec.items()}
                    module.params.update({key: value for key, value in values.items() if key in argument_spec})
                    module.json_output = {"changed": False}
                    module.update_secrets = False
                    module.get_one = lambda *args, **kwargs: copy.deepcopy(record) or None
                    module.resolve_name_to_id = lambda *args: 1
                    module.post_endpoint = post
                    def get(endpoint):
                        reads.append(endpoint)
                        return {"json": copy.deepcopy(update)}
                    module.get_endpoint = get
                    module.exit_json = lambda **value: (_ for _ in ()).throw(Completed(value))
                    module.fail_json = lambda **value: self.fail(str(value))
                    return module
                with patch.object(project, "ControllerAPIModule", side_effect=factory), patch.object(project.time, "sleep"):
                    with self.assertRaises(Completed) as result:
                        project.main()
                return result.exception.value, reads

            initial, initial_reads = run_project(native)
            self.assertTrue(initial["changed"])
            self.assertEqual(initial_reads, ["/project_updates/9/"])
            self.assertEqual(requests, ["projects"])
            record["summary_fields"] = {}
            repeated, repeat_reads = run_project(native)
            self.assertFalse(repeated["changed"])
            self.assertEqual(repeat_reads, [])
            self.assertEqual(requests, ["projects"])
            collision, collision_reads = run_project(normal)
            self.assertEqual(collision_reads, ["/project_updates/9/"])
            self.assertEqual(requests, ["projects", "/projects/1/update/"])
            self.assertEqual(collision["finished"], update["finished"])
            cache = directory / "async"
            cache.mkdir()
            tasks = []
            for name, result in (("initial", initial), ("repeat", repeated), ("collision", collision)):
                (cache / name).write_text(json.dumps(result))
                tasks.append({"ansible.builtin.async_status": {"jid": name}, "register": name})
            tasks.append({"ansible.builtin.assert": {"that": ["initial is finished", "repeat is finished",
                "initial.changed", "not repeat.changed",
                "not (collision is finished) if ansible_version.full is version('2.19', '<') else true"]}})
            tasks.append({"ansible.builtin.debug": {"msg": "PROJECT_REPEAT_ASYNC_PASSED"}})
            path = directory / "completion.yml"
            path.write_text(yaml.safe_dump([{"hosts": "localhost", "connection": "local", "gather_facts": False,
                                             "vars": {"ansible_async_dir": str(cache)}, "tasks": tasks}]))
            completed = subprocess.run([runner, "-i", "localhost,", str(path)], env=env,
                                       capture_output=True, text=True, timeout=30)
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)
            self.assertIn("PROJECT_REPEAT_ASYNC_PASSED", completed.stdout)

    def test_shared_base_skips_image_actions_only_in_image_free_mode(self):
        runner = shutil.which("ansible-playbook")
        if runner is None:
            self.skipTest("Existing native ansible-playbook is required")
        source = yaml.safe_load((ROOT / "playbooks/70-aap-base-content-config.yml").read_text())[0]
        names = ("Sync the EE repositories from their registries", "Look up the default EE",
                 "Make it the global default EE")
        for image_free in (False, True):
            with self.subTest(image_free=image_free), tempfile.TemporaryDirectory(prefix="aap-image-mode-") as temporary:
                directory = Path(temporary)
                play = copy.deepcopy(source)
                play.pop("module_defaults", None)
                play["vars"] = {"hub_ee_repositories": [{"name": "fixture-ee", "timeout": 30}],
                                "controller_execution_environments": [{"name": "fixture-ee"}]}
                if image_free:
                    play["vars"]["aap_bootstrap_image_free"] = True
                tasks = []
                for index, name in enumerate(names):
                    task = copy.deepcopy(next(item for item in source["tasks"] if item["name"] == name))
                    action = next(key for key in task if key.startswith("ansible."))
                    del task[action]
                    task.pop("register", None)
                    task["ansible.builtin.copy"] = {"content": "executed", "dest": str(directory / str(index)),
                                                   "mode": "0600"}
                    tasks.append(task)
                play["tasks"] = tasks
                path = directory / "fixture.yml"
                path.write_text(yaml.safe_dump([play]))
                result = subprocess.run([runner, "-i", "localhost,", str(path)],
                                        env=dict(os.environ, ANSIBLE_LOCAL_TEMP=str(directory / "local")),
                                        capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual([str(index) for index in range(3) if (directory / str(index)).exists()],
                                 [] if image_free else ["0", "1", "2"])


if __name__ == "__main__":
    unittest.main()
