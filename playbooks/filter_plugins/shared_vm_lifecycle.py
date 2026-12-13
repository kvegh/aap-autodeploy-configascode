"""Pure cross-AAP VM consumer plans; native tasks own observation, CAS and effects.

Certified provider modules do not supply a cross-instance consumer ledger.
Justification: ../../README.md#use-case-lifecycle-supporting-code.
"""

from copy import deepcopy
import json
import re
from uuid import UUID


REGISTRY = "shared-vm-registry"
CREATION_FIELDS = ("provider_uuid", "uuid", "name", "os", "ip", "disks", "nics", "nvram")


class SharedVmLifecycleError(ValueError):
    """The registry lacks consistent provenance or complete verification."""


def _require(condition, message):
    if not condition:
        raise SharedVmLifecycleError(message)


def _text(value):
    return isinstance(value, str) and bool(value.strip()) and value == value.strip() and not any(
        marker in value for marker in ("{{", "{%", "\x00", "\n", "\r")
    )


def _uuid(value):
    _require(_text(value), "A native provider/domain UUID is required")
    try:
        canonical = str(UUID(value))
    except (ValueError, AttributeError, TypeError) as error:
        raise SharedVmLifecycleError("A native provider/domain UUID is required") from error
    _require(canonical == value.lower(), "Use the complete native UUID representation")
    _require(canonical != "00000000-0000-0000-0000-000000000000", "A nonzero native UUID is required")
    return canonical


def _consumer(aap_instance, project):
    _require(_text(aap_instance) and aap_instance != REGISTRY, "An exact consuming AAP instance is required")
    _require(isinstance(project, str) and re.fullmatch(r"[a-z][a-z0-9]*(?:_[a-z0-9]+)*", project),
             "Use the canonical project label as consumer key")
    return {"aap_instance": aap_instance, "project": project}


def _consumer_key(consumer):
    return json.dumps([consumer["aap_instance"], consumer["project"]], separators=(",", ":"))


def _vm_key(receipt):
    return receipt["provider_uuid"] + "/" + receipt["uuid"]


def _identity(receipt):
    _require(isinstance(receipt, dict), "A selected VM identity must be a mapping")
    _require(_text(receipt.get("name")), "An exact selected VM name is required")
    return {"provider_uuid": _uuid(receipt.get("provider_uuid")),
            "uuid": _uuid(receipt.get("uuid")), "name": receipt["name"]}


def _receipt(value, created=False):
    identity = _identity(value)
    _require(value.get("os") in ("rhel", "linux", "windows") and _text(value.get("ip")),
             "A VM reference requires its selected OS and guest address")
    for field in ("disks", "nics"):
        _require(isinstance(value.get(field), list), "A VM reference requires explicit disk and NIC evidence")
    _require(all(_text(path) and path.startswith("/") and ".." not in path.split("/")
                 for path in value["disks"]), "Recorded disks require exact absolute paths without traversal")
    _require(len(value["disks"]) == len(set(value["disks"])), "Duplicate recorded VM disks")
    for nic in value["nics"]:
        _require(isinstance(nic, dict) and _text(nic.get("network")) and _text(nic.get("mac")),
                 "Each recorded NIC requires its native network and MAC")
    if "nvram" in value:
        _require(isinstance(value["nvram"], str) and (not value["nvram"] or
                 (_text(value["nvram"]) and value["nvram"].startswith("/") and
                  ".." not in value["nvram"].split("/"))), "Recorded NVRAM must be an exact absolute path")
    flag = value.get("created_by_deploy_usecase", False)
    _require(isinstance(flag, bool), "VM creation provenance must be boolean")
    _require(not created or flag is True, "Only explicit deployment creation evidence permits retirement")
    return {**deepcopy(value), **identity}


def _receipt_map(values, created=False):
    _require(isinstance(values, list), "Selected VM evidence must be a list")
    result = {}
    for value in values:
        receipt = _receipt(value, created=created)
        key = _vm_key(receipt)
        _require(key not in result, "A selected provider/domain identity appears more than once")
        result[key] = receipt
    return result


def _same_creation(first, second):
    # Collection order and creator-AAP inventory IDs do not change VM identity.
    for field in CREATION_FIELDS:
        before, after = first.get(field, ""), second.get(field, "")
        if field in ("disks", "nics"):
            before = sorted(json.dumps(item, sort_keys=True) for item in before)
            after = sorted(json.dumps(item, sort_keys=True) for item in after)
        _require(before == after, "Creation evidence conflicts with the original recorded VM")


def _state(state):
    _require(isinstance(state, dict) and state.get("schema_version") == 1 and
             state.get("instance_key") == REGISTRY, "Use the initialized shared VM registry")
    _require(all(isinstance(state.get(field), dict) for field in ("objects", "projects", "operation")),
             "The shared VM registry requires object, project and operation mappings")
    for key, record in state["objects"].items():
        _require(isinstance(record, dict), "Invalid shared VM record")
        identity = _identity(record)
        _require(key == _vm_key(identity), "Shared VM record key differs from its native identities")
        reference = _receipt(record.get("reference_receipt"))
        _require(_identity(reference) == identity, "Shared VM reference identity changed")
        _require("creation_receipt" in record, "VM creation provenance must be explicit, including unknown null")
        creation = record["creation_receipt"]
        if creation is not None:
            _require(_identity(_receipt(creation, created=True)) == identity,
                     "Shared VM creation identity changed")
        else:
            _require(not reference.get("created_by_deploy_usecase", False),
                     "Unknown creation provenance cannot be inferred from a reference")
        consumers = record.get("shared_by")
        _require(isinstance(consumers, list), "Shared VM consumers must be explicit")
        seen = set()
        for consumer in consumers:
            _require(isinstance(consumer, dict) and set(consumer) == {"aap_instance", "project"},
                     "A VM consumer must name exactly one AAP instance and project")
            token = _consumer_key(_consumer(**consumer))
            _require(token not in seen, "Duplicate shared VM consumer")
            seen.add(token)
            _require(token in state["projects"] and isinstance(state["projects"][token], dict) and
                     key in state["projects"][token].get("vms", []),
                     "A VM consumer lacks its complete project index")
        _require(creation is None or consumers, "Unreferenced creation evidence requires explicit reconciliation")
    for key, project in state["projects"].items():
        _require(isinstance(project, dict), "Invalid VM consumer project index")
        consumer = _consumer(project.get("aap_instance"), project.get("project"))
        _require(key == _consumer_key(consumer), "VM consumer project index has a different identity")
        vms = project.get("vms")
        _require(isinstance(vms, list) and all(isinstance(item, str) for item in vms) and
                 len(vms) == len(set(vms)), "Invalid VM consumer project membership")
        _require(project.get("status") in ("present", "absent") and
                 (project["status"] == "present" or not vms), "Invalid VM consumer project state")
        for vm_key in vms:
            _require(vm_key in state["objects"] and consumer in state["objects"][vm_key]["shared_by"],
                     "A VM project membership lacks its matching consumer")
    return state


def _operation(aap_instance, project, desired_state, token):
    consumer = _consumer(aap_instance, project)
    _require(desired_state in ("present", "absent"), "Select present or absent VM consumption")
    _require(isinstance(token, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}", token),
             "Supply the exact native lifecycle operation token")
    return {**consumer, "action": "deploy" if desired_state == "present" else "remove", "token": token}


def _check_claim(actual, expected, required=False):
    if not actual:
        _require(not required, "Commit requires the confirmed shared registry claim")
        return
    _require(all(actual.get(field) == value for field, value in expected.items()),
             "A different AAP/project/action/token holds the shared registry")
    _require(actual.get("status") in (("in_progress",) if required else ("in_progress", "failed")),
             "Resume the exact native claim before committing VM consumers")


def _selected(record, creation=False):
    receipt = deepcopy(record["creation_receipt"] if creation else record["reference_receipt"])
    # These numeric IDs belong to the creator's AAP. AAP object cleanup uses
    # the current instance record separately, never those historical IDs.
    receipt["inventory_hosts"] = []
    return receipt


def shared_vm_lifecycle_plan(state, aap_instance, project, desired_state,
                             creation_receipts=None, referenced_vms=None, token=None):
    """Plan cumulative acquisition or complete release without changing claims."""
    _state(state)
    operation = _operation(aap_instance, project, desired_state, token)
    _check_claim(state["operation"], operation)
    consumer = _consumer(aap_instance, project)
    consumer_key = _consumer_key(consumer)
    created = _receipt_map([] if creation_receipts is None else creation_receipts, created=True)
    references = _receipt_map([] if referenced_vms is None else referenced_vms)
    _require(set(created) <= set(references), "Creation evidence needs matching selected VM references")
    for key, creation in created.items():
        _require(_identity(creation) == _identity(references[key]), "Creation/reference identity mismatch")
        _require(references[key].get("created_by_deploy_usecase") is True,
                 "A reused VM reference cannot claim new creation")
    result = deepcopy(state)
    objects, projects = result["objects"], result["projects"]
    previous_keys = set(projects.get(consumer_key, {}).get("vms", []))
    retire_vms, retained_vms = [], []
    if desired_state == "present":
        for key, reference in references.items():
            if key not in objects:
                _require(not any(record["provider_uuid"] == reference["provider_uuid"] and
                                 record["name"] == reference["name"] and record["shared_by"]
                                 for record in objects.values()),
                         "A referenced VM name now has a different native domain UUID")
                _require(not reference.get("created_by_deploy_usecase", False) or key in created,
                         "A newly created VM reference needs its complete creation receipt")
                objects[key] = {**_identity(reference), "shared_by": [],
                                "reference_receipt": deepcopy(reference),
                                "creation_receipt": deepcopy(created.get(key))}
            else:
                record = objects[key]
                _require(_identity(record) == _identity(reference), "A shared VM identity was renamed or replaced")
                if key in created:
                    _require(record["creation_receipt"] is not None,
                             "Preexisting or unknown VM usage cannot upgrade to deployment creation")
                    _same_creation(record["creation_receipt"], created[key])
                record["reference_receipt"] = deepcopy(reference)
            record = objects[key]
            if consumer not in record["shared_by"]:
                record["shared_by"].append(deepcopy(consumer))
            record["shared_by"].sort(key=_consumer_key)
        keys = sorted(previous_keys | set(references))
        projects[consumer_key] = {**consumer, "status": "present", "vms": keys}
        retained_vms = [_selected(objects[key]) for key in keys]
    else:
        _require(consumer_key in projects, "Missing shared registry usage; reconcile legacy or unknown consumers")
        _require(set(references) <= previous_keys, "Removal references include an unrecorded VM consumer")
        for key, reference in references.items():
            _require(_identity(objects[key]) == _identity(reference), "Removal reference has a different native VM identity")
            if key in created:
                _require(objects[key]["creation_receipt"] is not None,
                         "Unknown VM usage cannot gain retirement authority during removal")
                _same_creation(objects[key]["creation_receipt"], created[key])
        for key in sorted(previous_keys):
            record = objects[key]
            record["shared_by"].remove(consumer)
            if not record["shared_by"] and record["creation_receipt"] is not None:
                retire_vms.append(_selected(record, creation=True))
                del objects[key]
            else:
                retained_vms.append(_selected(record))
        projects[consumer_key] = {**consumer, "status": "absent", "vms": []}
    return {"pending_state": deepcopy(state), "result_state": result,
            "operation": operation, "retire_vms": retire_vms, "retained_vms": retained_vms,
            "preconditions": {field: deepcopy(state[field]) for field in ("objects", "projects")}}


def shared_vm_lifecycle_commit(plan, outcomes, current_state=None):
    """Release consumers only after complete native outcomes; keep the CAS claim."""
    current = plan["pending_state"] if current_state is None else current_state
    _state(current)
    expected_operation = plan["operation"]
    _check_claim(current["operation"], expected_operation, required=True)
    _require(all(current[field] == plan["preconditions"][field] for field in ("objects", "projects")),
             "The shared VM registry changed after planning")
    _require(isinstance(outcomes, dict) and outcomes.get("complete") is True and
             outcomes.get("uncertain", False) is False,
             "Partial or uncertain VM outcomes cannot commit consumer release")
    items = outcomes.get("vms")
    _require(isinstance(items, (list, dict)), "Native VM verification outcomes are required")
    observed = {}
    for supplied_key, value in (items.items() if isinstance(items, dict) else ((None, item) for item in items)):
        identity = _identity(value)
        key = _vm_key(identity)
        _require(supplied_key is None or supplied_key == key, "A VM outcome key differs from its native identity")
        _require(key not in observed and isinstance(value.get("exists"), bool),
                 "A VM outcome requires one explicit native existence result")
        observed[key] = {**identity, "exists": value["exists"]}
    expectations = [(_identity(receipt), False) for receipt in plan["retire_vms"]]
    expectations += [(_identity(receipt), True) for receipt in plan["retained_vms"]]
    _require(set(observed) == {_vm_key(identity) for identity, _ in expectations},
             "Verify every selected VM and no unrelated provider/domain identity")
    for identity, exists in expectations:
        _require(observed[_vm_key(identity)] == {**identity, "exists": exists},
                 "Native VM verification did not reach the planned identity and existence")
    result = deepcopy(current)
    for field in ("objects", "projects"):
        result[field] = deepcopy(plan["result_state"][field])
    _state(result)
    return result


class FilterModule:
    def filters(self):
        return {"shared_vm_lifecycle_plan": shared_vm_lifecycle_plan,
                "shared_vm_lifecycle_commit": shared_vm_lifecycle_commit}
