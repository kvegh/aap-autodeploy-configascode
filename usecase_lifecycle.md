# Use-case lifecycle

This procedure covers the implemented source and its test contract. No live
removal acceptance is claimed. Read the README and private companion's lifecycle
section before operating on an instance. A catalog entry or published workflow
is not permission to remove an existing deployment.

## Scope and order

Deployment still uses infrastructure → AAP configuration → AAP content. Removal
uses **Plan → Infrastructure → AAP content → AAP configuration → Verify**:

1. Read the complete encrypted record, observe selected resources and validate
   shared consumers, drift, child relationships and owning infrastructure receipts.
   Claim the operation, persist its plan, and disable only recorded exclusive
   schedules/event activations. Preflight must finish before those mutations.
2. Refuse to continue while selected workload templates have active runs. Execute
   owning before-retirement hooks, retire only proven deployment-created VMs,
   execute after-retirement hooks, and verify those effects.
3. Remove exclusive AAP content and restore shared effective definitions through
   CoP. A fresh observation immediately before each operation guards against a
   change made after planning; verified step receipts support reconciliation.
4. Reverse the deployment's AAP configuration changes. Restore a captured prior
   value only when the current managed value still matches this operation.
5. Re-observe the complete result and verify infrastructure before releasing
   consumers and clearing the operation claim. Failure retains claims and recorded
   progress; confirmed commits stay authoritative. A failed later write does not
   imply rollback or permission to replay earlier effects.

A VM created by Deploy UseCase is removed as a complete unit, including later
application data and snapshots belonging to that VM. The user explicitly
confirmed this data is volatile. This does not extend deletion to separate
workload-created VMs, pre-existing/reused guests or shared backing images.

Only Deploy UseCase effects are selected. For example, removing AutoDeploy
installer content must preserve AAP instances later created by its runtime jobs;
removing AIOps must preserve a TRA created later by an AIOps workload. Shared
base provisioning capability remains shared. Runtime children added to an
otherwise exclusive inventory/project also prevent unsafe cascading deletion.

## Inputs and state

Upgrade the paired public source and private base CaC together. Apply the updated
base template definitions before launching tracked use-case jobs: the three
existing Deploy UseCase templates now receive `usecase_lifecycle_file`, and the
five removal templates/workflow must be registered. A project synchronization
fetches source; it does not apply these template settings. Older target templates
can stop on missing lifecycle inputs after source synchronization. Existing
installations still need explicit provenance reconciliation; this upgrade does
not fabricate historical receipts or adopt their resources.

Use **Remove UseCase from AAP** with one catalog `usecase_name` and one explicit
`usecase_target_aap`. No target is selected by default. Each node runs
`playbooks/usecase-remove.yml` with its declared `usecase_remove_phase` and
`desired_state: absent`. The plan job publishes one `usecase_operation_token`
to later nodes; command-line invocations must supply the same nonempty token to
all five stages. Automatically generated tokens combine the native job ID and a
fresh random suffix, so a reused job number cannot resume an older claim. Explicit
continuation tokens remain unchanged. Do not mix tokens, projects or instances.

The existing protected private-repository/Vault/API inputs remain required:
`cac_repository`, `cac_repository_ref`, `usecase_catalog_file`,
`usecase_lifecycle_file`, the selected repository read-write credential and Vault
source, and the target's existing AAP API token. Never put their secret values
in command lines, examples or unencrypted Git. TLS verification stays enabled.
Run from the established CaC EE and its pinned collections; no new dependency
installation is part of this feature. Ansible check mode is not a removal plan:
the state writer rejects it. The Plan workflow node performs the supported
preflight and explicitly recorded trigger-quiesce changes.

The whole-file encrypted record is `state/instances/<instance-key>.yml` in the
private AutoDeploy CaC repository. Schema 1 records each project's phase resource
keys and infrastructure receipt, each object's natural identity, original
baseline, last verified managed state, `shared_by` consumers and per-consumer
contributions. `operation` holds the claim, planned actions, preconditions,
completed stages and step receipts. A successful removal leaves a project
`status: absent` tombstone and preserves remaining consumers. Logical project
keys use lowercase/underscores; native AAP label support is not required.

Before native AAP changes, the pending operation stores its finite full plan,
including original observations, baseline definitions and intended actions. The
writer encrypts that record before publication. A failed first apply therefore
keeps captured recovery evidence; it still requires explicit reconciliation,
rather than an automatic replan or rollback. Known unsubmitted writes preserve
the last confirmed claim, while confirmed completion is not rewritten as failed
after a later global-release error.

Metadata such as `shared_object`/`shared_by` is kept outside CoP API payloads.
A job template's AAP reference selects the existing object it uses; the lifecycle
consumer list separately determines whether that object can be changed or removed.
Shared Hub collection requirements are combined across retained contributions;
incompatible pins stop. General version negotiation, including different EE
versions, is deferred rather than silently resolved.

The state reader first obtains the selected file metadata and its CAS SHA.
When GitHub omits inline content for a larger record, it reads the immutable blob
from the same selected repository and validates its SHA, encoding and size
before Vault processing. It does not follow response-provided download URLs.
The ordinary small-record path stays inline. This follows the documented
[Contents response limits](https://docs.github.com/en/rest/repos/contents#get-repository-content)
and [Git Blob interface](https://docs.github.com/en/rest/git/blobs#get-a-blob).

## Shared VM registry

The second whole-file encrypted document, `state/infrastructure/vms.yml`, uses
schema 1 and the fixed identity `shared-vm-registry`. Each VM is keyed by the
actual libvirt capabilities provider UUID and domain UUID, with `shared_by`
AAP-instance/project pairs and immutable creation evidence where it exists. A
previously unknown reused VM never gains deletion authority through registration.
The original consumer's AAP inventory IDs are audit evidence, not cleanup IDs to
replay against a different AAP.

VM deployment claims the shared registry before effects, verifies actual provider
and domain evidence, writes consumers, commits instance state and then releases
the shared claim. Removal holds the same claim across all five jobs and releases
it only after verified registry/instance completion. There is no timed expiry or
automatic foreign-claim removal. Deployments without infrastructure do not access
this registry. Old VM plans lacking global consumer proof stop explicitly.

Only the final registered consumer may retire a proven deployment-created VM.
Retained VMs are verified through a read-only reference path. Shared VMs with
external cleanup hooks currently block removal before quiescing because those
external effects lack independent sharing proof. This intentionally covers, for
example, an externally configured shared network; it does not silently skip its
cleanup. Manual/out-of-band changes and unknown legacy consumers require explicit
reconciliation rather than discovery by name or label.

## Infrastructure receipt contract

An owning infrastructure deployment receives protected current/prior receipt file
paths and emits JSON. The runner persists this into the encrypted instance record.
A receipt records `schema_version`, instance/project identity, immutable source
repository/revision, `complete`, `effects_complete`, `created_vms`,
`referenced_vms`, `external_effects`, `hooks` and any `retained_shared` artifacts. Previous receipts
retain the earliest before state and exact created identities across reruns.
Incomplete effects or failed runs must not claim completeness.

VM creation evidence includes `created_by_deploy_usecase: true`, provider UUID, name, OS/IP, domain UUID,
exact top-level disks, NIC/network/MAC/IP and any exact AAP inventory/host IDs.
The deployment-only retirement path compares the current domain and resource
identities before deletion. Names alone, shared image caches and the catalog's
full VM list are insufficient evidence. Existing manual retirement interfaces
remain distinct.

External changes need a read-only `preflight` hook, `verify`, and the applicable
`before_retire`/`after_retire` hook. Each hook is a relative playbook path plus
SHA-256 in the recorded immutable owning source. Hooks must compare their saved
before/applied state, preserve later changes and retained consumers, and verify
the reversal. A partial failure requires reconciliation of its real effects;
it does not justify inventing a complete receipt or rerunning all deployment.

## Failure and resume

Inspect the originating protected job result and encrypted operation first.
Resolve an active workload without automatic cancellation. When drift is real,
reconcile the current resource and intended prior state; do not overwrite it to
make a guard pass. After an uncertain Git write, read back the current blob and
operation before deciding whether a retry is safe. A foreign claim is a blocker,
not a reason to clear another operation. The same token permits only its recorded
continuation. Do not manually clear consumers to force deletion.

Legacy deployments without complete evidence, unreadable prior secrets, incomplete
cross-component organization dependency coverage and unsupported composite
resources stop explicitly. New masked credentials can be associated with an
observed creation/version receipt, but their secret bytes are not read back or
claimed API-verified. A later modification blocks cleanup. An existing masked
secret cannot be restored from an API export; it needs the established protected
input or a separately reviewed reconciliation.

## Verification

Use existing Python/Ansible tooling and the same pinned runtime/collections as the
CaC EE. Native tests require `ansible-playbook`, `ansible-vault` and the installed
`infra.aap_configuration` 4.11.1 / `infra.aap_configuration_extended` 4.13.1 and
matching Controller/Gateway/Hub dependencies. Native integration fixtures also
need the existing libvirt collection where the selected role requires it. No
package install is implicit. Production-target checks used core 2.20.10/Python
3.12.15; host compatibility checks use core 2.16.19. These are fixture results,
not real AAP or hypervisor acceptance.

```sh
python3 -m unittest discover -s tests -p 'test_usecase_lifecycle.py'
python3 -m unittest discover -s tests -p 'test_autodeploy_removal_boundary.py'
python3 -m unittest discover -s tests -p 'test_usecase_state_io.py'
python3 -m unittest discover -s tests -p 'test_usecase_state_large_io.py'
python3 -m unittest discover -s tests -p 'test_usecase_failure_state_io.py'
python3 -m unittest discover -s tests -p 'test_usecase_resource_observe.py'
python3 -m unittest discover -s tests -p 'test_usecase_present.py'
python3 -m unittest discover -s tests -p 'test_usecase_infra_lifecycle.py'
python3 -m unittest discover -s tests -p 'test_usecase_remove.py'
python3 -m unittest discover -s tests -p 'test_vm_retire.py'
python3 -m unittest discover -s tests -p 'test_shared_vm_lifecycle.py'
python3 -m unittest discover -s tests -p 'test_shared_vm_state_io.py'
python3 -m unittest discover -s tests -p 'test_usecase_shared_vm_registry.py'
python3 -m unittest discover -s tests -p 'test_usecase_operation_identity.py'
python3 -m unittest discover -s tests -p 'test_usecase_vm_snapshots.py'
python3 -m unittest discover -s tests -p 'test_usecase_explicit_retire.py'
python3 -m unittest discover -s tests -p 'test_usecase_infra_cleanup.py'
python3 -m unittest discover -s tests -p 'test_windows_vm_nvram.py'
```

Fixtures exercise native Ansible orchestration, state encryption/CAS, pinned
export/dispatch behavior, sharing, configuration restoration, failures and exact
identity guards. Fixture transport/API effects do not establish real AAP or
hypervisor behavior. A skip because tooling is missing is not acceptance.

Source verification for 0.35.0 used the existing core 2.20.10/Python 3.12.15
EE and existing pinned collections; compatibility checks also used core 2.16.19.
The 43 planner and 39 scoped observer tests passed together (82 tests). Shared VM
coverage includes 30 pure-model cases and ten native orchestration methods with
passing evidence across focused runs, including two-AAP last-consumer release
and late commit failures. Retirement/storage and five-stage no-infrastructure
regressions retain their separately scoped passing evidence.

Final affected checks passed seven present cases on both cores; an additional
real Vault/Git test proves the second pending PUT already contains original
baselines before apply. Four native shared-failure cases passed on both cores,
including exact scratch cleanup and no uncertain-write retries. The large-state
suite passed five target cases and two host compatibility cases; three existing
literal/shared-context/CAS target regressions also passed. Its synthetic state
was 941,060 plaintext bytes and 3,811,635 encrypted bytes; this is a fixture
measurement, not an export of an environment.

Development lint covers the 59 selected production YAML files with the existing
26.8/core-2.16 tool, followed by changed-file checks after final fixes. Three
unchanged transitive source exclusions remain explicit: libvirt shutdown,
Lightspeed registration and the RHEL parameter loader. The host tool reports a
collection/core compatibility warning and cannot evaluate three standalone
shared-registry expressions without initialized state; native tests cover those
paths separately. These checks are not a completed formal review or APME run,
and no live AAP, hypervisor or removal acceptance is claimed.

The maintained read-only deployed checker is:

```sh
ansible-playbook -i localhost, playbooks/check-usecase-lifecycle.yml --extra-vars @private-lifecycle-check.yml
python3 -m unittest discover -s tests -p 'test_usecase_lifecycle_checks.py'
python3 -m unittest discover -s tests -p 'test_usecase_native_associations.py'
```

Its protected input file supplies the normal repository/Vault/API selections,
`usecase_check_expected_project_state: absent` (or `present`) and nonempty
`usecase_check_resources` using ordinary CoP variables. For example:

```yaml
usecase_check_expected_project_state: absent
usecase_check_resources:
  controller_templates:
    - name: Example removed job
      state: absent
  controller_projects:
    - name: Example shared project
  controller_settings:
    EXAMPLE_SETTING: before
usecase_check_objects:
  - variable: controller_projects
    identity:
      name: Example shared project
    shared_by: [retained]
    id: '123'  # Replace with the ID actually captured before the test.
```

Expectations are test-specific and must come from the selected test's actual
before/after requirements. The checker reads the API independently of the state
tombstone, checks completed operation state and optional exact IDs/consumers, and
never applies CoP roles or writes state. Its manifest bounds coverage; it does
not verify unreadable secret bytes or hypervisor effects. Owning infrastructure
verification remains a separate required workflow stage.

Live acceptance must use an explicitly authorized disposable catalog/test target,
run its normal deploy workflow, verify shared consumers/before-state, run the five
removal stages, and compare actual AAP and owning-infrastructure outcomes. Preserve
unrelated resources and repeat only stages whose actual outcomes are known. The
reserved user-run native-base fixture must remain untouched. Live target selection
and real deploy/remove acceptance remain outstanding; source checks do not replace
that evidence.
