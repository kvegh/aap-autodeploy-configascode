"""Pure use-case lifecycle plans; all effects stay in native Ansible/CoP.

Rationale: ../../README.md#use-case-lifecycle-supporting-code.
No filesystem, network, Vault, or template-evaluation operations belong here.
"""

from copy import deepcopy
import json

import yaml


class LifecycleError(ValueError):
    """The selected lifecycle operation lacks sufficient provenance."""


MASKED = {"_lifecycle_unreadable": True}
TRANSIENT = {"state", "wait", "interval", "update_project", "update_repo", "sync", "update_secrets", "timeout_wait",
             "preserve_existing_hosts", "preserve_existing_children"}
RELATIONS = {"organization", "inventory", "project", "source_project", "credential",
             "credential_type", "execution_environment", "default_environment",
             "decision_environment", "remote", "team", "user", "role_definition"}
RELATION_LISTS = {"credentials", "labels", "instance_groups", "galaxy_credentials"}
COMPLEX = {"simplified_workflow_nodes", "survey_spec", "roles", "hosts", "children", "distribution"}
PARENTS = {"controller_inventories", "controller_projects", "controller_templates", "controller_workflows",
           "aap_organizations", "hub_collection_repositories"}
EXPLICIT_CHILD_PARENTS = {"controller_templates", "controller_workflows"}
C, G, E = "api/controller/v2/", "api/gateway/v1/", "api/eda/v1/"


def _kind(role, endpoint, fields, order, identity="name", singleton=False):
    return {"role": role, "endpoint": endpoint,
            "fields": set(("name description organization state " + fields).split()),
            "order": order, "identity": identity, "singleton": singleton}


KINDS = {
    "aap_organizations": _kind("gateway_organizations", G + "organizations/", "", 10),
    "aap_user_accounts": _kind("gateway_users", G + "users/", "username first_name last_name email password is_superuser is_platform_auditor", 20, "username"),
    "aap_teams": _kind("gateway_teams", G + "teams/", "", 25),
    "gateway_authenticators": _kind("gateway_authenticators", G + "authenticators/", "slug enabled create_objects remove_users configuration type order", 25),
    "gateway_authenticator_maps": _kind("gateway_authenticator_maps", G + "authenticator_maps/", "authenticator map_type revoke order triggers role team", 105),
    "gateway_role_definitions": _kind("gateway_role_definitions", G + "role_definitions/", "content_type permissions", 30),
    "controller_credential_types": _kind("controller_credential_types", C + "credential_types/", "kind inputs injectors", 30),
    "controller_credentials": _kind("controller_credentials", C + "credentials/", "credential_type inputs user team", 40),
    "controller_execution_environments": _kind("controller_execution_environments", C + "execution_environments/", "image pull credential", 50),
    "controller_projects": _kind("controller_projects", C + "projects/", "scm_type scm_url scm_branch scm_refspec scm_clean scm_delete_on_update scm_update_on_launch scm_update_cache_timeout allow_override credential default_environment timeout wait interval update_project", 60),
    "controller_inventories": _kind("controller_inventories", C + "inventories/", "variables kind host_filter prevent_instance_group_fallback instance_groups labels", 60),
    "controller_hosts": _kind("controller_hosts", C + "hosts/", "inventory variables enabled", 70),
    "controller_groups": _kind("controller_host_groups", C + "groups/", "inventory variables hosts children preserve_existing_hosts preserve_existing_children", 75),
    "controller_inventory_sources": _kind("controller_inventory_sources", C + "inventory_sources/", "inventory source source_project source_path source_vars source_script credential execution_environment overwrite overwrite_vars update_on_launch update_cache_timeout enabled_var enabled_value host_filter limit verbosity timeout wait", 80),
    "controller_labels": _kind("controller_labels", C + "labels/", "", 80),
    "controller_templates": _kind("controller_job_templates", C + "job_templates/", "project inventory execution_environment credentials labels playbook job_type forks limit verbosity extra_vars become_enabled allow_simultaneous timeout job_slice_count scm_branch survey_enabled survey_spec ask_variables_on_launch ask_inventory_on_launch ask_credential_on_launch ask_limit_on_launch ask_scm_branch_on_launch ask_execution_environment_on_launch ask_labels_on_launch ask_tags_on_launch ask_skip_tags_on_launch ask_job_type_on_launch ask_verbosity_on_launch ask_diff_mode_on_launch ask_forks_on_launch ask_job_slice_count_on_launch ask_timeout_on_launch ask_instance_groups_on_launch diff_mode fact_caching_enabled job_tags skip_tags instance_groups prevent_instance_group_fallback", 90),
    "controller_workflows": _kind("controller_workflow_job_templates", C + "workflow_job_templates/", "inventory extra_vars labels allow_simultaneous survey_enabled survey_spec ask_variables_on_launch ask_inventory_on_launch ask_limit_on_launch ask_scm_branch_on_launch ask_labels_on_launch limit scm_branch simplified_workflow_nodes", 100),
    "controller_schedules": _kind("controller_schedules", C + "schedules/", "unified_job_template rrule enabled extra_data inventory credentials execution_environment scm_branch job_type job_tags skip_tags limit diff_mode verbosity", 110),
    "eda_credential_types": _kind("eda_credential_types", E + "credential-types/", "inputs injectors", 30),
    "eda_credentials": _kind("eda_credentials", E + "eda-credentials/", "credential_type inputs", 40),
    "eda_projects": _kind("eda_projects", E + "projects/", "url scm_branch scm_refspec credential signature_validation_credential sync", 60),
    "eda_decision_environments": _kind("eda_decision_environments", E + "decision-environments/", "image image_url credential eda_credential", 60),
    "eda_event_streams": _kind("eda_event_streams", E + "event-streams/", "event_stream_type credentials credential_name additional_data additional_data_headers forward_events test_mode", 80),
    "eda_rulebook_activations": _kind("eda_rulebook_activations", E + "activations/", "project rulebook decision_environment credentials eda_credentials event_streams enabled restart_policy extra_vars execution_environment_id log_level", 110),
    "hub_collection_remotes": _kind("hub_collection_remote", "api/galaxy/pulp/api/v3/remotes/ansible/collection/", "url auth_url token policy requirements requirements_file username password tls_validation signed_only sync_dependencies", 40),
    "hub_collection_repositories": _kind("hub_collection_repository", "api/galaxy/pulp/api/v3/repositories/ansible/ansible/", "remote retain_repo_versions private pulp_labels distribution timeout sync update_repo wait interval", 50),
    "organization_galaxy_credentials": _kind(None, C + "organizations/", "galaxy_credentials", 125),
    "gateway_role_team_assignments": _kind("gateway_role_team_assignments", G + "role_team_assignments/", "team role_definition assignment_objects", 130),
    "gateway_role_user_assignments": _kind("gateway_role_user_assignments", G + "role_user_assignments/", "user role_definition assignment_objects", 130),
    "gateway_settings": _kind("gateway_settings", G + "settings/all/", "setting settings", 120, "setting", True),
    "controller_settings": _kind("controller_settings", C + "settings/all/", "setting settings", 120, "setting", True),
}
KINDS["aap_user_accounts"]["fields"].add("update_secrets")
KINDS["controller_templates"]["fields"].add("webhook_service")
KINDS["hub_collection_repositories"]["controls"] = {"timeout"}
ALIASES = {"controller_job_templates": "controller_templates",
           "controller_workflow_job_templates": "controller_workflows",
           "workflow_job_templates": "controller_workflows",
           "gateway_users": "aap_user_accounts"}


def _require(condition, message):
    if not condition:
        raise LifecycleError(message)


def _controls(descriptor):
    return set(descriptor.get("control_fields", TRANSIENT))


def _plain(value):
    if isinstance(value, dict):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_plain(item) for item in value]
    if isinstance(value, str):
        return value.replace("{% raw %}", "").replace("{% endraw %}", "")
    return value


def _copy_containers(value):
    """Materialize lazy mappings/lists without changing scalar safety tags."""
    if isinstance(value, dict):
        return {key: _copy_containers(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_copy_containers(item) for item in value]
    return value


def _identity_value(value):
    if isinstance(value, dict):
        value = value.get("name", value.get("username"))
    _require(isinstance(value, str) and value and "{{" not in value,
             "A resource identity must be a resolved nonempty name")
    return value


def _requirements(entries):
    result = []
    for entry in entries:
        if isinstance(entry, str) and entry.lstrip().startswith("{"):
            entry = json.loads(entry)
        result.append({"name": entry} if isinstance(entry, str) else deepcopy(entry))
    return result


def _nodes(nodes):
    """CoP's named graph has no meaningful ordering or empty default options."""
    result = []
    for original in nodes:
        _require(isinstance(original, dict) and original.get("identifier"), "Workflow nodes require stable identifiers")
        item = {key: deepcopy(value) for key, value in original.items()
                if key in ("identifier", "unified_job_template") or value not in (None, "", False, [], {})}
        for field in ("success_nodes", "failure_nodes", "always_nodes"):
            if field in item:
                item[field] = sorted(item[field])
        result.append(item)
    _require(len({item["identifier"] for item in result}) == len(result), "Ambiguous workflow node identifiers")
    return sorted(result, key=lambda item: item["identifier"])


def _descriptor(variable, definition):
    kind = KINDS[variable]
    definition = deepcopy(definition)
    _require(isinstance(definition, dict), "A resource definition must be a mapping")
    if "workflow_nodes" in definition:
        _require("simplified_workflow_nodes" not in definition, "Use only one workflow-node representation")
        definition["simplified_workflow_nodes"] = definition.pop("workflow_nodes")
    _require(not (set(definition) - kind["fields"]), "Unsupported managed field in " + variable)
    if variable == "eda_rulebook_activations" and definition.get("state") in ("enabled", "disabled"):
        definition["enabled"] = definition.pop("state") == "enabled"
    _require(definition.get("state", "present") in ("present", "absent"), "Unsupported per-object state")
    _require("requirements_file" not in definition, "Resolve Hub requirements_file before lifecycle compilation")
    if variable == "hub_collection_repositories":
        definition.setdefault("private", False)
        definition.setdefault("retain_repo_versions", 0)
        definition.setdefault("remote", None)
        if definition.get("distribution"):
            distribution = definition["distribution"]
            _require(isinstance(distribution, dict) and set(distribution) <= {"name", "state"},
                     "A Hub distribution requires a named present/absent definition")
            distribution.setdefault("name", definition["name"])
            distribution.setdefault("state", "present")
            _require(distribution["state"] in ("present", "absent"), "Unsupported Hub distribution state")
    if "requirements" in definition:
        definition["requirements"] = _requirements(definition["requirements"])
    if "simplified_workflow_nodes" in definition:
        definition["simplified_workflow_nodes"] = _nodes(definition["simplified_workflow_nodes"])
    integer_fields = {"timeout", "verbosity", "forks", "job_slice_count", "scm_update_cache_timeout", "update_cache_timeout", "order"}
    for field in integer_fields & definition.keys():
        if isinstance(definition[field], str):
            _require(definition[field].isdigit(), "Invalid numeric managed field: " + field)
            definition[field] = int(definition[field])
    _require(kind["identity"] in definition, "Missing resource identity field")
    identity = {kind["identity"]: _identity_value(definition[kind["identity"]])}
    for scope in ("organization", "inventory"):
        if scope in definition:
            identity[scope] = _identity_value(definition[scope])
    query = {key if key in ("name", "username") else key + "__name": value for key, value in identity.items()}
    if kind["singleton"]:
        definition.pop("setting")
        query = {}
    key = variable + ":" + json.dumps(identity, sort_keys=True, separators=(",", ":"))
    controls = TRANSIENT | kind.get("controls", set())
    fields = sorted(set(definition) - controls)
    return {"key": key, "variable": variable, "role": kind["role"], "identity": identity,
            "endpoint": kind["endpoint"], "query": query, "singleton": kind["singleton"],
            "definition": definition, "observe_definition": deepcopy(definition),
            "managed_fields": fields, "related_required": sorted(set(fields) & COMPLEX),
            "capture_full": definition.get("state") == "absent", "order": kind["order"],
            "control_fields": sorted(controls)}


ASSIGNMENT_TYPES = {
    "organizations": "aap_organizations", "teams": "aap_teams",
    "awx.project": "controller_projects", "awx.inventory": "controller_inventories",
    "awx.credential": "controller_credentials", "awx.jobtemplate": "controller_templates",
    "awx.workflowjobtemplate": "controller_workflows", "awx.executionenvironment": "controller_execution_environments",
    "eda.project": "eda_projects", "eda.activation": "eda_rulebook_activations",
    "eda.eventstream": "eda_event_streams", "eda.decisionenvironment": "eda_decision_environments",
    "eda.edacredential": "eda_credentials", "galaxy.collectionremote": "hub_collection_remotes",
    "galaxy.ansiblerepository": "hub_collection_repositories",
}


def _assignment_descriptors(variable, definition):
    actor = "team" if variable == "gateway_role_team_assignments" else "user"
    _require(set(definition) <= {actor, "role_definition", "assignment_objects", "state"},
             "Assignments require named actors, role definitions and typed named targets")
    actor_name = _identity_value(definition.get(actor))
    role_name = _identity_value(definition.get("role_definition"))
    targets = definition.get("assignment_objects")
    _require(isinstance(targets, list) and targets, "A role assignment requires explicit typed targets")
    descriptors = []
    for target in targets:
        _require(isinstance(target, dict) and set(target) <= {"name", "type", "organization"}
                 and target.get("type") in ASSIGNMENT_TYPES, "Unsupported role-assignment target")
        target_kind = ASSIGNMENT_TYPES[target["type"]]
        target_identity = {"name": _identity_value(target.get("name"))}
        if target.get("organization"):
            target_identity["organization"] = _identity_value(target["organization"])
        target_descriptor = _descriptor(target_kind, target_identity)
        item = {actor: actor_name, "role_definition": role_name, "assignment_objects": [deepcopy(target)],
                "state": definition.get("state", "present")}
        _require(item["state"] in ("present", "absent"), "Unsupported role-assignment state")
        identity = {field: value for field, value in item.items() if field != "state"}
        key = variable + ":" + json.dumps(identity, sort_keys=True, separators=(",", ":"))
        actor_field = "name" if actor == "team" else "username"
        descriptors.append({"key": key, "variable": variable, "role": KINDS[variable]["role"],
            "identity": identity, "endpoint": KINDS[variable]["endpoint"], "query": None,
            "singleton": False, "definition": item, "observe_definition": deepcopy(item),
            "managed_fields": sorted(identity), "related_required": ["assignment_objects"],
            "capture_full": item["state"] == "absent", "order": 130, "control_fields": sorted(TRANSIENT),
            "composite": "gateway_role_assignment", "reference_only": False,
            "declared_shared_by": [], "selectors": {
                "actor": {"endpoint": G + ("teams/" if actor == "team" else "users/"),
                          "query": {actor_field: actor_name}, "identity": {actor_field: actor_name}},
                "role_definition": {"endpoint": G + "role_definitions/", "query": {"name": role_name}, "identity": {"name": role_name}},
                "target": {**{field: target_descriptor[field] for field in ("endpoint", "query", "identity")}, "content_type": target["type"]}}})
    return descriptors


def _galaxy_descriptor(name, credentials):
    _require(isinstance(credentials, list), "Organization Galaxy credentials must be a named list")
    descriptor = _descriptor("organization_galaxy_credentials", {
        "name": name, "galaxy_credentials": [_identity_value(item) for item in credentials]})
    descriptor.update({"composite": "organization_galaxy_credentials",
                       "native_module": "ansible.controller.organization", "reference_only": False,
                       "declared_shared_by": []})
    return descriptor


def _active_consumers(consumers, state, selected_project):
    """Policy can name future consumers; only evidenced installations activate."""
    return sorted(consumer for consumer in set(consumers) if consumer == "base"
                  or consumer == selected_project
                  or state.get("projects", {}).get(consumer, {}).get("status") == "present")


def _policy_references(resources, state, shared, project):
    """Code-only dependencies are optional reads, never implicit installations."""
    if not project:
        return
    for entry in shared:
        if project == "base" or project not in entry["shared_by"] or not entry.get("shared_object"):
            continue
        variable = ALIASES.get(entry["variable"], entry["variable"])
        _require(variable in KINDS, "Unsupported typed shared-resource metadata")
        reference = _descriptor(variable, entry["identity"])
        key = reference["key"]
        if key in resources:
            continue
        previous = state.get("objects", {}).get(key)
        if previous:
            for field in ("observe_definition", "managed_fields", "related_required", "references"):
                if field in previous["descriptor"]:
                    reference[field] = deepcopy(previous["descriptor"][field])
            if previous["managed"]["exists"]:
                reference["expected_id"] = previous["managed"]["id"]
        reference.update({"reference_only": True, "optional_reference": True,
                          "declared_shared_by": deepcopy(entry["shared_by"]),
                          "preserve_opaque_reference": _masked(previous["managed"]["definition"]) if previous else False})
        resources[key] = reference


def _propagate_policy_consumers(resources, state, project):
    # Keeping a referenced template also keeps the explicit dependencies needed
    # to run it. Follow the already compiled/recorded graph, never playbook text.
    pending = list(resources)
    while pending:
        source = resources[pending.pop()]
        consumers = set(_active_consumers(source.get("declared_shared_by", []), state, project)) - {"base"}
        for key in source.get("references", []):
            target = resources[key]
            previous = set(target.get("declared_shared_by", []))
            if not consumers <= previous:
                target["declared_shared_by"] = sorted(previous | consumers)
                pending.append(key)


def usecase_lifecycle_compile(cop_variables, state=None, project=None, desired_state="present"):
    """Compile selected CoP variables, or recover all saved removal descriptors."""
    state = state or {}
    if desired_state == "absent":
        _require(project in state.get("projects", {}), "No recorded project provenance for removal")
        keys = {key for phase in state["projects"][project]["phases"].values() for key in phase["resources"]}
        return [deepcopy(state["objects"][key]["descriptor"]) for key in sorted(keys)]
    _require(desired_state == "present" and isinstance(cop_variables, dict), "Invalid compiler input")
    resources = {}
    shared = deepcopy(cop_variables.get("usecase_shared_resources", []))
    _require(isinstance(shared, list), "Shared resource metadata must be a list")
    for entry in shared:
        _require(isinstance(entry, dict) and isinstance(entry.get("identity"), dict) and entry["identity"]
                 and isinstance(entry.get("shared_by"), list) and all(isinstance(item, str) and item for item in entry["shared_by"]),
                 "Shared resource metadata requires scoped identity and named consumers")
        entry["shared_by"] = _active_consumers(entry["shared_by"], state, project)
    for original, entries in cop_variables.items():
        variable = ALIASES.get(original, original)
        if variable not in KINDS:
            _require(not (original.startswith(("controller_", "gateway_", "eda_", "hub_", "aap_")) and isinstance(entries, (dict, list))),
                     "Unsupported CoP resource variable: " + original)
            continue
        if variable.endswith("_settings"):
            if isinstance(entries, list):
                settings = {}
                for entry in entries:
                    _require(set(entry) == {"settings"}, "Unsupported settings wrapper")
                    settings.update(entry["settings"])
            else:
                settings = entries
            _require(isinstance(settings, dict), "Settings must be a mapping")
            entries = [{"setting": name, "settings": {name: value}} for name, value in settings.items()]
        _require(isinstance(entries, list), "Resource definitions must be lists: " + variable)
        for definition in entries:
            definition = deepcopy(definition)
            if variable in ("gateway_role_team_assignments", "gateway_role_user_assignments"):
                for descriptor in _assignment_descriptors(variable, definition):
                    _require(descriptor["key"] not in resources, "Duplicate role-assignment identity")
                    resources[descriptor["key"]] = descriptor
                continue
            if variable == "aap_organizations" and "galaxy_credentials" in definition:
                association = _galaxy_descriptor(definition["name"], definition.pop("galaxy_credentials"))
                _require(association["key"] not in resources, "Duplicate Galaxy credential association")
                resources[association["key"]] = association
            descriptor = _descriptor(variable, definition)
            descriptor["declared_shared_by"] = sorted({consumer for entry in shared
                if entry.get("variable") == variable and all(descriptor["identity"].get(field) == value for field, value in entry.get("identity", {}).items())
                for consumer in entry.get("shared_by", [])})
            descriptor["reference_only"] = ("base" in descriptor["declared_shared_by"]
                and variable in ("controller_credentials", "eda_credentials"))
            if variable == "hub_collection_remotes" and "base" in descriptor["declared_shared_by"]:
                auth_fields = {"token", "password", "client_key", "proxy_password"}
                descriptor["omitted_auth_fields"] = sorted(set(descriptor["definition"]) & auth_fields)
                descriptor["requires_opaque_version"] = True
                for field in descriptor["omitted_auth_fields"]:
                    descriptor["definition"].pop(field)
                    descriptor["observe_definition"].pop(field)
                descriptor["managed_fields"] = sorted(set(descriptor["definition"]) - _controls(descriptor))
            _require(not descriptor["reference_only"] or definition.get("state", "present") == "present",
                     "A base-owned shared credential cannot be an absence tombstone")
            key = descriptor["key"]
            _require(key not in resources, "Duplicate resource identity")
            previous = state.get("objects", {}).get(key)
            if previous:
                if previous["managed"]["exists"]:
                    descriptor["expected_id"] = previous["managed"]["id"]
                observed = deepcopy(previous["descriptor"]["observe_definition"])
                observed.update(descriptor["definition"])
                for field in descriptor.get("omitted_auth_fields", []):
                    observed.pop(field, None)
                descriptor["observe_definition"] = observed
                descriptor["managed_fields"] = sorted(set(observed) - _controls(descriptor))
                descriptor["related_required"] = sorted(set(observed) & COMPLEX)
            resources[key] = descriptor
    _policy_references(resources, state, shared, project)
    _add_references(resources, state, shared)
    _propagate_policy_consumers(resources, state, project)
    return sorted(resources.values(), key=lambda item: (item["order"], item["key"]))


def _add_references(resources, state, shared):
    """References are consumers even when their parent is declared elsewhere."""
    known = {**{key: record["descriptor"] for key, record in state.get("objects", {}).items()}, **resources}
    for entry in shared:
        variable = ALIASES.get(entry.get("variable"), entry.get("variable"))
        _require(variable in KINDS, "Unsupported typed shared-resource metadata")
        descriptor = _descriptor(variable, entry["identity"])
        descriptor["declared_shared_by"] = sorted(entry["shared_by"])
        known.setdefault(descriptor["key"], descriptor)
    for source in list(resources.values()):
        if source["definition"].get("state") == "absent":
            source["references"] = []
            continue
        eda = source["variable"].startswith("eda_")
        fields = {"organization": "aap_organizations", "inventory": "controller_inventories",
                  "project": "eda_projects" if eda else "controller_projects",
                  "source_project": "controller_projects", "execution_environment": "controller_execution_environments",
                  "default_environment": "controller_execution_environments", "credential_type": "eda_credential_types" if eda else "controller_credential_types",
                  "credential": "eda_credentials" if eda else "controller_credentials",
                  "credentials": "eda_credentials" if eda else "controller_credentials",
                  "eda_credentials": "eda_credentials", "eda_credential": "eda_credentials",
                  "credential_name": "eda_credentials", "decision_environment": "eda_decision_environments",
                  "team": "aap_teams", "user": "aap_user_accounts", "role_definition": "gateway_role_definitions",
                  "galaxy_credentials": "controller_credentials", "labels": "controller_labels"}
        if source["variable"] == "hub_collection_repositories":
            fields["remote"] = "hub_collection_remotes"
        extra_values, extra_scopes = {}, {}
        if source.get("composite") == "organization_galaxy_credentials":
            fields["_galaxy_org"] = "aap_organizations"
            extra_values["_galaxy_org"] = source["identity"]["name"]
        for index, target in enumerate(source["definition"].get("assignment_objects", [])):
            field = "_assignment_target_" + str(index)
            fields[field] = ASSIGNMENT_TYPES[target["type"]]
            extra_values[field] = target["name"]
            extra_scopes[field] = target.get("organization")
        for node in source["definition"].get("simplified_workflow_nodes", []):
            if node.get("approval_node"):
                continue
            name = _identity_value(node.get("unified_job_template"))
            candidates = [item for item in known.values()
                          if item["variable"] in ("controller_templates", "controller_workflows", "controller_projects", "controller_inventory_sources") and item["identity"].get("name") == name]
            node_scope = node.get("lookup_organization", source["identity"].get("organization"))
            if node_scope:
                scoped_candidates = []
                for item in candidates:
                    organization = item["identity"].get("organization")
                    if organization is None and item["identity"].get("inventory"):
                        inventories = [parent for parent in known.values() if parent["variable"] == "controller_inventories"
                                       and parent["identity"].get("name") == item["identity"]["inventory"]]
                        if len(inventories) == 1:
                            organization = inventories[0]["identity"].get("organization")
                    if organization == node_scope:
                        scoped_candidates.append(item)
                candidates = scoped_candidates
            _require(len(candidates) == 1, "Workflow dependencies require an unambiguous declared or tracked template")
            field = "_node_" + node["identifier"]
            fields[field] = candidates[0]["variable"]
            extra_values[field] = name
            extra_scopes[field] = node_scope
        source["references"] = []
        for field, variable in fields.items():
            value = extra_values.get(field, source["definition"].get(field))
            if value in (None, "", []):
                continue
            names = value if isinstance(value, list) else [value]
            for name in names:
                name = _identity_value(name)
                identity_field = KINDS[variable]["identity"]
                candidates = [item for item in known.values() if item["variable"] == variable and item["identity"].get(identity_field) == name]
                scope = extra_scopes.get(field, source["identity"].get("organization"))
                scoped = [item for item in candidates if item["identity"].get("organization") == scope]
                if scoped:
                    candidates = scoped
                _require(len(candidates) <= 1, "A referenced identity has ambiguous scope")
                if candidates:
                    target = candidates[0]
                    identity = deepcopy(target["identity"])
                else:
                    identity = {identity_field: name}
                    if scope and variable not in ("aap_organizations", "controller_credential_types", "eda_credential_types", "controller_execution_environments"):
                        identity["organization"] = scope
                reference = _descriptor(variable, identity)
                key = reference["key"]
                source["references"].append(key)
                if key in resources:
                    continue
                if key in known:
                    reference["observe_definition"] = deepcopy(known[key]["observe_definition"])
                    reference["managed_fields"] = deepcopy(known[key]["managed_fields"])
                    reference["related_required"] = deepcopy(known[key]["related_required"])
                reference.update({"reference_only": True, "declared_shared_by": deepcopy(known.get(key, {}).get("declared_shared_by", [])),
                                  "preserve_opaque_reference": _masked(state.get("objects", {}).get(key, {}).get("managed", {}).get("definition", {}))})
                resources[key] = reference
                known[key] = reference
    # A retained template also needs its saved runtime dependencies. Follow only
    # the explicit graph already recorded by earlier tracked applications.
    pending = list(resources)
    visited = set()
    while pending:
        key = pending.pop()
        if key in visited:
            continue
        visited.add(key)
        reference = resources[key]
        if not reference.get("reference_only"):
            continue
        for dependency in state.get("objects", {}).get(key, {}).get("descriptor", {}).get("references", []):
            _require(dependency in known, "A saved dependency lacks lifecycle provenance")
            reference.setdefault("references", []).append(dependency)
            if dependency in resources:
                continue
            previous = known[dependency]
            inherited = _descriptor(previous["variable"], previous["identity"])
            inherited.update({"reference_only": True, "declared_shared_by": deepcopy(previous.get("declared_shared_by", [])),
                              "observe_definition": deepcopy(previous["observe_definition"]),
                              "managed_fields": deepcopy(previous["managed_fields"]),
                              "related_required": deepcopy(previous["related_required"]),
                              "preserve_opaque_reference": _masked(state["objects"][dependency]["managed"]["definition"])})
            resources[dependency] = inherited
            pending.append(dependency)


def _named(value, field):
    if isinstance(value, dict):
        if "results" in value:
            return [_named(item, field) for item in value["results"]]
        value = value.get("name", value.get("username"))
    if isinstance(value, list):
        return [_named(item, field) for item in value]
    _require(isinstance(value, str) or value is None, "Missing named relation: " + field)
    return value


def _project_value(value, shape):
    if isinstance(shape, dict) and isinstance(value, dict):
        output = {key: _project_value(item, shape.get(key, item)) for key, item in value.items()}
        for key in shape:
            if key not in value and any(word in key.lower() for word in ("password", "secret", "token", "api_key")):
                output[key] = deepcopy(MASKED)
            elif key not in value:
                raise LifecycleError("A selected managed field is absent from the capture")
        return output
    if isinstance(value, str) and "$encrypted$" in value:
        return deepcopy(MASKED)
    if isinstance(value, list):
        return [_project_value(item, item) for item in value]
    return deepcopy(value)


def _public(value):
    """Keep observable values of a read-only reference, never secret masks."""
    if isinstance(value, dict):
        return {key: _public(item) for key, item in value.items() if item != MASKED}
    if isinstance(value, list):
        return [_public(item) for item in value if item != MASKED]
    return deepcopy(value)


def _readable_matches(current, expected):
    if current == MASKED:
        return True
    if isinstance(expected, dict):
        return isinstance(current, dict) and all(key in current and _readable_matches(current[key], value) for key, value in expected.items())
    if isinstance(expected, list):
        return isinstance(current, list) and len(current) == len(expected) and all(_readable_matches(left, right) for left, right in zip(current, expected))
    return current == expected


def _reference_matches(current, expected):
    if current == MASKED:
        return True
    if isinstance(expected, dict):
        return isinstance(current, dict) and all(_reference_matches(current[key], value) for key, value in expected.items() if key in current)
    return current == expected


def usecase_lifecycle_observe(descriptor, api_response):
    """Normalize native GETs; expanded CoP data supplies graph/survey fields."""
    response = deepcopy(api_response)
    if isinstance(response, dict) and "results" in response:
        _require(response.get("next") in (None, ""), "Incomplete paginated observation")
        _require(response.get("count", len(response["results"])) == len(response["results"]), "Incomplete observation count")
        response = response["results"]
    if isinstance(response, list):
        _require(len(response) <= 1, "Ambiguous resource identity")
        response = response[0] if response else None
    if response is None:
        _require(not descriptor["singleton"], "Missing settings response")
        return {"exists": False, "id": None, "definition": {}}
    _require(isinstance(response, dict), "Observation must be an API object or result list")
    if descriptor["singleton"]:
        name = descriptor["identity"]["setting"]
        _require(name in response, "Missing selected setting in API response")
        return {"exists": True, "id": descriptor["endpoint"], "definition": {"settings": {name: response[name]}}}
    identifier = response.get("id", response.get("pulp_href"))
    _require(identifier is not None, "Existing resource has no verified identity")
    summary = response.get("summary_fields", {})
    if descriptor["variable"] == "eda_event_streams" and "eda_credential" in response:
        summary.setdefault("credential_name", response["eda_credential"])
    if descriptor["variable"] == "eda_decision_environments" and "eda_credential" in response:
        summary.setdefault("eda_credential", response["eda_credential"])
    expanded = _plain(response.get("lifecycle_definition", {}))
    if "workflow_nodes" in expanded and "simplified_workflow_nodes" not in expanded:
        expanded["simplified_workflow_nodes"] = expanded.pop("workflow_nodes")
    definition = {}
    if descriptor.get("capture_full"):
        _require(response.get("lifecycle_capture_complete") is True and expanded,
                 "An existing absence tombstone requires a complete native reversible capture")
        fields = sorted(set(expanded) - _controls(descriptor))
    else:
        fields = descriptor["managed_fields"]
    for field in fields:
        shape = expanded[field] if descriptor.get("capture_full") else descriptor["observe_definition"][field]
        if field in COMPLEX or field == "assignment_objects":
            _require(field in expanded, "Native related-object capture is required for " + field)
            value = expanded[field]
        elif field in RELATIONS or field in RELATION_LISTS or field in ("authenticator", "credential_name", "eda_credential", "eda_credentials", "event_streams"):
            value = _named(expanded.get(field, summary.get(field, response.get(field))), field)
            _require(value is not None or shape is None, "Missing selected relation: " + field)
        elif field in response:
            value = response[field]
        elif field == "enabled" and "is_enabled" in response:
            value = response["is_enabled"]
        elif field == "requirements" and "requirements_file" in response:
            document = yaml.safe_load(response["requirements_file"] or "{}")
            value = document.get("collections", [])
        elif field in expanded:
            value = expanded[field]
        elif any(word in field.lower() for word in ("password", "secret", "token")):
            value = deepcopy(MASKED)
        else:
            raise LifecycleError("Missing selected field in native observation: " + field)
        if isinstance(shape, (dict, list)) and isinstance(value, str):
            value = yaml.safe_load(value) if value else type(shape)()
        if field == "retain_repo_versions" and value is None:
            value = 0
        if field == "simplified_workflow_nodes":
            definition[field] = _nodes(value)
        elif field in COMPLEX:
            definition[field] = _project_value(value, value)
        elif field == "requirements":
            definition[field] = _requirements(value)
        else:
            definition[field] = _project_value(value, shape)
    for field, expected in descriptor["identity"].items():
        actual = expanded.get(field, summary.get(field, response.get(field)))
        actual = actual if isinstance(expected, (dict, list)) else _named(actual, field)
        _require(actual == expected,
                 "Observed resource does not match the selected scoped identity")
    if descriptor.get("reference_only") and not descriptor.get("preserve_opaque_reference"):
        definition = _public(definition)
    version = next((response[field] for field in ("modified", "modified_at", "updated_at", "pulp_last_updated")
                    if isinstance(response.get(field), str) and response[field]), None)
    result = {"exists": True, "id": str(identifier), "definition": definition, "version": version}
    if "lifecycle_children" in response:
        result["children"] = deepcopy(response["lifecycle_children"])
        result["children_complete"] = response.get("lifecycle_children_complete") is True
    if "lifecycle_components" in response:
        result["components"] = deepcopy(response["lifecycle_components"])
    return result


def _masked(value):
    if value == MASKED:
        return True
    if isinstance(value, dict):
        return any(_masked(item) for item in value.values())
    if isinstance(value, list):
        return any(_masked(item) for item in value)
    return False


def _matches(current, expected):
    if isinstance(expected, dict) and expected != MASKED:
        return isinstance(current, dict) and all(key in current and current[key] == value for key, value in expected.items())
    return current == expected


def _observation(observations, key):
    _require(key in observations, "Missing observation for selected resource")
    result = observations[key]
    _require(isinstance(result, dict) and type(result.get("exists")) is bool and isinstance(result.get("definition"), dict), "Malformed resource observation")
    _require(not result["exists"] or result.get("id") is not None, "Existing resource has no provenance identity")
    return deepcopy(result)


def _check_record(record, observed):
    _require(set(record["shared_by"]) == set(record["contributions"]), "Inconsistent shared-consumer provenance")
    managed = record["managed"]
    _require(managed["exists"] == observed["exists"] and managed["id"] == observed["id"], "Resource identity changed since managed apply")
    _require(_matches(observed["definition"], managed["definition"]), "Managed fields changed after apply; explicit reconciliation is required")
    if _masked(managed["definition"]) or record["descriptor"].get("requires_opaque_version"):
        _require(managed.get("version") and managed["version"] == observed.get("version"),
                 "An opaque secret-bearing resource changed or lacks a modification version")
    if "components" in managed:
        _require(managed["components"] == observed.get("components"), "A managed component changed after apply")


def _effective(record):
    result = deepcopy(record["baseline"]["definition"])
    contributions = {}
    requirement_documents = []
    intents = set()
    for phases in record["contributions"].values():
        for definition in phases.values():
            intents.add(definition.get("state", "present"))
            for field, value in definition.items():
                if field in _controls(record["descriptor"]) or field == "_reference_only":
                    continue
                if field == "requirements":
                    requirement_documents.append({"collections": value})
                    continue
                if field == "galaxy_credentials":
                    contributions.setdefault(field, [])
                    contributions[field] += [name for name in value if name not in contributions[field]]
                    continue
                _require(field not in contributions or contributions[field] == value,
                         "Incompatible shared-object contributions; version selection remains deferred")
                contributions[field] = value
    result.update(contributions)
    if "galaxy_credentials" in contributions:
        original = record["baseline"]["definition"].get("galaxy_credentials", [])
        result["galaxy_credentials"] = original + [name for name in contributions["galaxy_credentials"] if name not in original]
    _require(len(intents) <= 1, "A shared consumer requires presence while another requires absence")
    result["state"] = next(iter(intents), "present")
    if requirement_documents:
        result["requirements"] = usecase_lifecycle_hub_requirements(
            {"collections": result.get("requirements", [])}, requirement_documents)["collections"]
    return result


def usecase_lifecycle_plan(state, instance_key, project, desired_state, resources, observations, phase="content"):
    """Prepare effects. Pending persistence never releases existing consumers."""
    _require(desired_state in ("present", "absent") and project and phase, "Invalid lifecycle selection")
    _require(isinstance(state, dict) and state.get("schema_version") == 1, "A native initialized lifecycle state is required")
    _require(state.get("instance_key") == instance_key, "Lifecycle state belongs to another instance")
    _require(not state.get("lifecycle_pending"), "An unfinished lifecycle plan requires explicit reconciliation")
    # Native lazy-container deepcopy also copies its templating context. Resolve
    # containers once, retaining scalar objects/tags, before isolated plan copies.
    # Rationale: ../../README.md#use-case-lifecycle-supporting-code.
    state = _copy_containers(state)
    resources = _copy_containers(resources)
    observations = _copy_containers(observations)
    result_state = deepcopy(state)
    _require(isinstance(result_state.get("projects"), dict) and isinstance(result_state.get("objects"), dict), "Invalid lifecycle state maps")
    selected = {item["key"]: deepcopy(item) for item in resources}
    _require(len(selected) == len(resources), "Duplicate selected resource")
    projects, objects = result_state["projects"], result_state["objects"]
    if desired_state == "present":
        # A missing optional runtime prerequisite must not install it or block
        # other demos. Previously tracked disappearance remains an error below.
        selected = {key: item for key, item in selected.items() if not
                    (item.get("optional_reference") and key not in objects
                     and not _observation(observations, key)["exists"])}
    old_project = projects.get(project, {"phases": {}})
    if desired_state == "absent":
        _require(project in projects, "No recorded project provenance for removal")
        old_keys = {key for data in old_project["phases"].values() for key in data["resources"]}
        _require(set(selected) == old_keys, "Removal must include every recorded phase")
    else:
        old_keys = set(old_project["phases"].get(phase, {}).get("resources", []))
        _require(old_keys <= set(selected), "Remove recorded resources through the complete removal workflow")
    actions, removed = [], []
    for key, descriptor in selected.items():
        observed = _observation(observations, key)
        if "distribution" in descriptor["managed_fields"] and observed["exists"]:
            component = observed.get("components", {}).get("distribution")
            _require(component is not None, "Distribution mutation requires native component provenance")
            _require(not component["exists"] or (component.get("id") and component.get("modified")),
                     "An existing distribution needs identity and modification provenance")
        if descriptor.get("requires_opaque_version"):
            _require(observed["exists"] and observed.get("version"),
                     "A shared authenticated remote needs its existing modification version")
        if descriptor.get("reference_only"):
            _require(observed["exists"] and _reference_matches(observed["definition"], descriptor["definition"]),
                     "A read-only dependency reference does not match observable fields")
            if not descriptor.get("preserve_opaque_reference"):
                observed["definition"] = _public(observed["definition"])
        if key in objects:
            record = objects[key]
            _check_record(record, observed)
            for field, value in observed["definition"].items():
                _require(field in record["managed"]["definition"] or not _masked(value),
                         "Prior newly managed secret values are unavailable")
                record["baseline"]["definition"].setdefault(field, deepcopy(value))
        else:
            _require(desired_state == "present", "Missing object ownership provenance")
            _require(not _masked(observed["definition"]), "Prior secret values are unavailable; reversal cannot be established")
            record = {"descriptor": deepcopy(descriptor), "baseline": deepcopy(observed),
                      "managed": deepcopy(observed), "shared_by": [], "contributions": {}}
            objects[key] = record
        for consumer in descriptor.get("declared_shared_by", []):
            if consumer == project:
                continue
            if consumer == "base" and consumer not in record["contributions"]:
                _require(observed["exists"], "A declared shared prerequisite must already exist")
                record["contributions"][consumer] = {"baseline": {**deepcopy(observed["definition"]), "_reference_only": True}}
            elif consumer != "base" and projects.get(consumer, {}).get("status") == "present":
                record["contributions"].setdefault(consumer, {"content": {
                    **deepcopy(descriptor["identity"]), "state": "present", "_reference_only": True}})
                content = projects[consumer]["phases"].setdefault("content", {"resources": []})
                content["resources"] = sorted(set(content["resources"]) | {key})
        released_reference = desired_state == "absent" and all(
            definition.get("_reference_only") for definition in record["contributions"].get(project, {}).values())
        if desired_state == "present":
            contribution = deepcopy(descriptor["identity"] if descriptor.get("reference_only") else descriptor["definition"])
            if descriptor.get("reference_only"):
                contribution["_reference_only"] = True
            contribution.setdefault("state", "present")
            record["contributions"].setdefault(project, {})[phase] = contribution
        else:
            _require(project in record["contributions"], "Missing project resource ownership")
            del record["contributions"][project]
        record["shared_by"] = sorted(record["contributions"])
        effective = _effective(record)
        action = deepcopy(record["descriptor"])
        canonical_reference = action.get("reference_only", False) and descriptor.get("reference_only", False)
        action.update({"definition": effective, "observe_definition": deepcopy(effective),
                       "managed_fields": sorted(set(effective) - _controls(action)), "related_required": sorted(set(effective) & COMPLEX)})
        action["reference_only"] = descriptor.get("reference_only", False)
        remaining_are_references = record["shared_by"] and all(
            definition.get("_reference_only") for phases in record["contributions"].values() for definition in phases.values())
        active_references = set(record["shared_by"]) - {"base"}
        effective_fields = {field: value for field, value in effective.items() if field not in _controls(action)}
        already_effective = (_readable_matches(observed["definition"], effective_fields)
                             if _masked(observed["definition"]) else _matches(observed["definition"], effective_fields))
        if ((remaining_are_references and (active_references or already_effective))
                or (released_reference and record["shared_by"] and already_effective)):
            action.update({"definition": deepcopy(observed["definition"]), "observe_definition": deepcopy(observed["definition"]),
                           "managed_fields": sorted(observed["definition"]), "reference_only": True})
            action["definition"]["state"] = "present"
        if desired_state == "present":
            action["definition"].update({field: deepcopy(value) for field, value in descriptor["definition"].items() if field in _controls(descriptor) and field != "state"})
        action.pop("expected_id", None)
        if observed["exists"]:
            action["expected_id"] = observed["id"]
        if observed.get("components", {}).get("distribution", {}).get("exists") and action["definition"].get("distribution", {}).get("state", "present") == "present":
            action["expected_component_ids"] = {"distribution": observed["components"]["distribution"]["id"]}
        action["allow_opaque_secret_write"] = not record["baseline"]["exists"]
        if not record["shared_by"]:
            removed.append(key)
            if not record["baseline"]["exists"]:
                action["definition"]["state"] = "absent"
                if action.get("composite") == "organization_galaxy_credentials":
                    action["definition"] = {"name": action["identity"]["name"], "galaxy_credentials": [], "state": "present"}
                    action["observe_definition"] = deepcopy(action["definition"])
                    action["managed_fields"] = ["galaxy_credentials", "name"]
                    action["allow_missing_container"] = True
        record["descriptor"] = deepcopy(action)
        record["descriptor"]["reference_only"] = canonical_reference
        actions.append(action)
    if desired_state == "present":
        projects.setdefault(project, {"phases": {}})["phases"][phase] = {"resources": sorted(selected)}
        projects[project]["status"] = "present"
    else:
        projects[project] = {"status": "absent", "phases": {}}
    actions.sort(key=lambda item: (item["order"], item["key"]), reverse=desired_state == "absent")
    marker = {"project": project, "phase": phase, "desired_state": desired_state,
              "token": state.get("operation", {}).get("token")}
    pending_state = deepcopy(state)
    pending_state["lifecycle_pending"] = marker
    plan = {"pending_state": pending_state, "result_state": result_state,
            "apply": [item for item in actions if not item.get("reference_only") and not
                      (item["definition"].get("state") == "absent" and not observations[item["key"]]["exists"])],
            "verify": deepcopy(actions), "operation": marker, "removed_keys": removed,
            "preconditions": deepcopy(observations)}
    for action in plan["apply"]:
        _validate_children(plan, action, observations[action["key"]])
    return plan


def _validate_children(plan, descriptor, current):
    if descriptor["variable"] not in PARENTS or descriptor["definition"].get("state") != "absent" or not current["exists"]:
        return
    _require(current.get("children_complete") is True, "Parent deletion requires complete native child coverage")
    saved = plan["pending_state"]["objects"].get(descriptor["key"])
    permitted = {}
    if saved and descriptor["variable"] not in EXPLICIT_CHILD_PARENTS and not saved["baseline"]["exists"] and saved["managed"].get("children_complete"):
        permitted = {(item["kind"], str(item["id"])): item.get("modified") for item in saved["managed"].get("children", [])}
    tracked = {}
    for key, record in plan["pending_state"]["objects"].items():
        if record["managed"]["exists"]:
            tracked[(record["descriptor"]["variable"], str(record["managed"]["id"]))] = key
    deleting = {item["key"] for item in plan["verify"] if item["definition"].get("state") == "absent"}
    for child in current.get("children", []):
        identity = (child["kind"], str(child["id"]))
        key = tracked.get(identity)
        if key:
            _require(key in deleting, "A retained tracked child prevents parent deletion")
            before = plan["preconditions"][key]
            permitted[identity] = before.get("version")
        _require(identity in permitted, "An untracked child prevents parent deletion")
        _require(permitted[identity] and child.get("modified") == permitted[identity],
                 "A child changed or lacks its recorded modification version")


def usecase_lifecycle_validate_step(plan, descriptor, observations):
    """Reject edits after planning; allow a proven already-completed step."""
    key = descriptor["key"]
    before = _observation(plan["preconditions"], key)
    current = _observation(observations, key)
    if descriptor.get("allow_missing_container") and not current["exists"]:
        return True
    if current.get("components") != before.get("components"):
        receipt = plan.get("step_receipts", {}).get(key, {})
        _require(receipt.get("components") == current.get("components"), "A component changed after lifecycle planning")
    _validate_children(plan, descriptor, current)
    same_fields = all(current.get(field) == before.get(field) for field in ("exists", "id", "definition"))
    if same_fields and (_masked(current["definition"]) or descriptor.get("requires_opaque_version")):
        _require(before.get("version") and current.get("version") == before["version"],
                 "An opaque resource changed after lifecycle planning")
    if same_fields:
        return True
    absent = descriptor["definition"].get("state") == "absent"
    if absent and not current["exists"]:
        return True
    if not absent and current["exists"]:
        receipt = plan.get("step_receipts", {}).get(key)
        expected_id = before["id"] if before["exists"] else (receipt or {}).get("id")
        _require(expected_id is not None and current["id"] == expected_id,
                 "A changed or newly appeared identity needs a verified step receipt")
        if _masked(current["definition"]) or descriptor.get("requires_opaque_version"):
            _require(receipt and receipt.get("version") and receipt["version"] == current.get("version"),
                     "Opaque repeat needs the verified write modification version")
        expected = {field: value for field, value in descriptor["definition"].items() if field not in _controls(descriptor)}
        _require(_readable_matches(current["definition"], expected) if _masked(current["definition"])
                 else _matches(current["definition"], expected), "Managed fields changed after lifecycle planning")
        return True
    raise LifecycleError("Resource existence changed after lifecycle planning")


def usecase_lifecycle_validate_result(descriptor, observations):
    """Verify the goal, rather than merely an allowed precondition."""
    current = _observation(observations, descriptor["key"])
    if descriptor.get("allow_missing_container") and not current["exists"]:
        return True
    if descriptor["definition"].get("state") == "absent":
        _require(not current["exists"], "Lifecycle result still exists")
        return True
    _require(current["exists"], "Lifecycle result is missing")
    expected_id = descriptor.get("expected_id")
    _require(expected_id is None or current["id"] == expected_id, "Lifecycle result has a different identity")
    for component, identifier in descriptor.get("expected_component_ids", {}).items():
        actual = current.get("components", {}).get(component, {})
        _require(actual.get("exists") and actual.get("id") == identifier, "Lifecycle result replaced a managed component")
    expected = {field: value for field, value in descriptor["definition"].items() if field not in _controls(descriptor)}
    if descriptor.get("requires_opaque_version"):
        _require(current.get("version"), "The authenticated remote result lacks a modification version")
    if _masked(current["definition"]):
        _require(descriptor.get("allow_opaque_secret_write") and current.get("version"),
                 "Masked fields require a newly owned resource and modification version")
        _require(_readable_matches(current["definition"], expected), "Lifecycle result has different readable fields")
    else:
        _require(_matches(current["definition"], expected), "Lifecycle result has different managed fields")
    return True


def usecase_lifecycle_commit(plan, observations_after):
    """Commit only fully verified outcomes; failure leaves the pending state."""
    _require(plan["pending_state"].get("lifecycle_pending") == plan["operation"], "Plan provenance does not match pending state")
    state = deepcopy(plan["result_state"])
    for descriptor in plan["verify"]:
        key = descriptor["key"]
        observed = _observation(observations_after, key)
        usecase_lifecycle_validate_result(descriptor, observations_after)
        expected_absent = descriptor["definition"].get("state") == "absent"
        cleared_missing_association = (
            descriptor.get("composite") == "organization_galaxy_credentials"
            and descriptor.get("allow_missing_container") is True
            and descriptor["definition"].get("galaxy_credentials") == []
            and not observed["exists"]
        )
        _require(observed["exists"] != expected_absent or cleared_missing_association,
                 "Lifecycle verification did not reach desired existence")
        if not expected_absent and observed["exists"]:
            previous = state["objects"][key]["managed"]
            if previous["exists"]:
                _require(previous["id"] == observed["id"], "Apply replaced an existing object identity")
        state["objects"][key]["managed"] = observed
        if observed["exists"]:
            state["objects"][key]["descriptor"]["expected_id"] = observed["id"]
    for key in plan["removed_keys"]:
        del state["objects"][key]
    # Native claim/CAS metadata is owned by the caller, not this filter.
    state["operation"] = deepcopy(plan["pending_state"].get("operation"))
    return state


def usecase_lifecycle_variables(descriptors):
    """Return only effective CoP variables; no original definitions leak in."""
    variables = {}
    for descriptor in descriptors:
        if descriptor.get("reference_only") or descriptor.get("composite") == "organization_galaxy_credentials":
            continue
        variable = descriptor["variable"]
        definition = deepcopy(descriptor["definition"])
        if "requirements" in definition:
            definition["requirements"] = [json.dumps(entry, sort_keys=True) for entry in _requirements(definition["requirements"])]
        if variable == "gateway_settings":
            variables.setdefault(variable, {}).update(definition["settings"])
        else:
            if variable == "controller_settings":
                definition.pop("state", None)
            variables.setdefault(variable, []).append(definition)
    # Pinned CoP prefers this defined legacy alias for workflow parents but
    # uses the canonical input for nodes. Both must contain only this plan.
    if "controller_workflows" in variables:
        variables["workflow_job_templates"] = variables["controller_workflows"]
    return variables


def usecase_lifecycle_variable_names(_value=None):
    return sorted(set(KINDS) | set(ALIASES))


def usecase_lifecycle_hub_requirements(base, consumer_requirements):
    """Union identical pins; differing pins require the deferred version choice."""
    collections = {}
    for document in [base] + list(consumer_requirements):
        _require(isinstance(document, dict) and set(document) <= {"collections"}, "Hub requirements must contain only collections")
        for item in document.get("collections", []):
            entry = {"name": item} if isinstance(item, str) else deepcopy(item)
            _require(isinstance(entry, dict) and entry.get("name"), "Invalid Hub collection requirement")
            name = entry["name"]
            _require(name not in collections or collections[name] == entry, "Incompatible Hub collection pins; shared versioning is deferred")
            collections[name] = entry
    return {"collections": [collections[name] for name in sorted(collections)]}


class FilterModule:
    """Expose pure filters without introducing another effect/persistence layer."""

    def filters(self):
        return {name: globals()[name] for name in (
            "usecase_lifecycle_compile", "usecase_lifecycle_observe", "usecase_lifecycle_plan",
            "usecase_lifecycle_commit", "usecase_lifecycle_variables", "usecase_lifecycle_variable_names",
            "usecase_lifecycle_hub_requirements", "usecase_lifecycle_validate_step",
            "usecase_lifecycle_validate_result")}
