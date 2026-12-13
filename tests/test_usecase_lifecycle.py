"""Exercise ownership, reversal and observation outcomes without API effects."""

from copy import deepcopy
import importlib.util
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("usecase_lifecycle", ROOT / "playbooks/filter_plugins/usecase_lifecycle.py")
LIFECYCLE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(LIFECYCLE)


def initial(instance="instance-one"):
    return {"schema_version": 1, "instance_key": instance, "target": "fixture", "projects": {},
            "objects": {}, "operation": {"token": "test-claim", "action": "present", "project": "alpha", "status": "running"}}


def compile_project(description="managed", state=None):
    return LIFECYCLE.usecase_lifecycle_compile({"controller_projects": [
        {"name": "Example", "description": description}]}, state)


def observation(descriptor, exists=True, identifier="7", definition=None):
    result = {"exists": exists, "id": identifier if exists else None,
            "definition": deepcopy(definition if definition is not None else
                                   {key: value for key, value in descriptor["definition"].items() if key != "state"}) if exists else {}}
    if exists and descriptor["variable"] in LIFECYCLE.PARENTS:
        result.update({"children": [], "children_complete": True})
    return result


def outcomes(plan):
    return {item["key"]: observation(item, item["definition"].get("state") != "absent") for item in plan["verify"]}


def install(state, project="alpha", resources=None, before=None, phase="content"):
    resources = resources or compile_project(state=state)
    if before is None:
        before = {item["key"]: state["objects"][item["key"]]["managed"] if item["key"] in state["objects"]
                  else observation(item, False) for item in resources}
    plan = LIFECYCLE.usecase_lifecycle_plan(state, state["instance_key"], project, "present", resources, before, phase)
    return LIFECYCLE.usecase_lifecycle_commit(plan, outcomes(plan)), plan


def remove(state, project="alpha"):
    resources = LIFECYCLE.usecase_lifecycle_compile({}, state, project, "absent")
    before = {item["key"]: state["objects"][item["key"]]["managed"] for item in resources}
    return LIFECYCLE.usecase_lifecycle_plan(state, state["instance_key"], project, "absent", resources, before)


class LifecycleTests(unittest.TestCase):
    @staticmethod
    def runtime_policy():
        return [{"variable": variable, "identity": {"name": name, "organization": "Default"},
                 "shared_object": True, "shared_by": ["aiops_selfhealing", "future_demo", "retired_demo"]}
                for variable, name in [("controller_templates", "Install app"),
                                       ("controller_credentials", "Runtime login")]]

    def runtime_install(self, state, project, provider=False, optional_exists=False):
        variables = {"usecase_shared_resources": self.runtime_policy()}
        if provider:
            variables.update({"controller_projects": [{"name": "Installer code", "organization": "Default"}],
                "controller_credentials": [{"name": "Runtime login", "organization": "Default", "inputs": {"username": "fixture"}}],
                "controller_templates": [{"name": "Install app", "organization": "Default",
                                          "project": "Installer code", "credentials": ["Runtime login"], "playbook": "install.yml"}]})
        else:
            variables["controller_labels"] = [{"name": "Demo content", "organization": "Default"}]
        resources = LIFECYCLE.usecase_lifecycle_compile(variables, state, project=project)
        before = {item["key"]: deepcopy(state["objects"][item["key"]]["managed"]) if item["key"] in state["objects"]
                  else observation(item, bool(item.get("reference_only")) and
                                   (not item.get("optional_reference") or optional_exists)) for item in resources}
        return (*install(state, project, resources, before), resources)

    def test_code_only_consumer_before_provider_is_optional_then_activated_with_phase_keys(self):
        state, consumer, resources = self.runtime_install(initial(), "aiops_selfhealing")
        optional_keys = {item["key"] for item in resources if item.get("optional_reference")}
        self.assertEqual(len(optional_keys), 2)
        self.assertFalse(optional_keys & set(state["objects"]))
        self.assertFalse(optional_keys & set(state["projects"]["aiops_selfhealing"]["phases"]["content"]["resources"]))
        self.assertEqual([item["variable"] for item in consumer["apply"]], ["controller_labels"])
        before_provider = deepcopy(state)
        state, provider, _resources = self.runtime_install(state, "ccng", provider=True)
        self.assertEqual(provider["pending_state"]["projects"], before_provider["projects"])
        for key in optional_keys:
            self.assertEqual(state["objects"][key]["shared_by"], ["aiops_selfhealing", "ccng"])
            self.assertIn(key, state["projects"]["aiops_selfhealing"]["phases"]["content"]["resources"])
        code = next(record for record in state["objects"].values() if record["descriptor"]["variable"] == "controller_projects")
        self.assertEqual(code["shared_by"], ["aiops_selfhealing", "ccng"])
        release_provider = remove(state, "ccng")
        self.assertEqual(release_provider["apply"], [])
        state = LIFECYCLE.usecase_lifecycle_commit(release_provider, outcomes(release_provider))
        release_last = remove(state, "aiops_selfhealing")
        deleted = {item["variable"] for item in release_last["apply"] if item["definition"].get("state") == "absent"}
        self.assertTrue({"controller_projects", "controller_templates", "controller_credentials"} <= deleted)
        for item in release_last["apply"]:
            self.assertTrue(item["definition"].get("name"))
        state = LIFECYCLE.usecase_lifecycle_commit(release_last, outcomes(release_last))
        self.assertEqual(state["objects"], {})

    def test_provider_first_adds_selected_code_only_consumer_and_releases_it_cleanly(self):
        state, _plan, _resources = self.runtime_install(initial(), "ccng", provider=True)
        self.assertTrue(all(record["shared_by"] == ["ccng"] for record in state["objects"].values()))
        state, consumer, resources = self.runtime_install(state, "aiops_selfhealing")
        self.assertEqual([item["variable"] for item in consumer["apply"]], ["controller_labels"])
        optional_keys = {item["key"] for item in resources if item.get("optional_reference")}
        self.assertEqual(len(optional_keys), 2)
        for key in optional_keys:
            self.assertEqual(state["objects"][key]["shared_by"], ["aiops_selfhealing", "ccng"])
        first = remove(state, "aiops_selfhealing")
        self.assertEqual([item["variable"] for item in first["apply"]], ["controller_labels"])
        state = LIFECYCLE.usecase_lifecycle_commit(first, outcomes(first))
        self.assertTrue(all(record["shared_by"] == ["ccng"] for record in state["objects"].values()))
        last = remove(state, "ccng")
        self.assertTrue(all(item["definition"].get("state") == "absent" for item in last["apply"]))

    def test_future_absent_and_other_instance_consumers_are_not_activated(self):
        state = initial()
        state["projects"]["retired_demo"] = {"status": "absent", "phases": {}}
        state, _plan, _resources = self.runtime_install(state, "ccng", provider=True)
        self.assertTrue(all(record["shared_by"] == ["ccng"] for record in state["objects"].values()))
        self.assertNotIn("future_demo", state["projects"])
        self.assertEqual(state["projects"]["retired_demo"], {"status": "absent", "phases": {}})
        other, _plan, _resources = self.runtime_install(initial("instance-two"), "ccng", provider=True)
        self.assertTrue(all(record["shared_by"] == ["ccng"] for record in other["objects"].values()))

    def test_optional_existing_runtime_reference_never_writes_or_deletes_preexisting_objects(self):
        state, plan, resources = self.runtime_install(initial(), "aiops_selfhealing", optional_exists=True)
        self.assertEqual([item["variable"] for item in plan["apply"]], ["controller_labels"])
        removal = remove(state, "aiops_selfhealing")
        self.assertEqual([item["variable"] for item in removal["apply"]], ["controller_labels"])
        missing = {item["key"]: deepcopy(state["objects"][item["key"]]["managed"]) for item in resources}
        optional = next(item for item in resources if item.get("optional_reference"))
        missing[optional["key"]] = observation(optional, False)
        with self.assertRaisesRegex(LIFECYCLE.LifecycleError, "reference"):
            LIFECYCLE.usecase_lifecycle_plan(state, state["instance_key"], "aiops_selfhealing", "present", resources, missing)

    def test_code_only_opaque_credential_reference_preserves_secret_version_guard(self):
        policy = [{"variable": "controller_credentials", "identity": {"name": "Runtime login"},
                   "shared_object": True, "shared_by": ["aiops_selfhealing"]}]
        resource = LIFECYCLE.usecase_lifecycle_compile({"controller_credentials": [{"name": "Runtime login",
            "inputs": {"username": "fixture", "password": "synthetic-only"}}],
            "usecase_shared_resources": policy}, initial(), project="ccng")[0]
        plan = LIFECYCLE.usecase_lifecycle_plan(initial(), "instance-one", "ccng", "present", [resource],
                                              {resource["key"]: observation(resource, False)})
        raw = {"id": 7, "name": "Runtime login", "modified": "2026-01-01T00:00:00Z",
               "inputs": {"username": "fixture", "password": "$encrypted$"}}
        captured = LIFECYCLE.usecase_lifecycle_observe(plan["verify"][0], [raw])
        state = LIFECYCLE.usecase_lifecycle_commit(plan, {resource["key"]: captured})
        references = LIFECYCLE.usecase_lifecycle_compile({"usecase_shared_resources": policy}, state, project="aiops_selfhealing")
        self.assertTrue(references[0]["preserve_opaque_reference"])
        consumer = LIFECYCLE.usecase_lifecycle_plan(state, "instance-one", "aiops_selfhealing", "present", references,
                                                 {resource["key"]: captured})
        self.assertEqual(consumer["apply"], [])
        state = LIFECYCLE.usecase_lifecycle_commit(consumer, {resource["key"]: captured})
        release = remove(state, "aiops_selfhealing")
        self.assertEqual(release["apply"], [])
        state = LIFECYCLE.usecase_lifecycle_commit(release, {resource["key"]: captured})
        raw["modified"] = "2026-01-02T00:00:00Z"
        changed = LIFECYCLE.usecase_lifecycle_observe(state["objects"][resource["key"]]["descriptor"], [raw])
        with self.assertRaisesRegex(LIFECYCLE.LifecycleError, "modification version"):
            LIFECYCLE.usecase_lifecycle_plan(state, "instance-one", "ccng", "absent",
                LIFECYCLE.usecase_lifecycle_compile({}, state, "ccng", "absent"), {resource["key"]: changed})

    def test_created_object_is_deleted_only_after_complete_verified_removal(self):
        original = initial()
        state, present = install(original)
        self.assertEqual(present["pending_state"]["projects"], {})
        self.assertEqual(original, initial())
        absent = remove(state)
        self.assertEqual(absent["apply"][0]["definition"]["state"], "absent")
        self.assertEqual(absent["pending_state"]["objects"], state["objects"])
        result = LIFECYCLE.usecase_lifecycle_commit(absent, outcomes(absent))
        self.assertEqual(result["objects"], {})
        self.assertEqual(result["projects"]["alpha"], {"status": "absent", "phases": {}})
        self.assertEqual(remove(result)["apply"], [])
        self.assertEqual(result["operation"], original["operation"])

    def test_unknown_removal_is_not_assumed_already_absent(self):
        with self.assertRaisesRegex(LIFECYCLE.LifecycleError, "provenance"):
            remove(initial())

    def test_preexisting_fields_are_restored_in_place(self):
        resources = compile_project()
        before_definition = {"name": "Example", "organization": "Default", "description": "original"}
        before = {resources[0]["key"]: observation(resources[0], definition=before_definition)}
        state, _ = install(initial(), resources=resources, before=before)
        plan = remove(state)
        self.assertEqual(plan["apply"][0]["definition"]["description"], "original")
        self.assertEqual(plan["apply"][0]["definition"]["state"], "present")
        result = LIFECYCLE.usecase_lifecycle_commit(plan, outcomes(plan))
        self.assertEqual(result["objects"], {})

    def test_two_consumers_keep_object_until_last_consumer_is_removed(self):
        state, _ = install(initial())
        state, _ = install(state, "beta")
        key = next(iter(state["objects"]))
        self.assertEqual(state["objects"][key]["shared_by"], ["alpha", "beta"])
        first = remove(state)
        self.assertEqual(first["apply"][0]["definition"]["state"], "present")
        state = LIFECYCLE.usecase_lifecycle_commit(first, outcomes(first))
        self.assertEqual(state["objects"][key]["shared_by"], ["beta"])
        self.assertEqual(remove(state, "beta")["apply"][0]["definition"]["state"], "absent")

    def test_instances_are_isolated_and_wrong_instance_is_rejected(self):
        first, _ = install(initial())
        second, _ = install(initial("instance-two"))
        key = next(iter(first["objects"]))
        second["objects"][key]["managed"]["id"] = "99"
        self.assertEqual(first["objects"][key]["managed"]["id"], "7")
        with self.assertRaisesRegex(LIFECYCLE.LifecycleError, "another instance"):
            LIFECYCLE.usecase_lifecycle_plan(first, "instance-two", "alpha", "present", [], {})

    def test_phase_install_does_not_erase_prior_phase(self):
        resources = LIFECYCLE.usecase_lifecycle_compile({"gateway_settings": {"FEATURE": True}})
        before = {resources[0]["key"]: {"exists": True, "id": resources[0]["endpoint"], "definition": {"settings": {"FEATURE": False}}}}
        plan = LIFECYCLE.usecase_lifecycle_plan(initial(), "instance-one", "alpha", "present", resources, before, "config")
        after = {resources[0]["key"]: {"exists": True, "id": resources[0]["endpoint"], "definition": {"settings": {"FEATURE": True}}}}
        state = LIFECYCLE.usecase_lifecycle_commit(plan, after)
        state, _ = install(state)
        self.assertEqual(set(state["projects"]["alpha"]["phases"]), {"config", "content"})
        removal = remove(state)
        self.assertEqual(len(removal["apply"]), 2)
        setting = next(item for item in removal["apply"] if item["singleton"])
        self.assertFalse(setting["definition"]["settings"]["FEATURE"])

    def test_changed_identity_or_fields_blocks_removal(self):
        state, _ = install(initial())
        resources = LIFECYCLE.usecase_lifecycle_compile({}, state, "alpha", "absent")
        key = resources[0]["key"]
        for field in ("id", "description"):
            current = deepcopy(state["objects"][key]["managed"])
            if field == "id":
                current["id"] = "different-object"
            else:
                current["definition"][field] = "later manual change"
            with self.assertRaises(LIFECYCLE.LifecycleError):
                LIFECYCLE.usecase_lifecycle_plan(state, "instance-one", "alpha", "absent", resources, {key: current})

    def test_partial_failure_does_not_release_membership_or_commit_success(self):
        state, _ = install(initial())
        plan = remove(state)
        with self.assertRaisesRegex(LIFECYCLE.LifecycleError, "still exists"):
            LIFECYCLE.usecase_lifecycle_commit(plan, {key: value["managed"] for key, value in state["objects"].items()})
        self.assertEqual(plan["pending_state"]["objects"], state["objects"])
        with self.assertRaisesRegex(LIFECYCLE.LifecycleError, "unfinished"):
            LIFECYCLE.usecase_lifecycle_plan(plan["pending_state"], "instance-one", "alpha", "present", [], {})

    def test_ambiguous_missing_or_unproven_existing_observation_fails(self):
        descriptor = next(item for item in LIFECYCLE.usecase_lifecycle_compile({"controller_projects": [
            {"name": "Example", "organization": "Default", "description": "managed"}]}) if item["variable"] == "controller_projects")
        api = {"id": 7, "name": "Example", "description": "old", "summary_fields": {"organization": {"name": "Default"}}}
        with self.assertRaisesRegex(LIFECYCLE.LifecycleError, "Ambiguous"):
            LIFECYCLE.usecase_lifecycle_observe(descriptor, [api, api])
        with self.assertRaisesRegex(LIFECYCLE.LifecycleError, "Missing observation"):
            LIFECYCLE.usecase_lifecycle_plan(initial(), "instance-one", "alpha", "present", [descriptor], {})
        api["summary_fields"]["organization"]["name"] = "Other"
        with self.assertRaisesRegex(LIFECYCLE.LifecycleError, "scoped identity"):
            LIFECYCLE.usecase_lifecycle_observe(descriptor, api)

    def test_prior_masked_secret_is_not_a_reversible_baseline(self):
        descriptor = LIFECYCLE.usecase_lifecycle_compile({"controller_credentials": [{"name": "Example", "inputs": {"password": "new-value"}}]})[0]
        captured = LIFECYCLE.usecase_lifecycle_observe(descriptor, [{"id": 7, "name": "Example", "inputs": {"password": "$encrypted$"}}])
        with self.assertRaisesRegex(LIFECYCLE.LifecycleError, "Prior secret"):
            LIFECYCLE.usecase_lifecycle_plan(initial(), "instance-one", "alpha", "present", [descriptor], {descriptor["key"]: captured})

    def test_expanded_graph_preserves_old_nodes_and_does_not_evaluate_jinja(self):
        descriptor = next(item for item in LIFECYCLE.usecase_lifecycle_compile({"controller_templates": [{"name": "New"}], "controller_workflows": [{"name": "Flow", "description": "new", "simplified_workflow_nodes": [{"identifier": "new", "unified_job_template": "New"}]}]}) if item["variable"] == "controller_workflows")
        api = {"id": 7, "name": "Flow", "description": "old", "lifecycle_definition": {
            "simplified_workflow_nodes": [{"identifier": "old", "unified_job_template": "Old", "extra_data": {"literal": "{% raw %}{{ keep_literal }}{% endraw %}"}}]}}
        captured = LIFECYCLE.usecase_lifecycle_observe(descriptor, [api])
        node = captured["definition"]["simplified_workflow_nodes"][0]
        self.assertEqual(node["identifier"], "old")
        self.assertEqual(node["extra_data"]["literal"], "{{ keep_literal }}")

    def test_raw_api_scalar_preserves_literal_raw_template_markers(self):
        descriptor = compile_project()[0]
        literal = "literal {% raw %}{{ keep_literal }}{% endraw %}"
        captured = LIFECYCLE.usecase_lifecycle_observe(descriptor, [{"id": 7, "name": "Example", "description": literal}])
        self.assertEqual(captured["definition"]["description"], literal)

    def test_base_shared_metadata_preserves_object(self):
        variables = {"controller_projects": [{"name": "Example", "description": "managed"}],
                     "usecase_shared_resources": [{"variable": "controller_projects", "identity": {"name": "Example"}, "shared_object": True, "shared_by": ["base"]}]}
        resources = LIFECYCLE.usecase_lifecycle_compile(variables)
        before = {resources[0]["key"]: observation(resources[0])}
        state, _ = install(initial(), resources=resources, before=before)
        plan = remove(state)
        self.assertEqual(plan["verify"][0]["definition"]["state"], "present")
        self.assertEqual(plan["apply"], [])
        self.assertEqual(plan["result_state"]["objects"][resources[0]["key"]]["shared_by"], ["base"])

    def test_conflicting_shared_values_fail_before_mutation(self):
        state, _ = install(initial())
        with self.assertRaisesRegex(LIFECYCLE.LifecycleError, "Incompatible shared"):
            install(state, "beta", compile_project("incompatible", state))

    def test_hub_union_and_pin_conflict(self):
        base = {"collections": [{"name": "ansible.controller", "version": "4.8.11"}]}
        shared = {"collections": ["community.general", {"name": "ansible.controller", "version": "4.8.11"}]}
        result = LIFECYCLE.usecase_lifecycle_hub_requirements(base, [shared, shared])
        self.assertEqual([item["name"] for item in result["collections"]], ["ansible.controller", "community.general"])
        with self.assertRaisesRegex(LIFECYCLE.LifecycleError, "Incompatible Hub"):
            LIFECYCLE.usecase_lifecycle_hub_requirements(base, [{"collections": [{"name": "ansible.controller", "version": "other"}]}])

    def test_hub_native_flow_maps_and_settings_variable_shapes(self):
        descriptors = LIFECYCLE.usecase_lifecycle_compile({"hub_collection_remotes": [{"name": "rh-certified", "url": "https://example.invalid/", "requirements": ['{"name":"example.content","version":"1.0.0"}']}], "gateway_settings": {"FLAG": False}, "controller_settings": [{"settings": {"OTHER": None}}]})
        variables = LIFECYCLE.usecase_lifecycle_variables(descriptors)
        self.assertEqual(variables["gateway_settings"], {"FLAG": False})
        self.assertEqual(variables["controller_settings"], [{"settings": {"OTHER": None}}])
        self.assertIn('"version": "1.0.0"', variables["hub_collection_remotes"][0]["requirements"][0])

    def test_unknown_managed_kind_is_rejected(self):
        with self.assertRaisesRegex(LIFECYCLE.LifecycleError, "Unsupported CoP"):
            LIFECYCLE.usecase_lifecycle_compile({"controller_unknown_objects": []})

    def test_absence_tombstone_does_not_create_an_already_absent_object(self):
        resources = LIFECYCLE.usecase_lifecycle_compile({"controller_projects": [{"name": "Retired", "state": "absent"}]})
        before = {resources[0]["key"]: observation(resources[0], False)}
        state, plan = install(initial(), resources=resources, before=before)
        self.assertEqual(plan["verify"][0]["definition"]["state"], "absent")
        self.assertEqual(plan["apply"], [])
        self.assertFalse(state["objects"][resources[0]["key"]]["managed"]["exists"])
        self.assertEqual(remove(state)["verify"][0]["definition"]["state"], "absent")
        self.assertEqual(remove(state)["apply"], [])

    def test_existing_tombstone_requires_full_capture_then_restores_prior_object(self):
        descriptor = LIFECYCLE.usecase_lifecycle_compile({"controller_projects": [{"name": "Retired", "state": "absent"}]})[0]
        raw = {"id": 7, "name": "Retired", "description": "original", "scm_type": "git", "scm_url": "https://example.invalid/repo",
               "lifecycle_children": [], "lifecycle_children_complete": True}
        with self.assertRaisesRegex(LIFECYCLE.LifecycleError, "complete native"):
            LIFECYCLE.usecase_lifecycle_observe(descriptor, [raw])
        raw["lifecycle_capture_complete"] = True
        raw["lifecycle_definition"] = {key: value for key, value in raw.items() if key not in ("id", "lifecycle_capture_complete", "lifecycle_children", "lifecycle_children_complete")}
        before = LIFECYCLE.usecase_lifecycle_observe(descriptor, [raw])
        state, _ = install(initial(), resources=[descriptor], before={descriptor["key"]: before})
        reversal = remove(state)
        self.assertEqual(reversal["apply"][0]["definition"]["scm_url"], raw["scm_url"])
        self.assertEqual(reversal["apply"][0]["definition"]["state"], "present")
        restored = outcomes(reversal)
        restored[descriptor["key"]]["id"] = "new-restored-id"
        LIFECYCLE.usecase_lifecycle_commit(reversal, restored)

    def test_shared_present_and_absent_intents_conflict(self):
        state, _ = install(initial())
        descriptors = LIFECYCLE.usecase_lifecycle_compile({"controller_projects": [{"name": "Example", "state": "absent"}]}, state)
        with self.assertRaisesRegex(LIFECYCLE.LifecycleError, "requires presence"):
            install(state, "beta", descriptors)

    def test_late_step_edits_and_replacement_are_blocked(self):
        state, _ = install(initial())
        plan = remove(state)
        descriptor = plan["apply"][0]
        before = deepcopy(plan["preconditions"])
        self.assertTrue(LIFECYCLE.usecase_lifecycle_validate_step(plan, descriptor, before))
        edited = deepcopy(before)
        edited[descriptor["key"]]["definition"]["description"] = "late edit"
        with self.assertRaises(LIFECYCLE.LifecycleError):
            LIFECYCLE.usecase_lifecycle_validate_step(plan, descriptor, edited)
        replaced = deepcopy(before)
        replaced[descriptor["key"]]["id"] = "different-id"
        with self.assertRaises(LIFECYCLE.LifecycleError):
            LIFECYCLE.usecase_lifecycle_validate_step(plan, descriptor, replaced)
        self.assertTrue(LIFECYCLE.usecase_lifecycle_validate_step(plan, descriptor, outcomes(plan)))

    def test_present_repeat_needs_existing_id_or_verified_creation_receipt(self):
        resources = compile_project()
        plan = LIFECYCLE.usecase_lifecycle_plan(initial(), "instance-one", "alpha", "present", resources,
                                              {resources[0]["key"]: observation(resources[0], False)})
        after = outcomes(plan)
        with self.assertRaisesRegex(LIFECYCLE.LifecycleError, "verified step receipt"):
            LIFECYCLE.usecase_lifecycle_validate_step(plan, plan["apply"][0], after)
        plan["step_receipts"] = {resources[0]["key"]: {"id": "7"}}
        self.assertTrue(LIFECYCLE.usecase_lifecycle_validate_step(plan, plan["apply"][0], after))

    def test_goal_validation_does_not_accept_precondition_or_masked_fields(self):
        state, present = install(initial())
        descriptor = present["apply"][0]
        self.assertTrue(LIFECYCLE.usecase_lifecycle_validate_result(descriptor, outcomes(present)))
        wrong = outcomes(present)
        wrong[descriptor["key"]]["definition"]["description"] = "old"
        with self.assertRaisesRegex(LIFECYCLE.LifecycleError, "different managed"):
            LIFECYCLE.usecase_lifecycle_validate_result(descriptor, wrong)
        masked = outcomes(present)
        masked[descriptor["key"]]["definition"]["description"] = LIFECYCLE.MASKED
        with self.assertRaisesRegex(LIFECYCLE.LifecycleError, "Masked"):
            LIFECYCLE.usecase_lifecycle_validate_result(descriptor, masked)
        absent = remove(state)
        with self.assertRaisesRegex(LIFECYCLE.LifecycleError, "still exists"):
            LIFECYCLE.usecase_lifecycle_validate_result(absent["apply"][0], outcomes(present))

    def test_whole_managed_mapping_detects_later_extra_keys(self):
        descriptor = LIFECYCLE.usecase_lifecycle_compile({"controller_inventories": [{"name": "Hosts", "variables": {"flag": True}}]})[0]
        raw = {"id": 7, "name": "Hosts", "variables": "flag: true\nmanual: keep\n"}
        before = LIFECYCLE.usecase_lifecycle_observe(descriptor, [raw])
        self.assertEqual(before["definition"]["variables"]["manual"], "keep")

    def test_runtime_controls_are_applied_but_not_looked_up_as_fields(self):
        descriptors = LIFECYCLE.usecase_lifecycle_compile({"controller_projects": [{"name": "Example", "timeout": "0", "wait": True, "update_project": True}]})
        self.assertNotIn("wait", descriptors[0]["managed_fields"])
        self.assertEqual(descriptors[0]["definition"]["timeout"], 0)
        _, plan = install(initial(), resources=descriptors)
        self.assertTrue(plan["apply"][0]["definition"]["wait"])
        self.assertTrue(plan["apply"][0]["definition"]["update_project"])

    def test_created_secret_is_opaque_and_later_modified_version_blocks_removal(self):
        resource = LIFECYCLE.usecase_lifecycle_compile({"controller_credentials": [{"name": "Owned", "inputs": {"username": "demo", "password": "synthetic-only"}}]})[0]
        plan = LIFECYCLE.usecase_lifecycle_plan(initial(), "instance-one", "alpha", "present", [resource],
                                              {resource["key"]: observation(resource, False)})
        raw = {"id": 7, "name": "Owned", "modified": "2026-01-01T00:00:00Z", "inputs": {"username": "demo", "password": "$encrypted$"}}
        after = LIFECYCLE.usecase_lifecycle_observe(plan["verify"][0], [raw])
        self.assertTrue(LIFECYCLE.usecase_lifecycle_validate_result(plan["verify"][0], {resource["key"]: after}))
        state = LIFECYCLE.usecase_lifecycle_commit(plan, {resource["key"]: after})
        saved = state["objects"][resource["key"]]["managed"]
        self.assertEqual(saved["definition"]["inputs"]["password"], LIFECYCLE.MASKED)
        self.assertEqual(saved["version"], raw["modified"])
        raw["modified"] = "2026-01-02T00:00:00Z"
        changed = LIFECYCLE.usecase_lifecycle_observe(state["objects"][resource["key"]]["descriptor"], [raw])
        resources = LIFECYCLE.usecase_lifecycle_compile({}, state, "alpha", "absent")
        with self.assertRaisesRegex(LIFECYCLE.LifecycleError, "modification version"):
            LIFECYCLE.usecase_lifecycle_plan(state, "instance-one", "alpha", "absent", resources, {resource["key"]: changed})

    def test_base_shared_secret_is_a_reference_without_native_writes(self):
        variables = {"controller_credentials": [{"name": "Base SSH", "inputs": {"username": "demo", "password": "synthetic-only"}}],
                     "usecase_shared_resources": [{"variable": "controller_credentials", "identity": {"name": "Base SSH"}, "shared_object": True, "shared_by": ["base"]}]}
        resource = LIFECYCLE.usecase_lifecycle_compile(variables)[0]
        raw = {"id": 7, "name": "Base SSH", "inputs": {"username": "demo", "password": "$encrypted$"}}
        captured = LIFECYCLE.usecase_lifecycle_observe(resource, [raw])
        self.assertNotIn("password", captured["definition"]["inputs"])
        plan = LIFECYCLE.usecase_lifecycle_plan(initial(), "instance-one", "alpha", "present", [resource], {resource["key"]: captured})
        self.assertEqual(plan["apply"], [])
        self.assertEqual(LIFECYCLE.usecase_lifecycle_variables(plan["verify"]), {})
        state = LIFECYCLE.usecase_lifecycle_commit(plan, {resource["key"]: captured})
        self.assertEqual(state["objects"][resource["key"]]["shared_by"], ["alpha", "base"])

    def test_reference_only_consumer_retains_resource_declared_by_another_project(self):
        resources = LIFECYCLE.usecase_lifecycle_compile({"controller_execution_environments": [{"name": "Shared EE", "image": "registry.invalid/example@sha256:fixture"}]})
        state, _ = install(initial(), "alpha", resources)
        beta_resources = LIFECYCLE.usecase_lifecycle_compile({"controller_templates": [{"name": "Beta job", "execution_environment": "Shared EE"}]}, state)
        state, beta = install(state, "beta", beta_resources)
        ee_key = resources[0]["key"]
        self.assertEqual(state["objects"][ee_key]["shared_by"], ["alpha", "beta"])
        self.assertEqual([item["variable"] for item in beta["apply"]], ["controller_templates"])
        alpha_remove = remove(state)
        self.assertEqual(alpha_remove["apply"], [])
        state = LIFECYCLE.usecase_lifecycle_commit(alpha_remove, outcomes(alpha_remove))
        self.assertEqual(state["objects"][ee_key]["shared_by"], ["beta"])
        beta_remove = remove(state, "beta")
        self.assertEqual([item["variable"] for item in beta_remove["apply"]], ["controller_templates", "controller_execution_environments"])
        self.assertTrue(all(item["definition"]["state"] == "absent" for item in beta_remove["apply"]))

    def test_children_evidence_is_preserved_outside_module_definition(self):
        descriptor = LIFECYCLE.usecase_lifecycle_compile({"controller_inventories": [{"name": "Hosts"}]})[0]
        raw = {"id": 7, "name": "Hosts", "lifecycle_children": [{"kind": "host", "id": 9}], "lifecycle_children_complete": True}
        captured = LIFECYCLE.usecase_lifecycle_observe(descriptor, [raw])
        self.assertEqual(captured["children"], raw["lifecycle_children"])
        self.assertTrue(captured["children_complete"])
        self.assertEqual(captured["definition"], {"name": "Hosts"})

    def test_parent_deletion_refuses_runtime_added_or_modified_host(self):
        resource = LIFECYCLE.usecase_lifecycle_compile({"controller_inventories": [{"name": "Owned hosts"}]})[0]
        plan = LIFECYCLE.usecase_lifecycle_plan(initial(), "instance-one", "alpha", "present", [resource],
                                              {resource["key"]: observation(resource, False)})
        raw = {"id": 7, "name": "Owned hosts", "lifecycle_children_complete": True,
               "lifecycle_children": [{"kind": "controller_hosts", "id": 9, "modified": "version-one"}]}
        after = LIFECYCLE.usecase_lifecycle_observe(plan["verify"][0], [raw])
        state = LIFECYCLE.usecase_lifecycle_commit(plan, {resource["key"]: after})
        resources = LIFECYCLE.usecase_lifecycle_compile({}, state, "alpha", "absent")
        for children in [[{"kind": "controller_hosts", "id": 9, "modified": "version-one"},
                          {"kind": "controller_hosts", "id": 10, "modified": "version-two"}],
                         [{"kind": "controller_hosts", "id": 9, "modified": "version-two"}]]:
            raw["lifecycle_children"] = children
            current = LIFECYCLE.usecase_lifecycle_observe(resources[0], [raw])
            with self.assertRaises(LIFECYCLE.LifecycleError):
                LIFECYCLE.usecase_lifecycle_plan(state, "instance-one", "alpha", "absent", resources, {resource["key"]: current})
        raw["lifecycle_children"] = [{"kind": "controller_hosts", "id": 9, "modified": "version-one"}]
        current = LIFECYCLE.usecase_lifecycle_observe(resources[0], [raw])
        removal = LIFECYCLE.usecase_lifecycle_plan(state, "instance-one", "alpha", "absent", resources, {resource["key"]: current})
        self.assertTrue(LIFECYCLE.usecase_lifecycle_validate_step(removal, removal["apply"][0], {resource["key"]: current}))
        shrunk = deepcopy(current)
        shrunk["children"] = []
        self.assertTrue(LIFECYCLE.usecase_lifecycle_validate_step(removal, removal["apply"][0], {resource["key"]: shrunk}))

    def test_shared_remote_unions_requirements_without_writing_opaque_auth(self):
        metadata = [{"variable": "hub_collection_remotes", "identity": {"name": "rh-certified"}, "shared_object": True, "shared_by": ["base"]}]

        def declaration(name, state=None):
            return LIFECYCLE.usecase_lifecycle_compile({"hub_collection_remotes": [{"name": "rh-certified", "url": "https://example.invalid/", "token": "synthetic-base-token", "requirements": [{"name": name}]}], "usecase_shared_resources": metadata}, state)

        alpha = declaration("example.alpha")
        key = alpha[0]["key"]
        raw = {"pulp_href": "/remotes/fixture/", "name": "rh-certified", "url": "https://example.invalid/", "token": "$encrypted$", "pulp_last_updated": "version-zero", "requirements_file": "collections: []"}
        before = LIFECYCLE.usecase_lifecycle_observe(alpha[0], [raw])
        plan = LIFECYCLE.usecase_lifecycle_plan(initial(), "instance-one", "alpha", "present", alpha, {key: before})
        self.assertNotIn("token", plan["apply"][0]["definition"])
        raw.update({"pulp_last_updated": "version-one", "requirements_file": "collections:\n- name: example.alpha\n"})
        after = LIFECYCLE.usecase_lifecycle_observe(plan["verify"][0], [raw])
        state = LIFECYCLE.usecase_lifecycle_commit(plan, {key: after})
        beta = declaration("example.beta", state)
        plan = LIFECYCLE.usecase_lifecycle_plan(state, "instance-one", "beta", "present", beta, {key: after})
        self.assertEqual([item["name"] for item in plan["apply"][0]["definition"]["requirements"]], ["example.alpha", "example.beta"])
        raw.update({"pulp_last_updated": "version-two", "requirements_file": "collections:\n- name: example.alpha\n- name: example.beta\n"})
        after = LIFECYCLE.usecase_lifecycle_observe(plan["verify"][0], [raw])
        state = LIFECYCLE.usecase_lifecycle_commit(plan, {key: after})
        removal = remove(state)
        self.assertNotIn("token", removal["apply"][0]["definition"])
        self.assertEqual(removal["apply"][0]["definition"]["requirements"], [{"name": "example.beta"}])
        raw.update({"pulp_last_updated": "version-three", "requirements_file": "collections:\n- name: example.beta\n"})
        after = LIFECYCLE.usecase_lifecycle_observe(removal["verify"][0], [raw])
        state = LIFECYCLE.usecase_lifecycle_commit(removal, {key: after})
        beta_removal = remove(state, "beta")
        self.assertEqual(beta_removal["apply"][0]["definition"]["requirements"], [])
        self.assertNotIn("token", beta_removal["apply"][0]["definition"])

    def test_workflow_node_records_consumer_of_a_tracked_template(self):
        templates = LIFECYCLE.usecase_lifecycle_compile({"controller_templates": [{"name": "Owned job", "description": "alpha"}]})
        state, _ = install(initial(), "alpha", templates)
        workflow = {"name": "Beta flow", "simplified_workflow_nodes": [{"identifier": "run", "unified_job_template": "Owned job"}]}
        resources = LIFECYCLE.usecase_lifecycle_compile({"controller_workflows": [workflow]}, state)
        state, _ = install(state, "beta", resources)
        self.assertEqual(state["objects"][templates[0]["key"]]["shared_by"], ["alpha", "beta"])
        self.assertEqual(remove(state)["apply"], [])
        with self.assertRaisesRegex(LIFECYCLE.LifecycleError, "unambiguous declared"):
            LIFECYCLE.usecase_lifecycle_compile({"controller_workflows": [workflow]})

    def test_workflow_reference_retains_saved_transitive_runtime(self):
        resources = LIFECYCLE.usecase_lifecycle_compile({"controller_execution_environments": [{"name": "Runtime", "image": "registry.invalid/example:fixture"}],
            "controller_projects": [{"name": "Code"}], "controller_templates": [{"name": "Owned job", "project": "Code", "execution_environment": "Runtime"}]})
        state, _ = install(initial(), "alpha", resources)
        workflow = {"name": "Beta flow", "simplified_workflow_nodes": [{"identifier": "run", "unified_job_template": "Owned job"}]}
        resources = LIFECYCLE.usecase_lifecycle_compile({"controller_workflows": [workflow]}, state)
        self.assertEqual({item["variable"] for item in resources}, {"controller_workflows", "controller_templates", "controller_projects", "controller_execution_environments"})
        state, _ = install(state, "beta", resources)
        self.assertEqual(remove(state)["apply"], [])

    def test_explicit_shared_template_metadata_resolves_base_workflow_node(self):
        resources = LIFECYCLE.usecase_lifecycle_compile({"controller_workflows": [{"name": "Flow", "simplified_workflow_nodes": [{"identifier": "stop", "unified_job_template": "Base shutdown", "lookup_organization": "Default"}]}],
            "usecase_shared_resources": [{"variable": "controller_templates", "identity": {"name": "Base shutdown", "organization": "Default"}, "shared_object": True, "shared_by": ["base"]}]})
        base = next(item for item in resources if item["variable"] == "controller_templates")
        self.assertTrue(base["reference_only"])
        self.assertEqual(base["declared_shared_by"], ["base"])

    def test_role_assignment_composite_splits_targets_and_normalizes_named_identity(self):
        variables = {"gateway_role_team_assignments": [{"team": "Builders", "role_definition": "Reader", "assignment_objects": [
            {"name": "First", "type": "awx.project", "organization": "Default"}, {"name": "Second", "type": "awx.project", "organization": "Default"}]}]}
        resources = LIFECYCLE.usecase_lifecycle_compile(variables)
        assignments = [item for item in resources if item.get("composite") == "gateway_role_assignment"]
        self.assertEqual(len(assignments), 2)
        descriptor = assignments[0]
        self.assertIsNone(descriptor["query"])
        self.assertEqual(descriptor["selectors"]["actor"]["query"], {"name": "Builders"})
        self.assertEqual(descriptor["selectors"]["target"]["query"]["organization__name"], "Default")
        raw = {"id": 71, "team": 1, "role_definition": 2, "object_id": 3,
               "lifecycle_definition": descriptor["definition"]}
        observed = LIFECYCLE.usecase_lifecycle_observe(descriptor, [raw])
        self.assertEqual(observed["definition"]["team"], "Builders")
        self.assertEqual(observed["definition"]["role_definition"], "Reader")
        self.assertEqual(observed["definition"]["assignment_objects"], descriptor["definition"]["assignment_objects"])
        self.assertEqual(len(LIFECYCLE.usecase_lifecycle_variables(assignments)["gateway_role_team_assignments"]), 2)

    def test_galaxy_association_is_separate_and_restores_original_priority(self):
        resources = LIFECYCLE.usecase_lifecycle_compile({"aap_organizations": [{"name": "Scoped", "galaxy_credentials": ["First", "Third"]}]})
        association = next(item for item in resources if item.get("composite") == "organization_galaxy_credentials")
        before = {item["key"]: observation(item) for item in resources}
        before[association["key"]] = observation(association, identifier="22", definition={"name": "Scoped", "galaxy_credentials": ["Second", "First"]})
        plan = LIFECYCLE.usecase_lifecycle_plan(initial(), "instance-one", "alpha", "present", resources, before)
        action = next(item for item in plan["apply"] if item.get("native_module"))
        self.assertIsNone(action["role"])
        self.assertEqual(action["definition"]["galaxy_credentials"], ["Second", "First", "Third"])
        variables = LIFECYCLE.usecase_lifecycle_variables(plan["apply"])
        self.assertNotIn("organization_galaxy_credentials", variables)
        self.assertNotIn("galaxy_credentials", variables["aap_organizations"][0])
        after = outcomes(plan)
        after[association["key"]]["id"] = "22"
        state = LIFECYCLE.usecase_lifecycle_commit(plan, after)
        removal = remove(state)
        restored = next(item for item in removal["apply"] if item.get("native_module"))
        self.assertEqual(restored["definition"]["galaxy_credentials"], ["Second", "First"])

    def test_new_org_association_can_verify_empty_after_owned_org_deletion(self):
        resources = LIFECYCLE.usecase_lifecycle_compile({"aap_organizations": [{"name": "Scoped", "galaxy_credentials": []}]})
        state, _ = install(initial(), resources=resources)
        removal = remove(state)
        association = next(item for item in removal["apply"] if item.get("native_module"))
        self.assertEqual(association["definition"]["galaxy_credentials"], [])
        self.assertEqual(association["definition"]["state"], "present")
        self.assertTrue(association["allow_missing_container"])
        final = {item["key"]: observation(item, False) for item in removal["verify"]}
        LIFECYCLE.usecase_lifecycle_commit(removal, final)

    def test_hub_distribution_is_retained_in_owned_repository_removal(self):
        resources = LIFECYCLE.usecase_lifecycle_compile({"hub_collection_repositories": [{"name": "Private", "distribution": {"name": "Private"}, "timeout": 1800, "sync": True}]})
        descriptor = resources[0]
        self.assertNotIn("timeout", descriptor["managed_fields"])
        self.assertNotIn("sync", descriptor["managed_fields"])
        plan = LIFECYCLE.usecase_lifecycle_plan(initial(), "instance-one", "alpha", "present", resources, {descriptor["key"]: observation(descriptor, False)})
        raw = {"pulp_href": "/repositories/fixture/", "name": "Private", "remote": None, "retain_repo_versions": None, "private": False,
               "lifecycle_definition": {"distribution": {"name": "Private", "state": "present"}},
               "lifecycle_children": [{"kind": "hub_collection_distributions", "id": "/distributions/fixture/", "modified": "version-one"}],
               "lifecycle_children_complete": True,
               "lifecycle_components": {"distribution": {"exists": True, "id": "/distributions/fixture/", "modified": "version-one", "name": "Private"}}}
        after = LIFECYCLE.usecase_lifecycle_observe(plan["verify"][0], [raw])
        state = LIFECYCLE.usecase_lifecycle_commit(plan, {descriptor["key"]: after})
        removal = remove(state)
        self.assertEqual(removal["apply"][0]["definition"]["state"], "absent")
        self.assertEqual(removal["apply"][0]["definition"]["distribution"]["name"], "Private")
        changed = deepcopy(after)
        changed["components"]["distribution"]["modified"] = "later-edit"
        with self.assertRaisesRegex(LIFECYCLE.LifecycleError, "component changed"):
            LIFECYCLE.usecase_lifecycle_validate_step(removal, removal["apply"][0], {descriptor["key"]: changed})


if __name__ == "__main__":
    unittest.main()
