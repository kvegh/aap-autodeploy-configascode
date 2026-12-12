# AutoDeploy acceptance checks: types, counts and examples

**293 was the number of successful Ansible task executions in one deployed-base
check, not 293 independent tests.** The checker has **17 assertion definitions
containing 63 conditions**, across **46 task definitions**. Its separate local
regression suite has **8 test methods**, expanding to **12 cases**.

This explains the checker at executable version **0.28.6**, source revision
`c9bc90fa8b8ebe78690dae7e26849e620431bc20`. It documents existing behavior; it does
not add checks or change deployment. Start with the
[README's deployed-base procedure](README.md#deployed-aap-base-checks).

## What the numbers mean

An assertion definition is an `ansible.builtin.assert` task in source. A condition
is one entry under `that` (including a scalar `that`). Several conditions can
belong to one assertion. A task definition is a leaf module action; named blocks
are containers and are not counted again. These source counts include optional
checks and exclude the implementation of imported collection roles.

The deployed-base checker reads the selected platform's configuration, content
and completed-job evidence through supported APIs. It repeats relevant checks
for each declared repository, template, survey question and workflow node. It
also reads local canonical CaC, stores results, includes files and prints progress.
All of those contribute to Ansible's task recap. A loop's recap accounting is
also different from its number of condition evaluations.

The recorded live result was `ok=293 changed=0 failed=0 skipped=20`, with optional
stage-70 provenance selected. It showed that this selected base passed the checks
below without configuration changes. Source counts alone cannot reconstruct an
exact per-type breakdown of those 293 executions; that needs the retained task
events from that run.

## Types of deployed-base check

The counts below are **definitions in source**, not counts of VMs or live jobs.
An EE is an execution environment; CaC is configuration as code.

| Type | Assertion definitions | Conditions | What must be true |
| --- | ---: | ---: | --- |
| Target and expected-input guards | 2 | 11 | Explicit HTTPS target, authentication, absolute local CaC path, nonempty expected objects and digest-pinned EE |
| Controller EE, project and API credential | 1 | 9 | Exact image, global/project EE links, own-API host and TLS validation, successful project with revision/update evidence |
| Hub EE image | 1 | 2 | Expected digest is actually present and the image-list response is complete |
| Collection repositories and distributions | 2 | 7 | Sync metadata, published distribution, matching Galaxy credential and actual collection-version content |
| Job templates and surveys | 4 | 12 | Unique named template, expected object/credential links and playbook; survey variables, types, choices, required flags and defaults |
| Workflow graphs | 3 | 6 | Unique named workflow, exact inputs/node identifiers, node templates and success ordering |
| Project-update completion | 2 | 8 | Successful finished update for that project and actual completed native collection installation with zero return codes |
| Optional deployment/sync provenance | 2 | 8 | Selected normal stage-70 job succeeded for the requested version; both EE and collection sync aggregates completed |
| **Total** | **17** | **63** | Includes optional provenance |

For context, the canonical catalog inspected for this explanation contained
3 collection repositories, 1 EE repository, 1 EE, 9 job templates, 5 enabled
surveys containing 10 questions, and 9 workflows containing 27 nodes. These are
catalog sizes, not global platform totals or a promise that every installation
has those counts. The checker uses the selected local CaC as its expectation.

For `R` collection repositories, `T` templates, `S` enabled surveys, `Q` survey
questions, `W` workflows and `V` workflow nodes, the successful-path condition
evaluations are:

```text
22 fixed + 7R + 7T + S + 4Q + 3W + 3V + 8 project-update conditions
Add 12 if deployment provenance is selected (one job and two sync aggregates).
```

That catalog gives 267 condition evaluations, or 279 with provenance. These
numbers describe expanded assertion evaluations, not Ansible recap tasks. A
failure can stop evaluation early. Optional fields still have guarding
conditions; a skipped survey block contributes no survey evaluations.

## Representative actual check code

Each excerpt is copied from the maintained checker, with surrounding tasks or
some conditions omitted for readability. These are fragments for explanation;
run the complete entrypoint so that input loading, protection and earlier guards
remain in effect. Protected blocks use `no_log: true`, including where it is
inherited from the enclosing block.

### 1. Target and expected-input guards

[Source](playbooks/check-aap-base.yml#L26): refuse an ambiguous target or a
relative canonical-input path before reading API state.

```yaml
ansible.builtin.assert:
  that:
    - aap_hostname is match('^https://[^/]+/?$')
    - aap_base_check_cac_dir is abs
```

### 2. Controller EE, project and API credential

[Source](playbooks/check-aap-base.yml#L94): compare actual relationships and
security settings with the selected expected configuration.

```yaml
- aap_check_ee.image == controller_execution_environments[0].image
- aap_check_settings.DEFAULT_EXECUTION_ENVIRONMENT | int == aap_check_ee.id
- aap_check_api_credential.inputs.verify_ssl | default(false) is true
- aap_check_project.default_environment == aap_check_ee.id
```

These are entries in `assert.that`. The global EE is read from
`/api/controller/v2/settings/all/`; a successful project alone is insufficient.

### 3. Hub EE image

[Source](playbooks/check-aap-base.yml#L125): check actual stored content, and
refuse to infer absence/presence from an incomplete image page.

```yaml
ansible.builtin.assert:
  that:
    - controller_execution_environments[0].image.split('@')[1] in aap_check_ee_images.data | map(attribute='digest') | list
    - not aap_check_ee_images.links.next | default(none)
```

### 4. Collection repositories and distributions

[Publication source](playbooks/tasks/aap-base-check-repository.yml#L17) compares
repository/distribution relationships. The separate
[content assertion](playbooks/tasks/aap-base-check-repository.yml#L36) requires
actual collection versions; an empty repository with a successful-looking
configuration does not pass.

```yaml
- aap_check_distribution.repository == aap_check_repository.pulp_href
- aap_check_distribution.base_path == aap_check_repository_expected.distribution.name
```

```yaml
ansible.builtin.assert:
  that:
    - aap_check_repository_version.content_summary.present['ansible.collection_version'].count | int > 0
```

### 5. Job templates and surveys

[Template source](playbooks/tasks/aap-base-check-template.yml#L23) checks links
and credential names without launching the template:

```yaml
- aap_check_template.playbook == aap_check_template_expected.playbook
- aap_check_template_credentials | map(attribute='name') | sort == aap_check_template_expected.credentials | sort
```

[Survey source](playbooks/tasks/aap-base-check-template.yml#L46) repeats the
following assertion for each declared question. Choice normalization accepts
the API's newline representation; defaults are compared only when declared.

```yaml
ansible.builtin.assert:
  that:
    - aap_check_question.type == item.type
    - aap_check_question.required == item.required | default(false)
    - item.choices is not defined or aap_check_actual_choices == aap_check_expected_choices
    - item.default is not defined or aap_check_question.default == item.default
```

### 6. Workflow graphs

[Workflow source](playbooks/tasks/aap-base-check-workflow.yml#L23) verifies the
whole selected graph's identifiers and inputs. The
[node assertion](playbooks/tasks/aap-base-check-workflow-node.yml#L16) then
checks each node's template and outgoing success edges:

```yaml
- aap_check_node.summary_fields.unified_job_template.name == aap_check_node_expected.unified_job_template
- aap_check_success_nodes | map(attribute='identifier') | sort == aap_check_node_expected.success_nodes | default([]) | sort
```

This checks graph configuration. It does not execute the graph.

### 7. Project-update completion

[Source](playbooks/tasks/aap-base-check-project.yml#L30): inspect actual successful
native installation events, rather than treating a cached/skipped install or
project status as proof that collection installation worked.

```yaml
ansible.builtin.assert:
  that:
    - aap_check_install_events | length > 0
    - aap_check_install_events | map(attribute='event_data.res.rc') | reject('equalto', 0) | list | length == 0
    - aap_check_install_events | selectattr('failed', 'equalto', true) | list | length == 0
```

### 8. Optional deployment/sync provenance

[Source](playbooks/tasks/aap-base-check-deployment.yml#L24): the selected job
must already have completed. Each sync aggregate must report completed results;
the checker does not launch a new sync to obtain evidence.

```yaml
- aap_check_sync_events | length == 1
- aap_check_sync_results | map(attribute='name') | sort == item.names | sort
- aap_check_sync_results | map(attribute='sync_status') | reject('equalto', 'Complete') | list | length == 0
- aap_check_sync_results | selectattr('failed', 'defined') | selectattr('failed') | list | length == 0
```

## Other task definitions are supporting work

| Source action | Definitions | Purpose |
| --- | ---: | --- |
| `ansible.builtin.assert` | 17 | Evaluate the conditions above |
| `ansible.builtin.set_fact` containing API reads | 12 | Obtain selected objects, relationships, content and completion events |
| Local-only `ansible.builtin.set_fact` | 3 | Keep the currently selected template, workflow or node |
| `ansible.builtin.include_role` | 2 | Read canonical base/deployer CaC using the existing filetree role |
| `ansible.builtin.include_tasks` | 5 | Expand checks for declared objects and optional provenance |
| `ansible.builtin.import_tasks` | 1 | Load project-update evidence checks |
| `ansible.builtin.debug` | 6 | Print safe progress checkpoints and the final result |
| **Total** | **46** | Excludes collection-role internals and block containers |

The 12 API-bearing definitions contain 19 `gateway_api` lookup/query expressions.
That is a source count, not a network-request count: loops and pagination affect
requests. For example, this
[existing read](playbooks/tasks/aap-base-check-template.yml#L16) uses the selected
`ansible.platform.gateway_api` lookup with the protected authentication mapping:

```yaml
ansible.builtin.set_fact:
  aap_check_template_credentials: >-
    {{ query('ansible.platform.gateway_api', aap_check_template.related.credentials,
             return_all=true, max_objects=100, **aap_base_check_auth) }}
no_log: true
```

## Local tests of the checker itself

These tests make checker development repeatable without modifying an AAP. They
exercise the actual local reader, installed lookup response shaping or native
checker against controlled fixtures. The Python harness supplies repeatable
positive/negative API responses; no separate test framework or production API
wrapper is introduced. Fixture outcomes do not replace deployed acceptance.

| Local test type | Test methods | Expanded cases | Coverage |
| --- | ---: | ---: | --- |
| Local CaC reader integration | 1 | 1 | Real filetree role loads temporary canonical base/deployer definitions |
| Installed lookup compatibility | 1 | 4 | Controller, Pulp and Galaxy response shapes, including a multi-object result; only the API client is mocked |
| Successful complete checker fixture | 1 | 1 | Maintained native checker accepts all expected fixture outcomes |
| Rejection fixtures | 5 | 6 | Wrong own-API host, disabled TLS, missing dependency-install evidence, started sync, wrong graph edge and empty collection content |
| **Total** | **8** | **12** | `unittest` reports 8 methods; two methods contain subcases |

Actual excerpts from [the test file](tests/test_aap_base_check.py):

```python
# Local reader: run the existing role against a temporary CaC tree.
self.assertEqual(result.returncode, 0, output)
self.assertIn("CANONICAL_EXPECTATIONS_LOADED", output)
```

```python
# Lookup compatibility: use the installed plugin and compare its shaped result.
result = plugin.run(["/api/galaxy/owned/"])
self.assertEqual(result, shaped)
```

```python
# Successful checker fixture.
code, output = self.run_native()
self.assertEqual(code, 0, output)
self.assertIn("PASS: named base/deployer", output)
```

```python
# Negative fixture: a started sync must not pass as completed.
api = responses()
api["aap_check_stage70_events"][0]["event_data"]["res"]["results"][0]["sync_status"] = "Started"
code, output = self.run_native(api)
self.assertNotEqual(code, 0, output)
```

The examples omit surrounding setup; see the full methods at
[reader](tests/test_aap_base_check.py#L131),
[lookup](tests/test_aap_base_check.py#L157),
[successful fixture](tests/test_aap_base_check.py#L193) and
[rejection fixtures](tests/test_aap_base_check.py#L198).

## Repeatable commands and prerequisites

Use the existing target-compatible native Ansible runtime and pinned project
collections, including `infra.aap_configuration_extended` and `ansible.platform`.
The local fixture suite also needs the existing Python/PyYAML/unittest tooling
and `ansible-playbook` on `PATH`. Do not install or upgrade dependencies merely
to read this explanation.

From the repository root, repeat the local suite with:

```sh
python3 -m unittest discover -s tests -p test_aap_base_check.py -v
```

For deployed-base acceptance, an explicitly authorized installed/configured AAP
2.7 must be reachable over trusted HTTPS. Prepare the owner-private target file,
rendered owning CaC inputs and the already selected external Vault password
source described in the [README](README.md#deployed-aap-base-checks). Keep secrets
encrypted/protected and off the command line. The paths below are placeholders:

```sh
ansible-playbook -i localhost, playbooks/check-aap-base.yml \
  -e @/protected/base-check-target.yml \
  -e @/checkouts/private/usecases/example/env_variables.yml \
  --vault-password-file /protected/vault-password
```

The target file supplies `aap_hostname`, authentication and
`aap_base_check_cac_dir`. Use the same rendered protected inputs as stages 60/70.
For provenance, additionally select `aap_base_check_stage70_job_id` and
`autodeploy_deployment_version`; if the job is on another controller, supply
its protected `aap_base_check_stage70_auth`. The README explains selecting an
actual dependency-install project update when the latest update is cache-only.

Expected result: exit zero and the final `PASS` summary. A failed read/assertion
returns nonzero. Omitting provenance prints `Stage-70 run evidence not selected`;
it does not silently claim that evidence. Checks preserve unrelated objects and
launch no jobs, syncs or use cases. Protected result output remains hidden.

## Evidence and limits

The existing README records eight methods passing on core 2.20.10 and 2.16.19,
strict offline production lint passing the seven checker YAML files, and the
selected deployed AAP 2.7 passing the 293-task run. Those are historical results;
no live checks or executable tests were repeated to write this document.

This checker covers named base/deployer configuration, stored Hub content and
actual completion evidence. It does not establish default-EE job execution,
business-workflow execution, every generic VM lifecycle case, full platform
object parity or a completed formal project review. It checks project revision
presence, not that an older selected dependency-install run verifies later
changed requirements. Use separate authorized functional acceptance for those
outcomes.
