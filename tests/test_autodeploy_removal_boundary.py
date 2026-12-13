"""Regress the optional AutoDeploy/base split without contacting AAP.

Use the existing planner and native five-job fixture, not another effect layer.
Definitions are minimal public-safe projections of the published 0.34 split;
protected inputs and later provisioned AAP environments are never test targets.
See ../README.md#use-case-lifecycle-supporting-code for fixture justification.
"""

from copy import deepcopy
import unittest
from unittest.mock import patch

import test_usecase_lifecycle as lifecycle
import test_usecase_remove as removal

MODEL = lifecycle.LIFECYCLE
PROJECT = "aap_autodeploy"
EE = "ee-proj-aap-cac"
CREDENTIAL = "AutoDeploy - CaC repository"
API_CREDENTIAL = "AutoDeploy - AAP API"
CREDENTIAL_TYPE = "AAP CaC repo read-write token"
BASE_JOBS = ("Deploy UseCases to AAP", "AutoDeploy - Deploy RHEL VMs",
             "AutoDeploy - Deploy Windows VMs", "AutoDeploy - Shutdown VMs",
             "AutoDeploy - Retire VMs")
OPTIONAL_JOBS = (("31 AutoDeploy - AAP VM create", "playbooks/31-aap-vm-create.yml"),
                 ("AutoDeploy - Instance retire", "playbooks/instance-retire.yml"),
                 ("AutoDeploy - CaC apply", "playbooks/aap-cac-apply.yml"))
WORKFLOWS = ("AutoDeploy - Hypervisor deploy", "AutoDeploy - AAP deploy")


def fixture_state(project=PROJECT, native_subset=False):
    """Keep complete parent coverage in pure checks; reuse supported native roles."""
    state = lifecycle.initial(removal.INSTANCE)
    state["operation"] = {}
    api = {}

    def apply(consumer, definitions):
        nonlocal state
        resources = MODEL.usecase_lifecycle_compile(definitions, state, project=consumer)
        before = {item["key"]: deepcopy(api.get(item["key"], lifecycle.observation(item, False)))
                  for item in resources}
        plan = MODEL.usecase_lifecycle_plan(state, removal.INSTANCE, consumer,
                                            "present", resources, before, phase="content")
        after = {item["key"]: removal.observation(item, before[item["key"]]["id"]
                  if before[item["key"]]["exists"] else 1000 + len(api) + index)
                 for index, item in enumerate(plan["verify"])}
        state = MODEL.usecase_lifecycle_commit(plan, after)
        api.update(after)

    base = {"controller_projects": [{"name": "AAP Base", "scm_type": "manual"}],
            "controller_inventories": [{"name": "AAP Base"}],
            "controller_credential_types": [{"name": CREDENTIAL_TYPE}],
            "controller_credentials": [{"name": CREDENTIAL, "credential_type": CREDENTIAL_TYPE},
                                       {"name": API_CREDENTIAL}],
            "controller_execution_environments": [{"name": EE, "image": "registry.invalid/fixture:1"}],
            "controller_labels": [{"name": PROJECT}],
            "controller_templates": [{"name": name, "project": "AAP Base", "inventory": "AAP Base",
                "playbook": "fixture.yml", "execution_environment": EE,
                "credentials": [CREDENTIAL, API_CREDENTIAL], "labels": [PROJECT]} for name in BASE_JOBS],
            "controller_workflows": [{"name": "Deploy UseCase AutoDeploy"},
                                     {"name": "Remove UseCase from AAP"}]}
    apply("base", base)
    base_api = deepcopy(api)
    optional = {"controller_projects": [{"name": name, "scm_type": "manual"}
                                         for name in ("AutoDeploy", "AutoDeploy CaC")],
                "controller_templates": [{"name": name, "project": "AutoDeploy", "playbook": playbook,
                    "execution_environment": EE, "credentials": [CREDENTIAL, API_CREDENTIAL], "labels": [PROJECT]}
                    for name, playbook in OPTIONAL_JOBS],
                "controller_workflows": [{"name": name} for name in WORKFLOWS]}
    if not native_subset:
        optional["controller_credentials"] = [{"name": "AutoDeploy CaC GitHub"}]
        optional["controller_projects"][1]["credential"] = "AutoDeploy CaC GitHub"
        optional["controller_inventories"] = [{"name": "AutoDeploy"}]
        optional["controller_inventory_sources"] = [{"name": "AutoDeploy Inventory from Git",
            "inventory": "AutoDeploy", "source": "scm", "source_project": "AutoDeploy CaC",
            "source_path": "usecases/autodeploy/inventory/hosts.yml"}]
        for item in optional["controller_templates"] + optional["controller_workflows"]:
            item["inventory"] = "AutoDeploy"
    apply(project, optional)
    optional_keys = {key for key in api if key not in base_api}
    # These API-visible objects were created by a later runtime job, not Deploy
    # UseCase. Absence compilation must not discover them by name or label.
    runtime = MODEL.usecase_lifecycle_compile({"controller_projects": [{"name": "Runtime AAP environment"}],
        "controller_inventories": [{"name": "Runtime AAP environment"}]})
    for index, item in enumerate(runtime):
        api[item["key"]] = removal.observation(item, 9000 + index)
    return state, api, base_api, optional_keys, {item["key"] for item in runtime}


class AutoDeployRemovalBoundaryTests(unittest.TestCase):
    def test_only_deploy_effects_are_removed_while_base_and_runtime_are_preserved(self):
        state, api, base_api, optional_keys, runtime_keys = fixture_state()
        selected = MODEL.usecase_lifecycle_compile({}, state, PROJECT, "absent")
        self.assertTrue(optional_keys)
        self.assertFalse(runtime_keys & {item["key"] for item in selected})
        plan = MODEL.usecase_lifecycle_plan(state, removal.INSTANCE, PROJECT, "absent", selected, api)
        self.assertEqual({item["key"] for item in plan["apply"]}, optional_keys)
        self.assertTrue(all(item["definition"]["state"] == "absent" for item in plan["apply"]))
        final_api = deepcopy(api)
        final_api.update({item["key"]: lifecycle.observation(item, False) for item in plan["apply"]})
        result = MODEL.usecase_lifecycle_commit(plan, final_api)
        self.assertEqual(result["projects"][PROJECT]["status"], "absent")
        for key, original in base_api.items():
            self.assertEqual(final_api[key], original)
            self.assertEqual(result["objects"][key]["shared_by"], ["base"])
        for key in runtime_keys:
            self.assertEqual(final_api[key], api[key])
        repeated = MODEL.usecase_lifecycle_compile({}, result, PROJECT, "absent")
        self.assertEqual(repeated, [])

    def test_existing_base_label_is_preserved_without_explicit_shared_metadata(self):
        # The real policy does not mark this label shared; its captured existing
        # baseline, rather than the label text, is what prevents deletion.
        resources = MODEL.usecase_lifecycle_compile({"controller_labels": [{"name": PROJECT}]})
        key = resources[0]["key"]
        before = {key: removal.observation(resources[0], 7)}
        state, _plan = lifecycle.install(lifecycle.initial(), PROJECT, resources, before)
        plan = lifecycle.remove(state, PROJECT)
        self.assertEqual(plan["verify"][0]["definition"]["state"], "present")
        self.assertFalse(any(item["definition"]["state"] == "absent" for item in plan["apply"]))
        result = MODEL.usecase_lifecycle_commit(plan, before)
        self.assertEqual(result["projects"][PROJECT]["status"], "absent")
        self.assertNotIn(key, result["objects"])

    def test_runtime_added_inventory_host_refuses_parent_cleanup_before_changes(self):
        state, api, _base, _optional, _runtime = fixture_state()
        inventory = next(key for key, value in state["objects"].items()
                         if value["descriptor"]["variable"] == "controller_inventories"
                         and value["descriptor"]["identity"]["name"] == "AutoDeploy")
        api[inventory]["children"] = [{"kind": "controller_hosts", "id": "runtime-host",
                                      "modified": "2026-01-02T00:00:00Z"}]
        before_state, before_api = deepcopy(state), deepcopy(api)
        with self.assertRaisesRegex(MODEL.LifecycleError, "untracked child"):
            MODEL.usecase_lifecycle_plan(state, removal.INSTANCE, PROJECT, "absent",
                MODEL.usecase_lifecycle_compile({}, state, PROJECT, "absent"), api)
        self.assertEqual(state, before_state)
        self.assertEqual(api, before_api)

    def test_native_five_stage_noinfra_removal_never_touches_global_vm_state(self):
        # The existing native fixture supports these actual project/JT/workflow
        # roles. Inventory/source deletion is covered by the complete pure case.
        state, api, base_api, optional_keys, runtime_keys = fixture_state("example", native_subset=True)
        case = removal.RemoveUsecaseTests()
        with patch.object(removal, "starting_state", return_value=(state, api)):
            code, result, final_api, output, phase = case.run_workflow()
        self.assertEqual(code, 0, output[-5000:])
        self.assertEqual(phase, "verify")
        self.assertEqual(case.evidence["shared_vm_io"], [])
        self.assertEqual([item["phase"] for item in case.evidence["phases"]],
                         ["plan", "infra", "content", "config", "verify"])
        self.assertEqual(result["projects"]["example"]["status"], "absent")
        for key in optional_keys:
            self.assertFalse(final_api[key]["exists"])
        for key, original in base_api.items():
            self.assertEqual(final_api[key], original)
        for key in runtime_keys:
            self.assertEqual(final_api[key], api[key])


if __name__ == "__main__":
    unittest.main()
