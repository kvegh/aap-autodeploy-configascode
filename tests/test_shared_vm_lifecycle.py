"""Verify cross-AAP membership and last-release decisions without any I/O.

Native CAS/provider verification is tested at its separate task boundaries.
Justification: ../README.md#use-case-lifecycle-supporting-code.
"""

from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("shared_vm", ROOT / "playbooks/filter_plugins/shared_vm_lifecycle.py")
MODEL = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODEL)
PROVIDER = "aaaaaaaa-1111-2222-3333-444444444444"
OTHER_PROVIDER = "bbbbbbbb-1111-2222-3333-444444444444"
DOMAIN = "11111111-2222-3333-4444-555555555555"
OTHER_DOMAIN = "22222222-2222-3333-4444-555555555555"
KEY = PROVIDER + "/" + DOMAIN


def empty():
    return {"schema_version": 1, "instance_key": "shared-vm-registry", "projects": {}, "objects": {}, "operation": {}}


def receipt(created=True, provider=PROVIDER, domain=DOMAIN, name="fixture-guest"):
    return {"provider_uuid": provider, "uuid": domain, "name": name,
            "created_by_deploy_usecase": created, "os": "rhel", "ip": "192.0.2.10",
            "disks": ["/owned-vms/fixture-guest.qcow2"],
            "nics": [{"network": "fixture-network", "mac": "52:54:00:11:22:33", "ip": "192.0.2.10"}],
            "nvram": "/owned-vms/fixture-guest.nvram",
            "inventory_hosts": [{"inventory_id": 4, "host_id": 9, "name": name}]}


def claim(state, aap="aap_a", project="example", desired="present", token="job-42", **metadata):
    result = deepcopy(state)
    result["operation"] = {"aap_instance": aap, "project": project,
        "action": "deploy" if desired == "present" else "remove", "token": token,
        "status": "in_progress", **metadata}
    return result


def plan(state, aap="aap_a", project="example", desired="present", references=None, created=None, token="job-42"):
    return MODEL.shared_vm_lifecycle_plan(state, aap, project, desired,
        creation_receipts=[] if created is None else created,
        referenced_vms=[] if references is None else references, token=token)


def verified(selected):
    observations = []
    for field, exists in (("retire_vms", False), ("retained_vms", True)):
        for item in selected[field]:
            observations.append({key: item[key] for key in ("provider_uuid", "uuid", "name")})
            observations[-1]["exists"] = exists
    return {"complete": True, "vms": observations}


def deploy(state=None, aap="aap_a", project="example", reference=None, created=True):
    reference = deepcopy(reference if reference is not None else receipt(created=created))
    state = claim(empty() if state is None else state, aap=aap, project=project)
    selected = plan(state, aap=aap, project=project, references=[reference], created=[reference] if created else [])
    result = MODEL.shared_vm_lifecycle_commit(selected, verified(selected))
    # Fixture for the separate native release after both durable commits.
    result["operation"] = {}
    return result


class SharedVmLifecycleTests(unittest.TestCase):
    def test_acquisition_before_uuid_is_known_does_not_invent_vm_usage(self):
        state = empty()
        selected = plan(state)
        self.assertEqual(selected["pending_state"], state)
        self.assertEqual(selected["result_state"]["objects"], {})
        self.assertEqual(selected["retire_vms"], [])
        with self.assertRaisesRegex(MODEL.SharedVmLifecycleError, "confirmed"):
            MODEL.shared_vm_lifecycle_commit(selected, verified(selected))

    def test_preclaim_plan_uses_confirmed_current_claim_without_clearing_it(self):
        selected = plan(empty(), references=[receipt()], created=[receipt()])
        current = claim(empty(), partial_receipts={"complete": False, "created_vms": [receipt()]})
        result = MODEL.shared_vm_lifecycle_commit(selected, verified(selected), current)
        self.assertEqual(result["operation"], current["operation"])
        self.assertEqual(result["objects"][KEY]["shared_by"], [{"aap_instance": "aap_a", "project": "example"}])
        self.assertEqual(current["objects"], {})

    def test_created_a_reused_b_releases_a_then_only_last_b_retires(self):
        first = receipt()
        state = deploy()
        reused = receipt(created=False)
        reused["inventory_hosts"] = [{"inventory_id": 14, "host_id": 19, "name": reused["name"]}]
        state = deploy(state, aap="aap_b", reference=reused, created=False)
        self.assertEqual(state["objects"][KEY]["creation_receipt"], first)
        self.assertEqual(len(state["objects"][KEY]["shared_by"]), 2)
        state = claim(state, desired="absent")
        selected = plan(state, desired="absent")
        self.assertEqual(selected["retire_vms"], [])
        self.assertEqual(len(selected["retained_vms"]), 1)
        remaining = MODEL.shared_vm_lifecycle_commit(selected, verified(selected))
        self.assertEqual(remaining["operation"], state["operation"])
        self.assertEqual(remaining["objects"][KEY]["creation_receipt"], first)
        self.assertEqual(remaining["objects"][KEY]["shared_by"], [{"aap_instance": "aap_b", "project": "example"}])
        remaining["operation"] = {}
        remaining = claim(remaining, aap="aap_b", desired="absent")
        selected = plan(remaining, aap="aap_b", desired="absent", references=[reused])
        self.assertEqual(selected["retained_vms"], [])
        self.assertEqual(len(selected["retire_vms"]), 1)
        retirement = selected["retire_vms"][0]
        self.assertTrue(retirement["created_by_deploy_usecase"])
        self.assertEqual(retirement["disks"], first["disks"])
        self.assertEqual(retirement["nics"], first["nics"])
        self.assertEqual(retirement["nvram"], first["nvram"])
        self.assertEqual(retirement["inventory_hosts"], [])
        result = MODEL.shared_vm_lifecycle_commit(selected, verified(selected))
        self.assertNotIn(KEY, result["objects"])
        self.assertEqual(result["operation"], remaining["operation"])

    def test_same_aap_can_have_two_distinct_project_consumers(self):
        state = deploy()
        state = deploy(state, project="other_project", reference=receipt(created=False), created=False)
        selected = plan(claim(state, desired="absent"), desired="absent")
        self.assertEqual(selected["retire_vms"], [])
        self.assertEqual(selected["result_state"]["objects"][KEY]["shared_by"],
                         [{"aap_instance": "aap_a", "project": "other_project"}])

    def test_equal_aap_job_tokens_cannot_share_or_steal_a_claim(self):
        current = claim(empty(), token="job-42")
        with self.assertRaisesRegex(MODEL.SharedVmLifecycleError, "different AAP"):
            plan(current, aap="aap_b", token="job-42")
        prepared = plan(empty(), references=[receipt()], created=[receipt()], token="job-42")
        with self.assertRaisesRegex(MODEL.SharedVmLifecycleError, "different AAP"):
            MODEL.shared_vm_lifecycle_commit(prepared, verified(prepared), claim(empty(), aap="aap_b", token="job-42"))

    def test_preexisting_vm_final_release_preserves_physical_vm_and_unknown_history(self):
        state = deploy(reference=receipt(created=False), created=False)
        selected = plan(claim(state, desired="absent"), desired="absent")
        self.assertEqual(selected["retire_vms"], [])
        self.assertFalse(selected["retained_vms"][0]["created_by_deploy_usecase"])
        result = MODEL.shared_vm_lifecycle_commit(selected, verified(selected))
        self.assertEqual(result["objects"][KEY]["shared_by"], [])
        self.assertIsNone(result["objects"][KEY]["creation_receipt"])
        with self.assertRaisesRegex(MODEL.SharedVmLifecycleError, "upgrade"):
            plan(claim(result, aap="aap_b"), aap="aap_b", references=[receipt()], created=[receipt()])

    def test_preexisting_vm_cannot_gain_creation_while_still_referenced(self):
        state = deploy(reference=receipt(created=False), created=False)
        with self.assertRaisesRegex(MODEL.SharedVmLifecycleError, "upgrade"):
            plan(claim(state, aap="aap_b"), aap="aap_b", references=[receipt()], created=[receipt()])

    def test_unknown_legacy_membership_cannot_be_removed_from_local_receipt_alone(self):
        with self.assertRaisesRegex(MODEL.SharedVmLifecycleError, "legacy"):
            plan(empty(), desired="absent", references=[receipt()], created=[receipt()])

    def test_unselected_vm_and_other_consumers_remain_unchanged(self):
        state = deploy()
        unrelated = receipt(created=False, domain=OTHER_DOMAIN, name="runtime-or-preexisting-guest")
        state = deploy(state, aap="aap_b", reference=unrelated, created=False)
        unrelated_key = PROVIDER + "/" + OTHER_DOMAIN
        before = deepcopy(state["objects"][unrelated_key])
        selected = plan(claim(state, desired="absent"), desired="absent")
        self.assertEqual([item["uuid"] for item in selected["retire_vms"]], [DOMAIN])
        result = MODEL.shared_vm_lifecycle_commit(selected, verified(selected))
        self.assertEqual(result["objects"][unrelated_key], before)

    def test_provider_identity_is_part_of_key_and_never_uses_connection_alias(self):
        state = deploy()
        elsewhere = receipt(provider=OTHER_PROVIDER)
        state = deploy(state, aap="aap_b", reference=elsewhere)
        self.assertEqual(len(state["objects"]), 2)
        selected = plan(claim(state, desired="absent"), desired="absent")
        self.assertEqual([item["provider_uuid"] for item in selected["retire_vms"]], [PROVIDER])
        invalid = receipt(provider="hypervisor-alias")
        with self.assertRaises(MODEL.SharedVmLifecycleError):
            plan(empty(), references=[invalid], created=[invalid])

    def test_uuid_matching_is_case_insensitive_and_canonical(self):
        uppercase = receipt(provider=PROVIDER.upper())
        state = deploy(reference=uppercase)
        self.assertIn(KEY, state["objects"])
        state = deploy(state, aap="aap_b", reference=receipt(created=False), created=False)
        self.assertEqual(len(state["objects"]), 1)
        self.assertEqual(len(state["objects"][KEY]["shared_by"]), 2)

    def test_missing_zero_and_incomplete_provider_or_domain_uuid_are_rejected(self):
        for field in ("provider_uuid", "uuid"):
            for value in (None, "", "00000000-0000-0000-0000-000000000000", "a" * 32, "alias"):
                with self.subTest(field=field, value=value):
                    changed = receipt(); changed[field] = value
                    with self.assertRaises(MODEL.SharedVmLifecycleError):
                        plan(empty(), references=[changed], created=[changed])

    def test_duplicate_identity_and_renamed_domain_are_rejected(self):
        with self.assertRaisesRegex(MODEL.SharedVmLifecycleError, "more than once"):
            plan(empty(), references=[receipt(), receipt()], created=[receipt()])
        state = deploy()
        changed = receipt(created=False); changed["name"] = "different-domain-name"
        with self.assertRaisesRegex(MODEL.SharedVmLifecycleError, "renamed"):
            plan(claim(state, aap="aap_b"), aap="aap_b", references=[changed])

    def test_same_provider_name_with_changed_uuid_cannot_hide_active_consumers(self):
        state = deploy()
        changed = receipt(created=False, domain=OTHER_DOMAIN)
        with self.assertRaisesRegex(MODEL.SharedVmLifecycleError, "different native domain UUID"):
            plan(claim(state, aap="aap_b"), aap="aap_b", references=[changed])

    def test_unknown_native_operation_status_never_becomes_a_fresh_claim(self):
        state = claim(deploy(), desired="absent", status="uncertain")
        original = deepcopy(state)
        with self.assertRaisesRegex(MODEL.SharedVmLifecycleError, "Resume"):
            plan(state, desired="absent")
        self.assertEqual(state, original)

    def test_original_creation_evidence_cannot_be_overwritten(self):
        state = deploy()
        for field, value in (("disks", ["/other/disk.qcow2"]), ("nics", []),
                             ("nvram", "/other/firmware.nvram"), ("ip", "192.0.2.99")):
            with self.subTest(field=field):
                changed = receipt(); changed[field] = value
                with self.assertRaisesRegex(MODEL.SharedVmLifecycleError, "conflicts"):
                    plan(claim(state), references=[changed], created=[changed])
        self.assertEqual(state["objects"][KEY]["creation_receipt"], receipt())

    def test_reuse_reference_does_not_replace_original_disk_creation_evidence(self):
        state = deploy()
        reused = receipt(created=False); reused["disks"] = ["/owned-vms/later-snapshot.qcow2"]
        state = deploy(state, aap="aap_b", reference=reused, created=False)
        self.assertEqual(state["objects"][KEY]["creation_receipt"]["disks"], receipt()["disks"])
        self.assertEqual(state["objects"][KEY]["reference_receipt"]["disks"], reused["disks"])

    def test_creator_aap_inventory_ids_are_audit_only(self):
        state = deploy()
        selected = plan(claim(state, desired="absent"), desired="absent")
        self.assertEqual(selected["retire_vms"][0]["inventory_hosts"], [])
        self.assertEqual(state["objects"][KEY]["creation_receipt"]["inventory_hosts"], receipt()["inventory_hosts"])
        selected["retire_vms"][0]["inventory_hosts"].append({"inventory_id": 99, "host_id": 98})
        self.assertEqual(state["objects"][KEY]["creation_receipt"]["inventory_hosts"], receipt()["inventory_hosts"])

    def test_creation_requires_complete_proof_and_matching_selected_reference(self):
        with self.assertRaisesRegex(MODEL.SharedVmLifecycleError, "matching"):
            plan(empty(), created=[receipt()])
        with self.assertRaisesRegex(MODEL.SharedVmLifecycleError, "complete creation"):
            plan(empty(), references=[receipt()])
        with self.assertRaisesRegex(MODEL.SharedVmLifecycleError, "reused"):
            plan(empty(), references=[receipt(created=False)], created=[receipt()])
        for field in ("disks", "nics", "os", "ip"):
            with self.subTest(field=field):
                changed = receipt(); changed.pop(field)
                with self.assertRaises(MODEL.SharedVmLifecycleError):
                    plan(empty(), references=[changed], created=[changed])

    def test_repeated_present_is_idempotent_and_omissions_never_release(self):
        state = deploy()
        selected = plan(claim(state))
        self.assertEqual(selected["result_state"]["objects"], state["objects"])
        self.assertEqual(len(selected["retained_vms"]), 1)
        result = MODEL.shared_vm_lifecycle_commit(selected, verified(selected))
        self.assertEqual(result["objects"], state["objects"])
        self.assertEqual(result["projects"], state["projects"])
        incomplete = {"complete": True, "vms": []}
        with self.assertRaisesRegex(MODEL.SharedVmLifecycleError, "every selected"):
            MODEL.shared_vm_lifecycle_commit(selected, incomplete)

    def test_removal_cannot_import_another_consumers_receipt(self):
        state = deploy()
        foreign = receipt(created=False, domain=OTHER_DOMAIN)
        with self.assertRaisesRegex(MODEL.SharedVmLifecycleError, "unrecorded"):
            plan(claim(state, desired="absent"), desired="absent", references=[foreign])

    def test_partial_or_uncertain_results_cannot_release_consumers_or_claim(self):
        state = claim(deploy(), desired="absent", partial_receipts={"complete": False, "created_vms": [receipt()]})
        selected = plan(state, desired="absent")
        before = deepcopy(state)
        for outcome in ({}, {"complete": False, "vms": []}, {"complete": "true", "vms": []},
                        {**verified(selected), "uncertain": True}):
            with self.subTest(outcome=outcome):
                with self.assertRaises(MODEL.SharedVmLifecycleError):
                    MODEL.shared_vm_lifecycle_commit(selected, outcome)
        self.assertEqual(state, before)
        result = MODEL.shared_vm_lifecycle_commit(selected, verified(selected))
        self.assertEqual(result["operation"], before["operation"])
        self.assertIn("partial_receipts", result["operation"])

    def test_failed_claim_requires_native_resume_and_preserves_partial_evidence(self):
        state = claim(deploy(), desired="absent", status="failed", partial_receipts={"created_vms": [receipt()]})
        selected = plan(state, desired="absent")
        with self.assertRaisesRegex(MODEL.SharedVmLifecycleError, "Resume"):
            MODEL.shared_vm_lifecycle_commit(selected, verified(selected))
        resumed = deepcopy(state); resumed["operation"]["status"] = "in_progress"
        result = MODEL.shared_vm_lifecycle_commit(selected, verified(selected), resumed)
        self.assertEqual(result["operation"], resumed["operation"])

    def test_wrong_outcome_identity_existence_or_scope_is_rejected(self):
        selected = plan(claim(deploy(), desired="absent"), desired="absent")
        good = verified(selected)
        cases = []
        for field, value in (("provider_uuid", OTHER_PROVIDER), ("uuid", OTHER_DOMAIN),
                             ("name", "replacement"), ("exists", True), ("exists", "false")):
            changed = deepcopy(good); changed["vms"][0][field] = value; cases.append(changed)
        changed = deepcopy(good); changed["vms"].append(deepcopy(changed["vms"][0])); cases.append(changed)
        cases.append({"complete": True, "vms": []})
        for outcome in cases:
            with self.subTest(outcome=outcome):
                with self.assertRaises(MODEL.SharedVmLifecycleError):
                    MODEL.shared_vm_lifecycle_commit(selected, outcome)

    def test_native_outcome_mapping_requires_exact_identity_keys(self):
        selected = plan(claim(deploy(), desired="absent"), desired="absent")
        value = verified(selected)["vms"][0]
        result = MODEL.shared_vm_lifecycle_commit(selected, {"complete": True, "vms": {KEY: value}})
        self.assertNotIn(KEY, result["objects"])
        with self.assertRaisesRegex(MODEL.SharedVmLifecycleError, "key differs"):
            MODEL.shared_vm_lifecycle_commit(selected, {"complete": True, "vms": {"wrong": value}})

    def test_commit_refuses_stale_registry_preconditions(self):
        selected = plan(empty(), references=[receipt()], created=[receipt()])
        changed = deploy(aap="aap_b", reference=receipt(created=False), created=False)
        changed = claim(changed)
        with self.assertRaisesRegex(MODEL.SharedVmLifecycleError, "changed after"):
            MODEL.shared_vm_lifecycle_commit(selected, verified(selected), changed)

    def test_commit_claim_is_bound_to_all_four_operation_fields(self):
        selected = plan(claim(empty()), references=[receipt()], created=[receipt()])
        for field, value in (("aap_instance", "aap_b"), ("project", "other_project"),
                             ("action", "remove"), ("token", "job-43")):
            current = claim(empty()); current["operation"][field] = value
            with self.subTest(field=field):
                with self.assertRaisesRegex(MODEL.SharedVmLifecycleError, "different AAP"):
                    MODEL.shared_vm_lifecycle_commit(selected, verified(selected), current)

    def test_corrupt_or_cross_instance_registry_is_held_without_guessing_usage(self):
        for state in ({}, {**empty(), "instance_key": "aap_a"}, {**empty(), "schema_version": 2}):
            with self.subTest(state=state):
                with self.assertRaises(MODEL.SharedVmLifecycleError):
                    plan(state)
        for field in ("reference_receipt", "shared_by", "creation_receipt"):
            state = deploy(); state["objects"][KEY].pop(field)
            with self.subTest(field=field):
                with self.assertRaises(MODEL.SharedVmLifecycleError):
                    plan(state)
        state = deploy(); state["projects"] = {}
        with self.assertRaisesRegex(MODEL.SharedVmLifecycleError, "index"):
            plan(state)

    def test_final_release_repeat_is_empty_and_never_retires_another_vm(self):
        state = claim(deploy(), desired="absent")
        selected = plan(state, desired="absent")
        result = MODEL.shared_vm_lifecycle_commit(selected, verified(selected))
        result["operation"] = {}
        selected = plan(claim(result, desired="absent"), desired="absent")
        self.assertEqual(selected["retire_vms"], [])
        self.assertEqual(selected["retained_vms"], [])
        MODEL.shared_vm_lifecycle_commit(selected, verified(selected))

    def test_filter_exports_only_the_two_pure_lifecycle_operations(self):
        self.assertEqual(set(MODEL.FilterModule().filters()), {"shared_vm_lifecycle_plan", "shared_vm_lifecycle_commit"})


if __name__ == "__main__":
    unittest.main()
