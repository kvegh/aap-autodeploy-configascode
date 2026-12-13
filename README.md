# AAP AutoDeploy, Configuration as Code

Release **0.35.6** supplies the lifecycle-policy path to the standalone
development-VM launcher in private CaC. A native regression exercises real
launcher defaults through the production metadata gate on cores 2.16 and 2.20.
This verifies the corrected input contract; fresh VM creation and complete
live removal remain separate acceptance checks.

Release **0.35.5** corrects CoP workflow-variable precedence. Both canonical
and legacy workflow inputs now contain the same selected planned definitions;
alias clearing and all lifecycle guards remain. Target native verification
passed 49 cases, including actual pinned CoP task control flow for present,
restoration and consecutive removal. Complete live import/removal is pending.

Release **0.35.4** fixes native planner input copying. It materializes dictionaries
and lists once while retaining scalar values and safety tags; existing lifecycle
guards and input isolation remain unchanged. The native synthetic 44-resource
case completes in 0.115s, with matching input/result hashes. Target-runtime
48 cases and host-runtime 48 cases pass. Live acceptance remains pending.

Release **0.35.3** aligns two optional shared-credential descriptions with their
base definitions in the private CaC. The unchanged read-only guard caught the
mismatch before content application. The corrected full 44-resource pure plan
passes. The live retry failed during native Ansible planning; acceptance remains
incomplete. Runtime code and credential inputs are unchanged.
Commit `8183f3b59fecd0ca0ea8c743c45be1a265d43d09` was independently matched on remote main.

Patch **0.35.2** corrects read-only lifecycle-checker cleanup: a selected local
CaC directory is preserved, and only downloaded scratch is removed. All ten
checker cases pass on core 2.20; the two new cases also pass on core 2.16.
Deployment/removal behavior and CaC object payloads are unchanged.
Patch commit `b8a163ee9eff3697f642b249fdf0ef29e85cf21f` was independently matched on remote main.


Previous verification patch `fc9243ca2f8202ec02adb76e62e070cfd50b6d02` was independently matched on remote main.
Live acceptance remains unverified.

Rebuild a physical host and an Ansible Automation Platform instance from
configuration as code, through AAP job templates and workflows.

Quick overview: [TLDR.md](TLDR.md).

Source **0.35.6** includes **Remove UseCase from AAP**: Plan → Infrastructure →
AAP content → AAP configuration reversal → Verification. It tracks per-AAP object
consumers and cross-AAP VM consumers in private encrypted CaC. Read the
[lifecycle procedure and verification limits](usecase_lifecycle.md); live removal
acceptance remains unverified.
Functional 0.35.0 implementation `47e60516d64276bac87dd3d29d324b0668db1905` was independently verified on remote main.

The [use-case label naming decision](design_decisions_history.md#2026-12-13--use-case-label-names-selected-table-only)
records the six user-selected names and the remaining proposals. This is a naming
record; installed AAP labels are unchanged. The VM lifecycle verification fixture
is internal test content, not a separate demo use case.

## Optional AutoDeploy removal boundary (0.35.1)

The follow-up source check confirms that the separate AutoDeploy catalog has no
infrastructure playbook and explicitly no platform configuration tree. Removing
its recorded tooling does not provision or retire the AAP guests created later
by its jobs. AAP Base execution objects and shared dependencies remain protected;
labels do not select deletion. Later untracked or changed inventory children
cause a preflight hold rather than deletion of their parent.

This patch adds targeted regression coverage and documentation; production
lifecycle behavior and CaC object payloads are unchanged from 0.35.0. Four
focused tests passed on core 2.20.10/Python 3.12.15 in 52.969 seconds. The source
checks use small projections aligned to the actual catalog plus the existing
native five-stage NoInfra fixture. They do not establish live acceptance.

## Separate base resources from the optional AutoDeploy use case (0.34.0)

Base contains everything needed to deploy supported use cases into AAP, together
with their shared resources and VM management. Its shared source Project and
empty localhost Inventory are named **AAP Base**. All nine base job templates
use those objects; the four generic VM jobs, development launcher, use-case
survey and nine import workflows remain available. Existing credential names,
canonical project labels, source repositories and collection/runtime choices
are unchanged.

Selecting **AutoDeploy** through **Deploy UseCases to AAP** separately installs
Project and runtime Inventory **AutoDeploy**, its Git inventory source, eighteen
deployment job templates and two provisioning workflows. These definitions no
longer overwrite the base Project or Inventory. Shared API/repository credentials
and the repository credential type remain deliberate dependencies. Registration
alone does not provision infrastructure or execute the registered workflows.

This is a source/CaC boundary change. Applying the new definitions to an existing
AAP creates the new base objects and rebinds its base jobs; it does not rename or
delete legacy objects named AutoDeploy. On a target with the full use case
installed, its existing objects stay in place. A base-only target can retain the
old empty inventory/project until an explicitly selected migration checks their
references and removes them. Do not delete by name or label, and do not infer
live migration from this release. Production and user-reserved test fixtures
are not selected by this source change.


Source verification for 0.34.0 passed on 2026-12-13 CET: three paired-CaC boundary
checks and the existing actual-project first/repeat regression passed. The latter
used native ansible-core 2.16.19/Python 3.12.14 and the existing pinned certified
ansible.controller 4.8.11 collection, rendering normal and image-free definitions;
AAP I/O was replaced by the existing local fixture. Eleven changed/new private
YAML definitions parsed successfully. The pinned CoP filetree reader loaded the
renamed project/inventory with 13 OK tasks, zero changes/failures. Independent
diff review found no blocking findings. Optional AutoDeploy content, catalog, workflows, credentials
and labels are unchanged. This was the source-publication checkpoint. Subsequently, one explicitly
selected existing base-only AAP was migrated and verified: its original Project
and Inventory IDs and nine job bindings were preserved; the maintained GET-only
checker passed289OK/0changed/0failed and the desired-state repeat passed336OK/
0changed/0failed. All captured configuration fields, labels, credentials, workflow
objects and IDs were preserved. One inventory modification timestamp advanced;
AAP activity attributed a save to host_filter while its API-visible null value
remained unchanged. No extra source sync or workload ran on repeat. Existing
native invocation prerequisites are clarified under [base checks](#deployed-aap-base-checks).
Exact protected target, timings and investigation evidence are in the private
companion. Other targets were not migrated. Full optional-use-case import,
provisioning, workloads and formal code-review acceptance remain outside this check.

For a manually installed AAP, use the [native standalone base entrypoint](#standalone-aap-base-configuration): the same platform/base stages, without another AAP or an EE running the playbook.

**Provisioning boundary:** AutoDeployer registers generic VM job templates
during base AAP configuration for demo and development guests ("AutoDeploy -
Deploy RHEL VMs", "- Deploy Windows VMs", "- Shutdown VMs", "- Retire VMs",
section "Generic VM job templates"). Registration makes the jobs available;
it does not create guests automatically. CCNG installs only on an existing VM;
application/development-specific setup stays in the existing setup and project
repositories. See the
[ownership decision](design_decisions_history.md#2026-12-08--autodeployer-owns-generic-guest-provisioning).

The received development-host requirement adds a launcher to fresh-AAP base
content for a standalone, unversioned guest on the selected hypervisor. Its
initial sizing baseline is 2 vCPUs, 8 GiB RAM and 20 GiB disk. Generic VM
provisioning remains in AutoDeploy; the Setup repositories own development
bootstrap and native CLI/Linux/Zabbix/AAP MCP configuration, and CCNG `main`
installs onto the resulting existing guest. The guest-only Setup bootstrap
source and private launcher bindings are implemented in their owning repositories;
base registration has passed. Full guest/provider/HTTPS/CCNG/recreation acceptance
remains separately qualified in the private companion. The separately approved
development HTTPS pattern is unchanged. This overview selects no new target,
credential or MCP profile.

**Main AAP:** AutoDeploy's first AAP is the main AAP. The established design
supports Active Directory and local logins side by side. Install the AD use case
on that main AAP through the use-case deployer when selected, with no second AD
guest AAP. The Intelligent Assistant
remains part of software installation (stage52), with the existing shared model
backend selected in the private companion.

The selected fresh test-host rebuild through normal AAP base configuration
passed on 2026-12-12 CET. All hypervisor and AAP workflow stages succeeded; the
maintained read-only base checker passed 293 OK tasks with zero changes/failures.
Independent target readback found no normal job, workflow or ad hoc runs. The
operator stopped at base. Exact protected targets, receipts and deployment state
are in the private companion. The hypervisor workflow ends at image staging;
the AAP workflow ends at stage 70 and registers deployer definitions without
installing or launching use cases. This operational run changes no architecture
or native/bootstrap behavior; later workloads and restore tests remain separate.

## Software/subscription-only fixture for a native test

To prepare an additional clean AAP for a user-run native base test, use individual
jobs rather than the full AAP workflow. Allocate once with **30 AutoDeploy -
Deployment version**, confirm the returned generation, then run31 →40 →50 →51 →52
in order. Those later jobs take `autodeploy_deployment_version: vNN` for the
confirmed generation; `deployment_version` is only stage30's optional selection.
Preserve existing guests and check capacity and name/disk/IP conflicts first.
Never retry an uncertain empty allocation without reconciling its actual effects.

Complete only subscription attachment through the existing service-account path
or subscription wizard. Do not run full stage60/70. Verify trusted HTTPS, the
subscription and preserved factory state before the user runs the native base
entrypoint. Preparing a target inventory/command does not execute that test.
Environment-specific selections and receipts stay in the private companion. A new
software/subscription-only fixture passed on 2026-12-13 CET: all 50 captured factory objects,
vendor EEs and global default were preserved; only licensing settings changed.
No platform/base or user-native test ran as part of that preparation.

## Repository continuity and current limits

The recovery baseline is this repository, its private companion and established
protected credential access. Read this README, [TLDR.md](TLDR.md) for the short
workflow overview, [decision history](design_decisions_history.md) for rationale
and qualifications, and the private README for owning configuration and protected
prerequisites. The hyphenated repository pair is current; underscore predecessors
are historical references. Neither old chats nor the previous Beads database is
required as project documentation. Beads remains the live task tracker.
The predecessor's [presentation explanation](https://github.com/kvegh/aap_autodeploy_configascode/blob/f95ff2168e1d0000b23687772393969c1d37047e/demo/README.md)
and [development-speed research](https://github.com/kvegh/aap_autodeploy_configascode/blob/fed53fd5954c9975b4ca1bb5007c64815478805b/docs/development-speed-improvement-review.md)
retain historical context; their diagrams and measurements do not establish
current implementation or complete recovery coverage.

On 2026-12-11 the user withdrew the central shared Dolt deployment and its
first-deployment CaC requirement. This supersedes the 2026-12-10 placement
selection. No shared-server installation, migration, client cutover, backup
service or deletion of existing records is part of repository continuity.
Repository-only continuation/recreation remains a goal until exercised; these
documentation changes do not prove a fresh rebuild.

Executable capability is **0.35.6**, including image-free native AAP base configuration and the read-only live Git inventory
checker. Earlier 0.30.0 behavior remains: stage 52 retries the AAP product installer
once automatically, a workaround for an installer rerun race (see
[Known issues](#known-issues)). Earlier 0.29.0 runtime shared-input readers use the
private standard YAML inventory, and AD content import ends after applying its
definitions. AD owns its explicitly launched readiness job; AutoDeploy launches
no AD workaround or smoke test. A selected test AAP now has the five Git inventory sources and explicit AD
preparation definition. The maintained GET-only checker passed all five imports
with zero changes, including reviewed revisions and canonical source-owned data.
No preparation or workload job ran; automatic job-launch dependency handling,
stale-field deletion and end-to-end workloads remain unverified. Earlier capability includes a 60-second API request timeout
for use case content application. The 60 s timeout is a **workaround**: it
treats the symptom (status polls of `project_updates/<id>/` exceeding the 10 s
default while a use case's project syncs run in parallel on a single-node AAP),
not the cause, which is under measurement. It also includes safe HTTP-status reporting when
the protected canonical token save fails. Request/response bodies and token
values stay hidden; the job still fails, and canonical/token state must be
reconciled before retrying this non-idempotent step. This does not change the
selected credential or bypass repository access controls. It also includes the
read-only [deployed-base checker](#deployed-aap-base-checks), which passed on one
newly provisioned AAP 2.7 with zero changes. It reads the global EE setting from
the supported `settings/all` category. The deployment code excludes current DHCP leases
when assigning a new AAP address and adds an explicit, identity-checked retry
for interrupted initial VM setup. One selected existing-guest setup resume passed
through registration, disk growth, package update, reboot and login/sudo checks;
one additional AAP guest then passed normal fresh lease-aware allocation, setup,
software installation and DNS/certificate/nginx publication. The ordinary AutoDeploy catalog
registration passed on one existing test AAP; see [catalog acceptance](#catalog-subtree-checks).
That selected fresh AAP path does not establish native cold-bootstrap or self-CaC
repeat acceptance. Generic VM
existing-guest repeats and the selected ordinary Windows creation, WinRM,
shutdown/restart/retirement checks passed; broader OS/fallback acceptance remains
qualified in [generic VM verification](#generic-vm-job-templates).
Development launcher registration and guest deployment are separate outcomes;
current protected continuation evidence is in the private companion README.
Before resuming an operation, verify its actual target, current native request,
job outcome and executed source revision. A cached project may run older source.
Historical approvals and documentation never transfer live operational authority.
A production controller can launch a test-target operation; the actual affected
target and effects determine its scope. The production reference stays preserved.

Selected future work and holds are retained in the existing [backlog](TODO.md):

The backlog gives short goals, constraints and completion checks. The generic
deployer stays in AutoDeploy base; formal/helper review and subsequent fresh
deployment proof remain distinct from current source/runtime acceptance.

- Artifact/EE builds belong on a separate development VM, outside AAP deployment
  (user decision 2026-11-20). This supersedes the earlier undecided build location;
  the build-host delivery remains deferred, with no particular host selected here.
- The broad repeat-run/idempotency campaign and formal after-rewrite review remain
  deferred. Narrow successful repeats, fixtures, lint and APME are scoped evidence.
- An exhaustive API-versus-CoP scan was stopped after a question was mistaken for
  execution authority. Later bounded research did not resume or complete it.
- Permanent removal of CaC entries after applying and verifying `absent` remains
  deferred. The implemented lifecycle retains the definitions needed to recreate
  a use case; removing a Git entry is a separate operation.

## Use-case removal state

**Remove UseCase from AAP** uses five success-linked stages: **Plan →
Infrastructure → AAP content → AAP configuration → Verify**. It reverses only
Deploy UseCase effects. Resources created later by workload jobs remain outside
that scope. Sharing is recorded per AAP instance using `shared_by` consumer keys,
independently of native labels. Remaining consumers and pre-existing resources
are preserved; later changes block restoration rather than being overwritten.

The private companion owns `state/instances/<instance-key>.yml` and the shared
VM consumer registry `state/infrastructure/vms.yml`, each encrypted as a whole
Ansible Vault document with the already selected Vault source. VM consumers are
AAP-instance/project pairs bound to the actual libvirt provider UUID and domain
UUID. Proven creation evidence stays with the VM until its last consumer releases
it; that final release permits retirement of the entire volatile VM, including
its later application data and snapshots. Pre-existing/reused guests without
creation proof and separate runtime-created guests remain protected. Native
Ansible tasks read and write these records through GitHub's Contents API with the observed
blob SHA. This compare-and-swap prevents two writers from silently replacing the
same state. A separate shared claim serializes VM consumer changes across AAPs;
it remains held through verified instance and registry commits. Failed or
uncertain operations retain evidence for reconciliation. Decrypted state is read
as module-returned data, preserving literal Jinja text instead of evaluating it.
The API acknowledgement is required; an uncertain write requires
readback/reconciliation before retry. CoP and certified AAP modules do not manage
Git blob transactions. The native `ansible-vault` CLI is used because a running
Ansible loader cannot acquire a newly staged credential file; all plaintext and
credential scratch files are owner-private and removed by `always` tasks.

Use the workflow, not individual cleanup nodes. A missing historical receipt,
unrecoverable prior secret, unknown dependent object or later configuration drift
blocks cleanup before the dependent action. Existing installations are not adopted
by guessing from names or labels. See the [operator and test procedure](usecase_lifecycle.md)
for inputs, recovery, infrastructure receipts and current verification limits.
Retained VMs with external cleanup hooks currently stop removal before trigger
quiescing unless their sharing can be proven safe; the registry does not invent
shared network or service ownership. Legacy and out-of-band changes require
explicit reconciliation. The existing Elastic catalog lacks a supported native
CaC file tree and remains blocked rather than treated as an empty success.
Source implementation and fixture verification do not establish live deployment
or successful deletion on an AAP. General shared-object usage versioning remains
[deferred](TODO.md).

## Use-case lifecycle supporting code

The planner first copies dictionary/list structure into ordinary containers,
retaining the original scalar objects, values and safety/trust tags. Native core
2.20 lazy-container `deepcopy` also copies templating context; repeated planner
copies made a synthetic 44-resource case exceed 40 seconds. This focused
normalization reduces that case to 0.115 seconds before the unchanged isolated
planner logic. No data is serialized, evaluated, retrieved or written by it.
Native JSON/YAML round trips are unsuitable because they discard scalar metadata;
CoP/certified AAP modules do not normalize Python container objects inside this
pure filter. This small existing-plugin correction adds no dependency or module.
The [Ansible porting guide](https://docs.ansible.com/projects/ansible-core/2.19/porting_guides/porting_guide_core_2.19.html#lazy-templating)
describes lazy templating and the related data/trust changes.

Run the focused native and guard regressions using an existing Ansible runtime:

```sh
python -m unittest discover -s tests -p test_usecase_native_containers.py -v
python -m unittest discover -s tests -p test_usecase_lifecycle.py -v
```

The new tests exercise real native 44-resource planning, scalar trust/literal
preservation and nested input isolation; existing opaque/version/identity guards
remain covered. No live credentials or AAP writes are used by these fixtures.

CoP remains the apply engine. The focused
[`usecase_lifecycle.py`](playbooks/filter_plugins/usecase_lifecycle.py) filter only
transforms data: natural resource identities, shared consumer contributions,
requirement unions, before/after comparisons and ordered plans. It performs no
API access, filesystem access or credential retrieval. CoP does not provide this
per-instance consumer/provenance model or a deployment-only reverse plan. The
separate [`shared_vm_lifecycle.py`](playbooks/filter_plugins/shared_vm_lifecycle.py)
filter provides only the cross-AAP VM consumer/creation-proof plan and claim
validation; it likewise performs no I/O. Both use native Ansible orchestration
and the same encrypted Git transaction implementation. Native
Gateway lookups and pinned CoP exporters supply scoped observations; masked
secrets are preserved as unknown, never treated as recovered values. Native
certified modules handle verified role gaps, including clearing an organization's
Galaxy credential association without resetting unrelated fields.

Owning infrastructure playbooks capture exact before/applied effects and expose
pinned native reversal hooks. The generic runner verifies their source revision,
file digest and current resource identity before execution. It does not interpret
a VM catalog as evidence of creation or turn deployment playbooks into teardown
with a blanket `state: absent`. The [lifecycle procedure](usecase_lifecycle.md)
documents supported behavior, conservative holds and focused tests. This is
development validation; the separately deferred formal review remains unfinished.

### Capture is not complete recovery evidence

The current apply path pins `infra.aap_configuration` 4.11.1 and
`infra.aap_configuration_extended` 4.13.1. Matching filetree layout does not prove
that all live changes can be exported and recreated. Upstream's
[capture guide](https://github.com/redhat-cop/aap_configuration_extended/blob/devel/docs/filetree_create_capture.md)
covers supported objects; its moving `devel` documentation is not pinned-release
coverage proof. Red Hat's [AAP 2.7 secret-handling documentation](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.7/secure-con_controller_secret_handling)
states that controller REST responses do not expose secret field values.
Existing protected inputs are therefore required. A snapshot also misses changes
made and undone between captures, and deletions need explicit handling. Valid
live edits must return to reviewed, re-applicable owning CaC; no universal
exporter, watcher or automatic acceptance of every live edit is selected.
Exact pinned-version exhaustive export/apply and full recreation remain unverified.

## This repository is a refactor

It replaces [`aap_autodeploy_configascode`](https://github.com/kvegh/aap_autodeploy_configascode)
and the host automation in `hactarconfig`. Those work, and the rebuilt host and
platform they produce are real. They are also much larger than the task needs.

A review of the host rebuild workflow on 17 November 2026 counted 439 rated
task lines. 67 of them, 15 percent, did essential work. 284, 65 percent, were
repeated assertions, evidence bookkeeping, or defensive checks of state that
Ansible and AAP already guarantee. The same check appeared up to seven times in
one playbook. Around 500 lines of orchestration lived in custom Python, and two
helper scripts were copied onto the managed host and executed there.

Every failure during the rebuild on 16 November 2026 came from that extra
machinery passing values between workflow nodes, not from the work itself.
Provider reinstall, conversion, host setup, DNS and image staging each
succeeded on the first attempt.

This repository keeps what the old one proved and drops the rest.

### Principles

- Certified and maintained collections first. Custom code needs a stated gap.
- No helper scripts copied onto managed hosts. Facts come from `setup`,
  `service_facts` and `package_facts`.
- One check in one place. A condition is asserted where it is acted on.
- Values that pass between workflow nodes get names that nothing else uses,
  and are never named after a variable a later play registers.
- Safety requirements are kept: production is excluded by address, the exact
  target is confirmed before an erase, and a fresh installation is verified
  before anything trusts it.
- Configuration is separated from execution code. This repository holds
  execution code only; every configuration value (packages, services,
  sysctl and KSM values, SELinux mode and booleans, sshd and fail2ban
  settings, paths, ports, sizes and timeouts that are design choices) lives in
  the private companion repository's CaC, as variables of the AAP inventory
  AutoDeploy. Playbooks carry no defaults for configuration values: a
  missing value fails where it is used. Secrets come from AAP credentials.

### Parts

Seven parts, two workflows. Playbooks are `PS-<subject>-<action>.yml` and
job templates `PS AutoDeploy - <what>`, where P is the part and S the
order inside it. Job templates and workflows outside the part order are
`AutoDeploy - <what>`. Job templates, workflows and the inventory carry the
label `autodeploy_aap` (AAP has no labels for projects and credentials).

| Part | Playbooks (job template number) |
|---|---|
| 1 Hypervisor install | `10-provider-reinstall`, `11-dns-record-publish`, `12-hypervisor-access-bootstrap`, `13-rhel-convert`, `14-rhel-update` |
| 2 Hypervisor OS config | `20-hypervisor-setup` (stages in `playbooks/hypervisor/`), `21-hypervisor-reboot-verify`, `22-images-download` |
| 3 AAP VM deploy | `30-deployment-version-assign`, `31-aap-vm-create` |
| 4 AAP VM OS config | `40-aap-vm-os-config` |
| 5 AAP software deployment | `11-dns-record-publish` with the AAP name (50), `51-aap-certificate-request`, `52-aap-install` |
| 6 AAP platform config | `60-aap-platform-config` |
| 7 AAP base content config | `70-aap-base-content-config`, ending with the use case deployer |

Workflow "AutoDeploy - Hypervisor deploy" first retires every live instance
(instance retire job with `retire_versions: all`, see below), then runs parts
1–2 (10 → 22, behind the erase confirmation survey), once per hypervisor. Workflow
"AutoDeploy - AAP deploy" runs parts 3–7 (30 → 70, survey
`deployment_version`), once per AAP instance. Data passes between parts only
through the version artifact `autodeploy_deployment_version`, the CaC
values of the AAP inventory AutoDeploy and the private vault (part 6
stores the new AAP's tokens, part 7 reads them). Parts 3–4 use generic `vm_`
variables; the AAP values sit in the CaC.

### Inventory: Git values only

The private companion owns the standard YAML runtime inventory at
`usecases/autodeploy/inventory/hosts.yml`. Its inventory-only SCM project and
source refresh it before each job, with zero project/source cache timeout and
replacement of source-managed hosts, groups and variables. Apply these AAP
object definitions explicitly; later runtime-setting changes need only a Git
commit and the next source synchronization. The initial base/deployer inventory
stays empty until the AutoDeploy use case is explicitly installed.

No job writes persistent state into this inventory. The deployment counter and
instance registry remain in their existing state files; secrets remain in
credentials. Shared VM/use-case readers select `all.vars` from that same file.
Native inventory strings use ordinary Jinja, without CoP apply-time `!unsafe`
markers. Target core 2.20 supplies the existing lazy-template behavior; the older
local 2.16 executable does not establish consumer compatibility.

The paired use-case repositories migrate their runtime inventories by the same
pattern. Refresh the matching public reader projects and apply the matching
private definitions together before running deployment jobs. Inventory-source
configuration is a manual CaC change; synchronization does not apply unrelated
AAP templates, credentials or projects. See the private README for paths,
credential bindings and the current source/live verification boundary.

Connection values that used to be written by jobs are derived instead:

- Hypervisor SSH port: the CaC host `hactar-ng` sets `ansible_port` to
  `{{ host_ssh_port }}`, the managed port. The only stage that runs while SSH
  is still on port 22, the host access bootstrap (12), starts on
  `host_bootstrap_port` (22) as `host_bootstrap_user` (root) through its own
  play variables and switches to the automation account and the managed port
  itself. The provider reinstall (10) runs on localhost and checks port 22 by
  address; it never connects to the host.
- AAP VMs (`aap27-vXY`): they are not inventory hosts. Every stage that
  reaches a VM (31, 40, 52) first runs `tasks/aap-vm-host-add.yml` on the
  hypervisor, which reads the address of the VM's DHCP reservation (named
  `vm_name`, created by stage 31) from the running `vm_network` and adds the
  VM with `add_host` under `vm_name` with the CaC connection values
  `vm_connection` (FQDN, SSH jump through the hypervisor's managed port).
  `/etc/hosts` on the VM and the nginx upstream of its vhost use that
  address. The address, not an internal DNS name: the SSH jump and nginx
  resolve names on the hypervisor, whose resolver does not ask the internal
  network's dnsmasq (split DNS was tried in 0.11.0 and withdrawn in 0.14.0,
  user decision 2026-12-04: a guest AAP whose DHCP name expired would make
  nginx fail its configuration test for all sites).
  The stages 60 and 70 and the use case deployer reach the AAP through its
  public URL and need no host.

### Status

Refactored, reviewed and committed:

| Stage | Tasks before | Tasks after |
|---|---|---|
| Provider reinstall | 24 | 13 |
| Deployment version | 34 | 5 |
| Host DNS | about 45 | 3 |
| Host access bootstrap | part of host setup | 19 |
| Conversion to RHEL | about 120 | 14 |
| RHEL update | about 20 | 2 |
| Host setup (8 stages) | about 368 | 32 + 5 handlers |
| Reboot and verify | about 78 | 14 |
| Image download | 68 | 9 |
| AAP VM create | about 147 | 8 + VM host task file (3) + role `rhel_vm` (9 + 9 setup) |
| AAP DNS and certificate | about 50 | 2 (DNS reuses the host DNS stage) |
| AAP VM OS config | part of AAP install | 6 + VM host and snapshot task files + 1 handler |
| AAP install | 49 | 15 + VM host, snapshot, download and Lightspeed task files + 3 handlers |
| AAP platform config | part of AAP base config | 16 + download task file |
| AAP base content config | about 300 (74 + about 230 in task files) | 10 + download task file |
| Instance retire | 69 | 19 + 1 handler |

The reinstall stage ends by proving the server presents the host keys the
provider reports for the last installation. The deployment version stage reads
the plaintext counter in the private repository, publishes it as
`autodeploy_deployment_version` and writes the next number back, with the
assigned version added to the list of live instances, through the GitHub
contents API. A launch may instead name a live version in
`deployment_version` (for example to rerun a deployment); it is published
as it is and the counter is not changed. The host DNS stage creates or corrects the name
`host_fqdn` (in the CaC: `<label>.<zone>`, without the deployment version) at GoDaddy and waits until public DNS returns the host
address. It never deletes names: older versions may still be live instances;
the instance retire job removes them.

The host access bootstrap runs as root on port 22 (`host_bootstrap_user`
and `host_bootstrap_port`, set in its own play), minutes after the
reinstall, because the host is exposed to the internet from the start. It
creates the automation account `host_automation_user` (the AAP machine
credential user, `ansible` in the CaC) with its keys and sudo rule, and the
personal accounts with their keys (admins in `wheel`, which gets its own sudo
rule; both rules come from the CaC), proves login and sudo as the automation
account,
then turns off root, password and keyboard-interactive login and limits login
to the declared accounts (`AllowUsers`). All SSH configuration lives in this
stage. Still on Rocky Linux, it also moves SSH to the managed port: the sshd
role labels the port `ssh_port_t` (SELinux enforces on the fresh
installation), the firewall role makes sure firewalld runs, binds the public
interface (the interface of the default IPv4 route) to the public zone and
opens the managed port to everyone; with `net.ipv4.ip_nonlocal_bind` set,
sshd listens on the public address on port 22 and the managed port and on the
internal libvirt bridge address on port 22 (the bridge appears with the host
setup's libvirt network; nonlocal bind also covers boot), the run proves login
and sudo on the managed port, then drops the public port 22 and closes it on
the public zone. Later stages find the managed port in the CaC host's
`ansible_port`, derived from `host_ssh_port`. The bridge sits in firewalld's libvirt zone, which allows ssh (the
hypervisor setup's firewall stage later opens that zone fully). Every
later stage runs as the automation account on the managed port; the conversion is in place
and keeps it.

The conversion stage updates Rocky Linux, runs `convert2rhel -y` with
temporary root-only credentials and proves the running kernel is Red Hat's.
Its configuration file sets the override `skip_kernel_currency_check`: the
Rocky mirrorlist puts a mirror in the provider's network first, which can
lag about a day behind and then reports an older kernel than the booted one
(user decision 2026-12-03).

The RHEL update stage updates all packages and reboots if anything changed.

The hypervisor setup (`20-hypervisor-setup.yml`) runs eight stages from `playbooks/hypervisor/`:
base (EPEL, names, timezone, admin tools, hardware monitors), virtualization,
SELinux (permissive), VM storage (the pool directories and the plain image
directory `/opt/images`, `root:libvirt` 2775), libvirt networks, firewall
(the public zone is an allowlist: only the web services and the managed SSH
port stay open, every other service or port is closed, user decision
2026-11-30; the libvirt zone's
reject rule removed, so the VMs on the internal libvirt networks reach every
hypervisor port, user decision 2026-11-25), the web edge (nginx base, certbot, fail2ban) and tuning. The stage files keep
their numbers; 06 (users) and 08 (SSH) moved into the host access bootstrap.
fail2ban never bans our own public addresses. File templates live in the
public repository; their values come from the private repository's CaC. nginx is installed and configured but neither enabled nor started;
the AAP deployment starts it and brings the AAP login rate limit
(`limit_req_zone` in `conf.d`, used by the AAP vhost). fail2ban runs with the
sshd jail only.
Use cases add their own nginx vhosts, basic-auth files and fail2ban jails for
their nginx logs. The CaC sets fail2ban's default ban port to the web ports,
so a jail without its own port bans only HTTP/HTTPS; fail2ban's built-in
default is every port, where a web ban would also block SSH.

The reboot and verify stage (`21-hypervisor-reboot-verify.yml`) reboots the finished
host and proves that the host setup survives a boot: SELinux mode, services
running and enabled, the certificate renewal timer, libvirt networks and
storage pools in their configured state with autostart, sysctl and KSM values,
then from outside: port 22 is closed on the public address and a real root
login on the managed port is refused. The web ports are not checked, since
nginx runs only after the AAP deployment. It runs as the automation account on the managed port with no
fallback to port 22 or root. The old workflow ran a separate verify before
the reboot as well; it is dropped, since the host access bootstrap proves
login and sudo itself and only the run after the reboot shows something new.
Every value that a setup stage sets and this stage checks is defined once, as
a CaC inventory variable, and read by both.

The instance retire job (`instance-retire.yml`) runs by hand or with `all`
as the first node of the hypervisor deploy workflow. Several instances may be
live at once, so by hand a person names the versions to retire in its survey,
for example `v24, v25`. Only versions in the
live list are accepted, never the counter's next number. Everything an
instance owns is found by the version in its name, without a separate
registry. It deletes every A record in the zone that has the version as a
whole label (`host.v24`, `aap.v24`, never `host.v240`), then removes the
versions from the live list with the same SHA-guarded write as the deployment
version stage. Before DNS it deletes each version's AAP VM snapshots, stops,
undefines and deletes the AAP VM and disk on the hypervisor (names from the
CaC templates), deletes its DHCP reservation (`virsh net-update ... delete
ip-dhcp-host`, matched by the name `vm_name`, live and persistent: the
`community.libvirt.virt_net` `modify` command only adds or changes host
entries), removes the AAP vhost and deletes the
certificate of the AAP name with `certbot delete`. It also removes the AAP
VM's token block from the private vault file (marked block, see the platform
configuration stage). The AAP inventory holds no
host per instance, so there is nothing to remove there. VMs and DNS go before the list, so a failed delete leaves the version live and
a rerun finds its names again. `all` (user decision 2026-12-09) takes every
version in the live list; the hypervisor deploy workflow passes it as node
extra data, which answers the job template's survey. It skips the hypervisor
steps (snapshots, VM, DHCP reservation, vhost, certificate): the reinstall
erases them, and a broken hypervisor must not block its own reinstall. DNS
records, vault token blocks and live list entries go as for named versions;
an empty live list ends the run without a change. Extension rule:
every later stage that creates something per instance (VMs, vhosts,
certificates, generated secrets, monitoring) adds its
own cleanup step to this job when it is built. Removing the Red Hat
registration is a planned follow-up that needs a Red Hat API token.

The image download stage (`22-images-download.yml`) downloads the VM images
and installer files (the RHEL 9.9 and 9.4 KVM guest images, the Windows
Server images and the AAP setup bundle 2.7-12.5, which the AAP VM stage
copies into each new AAP VM; the golden image is no longer downloaded). It runs as the automation
account on the managed port. If at least one image of the CaC list is
missing, it first requires the configured free space (`images_min_free_gib`)
on `/opt`, read with `df`; with every image present the check is skipped, so a
rerun after a complete download does not fail on the space the images use.
It then installs rclone, writes the Google Drive rclone configuration from
the AAP credential "AutoDeploy - Google Drive" (the same Drive access
production uses, kept on purpose for the demo environment), downloads each
image of the CaC list `images_download` that is not there yet (`rclone
copyto` with the CaC retry counts, `creates:`, async with a 30 second poll) and requires the pinned SHA-256 of every image.
A file with a wrong checksum is not deleted automatically: the failure names
it and says to delete it by hand and run the job again, because a rerun skips
files that exist. Files keep root ownership and mode 0644; the image
directories, their SELinux label and owner come from the storage stage, and
libvirt takes over a VM's disks when it starts. The image list and its
checksums are required CaC in the private repository.

### AAP VM address checks

Version 0.28.3 selects a new AAP address only when it is absent from both static
DHCP reservations and libvirt's current IPv4 lease view. A retired guest can
leave an unexpired lease after its reservation is removed; selecting that
address would make dnsmasq give the replacement guest another address and leave
the deployment waiting at the reservation. Existing same-MAC reservations keep
their address and skip the additional read. Default existing-guest creation and
setup rules are unchanged; this does not relocate a guest, delete a lease or
restart networking.

The selected `community.libvirt.virt_net` module exposes network XML but no
DHCP lease query. A bounded, read-only native
[`virsh net-dhcp-leases`](https://libvirt.org/manpages/virsh.html#net-dhcp-leases)
call fills that gap; libvirt excludes expired leases, while infinite leases
remain occupied. `LC_ALL=C` stabilizes the protocol column and native Ansible
filters extract only IPv4 addresses. No helper, parser plugin, dependency or
parallel address registry is added. A failed native query stops allocation.
This retains the existing selected libvirt content instead of creating a custom
collection for one read operation.

For a first run interrupted before guest setup completed, rerun only stage 31
with the original deployment version, `aap_vm_resume_setup: true` and
`aap_vm_resume_expected_uuid` set to the independently verified existing domain
UUID. These are launch inputs; do not persist the retry flag in CaC. The default
is `false`. The opt-in validates the exact existing domain name/UUID, single
expected disk path, network MAC and named DHCP reservation before provisioning
can run, then selects only that guest for the same shared registration, root
filesystem growth, package update and conditional reboot tasks. The creation
and resume paths use one shared guest profile. A missing domain or identity
mismatch stops the retry. It does not create another guest or allocate another
deployment version. An ordinary repeat still skips existing-guest setup.

Run the focused fixtures in the existing target-core Ansible environment:

```sh
python3 -m unittest discover -s tests -p 'test_aap_vm_*.py' -v
```

The native fixtures load the actual playbook variables and free-address guard,
provide owned lease-query output, and cover no leases, an unexpired other-MAC
lease, static reservations plus leases, same-MAC reuse, exhausted ranges,
infinite leases and IPv6 rows. Resume fixtures run actual XML identity queries,
guards and shared setup-group selection with owned domain XML, covering default
skip, explicit selected retry, UUID/MAC/disk/reservation mismatch, missing UUID,
invalid boolean input and one setup selection for a new guest. They contact no
hypervisor or guest. They require the existing `community.general` collection
and its XML requirements in addition to the target Ansible runtime. The existing
`test_rhel_vm_parameters.py` checks retain coverage of no creation/first-boot
setup for an existing guest. All 13 address/resume tests passed on Ansible core
2.20.10, including four identity-mismatch subcases; the six existing VM-parameter
fixtures also passed. Strict offline production lint passed all five encountered
YAML files with zero findings. These local checks do not establish live retry or
allocation acceptance; a full formal review is not claimed.

The AAP VM stage (`31-aap-vm-create.yml`), the first step of the AAP
deployment, builds the VM with the shared role `rhel_vm` (section "Shared VM
roles") from the plain RHEL 9.9 KVM guest image `vm_image` (user decision
2026-12-08, option A: the golden image is gone). The role, for a VM that is
not defined yet, writes its DHCP host entry, copies the image to
`<vm_dir>/<vm_name>.qcow2`, grows it to `vm_disk_size` and prepares it
offline with `virt-customize`: the FQDN `vm_fqdn` (`aap27.vXY.<zone>`) as
host name, the automation account with exactly its declared keys and
passwordless sudo, an empty machine-id, `subscription-manager clean`,
cloud-init removed, the AAP setup bundle `aap_installer_bundle` copied in to
`aap_installer_sources_dir` (unpacked by the installation stage), and a
SELinux relabel; then `community.libvirt.virt_install` imports it as
`vm_name` (`aap27-vXY`) with the CaC sizes, OS type `rhel9.0` (virtio),
autostart and one NIC on `vm_network`. A VM created in this run is then set
up once by the role's setup entry point: registered with `rhc` (the
activation key of the conversion stage, credential "AutoDeploy - Red Hat
Subscription"), root partition and filesystem grown, all packages updated,
rebooted only if `dnf needs-restarting -r` asks for it. By default, a rerun with
the VM defined touches neither the VM nor its disk and neither updates nor
reboots it (user decision 2026-12-08: setup only at creation). The explicit,
identity-checked interrupted-setup retry above is the narrow exception.
Every AAP VM gets a fixed address
(user decision 2026-12-04): the stage passes the role a MAC generated from
`vm_name` and the hypervisor (`community.general.random_mac` with a seed, so a
rerun gets the same) and the lowest address of the CaC range
`net_internal.aap_address_range` that no reservation or current IPv4 DHCP lease
of the network holds
(or the address its own MAC already holds, after a run that failed later);
the role adds the reservation, named `vm_name`, to the running network with
`community.libvirt.virt_net` (`command: modify`, live and persistent). The
first AAP on a hypervisor gets the first address of the range. The range lies
outside the current dynamic DHCP pool. Old retained leases can still occupy
an address after prior configuration changes, so allocation checks them too.
AAP addressing uses its reservation. The adoption of pre-0.15.0 reservations and the check
for DHCP-only AAP VMs are gone (no such VM is left; a defined VM without a
reservation fails when the stage reads its address). The VM is not recorded in the AAP
inventory: `tasks/aap-vm-host-add.yml` adds it to the run with `add_host` as
`vm_name`, with that address as `ansible_host` plus the host variables of the
CaC dict `vm_connection` (`ansible_fqdn`, and `ansible_ssh_common_args` with
a ProxyCommand through the hypervisor's managed port); the stage waits for
the connection and proves login and sudo with `ping`, also on reruns. The machine credential
covers both hops. The
instance retire job removes the VM, its disk and its reservation.

Several AAPs on one hypervisor: every name an instance owns carries its
deployment version (VM `aap27-vXY`, disk, AAP name
`aap27.vXY.<zone>` and its DNS record, certificate, vhost, snapshots are per
VM, vault tokens per VM name, reservation `vm_name`). Every AAP has its own
reserved address from `net_internal.aap_address_range` (ten addresses in the
CaC, so up to ten AAPs per hypervisor), so a second deployment version runs
next to the first. Every stage that reaches the VM reads its address again
(section "Inventory: Git values only"): the VM plays connect to it, the VM OS
configuration stage writes it into `/etc/hosts` and the installation stage
proxies the vhost to it (`hostvars[vm_name].ansible_host` of the in-memory
host). The nginx login rate limit zone is shared by all vhosts. An AAP VM
keeps its address however long it is off; the limitation of DHCP-addressed
AAPs (accepted 2026-11-23) is gone.

The AAP name `vm_fqdn` is published by the host DNS stage itself:
`11-dns-record-publish.yml` runs unchanged under its own job template, whose
extra variables set `host_dns_record` and `host_fqdn` to the AAP name. The
record points to the hypervisor's public address, like the host name.
`51-aap-certificate-request.yml` then enables and starts nginx on the
hypervisor (the web edge stage left it stopped) and runs `certbot certonly
--webroot` for the AAP name into the web edge stage's webroot
`/var/lib/letsencrypt`, with the account address `host_certbot_email` from the
CaC; `creates:` skips it once the certificate exists. No temporary nginx
configuration: the AAP vhost is written once, after the AAP install. The
instance retire job deletes the certificate.

Step 15 of the old host rebuild workflow, the old replacement playbook run on
its own as the last node, is dropped: it switched on VM network isolation and
made libvirt depend on that firewall, which the new design does not want.
The old `aap.yml` dispatcher, which every job template ran first, is dropped
as well: each job template points directly at its own playbook.

The VM OS configuration stage (`40-aap-vm-os-config.yml`) takes the
deployment version as an extra variable, first adds the VM to the run
(`tasks/aap-vm-host-add.yml`), then targets that host (`aap*-<version>`) and
the hypervisor group. Registration, update and root growth happen in the VM
stage at creation, not here. It takes a cold libvirt snapshot (shut down,
`virsh snapshot-create-as`, start, wait for SSH; names from
`vm_snapshot_names`; a rerun skips an existing snapshot without shutting
the VM down), adds the shared AutoDeploy CA to the
VM's trust store, resolves the AAP name to the VM in `/etc/hosts`, installs
`vm_packages` (`ansible-core`, `acl` for Ansible's become to the installer
account, `passt` for the job containers' pasta networking) and creates the
installer account `aap_install_user` with passwordless sudo
(`community.general.sudoers`) and lingering (`loginctl enable-linger`, no
module), which the golden image used to provide. No vault is needed.

The installation stage (`52-aap-install.yml`) downloads the private
repository with the GitHub credential (task file shared with the CaC apply
job), decrypts the installer secrets (`vaulted_aap_installer`) with the vault
credential, unpacks the setup bundle the VM stage copied in
(`ansible.builtin.unarchive` into `aap_installer_sources_dir`, owned by
`aap_install_user`, skipped once `aap_installer_dir` exists), renders the installer inventory (growth topology, bundle install,
MCP server with write operations, Lightspeed chatbot with its MCP servers,
`ca_tls_cert`/`ca_tls_key` from the shared CA, no hub seeding, plus the
golden image baseline's controller memory share, Gateway runtime feature
flags and MCP page size)
into the bundle directory and runs the containerized installer as
`aap_install_user`. A Gateway ping on the VM against the shared CA proves the
install. Job container networking: the installer writes
`DEFAULT_CONTAINER_RUN_OPTIONS` into the controller's settings file (the API
cannot change it), so the inventory sets it through
`controller_extra_settings` from `aap_installer_container_run_options`:
pasta with its own container address instead of AAP's default slirp4netns,
which stalls large downloads in job containers (hub artifact hash
mismatches); plain pasta would give the container the VM's address. The cold snapshot after the install follows, then the hypervisor gets the AAP
vhost (Let's Encrypt certificate, upstream verified with the shared CA, login
rate limit; `nginx -t` before the reload), and a ping of the public URL proves
the path end to end.

The platform configuration stage (`60-aap-platform-config.yml`) runs on the deploying
AAP's execution environment against the new AAP's public URL, logged in as
`aap_base_user` (admin) with the installer's admin password from the vault.
When the vault has no tokens for the AAP VM yet, it creates two Gateway
tokens (read scope for the AAP's own hub, write scope for MCP clients) and
writes them into the vault file through the GitHub contents API. The vault
file is plain YAML with inline `!vault` values, so it is edited as text in a
job-local copy and written back with the blob SHA (GitHub refuses the write if
the file changed meanwhile): each token is encrypted on its own with the
`ansible.builtin.vault` filter (vault ID `cac`, password
`vaulted_cac_vault_password` from the vault), and `ansible.builtin.blockinfile`
inserts them as one block marked `# BEGIN/END tokens of <vm_name>` right after
the bare key line `vaulted_aap_instance_tokens:` (a `lineinfile` task first
makes sure that line exists without a value; with no blocks the key loads as
null, which the readers treat as empty). Comments and all other values stay
untouched. The instance retire job removes the block of a retired AAP by its
marker (`state: absent`) the same way. It
attaches the subscription with the CoP role `controller_license` (Red Hat
service account, filter from the CaC), then reads the private repository's
AAP config tree (`aap_config_cac_dir`, `aap-config/`, outside `usecases/` so the CaC apply
job never applies it to the deploying AAP) with `filetree_read` and applies it
with `dispatch`: what changes AAP itself, namely organization Default with
three Galaxy credentials on the AAP's own hub (hub token), the collection
remotes rh-certified, validated and community (requirements files next to
them) and the deploying AAP's hub as an anonymous container registry.

The base content stage (`70-aap-base-content-config.yml`) logs in the same
way, takes the AAP's tokens from the vault and applies the base content tree
(`aap_content_cac_dir`, `aap-content/base/`): the collection repositories
and distributions (no sync), the repository of the default EE, the registry
credential on the AAP's own hub, the default EE pinned by digest, the Git
write credential type and the vault, Git write and own-AAP (MCP token)
credentials the deployer uses. Then it syncs the EE repository itself (the CoP sync role
stops waiting after about 50 s), sets `DEFAULT_EXECUTION_ENVIRONMENT` and
syncs the three collection repositories, whose remotes carry requirements
files with exactly the collections the deployer project needs
(`collections/requirements.yml` plus dependencies). Last, it reads the use
case deployer tree (`aap_deployer_cac_dir`, `aap-content/usecase-deployer/`, a
sibling of the base content tree) and
applies only its inventory, project, job templates and workflows; the
project's first sync installs the collections from the new hub (6 to 14 min; waited for up to 25 min).
Route timeouts keep their defaults.

The use case deployer (job template "Deploy UseCases to AAP",
`usecase-deploy.yml`) runs, for each use case chosen in its survey, that use
case's workflow on the AAP it lives on, passing the target AAP typed into the
second survey question (free text, an AAP VM name; each workflow's first step
checks it against the AAPs with tokens in the current vault and lists them if
it is unknown). Each
workflow has the same three generic nodes, infra → config → content
(`usecase-aap-infra.yml`, `usecase-aap-config.yml`, `usecase-aap-content.yml`);
only the workflow variable `usecase_name` differs. Each node downloads the
private repository (vault and use case catalog), then the use case's -secrets
repository with the GitHub token the catalog names (one vault variable per
repository) and loads its `env_variables.yml` by default. An optional catalog
`secrets_file` can name that repository's existing encrypted YAML file instead,
for example `environments/example/inputs.vault.yml`. This changes only the
input path: the job still requires the separately approved Vault credential;
no password, Vault ID, connection profile or data layout is selected for it.
The path must remain inside that downloaded repository. An explicit missing
file or decryption failure stops the run; neither falls back to another file.
The sections follow the user's rule of 23 November 2026:

- infra = outside AAP (hosts, VMs, hypervisor, RHEL under AAP, client
  machines): the node runs the use case's own playbook if its catalog entry
  declares `infra_playbook`, otherwise it does nothing. Playbooks are code
  normally live in the use case's public repository; the -secrets repository
  holds only secrets and configuration (user decision 2026-11-23). An explicitly
  selected private source repository stays private. The node
  first applies the hub part of its `aap-content/` tree with one `dispatch`
  call and the role's default hub list (`hub_configuration_dispatcher_roles`:
  remotes, repositories and their syncs; the content node repeats it
  idempotently), so the target AAP's hub has them on a first deploy; then it
  clones public source (`infra_repository` at `infra_ref`, no token). An optional
  `infra_token_variable` instead names an existing Vault variable containing the
  private source repository's read token. This path downloads the same ref as an
  authenticated archive into the job's private scratch directory. The selected
  token must exist and be nonempty; an authentication failure stops the run and
  never falls back to public access. Tokens are omitted from redirected requests,
  process arguments and Git configuration. Source download remains TLS-verified,
  with netrc credentials disabled and protected output. If the source has
  `collections/requirements.yml`, the node
  installs the collections this job does not already have from that hub
  only: the catalog's `usecase_hub_distributions` (rh-certified, validated,
  community) as the galaxy servers
  `https://<target>/api/galaxy/content/<distribution>/`, with the target's
  hub token from the vault in a 0600 galaxy configuration file
  (`ANSIBLE_CONFIG` of the install only; a job gets no galaxy configuration
  from AAP and would otherwise use galaxy.ansible.com). Then it runs `infra_playbook` (path from the
  repository root) from that checkout with the use case vault (password from
  a 0600 file in the scratch directory, so the nested output stays visible)
  and the extra variables `usecase_target_aap`, `usecase_secrets_dir`
  (the -secrets checkout), `usecase_input_file` (the validated relative catalog
  input path), `usecase_vault_password_file` (the same temporary mode-0600 Vault
  file already used by this nested process), and `autodeploy_secrets_dir` (this repository's
  private checkout, the shared storage for values several use cases need,
  e.g. the AutoDeploy CA; its vault opens with the same password), with `localhost` as its only inventory host. Declared by: Disconnected Windows, Active Directory.
  The infra runner alone accepts optional catalog `content_dir` when a use case
  shares a private owner repository with other content, for example
  `usecases/example/aap-content`. Its default remains `aap-content`. The selected
  relative path must resolve inside the downloaded repository before
  `filetree_read`; absolute, traversing and escaping symlink paths are rejected
  without fallback. This does not change the config/content deploy entrypoints.

- config = AAP itself, from `aap-config/`: settings, organizations, teams,
  local users, role definitions, authenticators and maps, OAuth applications, hub collection
  remotes and EE registries (sync sources and tokens), credential types that
  several use cases share.
- content = what AAP uses with external systems, from `aap-content/`: hub
  collection remotes, repositories and EE repositories and their syncs;
  credential types of this use case only, credentials, EEs, labels, projects,
  inventories, inventory sources (e.g. an inventory sourced from the use
  case's private repository, updated once), hosts, groups, job templates
  (with surveys), workflows, schedules and the EDA objects (credentials,
  projects, event streams, decision environments, rulebook activations);
  team role assignments last.

For a bounded infra update, launch the existing "Deploy UseCase AAP infra"
job with optional `usecase_infra_tags` as a comma-separated string, for example
`usecase_infra_tags: aiops_frontend_auth`. Only the nested `ansible-playbook`
receives this selection through standard `ANSIBLE_RUN_TAGS`. Omit the input to
run all tasks as before. Outer repository downloads, hub preparation and scratch
cleanup still run normally. The use case owns its tagged prerequisites and
cleanup; normal Ansible tag rules apply, including skip-tag precedence. See
[Ansible-core 2.20 tag configuration](https://docs.ansible.com/projects/ansible-core/2.20/reference_appendices/config.html#tags-run).

Both AAP nodes read their section with `filetree_read` and apply it with
one `dispatch` call and the role's default object list (CoP order, user
decision 2026-12-04), logged in to the target with the target's MCP token.
`dispatch` applies only the object types whose variables the tree defines.
One exception in the content node: the default list runs
`gateway_role_team_assignments` with the gateway objects, before the
projects, inventories, credentials and job templates the assignments refer
to, so the playbook excludes it from the dispatch call
(`aap_configuration_dispatcher_exclude_roles`) and applies the role right
after it. The sync waits of the CoP roles (hub collection and EE repository
syncs, project syncs) are the extra variables `aap_configuration_async_retries:
300` and `aap_configuration_async_delay: 5` (1500 s) of the deployer job
templates in the private repository, not playbook variables. What a sync
role does depends on the tree: a hub collection repository syncs unless it
sets `sync: false`; an EE repository syncs only with `sync: true` and the
variable `hub_ee_repository_sync` defined (the dispatcher's switch for that
role); an existing project re-syncs on a rerun only with `update_project:
true` (and waits with `wait: true`, the module default), so the job
templates find its current playbooks. Deploy
means ready to demonstrate: rulebook activations are created as their tree
says (enabled). Active Directory readiness and its functional test are explicitly launched
AD-owned jobs, as described below. Content import launches no runtime job
templates or workflows.
Deployed to v31 (23 November 2026): AIOps self-healing, RHEL sniper patching,
CCNG, Disconnected Windows, Assistant team, Automation Orchestrator.

### Read-only live Git inventory verification

After an explicitly authorized configuration apply and waited source update,
run the maintained checker through the selected AAP API:

```sh
ansible-playbook -i localhost, playbooks/check-git-inventories.yml \
  -e @<protected-api-inputs.yml> -e @<protected-inventory-checks.yml>
```

Use the existing target-compatible runtime and pinned `ansible.platform`
collection. The API input provides an explicit `aap_hostname` HTTPS origin and
existing `aap_token`, or `aap_username`/`aap_password`. Keep those inputs outside
public Git and follow the existing protected credential mechanism; certificate
verification is mandatory. The checker performs GET requests only and returns
nonzero on an assertion/API failure. It launches no job or synchronization.

The protected `inventory_checks` list supplies, per source:

- `inventory_name`, `organization_name`, `source_name`, `project_name`, `source_path`.
- `update_id`: the exact native update receipt; `project_revision`: its reviewed
  source commit. A launch acknowledgement is insufficient.
- `inventory_variables_sha256` and `hosts`/`groups` lists. Each resource has `name`
  and `variables_sha256`; optional `description` checks imported metadata.

Hashes are SHA-256 of parsed raw variable maps, excluding only `_awx_description`,
serialized as sorted compact ASCII JSON (`sort_keys=True`, `ensure_ascii=True`,
`separators=(',', ':')`). Preserve literal job-time Jinja; do not hash flattened
inherited host variables or render those expressions. Source ownership links
limit comparisons to the selected source's hosts/groups, preserving unrelated
manual objects such as the AD regional fixtures.

The checker requires exact source/project/inventory relationships, zero-cache
SCM/update-on-launch/overwrite settings, independent successful update records,
project revision and canonical imported data. Manual synchronization plus these
flags does not execute the automatic job-launch dependency. Exercising that
requires a separately authorized job; the configuration-only check makes no
claim about workload behavior. On 2026-12-12 CET, the checker passed five
authorized imports on one selected AAP 2.7: 42 tasks, zero changes/failures.
Exact protected target/update evidence is in the private companion delivery
record. Stale-variable deletion is established only when
a real stale field or a bounded owned nonsecret metadata marker is observed to
be removed by synchronization, not from flags alone.

### AD-owned readiness (AAP-102555)

The owner directed AD-specific runtime work out of AutoDeploy. Content import
now only applies the AD definitions and team assignments. It does not authenticate
the demo users, reconcile controller resources, launch an AD job or run its smoke
test. The previous `tasks/usecase-ad-readiness.yml` implementation is removed.

The [AAP-ActiveDirectory use case](https://github.com/kvegh/AAP-ActiveDirectory)
owns the explicitly launched **Active Directory - Prepare demo access** job,
its affected-version guard, user-preservation checks, reconciliation validation
and full twelve-user verification. Its ordinary **Active Directory - Smoke Test**
remains independently runnable and observational. The AD repository documents
prerequisites, protected credential bindings, verification and the condition for
removing the temporary workaround after a vendor fix is actually demonstrated.

Earlier 9 December content-stage runs proved the old integrated behavior.
They do not establish deployment or live verification of this relocation.
The local content-tree fixture now exercises the AD case and requires import to
finish without executing runtime readiness. No live AD operation is launched by
these source changes.

### Inventory runtime input checks

Use the existing target-compatible EE with core 2.20 and Python/PyYAML; no new
runtime dependency or production helper is needed. From the repository root:

```sh
python3 -m unittest discover -s tests -p test_autodeploy_runtime_inventory.py -v
python3 -m unittest discover -s tests -p test_usecase_trees.py -v
```

The first command exercises the actual shared-input tasks against owned local
standard inventories, including unrelated unresolved runtime Jinja and missing
input refusal. The second runs the existing tree guards and AD import-only
regression with local role fixtures. Neither contacts a managed host or proves
AAP source-update-on-launch. Post-apply acceptance still requires an authorized
AAP job to consume newly synchronized values; no production launch is implied.

The web edge's port-80 catch-all serves `/.well-known/acme-challenge/` from
the certbot webroot for every name and answers everything else with 444, so
Let's Encrypt issuance and renewal need no per-name port-80 server.

Both workflows have run end to end from bare metal on the test hypervisor:
v30 on 22 November 2026 (before the restructure into parts) and, with 0.15.0,
on 5 December 2026 without a single rerun: instance retire of v34, hypervisor
deploy, AAP deploy of v35 and v36 (two AAPs, each on its own reservation), then
the use cases AIOps self-healing, CCNG, Disconnected Windows (all eight stages)
and Active Directory (on v36) deployed and their functional tests passed.
AD on its own guest AAP was the layout then; since 2026-12-12 AD runs on the
main AAP (see "Main AAP" at the top).

## Shared VM roles

Two roles in `playbooks/roles/` create every VM on the hypervisor (user
decisions 2026-12-08, design history). Interface, parameters, exposed
values and examples: [`rhel_vm`](playbooks/roles/rhel_vm/README.md) and
[`windows_vm`](playbooks/roles/windows_vm/README.md).

- `rhel_vm`: RHEL guests (AAP VMs of stage 31, AIOps, sniper Satellite and
  clients, assistant team) from a VM list; DHCP entry, image copy, resize,
  virt-customize, virt-install; then, for VMs created in this run only,
  registration, root growth, update and a reboot only if needed. Per VM
  `register: false` skips registration and update (sniper demo clients).
- `windows_vm`: all Windows VMs (Windows patching, Active Directory); DHCP
  entries per NIC, full sparse copy, virt-install with q35/SATA/e1000e/VNC,
  UEFI per image; waits for the WinRM login.

Both skip existing VMs entirely and expose the VMs they created (fact and
in-memory group `rhel_vm_created` / `windows_vm_created`), so projects run
first-boot steps only on new VMs. Shutdown and removal are the third role,
`libvirt_vm` ([README](playbooks/roles/libvirt_vm/README.md)), behind the
generic job templates below. Use case
playbooks get the roles through `ANSIBLE_ROLES_PATH`, which the deployer's
infra node (`usecase-aap-infra.yml`) sets to this checkout's
`playbooks/roles`; they come from this repository's main branch (no pinning).

### Generic VM job templates

The base content gives every AAP four job templates on the AAP Base
project (user decisions 2026-12-08 and 2026-12-09), defined in the private
repository's use case deployer tree next to "Deploy UseCases to AAP":

| Job template | Playbook | Does |
|---|---|---|
| AutoDeploy - Deploy RHEL VMs | `vm-deploy-rhel.yml` | `rhel_vm` for the chosen `rhel` VMs not defined yet, then registration, growth, update |
| AutoDeploy - Deploy Windows VMs | `vm-deploy-windows.yml` | `windows_vm` for the chosen `windows` VMs not defined yet, waits for WinRM |
| AutoDeploy - Shutdown VMs | `vm-shutdown.yml` | any OS: guest shutdown (SSH or WinRM), wait ≤ 1 min, ACPI, wait ≤ 1 min, power off |
| AutoDeploy - Retire VMs | `vm-retire.yml` | RHEL: unregister if reachable; then power off, undefine, exact VM disks, Windows stage-1–8 disk/NVRAM files, DHCP entries, this AAP's inventory hosts |

Survey: use case (free text, a catalog key, checked against the catalog) and
VMs (names separated by commas or spaces, or `all`; every name is checked
against the use case's VMs). `usecase_target_aap` is the AAP itself
(templated from `vm_name` by the base content run), so the job works on the
hypervisor it runs on and AAP-name-dependent VM names resolve to this AAP's.
The VMs come from the use case's private configuration: its catalog entry
names the `aap-infra/*.yml` variables holding them (`vm_variables` with
`rhel`, `windows` and `linux` for other Linux VMs, which only shutdown and
retire handle), loaded through `tasks/usecase-repository-download.yml` and
`tasks/usecase-vms-load.yml`. The loader reads only `.yml` files and ignores
other file types, so an infra directory may also contain its README. Invalid YAML
still fails the load. Windows lifecycle entries support either the existing
flat `ip`/`mac` profile or the deployment profile's `nics` list; the selected
first-NIC address is used when that list is present. Logins reuse existing secrets of the private
vault: the AutoDeploy automation key (hypervisor, RHEL guests), the Windows
base image Administrator password (WinRM), the Red Hat activation key
(registration) and this AAP's MCP token (inventory hosts). Retire probes a registered RHEL guest before invoking its unregistration role;
an unreachable guest skips only that guest play, while hypervisor cleanup still
runs. Reachable-guest role failures remain visible. Retire never
changes a use case's Git configuration: the configuration still defines the
VMs and the next deploy creates them again. These provide the shared capability
for replacing project-owned shutdown and destroy jobs. Consumer workflow adoption
is separate from registering the generic jobs: sniper patching and Windows
patching integration remains pending in their owning projects. Do not assume all
existing consumer jobs have been replaced. Deploy creates bare VMs only;
use case guest setup (evaluation rearm, domain,
applications) stays in each use case's deployer infra node.

For the focused native loader and retirement-selection regressions, run
`python3 -m unittest discover -s tests -p test_vm_retire.py -v` in the existing
Ansible 2.20 execution environment. The loader fixtures exercise the actual
include task with mixed documentation/YAML files and reject malformed YAML;
these local checks do not replace an authorized live retirement.

Deployed existing-guest verification passed on 2026-12-09 CET: two consecutive
runs selected one already defined RHEL VM. Both produced empty new/created VM
lists, skipped all six provisioning loops and guest setup, and reported zero
hypervisor changes. Before/after snapshots matched VM UUID, inactive domain
XML, disk capacity, CPU, memory, running state, autostart and DHCP reservation.
Temporary checkout/key bookkeeping still reports changes on localhost; this
does not mean that the VM changed. This verifies safe existing-guest repeats,
not fresh provisioning or the other lifecycle paths. Narrow retirement
verification is qualified below.

To repeat this check during an authorized deployment, record those VM/network
invariants, select the exact existing VM in the RHEL job survey, run the same
job twice and compare the final snapshot. Both jobs must succeed, report no
new/created guests and skip guest setup; the target invariants must match.
Do not substitute `all` or use shutdown/retirement to test an existing app VM.

Selected generic retirements subsequently removed disposable Linux, RHEL and
Windows guests through their normal owning-use-case jobs. A documented-directory
load and existing flat Windows profile exposed two compatibility defects; the
fixes passed a normal AAP retirement at implementation
`5465bff01fa88cc775b7094d5b4ecc3eb338c1d3`. Independent selected-resource checks
confirmed removal. The unreachable-guest correction has native offline
continuation coverage; its already-deleted guest was not recreated for another
live unregister attempt. Fresh provisioning, broad repeat acceptance and formal
project review remain separate. Exact protected operational outcomes belong in
the private companion.

On 2026-12-12 CET, one separately declared disposable Windows Server2022 VM
passed the normal generic Windows deploy job and authenticated WinRM wait,
graceful Windows shutdown (ACPI/forced-off fallback tasks skipped), guarded
same-UUID restart, WinRM TCP-listener reachability and generic retirement.
Independent checks confirmed its domain, disk and static DHCP reservation absent,
and existing guest identities/states/disk inodes preserved. A normal expiring
owned DHCP lease remained. Separately owned demo snapshot/revert work changed
four other XML definitions during the observation window; byte-identical XML
preservation is not claimed. Exact receipts and scope are in the private
companion's dated operation record. This proves that selected ordinary path,
not every Windows version, UEFI profile or forced-fallback branch. Existing
version-controlled generic jobs provide the repeatable checks with the exact
private fixture selector; fresh run/cleanup require actual target authorization.

Guest shutdown uses the normal asynchronous command for `rhel` entries and a
Python-independent raw command for other `linux` appliances. This lets a guest
with an older system Python shut itself down through the shared automation
account and sudo. Windows and the wait/ACPI/power-off escalation are unchanged.

Retirement also removes an explicitly declared `inventory_alias` of a selected
VM, in addition to its VM name and fully qualified name. Windows file cleanup
recognizes only `<VM>-stage-[1-8]-<description>.qcow2` and `.nvram`, with literal
VM names and complete filename matching. Other VM disks, backups and arbitrary
prefix matches are preserved. VM names must not equal another VM's stage-file
stem; arbitrary snapshot naming is outside this demo's supported contract.

Run the offline retirement regression checks inside the existing Ansible 2.20
execution environment, from the repository root:

```sh
python3 -m unittest discover -s tests -p test_vm_retire.py -v
```

These use synthetic VM definitions and filenames, the actual playbook
expressions and Ansible's file filter. They contact no host or API and return a
nonzero exit status on failure. They cover aliases, all eight Windows stages,
unrelated-file preservation and repeat selection; they do not establish live
VM retirement, inventory deletion or complete deployed functionality.

For 0.21.1, all eight checks passed with ansible-core 2.20.10 and Python
3.12.15. An empty VM selection matches no files. Live retirement and AAP
inventory deletion remain unverified for this correction.

Address plan of the internal network (private CaC `net_internal`,
documentation data): .20-.29 Windows patching, .30-.39 Active Directory,
.40-.49 assistant team, .50-.59 sniper patching, .60-.69 AIOps, .70-.124
free, .125-.134 AAP VMs (`aap_address_range`), .200-.254 DHCP pool. The
network definition carries no fixed DHCP host entries any more: every VM's
entry is written to the running network when the VM is created.

## Explicit RHEL VM parameters

From 0.26.0, the existing `playbooks/vm-deploy-rhel.yml` also accepts an explicit
`rhel_vm_parameters` mapping. Without that mapping, the catalog-driven path is
unchanged. An invalid explicit mapping fails; it never falls back to the catalog
or derives a different hypervisor from the hosting AAP.

The mapping contains:

| Field | Contract |
| --- | --- |
| `vms` | Nonempty list of existing `rhel_vm` definitions: unique `name`, `ip`, `mac`, `vcpus`, `memory_mib`; existing optional fields such as `disk_size`, `image` and `register` remain supported |
| `hypervisor_connection` | Explicit `ansible_host`, `ansible_user` and selected native connection settings |
| `guest_connection` | Common selected native connection settings; `ansible_user` equals `automation_user`; omit `ansible_host`, because each VM's `ip` selects its guest address |
| `automation_user`, `automation_public_keys` | Account and public keys injected by the existing role |
| `domain` | Explicit guest DNS domain |
| `rhsm_org`, `rhsm_activation_key` | Existing protected Red Hat registration inputs |
| `dir`, `network` | Optional existing-role disk-directory/libvirt-network overrides; omission preserves existing role defaults |

Supported connection keys are `ansible_host`, `ansible_user`, `ansible_port`,
`ansible_connection`, `ansible_ssh_private_key_file`, `ansible_ssh_common_args`,
`ansible_ssh_extra_args`, `ansible_host_key_checking`,
`ansible_ssh_host_key_checking` and `ansible_python_interpreter`. Unknown fields
are rejected instead of silently discarding connection or trust settings.
The caller stages approved keys in its owned protected scratch directory or
uses native credential injection. This playbook receives key-file paths; it
does not select a key source, write raw keys for this mode, or remove caller-owned
files. Keep resolved secrets out of stored job-template extra variables.

From 0.26.1, cleanup requires the legacy key result to contain a `path`.
Ansible registers a skipped tempfile task even in explicit mode; checking only
the result mapping would fail after otherwise successful provisioning. Explicit
mode preserves caller-owned files, while legacy mode removes its real tempfile.

Use the existing approved protected-file interface, for example:

```sh
ansible-playbook -i localhost, playbooks/vm-deploy-rhel.yml \
  --extra-vars @<protected-parameters-file> \
  --vault-id <approved-id>@<approved-external-source>
```

Both input modes use the same shared creation and new-guest setup plays. A
defined VM still skips creation and first-boot registration/update. The explicit
mode does not provision application software; applying saved TRA configuration
is a separate owning-caller step. Development parameters/configuration belong
in private AutoDeploy; demo automation parameters/configuration belong in private
AIOps. Setup remains the reusable guest bootstrap owner. This source increment
adds no TRA orchestration entrypoint, new job template, provisioner or secret store.

Connection settings are not generated or relaxed here. In particular, this path
does not copy the catalog loader's historical host-key bypass flags. The shared
role begins first-boot setup with SSH `wait_for_connection` and does not export
a new guest's host key. The caller must establish the authorized first-boot trust
prerequisite before that connection; this source does not establish a new trust
policy or prove deployed SSH acceptance.

### Explicit RHEL VM parameter checks

```sh
python3 -m unittest discover -s tests -p test_rhel_vm_parameters.py -v
```

The standard-library Python driver runs the actual parameter loader, optional
role-option assignments and existing-role new-VM selection through native
Ansible. An owned legacy-loader fixture tests the mode selector and actual tempfile
cleanup without downloads, including Ansible's skipped-registration result.
For an existing-VM fixture, the real setup play has no created hosts. No libvirt,
hypervisor or guest operation runs. Python is needed for fixture/process and
caller-file preservation assertions; it adds no production helper or dependency.

Six focused tests passed on the existing offline core 2.20.10/Python 3.12.15 EE
in 8.117 seconds after fixing a cross-play option-scope issue. They cover explicit
platform/connection selection, missing-platform failure, duplicate names,
malformed explicit input without fallback or a later pre-existing hypervisor
play, existing-VM skip behavior, and the legacy mode selector. Synthetic activation input stayed out of output and the
caller-owned key file was preserved. Source YAML/test AST and whitespace checks
passed. Actual new-VM provisioning, first-boot trust, caller registration and
live repeat-run acceptance remain unverified for this new input mode.

The existing use-case infra runner also passes `autodeploy_source_dir`, the
current AutoDeploy source checkout, to its nested owning playbook. This is only
a source-directory identity, alongside the existing selected input/Vault file
identities. It lets that caller invoke the same general RHEL entrypoint before
guest configuration; no dependency staging or automatic parameter loading is
added. A separate native metadata fixture passed in 5.695 seconds. Existing
public use-case playbooks do not consume this new name.

A separate bounded native content-root check passed in 5.496 seconds: the
unchanged default and an explicit nested tree are accepted; absolute, parent
traversal and escaping-symlink selections stop before content reading. This
verifies metadata selection, not live Hub application.

## Use-case input loading checks

Run inside the existing Ansible 2.20 execution environment, from the repository
root; no real Vault credentials, hosts or network access are needed:

```sh
python3 -m unittest discover -s tests -p test_usecase_secret_file.py -v
```

The small standard-library Python driver runs the actual `include_vars` task
through native `ansible-playbook` and encrypts temporary synthetic inputs with
native `ansible-vault`. Python only manages fixtures, subprocess outcomes and
secret-output assertions; it adds no production helper or test dependency.
The five tests verify the legacy path, an explicit whole-file Vault path,
missing-key failure, missing-file failure without fallback, and refusal of
absolute/traversing paths. All five passed with core 2.20.10 in the existing
offline execution environment. This proves input loading, not development-host
provisioning or selection of a real Vault source.

## Private infra source checks

Version 0.24.0 adds the optional private-source download to the existing infra
runner. No new job architecture, VM provisioner, runtime helper or credential
source is introduced. Public consumers keep the existing native Git task.
For private source, native `ansible.builtin.get_url` and `unarchive` reuse the
existing authenticated configuration-download pattern. An authenticated Git URL
would put a token in process arguments or Git metadata; the archive interface
avoids that. `unredirected_headers: [Authorization]` prevents forwarding the
initial credential to an archive redirect, and `use_netrc: false` excludes
ambient credentials. The catalog supplies only the token variable's name;
actual values stay in the approved protected configuration.

The nested playbook also receives the selected input path and the existing
temporary Vault-password filename as metadata. An owning caller can explicitly
reuse them for an unchanged guest installer. The runner does not inject the
input file with `--extra-vars @file`, stage application-specific dependencies
or select another decryption source. Existing public consumer playbooks do not
use these new names; their variable precedence remains unchanged. The temporary
Vault file remains in this job only and is removed by the existing cleanup.

Run the focused checks in the existing Ansible 2.20 execution environment:

```sh
python3 -m unittest discover -s tests -p test_usecase_infra_source.py -v
```

The standard-library Python driver supplies owned temporary HTTP/Git fixtures
and records redirect headers; native Ansible executes the actual source tasks.
Only the private download URL is redirected to the local fixture. The public
Git task is unchanged, with a temporary fixture-only Git URL mapping to owned
local content. No real token, remote repository or host is contacted, and no
package or image is installed. This test driver is necessary to observe HTTP
headers and subprocess outcomes; it adds no production helper or dependency.

Four tests passed on core 2.20.10/Python 3.12.15 in 11.004 seconds: successful
private extraction with redirect authentication removed; missing/empty token
failure before any request; rejected authentication without public fallback;
and the existing public clone path without a private token. Synthetic token
values were absent from task output. A separate native metadata fixture passed
in 6.008 seconds for both default and explicit encrypted input paths: values
were not auto-loaded, and the nested playbook could explicitly decrypt the
selected file with the same existing Vault source. The four source-download
checks were not repeated because that follow-up changed only nested argv.
YAML/whitespace checks passed. These checks
verify the independent source-fetch component; they do not prove real repository
access, a complete development caller or deployed functional acceptance. No
strict full-project lint/APME or formal review acceptance is claimed here.

## Lightspeed model registration

Version 0.25.0 keeps platform installation in the existing stage 52. Optional
`aap_installer_lightspeed_by_deployment` selects overrides for that exact
`autodeploy_deployment_version`; no selected entry preserves the existing shared
inputs. The six allowed keys are the native installer values:

```yaml
aap_installer_lightspeed_by_deployment:
  <deployment-version>:
    lightspeed_chatbot_default_provider: openai
    lightspeed_chatbot_model_url: https://model.example.invalid/v1/
    lightspeed_chatbot_model_id: <approved-model-id>
    lightspeed_chatbot_model_api_key: '{{ vaulted_selected_model_api_key }}'
    lightspeed_mcp_controller_enabled: true
    lightspeed_mcp_lightspeed_enabled: true
```

Keep this mapping in the existing private `env_variables.yml` loaded by stage
52, with its API key Vault-encrypted or referencing a Vault-encrypted value in
that same trusted input. Launch with a literal deployment version; no controller
inventory update or launch-time Jinja expression is needed. It introduces no
credential source, loader or model default.
The ordinary installer still renders the provider, endpoint, model, protected
Podman secret and both model-mesh pipelines. No Python settings override is used.

The vendor bundle 2.7-12.5 omits inference registration for `openai` and `azure`.
After installation, `tasks/aap-lightspeed-registration.yml` reads the existing
regular chatbot configuration. It requires the expected provider and registry,
adds the missing selected model with its explicit provider model ID, and retains
embedding/provider/unrelated configuration. Conflicting or ambiguous model
entries fail before writing. A valid existing registration preserves file bytes.
Only a changed registration notifies the installer account's chatbot user-service
handler. The source vendor collection and production reference are not modified.

The certified/native platform interfaces were checked first: neither the vendor
role's settings nor documented `ansible.platform` modules expose this registration
block. Builtin `slurp`, YAML filters, `copy`, `getent` and `systemd_service` supply
the missing operation; no custom runtime script, plugin or dependency is added.
Configuration reads, profile selection, writes and diffs are protected. The
handler obtains the existing installer account's user-service identity and does
not restart other AAP services.

The isolated repair preserves an already valid file without a restart. A full
stage-52 repeat still runs the vendor installer, which overwrites this file
without the missing registration. The repair then adds it again and restarts the
chatbot. This vendor limitation means the full stage is not change-free on repeat.

### Lightspeed model registration checks

Run in the existing core 2.20 execution environment with PyYAML:

```sh
python3 -m unittest discover -s tests -p test_lightspeed_registration.py -v
```

The standard-library Python test driver runs the actual YAML tasks against
owned temporary files. It is necessary for subprocess outcomes and exact byte
preservation assertions; no production helper is installed. Fixtures cover
missing-model repair and repeat application, existing literal/environment
registrations, unrelated-data preservation, conflicting/bare model refusal,
provider mismatch, check mode, selected private-input references resolved after
native `include_vars`, unchanged defaults and unknown fields. They use no real key,
provider/model request, service restart or live host. Source checks do not replace
actual chatbot documentation/MCP answers and repeated deployed application.

Nine native fixture methods passed in 21.488 seconds on core 2.20.10/Python
3.12.15, including direct private-input reference resolution. Whole-stage syntax
passed on the existing local core 2.16.19 with a synthetic deployment version;
its community.general version-support warning remains. In the existing offline
core 2.20 EE, whole-stage syntax stops at the unchanged VM import because
`community.libvirt` is absent. No dependency was installed. YAML, Python syntax
and whitespace checks passed. These offline gaps are not reported as passes.

Deployed verification on 2026-12-10: the normal AAP installation route completed
successfully with source 0.25.0. Version-controlled WF5 test source 0.0.3 then
passed both real workflows: the exact documentation fact plus official reference,
and an actual read-only Controller MCP call/result whose data and assistant
answer matched independent before/after API reads. The passing run was collected
by 13:18:46 CET. Earlier test-client negotiation/answer-field assumptions were
corrected without changing the model or runtime during functional verification.
This is bounded deployed acceptance, not a formal full-project review or an
unrestricted answer-quality benchmark. The full-stage repeat limitation above
still applies. A native core-2.20.10 check-mode replay of the exact published
repair against actual deployed configuration bytes in an owned temporary copy
also passed: copy skipped, zero changes/failures, and the real file hash stayed
unchanged. This is a replay of deployed data, not another remote/full-installer
run. Owned recovery residue was removed after functional acceptance; native
maintenance health was preserved.

## AAP installer inventory settings

`playbooks/templates/aap-installer-inventory.j2` renders the AAP 2.7
containerized installer inventory. For each setting it carries a comment
with its purpose and the reason it is set; this table repeats them.
"Purpose" is what the setting does per the Red Hat AAP 2.7 documentation
(install guide, extend guide; page numbers of the PDFs). "Why we set it" is
the project reason with its source; "reason not documented" means no project
source records one. "Golden image" means restored from the golden image's
baked inventory (user decision 2026-12-03, design history); the original
purpose is given where a source records it. Values are in the private CaC
(`aap_installer_*` in AutoDeploy), secrets in the vault dict
`vaulted_aap_installer` (one shared set, private design history 2026-11-20).
This table describes shared-default provenance. The deployment-keyed selection
above can use another already approved backend; the historical Gemini row alone
does not identify the backend used by a particular accepted deployment.

| Setting | Purpose | Why we set it | Source |
|---|---|---|---|
| `[automationgateway]`, `[automationcontroller]`, `[automationhub]`, `[automationeda]`, `[database]` | Hosts of each component and of the installer-managed PostgreSQL | Growth topology (all-in-one): every component on the AAP VM; why growth rather than enterprise topology: reason not documented | Design history 2026-11-20; install guide p37 |
| `[automationmetrics]` | Metrics service host | Required whenever `[automationcontroller]` is present; the preflight check fails without it | Install guide p35, p43 |
| `[ansiblelightspeed]` | Ansible Lightspeed host (intelligent assistant) | Golden image; its settings match the intelligent assistant guide (purpose there: chatbot on Gemini) | Design history 2026-12-03; extend guide p42; AAP-advanced-features `intelligent-assistant/intelligent-assistant-setup.md` |
| `[ansiblemcp]` | MCP server for AI clients, served on port 8448 | MCP access to the new AAP (decided with the install stage; base config creates the MCP token) | Design history 2026-11-20; wf2-analysis `04-build-plan.md` section 6; extend guide p16-17 |
| `ansible_connection=local` | All-in-one install, installer on the AAP node | The installer runs on the VM it installs | Install guide p39 |
| `postgresql_admin_username`, `postgresql_admin_password` | Superuser of the installer-managed PostgreSQL | User name from the guide's growth example; further reason not documented | Design history 2026-11-20; install guide p37 |
| `redis_mode` | Redis mode, `standalone` or `cluster` (default `cluster`) | `standalone` as in the guide's growth example; further reason not documented | Design history 2026-11-20; install guide p38, p117 |
| `bundle_install`, `bundle_dir` | Offline install from the setup bundle's images | The bundle (2.7-12.5) is downloaded by stage 22, copied into the new VM by stage 31 and unpacked by stage 52; no registry credentials needed (instead of `registry_username`/`registry_password`); kept from the old implementation | Design history 2026-11-20, 2026-12-03, 2026-12-08; wf2-analysis `03-aap-install.md`; install guide p35, p102 |
| `ca_tls_cert`, `ca_tls_key` | CA that signs every service certificate | Shared AutoDeploy CA: the hypervisor's nginx verifies the VM's certificate, hubs in a chain trust each other | Design history 2026-11-20 "Shared AutoDeploy CA"; install guide p67, p102 |
| `gateway_admin_password` | Platform admin password | The installer sets the final password, no rotation afterwards; later stages log in with it | wf2-analysis `03-aap-install.md`; design history 2026-11-20; memory note on the admin password lifecycle |
| `controller_admin_password`, `hub_admin_password`, `eda_admin_password` | Component admin passwords | As in the guide's growth example; values from the shared secret set; further reason not documented | Install guide p38; private design history 2026-11-20 |
| `*_pg_host` (gateway, controller, hub, eda, automationmetrics, automationmetrics_controller_read, lightspeed) | Database host of each component | All-in-one: the database is on the VM (`vm_fqdn` instead of the golden image's name) | Design history 2026-12-03; install guide p38, p86, p96, p111 |
| `*_pg_password` (same components) | Database passwords | Required by the installer; values from the shared secret set | Install guide p38, p316; private design history 2026-11-20 |
| `gateway_extra_settings` (`RUNTIME_FEATURE_FLAGS`) | Enables the feature flags UI page | Golden image; why it was enabled: reason not documented | Design history 2026-12-03; install guide p69 |
| `controller_percent_memory_capacity` (0.5) | Not described in the AAP 2.7 docs; appears only in the growth example | Golden image; the value matches the guide's growth example; why it was set: reason not documented | Design history 2026-12-03; install guide p38; plan guide p16 |
| `controller_extra_settings` (`DEFAULT_CONTAINER_RUN_OPTIONS`) | Extra controller settings written into its settings file | Job containers on pasta with their own address: slirp4netns stalls large downloads (hub hash mismatches); the settings file wins over the API | Design history 2026-11-23; install guide p90 |
| `hub_seed_collections=false` | Whether the installer seeds the hub with collections | The hub gets content from its sync sources (base config); seeding needs 32 GB RAM and takes 45+ min | Design history 2026-11-20; wf2-analysis `03-aap-install.md`; install guide p26 |
| `mcp_allow_write_operations=true` | MCP server read-write instead of read-only (default `false`) | Golden image; there it was the AIOps demo's single write path, letting the AI client launch job templates | Design history 2026-12-03; extend guide p16-17; AIOps archive `docs/01-aap-mcp.md` |
| `mcp_extra_settings` (`DEFAULT_PAGE_SIZE` 25) | Page size of list-type MCP responses | Golden image; keeps tool responses small for the model context | Design history 2026-12-03; extend guide p17; AIOps archive `docs/01-aap-mcp.md` |
| `lightspeed_admin_password` | Lightspeed admin password (required) | Golden image; value from the shared secret set | Extend guide p42, p44; private design history 2026-11-20 |
| `lightspeed_chatbot_default_provider` (`openai`), `lightspeed_chatbot_model_url`, `lightspeed_chatbot_model_id`, `lightspeed_chatbot_model_api_key` | LLM provider type, endpoint, model and key of the chatbot | Golden image; Gemini through its OpenAI-compatible API: a static API key instead of Vertex AI's hourly OAuth tokens; model as in that guide; why that model: reason not documented | Design history 2026-12-03; extend guide p41, p50-52; `intelligent-assistant-setup.md` |
| `lightspeed_mcp_controller_enabled`, `lightspeed_mcp_lightspeed_enabled` | Chatbot MCP servers (default `false`) | Golden image; let the chatbot query and act on AAP | Design history 2026-12-03; extend guide p52; `intelligent-assistant-setup.md` |

Not installer inventory settings but read by the install stage:
`aap_installer_bundle` (archive on the hypervisor), `aap_installer_sources_dir`
(its directory in the VM), `aap_installer_dir` (the unpacked bundle) and
`aap_installer_timeout` (7200 s async, kept from the old implementation;
design history 2026-11-20, wf2-analysis `03-aap-install.md`).

## Known issues

- **Product installer gateway/systemd race on reruns** (user decision
  2026-12-12). On a rerun, Red Hat's containerized installer
  (`ansible.containerized_installer`) can recreate the gateway containers
  because the redis ACL file and the gateway redis URL secret changed
  (suspected: the installer regenerates them on reruns) and start them outside
  systemd. systemd rejects the new main PID (result `protocol`), the start
  fails and the installer aborts before the Lightspeed role; systemd restarts
  gateway and proxy successfully a second later. Evidence: Job 5897 — 52
  AutoDeploy - AAP install (v39, 2026-12-12 17:39–17:47 CET) failed this way;
  the immediate rerun, Job 5900, succeeded. Workaround for vendor behaviour:
  stage 52 retries the installer task once automatically (native
  `until`/`retries: 1`/`delay: 30`, covering the whole async run). If the
  failure recurs after the retry, investigate deeper instead of adding retries.

## Conventions

- Playbooks are `PS-subject-action.yml` (part, order inside the part; see
  Parts). A playbook reused by a later part keeps its number; the reusing job
  template gets its own. Jobs outside the deployment workflows, started by
  hand, are unnumbered
  (`instance-retire.yml`, `aap-cac-apply.yml`), and so are the use case
  deployer's (`usecase-*.yml`).
- Variables use `snake_case` with a prefix naming their source: `robot_` for
  provider API inputs and confirmations, `provider_` for values this automation
  derives at run time, `counter_` for the deployment counter, `dns_` for the host DNS stage, `rhsm_` for subscription inputs,
  `host_` for host configuration, `aap_` for AAP values, `vm_` for the VM of parts 3–4 (generic names, AAP values in the CaC), `retire_` for the instance retire job, `cac_` for the CaC apply
  job, `usecase_` for the use case deployer. Variables the CoP roles define keep their CoP names (`dir_orgs_vars`,
  `aap_hostname`). Registered
  values carry the stage name, for example `rhel_convert_`. Values published
  for later workflow nodes start with `autodeploy_`.
- Task names start with a capital and an imperative verb, and say what the task
  achieves rather than which module it calls.

## Idempotency

Reinstalling a server is inherently not idempotent: it destroys the running
system. Running the reinstall stage twice reinstalls twice. This is why the
provider writes are guarded by the target confirmations and the production
exclusion, and why a workflow must not retry this stage automatically. The
stages that follow are written to be repeatable.

Check mode is not supported for the provider writes. The query and the
assertions are read-only and safe to run at any time.

## Deployed AAP base checks

See [acceptance check types, counts and code examples](acceptance_tests.md) for
what the checker tests and why a 293-task recap does not mean 293 test cases.

After stage 70, run `playbooks/check-aap-base.yml` against the selected AAP 2.7
through its platform gateway. This is a read-only acceptance command: it never
creates objects, starts syncs, launches a job/use case or changes an inventory.
It reads the same local private base/deployer CaC with the existing
`infra.aap_configuration_extended.filetree_read` role and uses the selected
`ansible.platform.gateway_api` lookup for authenticated GETs across Controller
and Galaxy. No API wrapper, new collection or dependency is added. Reuse the
existing pinned collections and target-compatible native Ansible runtime.

```sh
ansible-playbook -i localhost, playbooks/check-aap-base.yml \
  -e @/protected/base-check-target.yml \
  -e @/checkouts/private/usecases/example/env_variables.yml \
  --vault-password-file /protected/vault-password
```

Keep the target file outside public source. Supply `aap_hostname` (the selected
HTTPS gateway), `aap_username`/`aap_password` or `aap_token`, and
`aap_base_check_cac_dir` (absolute local private checkout). Use the same rendered
protected CaC inputs as stages 60/70, including `vm_fqdn`, `vm_name`,
`aap_base_user`, `aap_base_tokens`, the selected instance identity/tokens and any
references in its definitions. `aap_base_user` is the established base admin name,
even when API authentication uses a token. Do not pass a global `dir_orgs_vars`
extra variable: it overrides the checker's separate base/deployer reader paths.
Secrets remain Vault values; the command uses the existing selected external
Vault password source.
Use a regular protected target file: native core 2.16 cannot read extra variables
through a `/dev/stdin` pipe resolved by its data loader. Do not put passwords/tokens
on the command line. TLS validation defaults to
true. Optional `aap_content_cac_dir` and `aap_deployer_cac_dir` retain the normal
`aap-content/base` and `aap-content/usecase-deployer` paths.

The checker verifies:

- The named default EE's exact pinned image, global default selection and
  project link; the own-AAP API credential's host and `verify_ssl: true`.
- Each named collection repository has sync metadata, actual collection-version
  content and its declared distribution; the project organization's matching
  Galaxy credential points to this AAP's distribution. The expected default EE
  digest is present in its own Hub repository.
- Each canonical deployer template has the expected project, inventory, EE,
  playbook and credentials. Surveys preserve declared variables, types, choices,
  required flags and defaults, allowing the API's extra default fields and
  newline choice representation. Each selected workflow preserves its use-case
  input, node templates and success ordering.
- The selected project's successful update has a nonempty revision and finished
  time, and an actual successful native collection-install event with `rc: 0`.
  A successful project status alone, a skipped install or a cached task does not
  pass this check. By default it checks `related.last_update`; for a later
  cache-only sync, explicitly select `aap_base_check_project_update_id` from the
  successful dependency-install run of that same project. Its revision is
  checked for presence, not assumed equal to a later cached revision; this does
  not prove changed requirements in an untested later source revision. Current
  source has collection requirements, so a separate role-install event is not
  required.

For normal deployment provenance, also supply `aap_base_check_stage 70_job_id`
and `autodeploy_deployment_version`. If that job ran on another controller,
provide `aap_base_check_stage 70_auth` using the lookup's protected `host`,
`username`/`password` or `oauth_token`, `verify_ssl` and `request_timeout` fields.
The checker reads that actual job and its successful aggregate events, requires
the correct playbook/version and terminal success, and requires every selected
EE/collection sync result to report `sync_status: Complete`. Omitting the job
prints `Stage-70 run evidence not selected`; it does not claim that provenance.
The selected pinned Hub modules return those fields only after their wait loops
observe completed tasks. No sync is repeated to obtain evidence.

The command returns nonzero on a failed assertion/read and zero only after its
final `PASS` summary. Protected output stays hidden; static progress checkpoints
and descriptive task names identify the failed check group. Controller/Pulp
list pagination uses the existing lookup; the Hub image response retains its
`meta/links/data` shape and refuses an incomplete page. Checks concern named
objects, never global platform totals, and leave unrelated objects untouched.

Local validation passed eight native fixtures on Ansible core 2.20.10, including
actual local CaC reading, selected lookup response shaping and rejection of
missing dependency-install evidence, a started sync, empty collection content,
wrong graph edges and wrong own-API host/disabled TLS. All eight also passed
in the existing native core 2.16.19 runtime. Strict offline production lint
passed seven YAML files with zero findings. Repeat the fixtures with:

```sh
python3 -m unittest discover -s tests -p test_aap_base_check.py -v
```

They require the existing `infra.aap_configuration_extended` and
`ansible.platform` collections. Fixture responses alone do not establish deployed
acceptance. Actual execution then passed on one newly provisioned AAP 2.7:
293 tasks OK, zero changed, zero failed, with normal stage-70 provenance selected.
The live check exposed and corrected the earlier assumption that the jobs settings
category contained the global EE field; `settings/all` is the category used by the
certified settings module and contains that field. The checker verifies actual content/dependency outcomes and
configuration relationships; EE job execution and business use-case execution
are separate acceptance scopes. It does not claim a formal full-project review.
See the official AAP 2.7 guidance on
[gateway component APIs](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.7/upgrade-con_upgrade_api_changes_27),
[collection syncs](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.7/administer-proc_create_synclist)
and [project collection dependencies](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.7/develop-ref_projects_collections_support).

## Layout

    playbooks/                one playbook per stage
    playbooks/hypervisor/     hypervisor setup stages, imported by 20-hypervisor-setup.yml
    playbooks/hypervisor/templates/ file templates, structure only (values come from the
                              private repo's CaC)
    playbooks/hypervisor/files/ static files (public, no secrets)
    playbooks/tasks/          task files imported by more than one play
    playbooks/roles/          shared VM roles rhel_vm, windows_vm and libvirt_vm (interface in each README.md)
    playbooks/templates/      file templates of the AAP stages
    collections/  collection requirements

## Applying the CaC

`playbooks/aap-cac-apply.yml` applies the CaC of one use case (`cac_usecase`,
for example `autodeploy`) with the Ansible Community of Practice collections
`infra.aap_configuration` 4.11.1 and `infra.aap_configuration_extended`
4.13.1. The private repository holds each use case as the tree the CoP export
`filetree_create` writes, under `usecases/<use case>/`; the playbook loads its
encrypted `env_variables.yml`, reads the tree with `filetree_read`
(`controller_configuration_filetree_read_layout: create`) and applies it with
`dispatch`. Export and apply therefore use the same layout and variable names.

What the job template needs (in AAP: "AutoDeploy - CaC apply"):

- **Private repository.** An AAP job sees only its own project, so a second
  AAP project for the private repository is no use. The playbook downloads
  the repository itself: the GitHub contents API tarball of `cac_repository`
  (owner/name) at `cac_repository_ref`, with the account and
  token of the existing credential "AutoDeploy - CaC repository"
  (`counter_git_username`, `counter_git_token`), into a scratch directory it
  removes at the end. On the command line, `cac_repository_path` points at a
  local checkout instead and nothing is downloaded. The playbook has no
  defaults: the job template's extra variables set `cac_repository`,
  `cac_repository_ref` (`main`) and `cac_usecase` (`autodeploy`); command
  line runs pass them with `-e`.
- **Vault password.** An AAP vault credential with the private repository's
  vault password; AAP passes it to `ansible-playbook`, which decrypts
  `env_variables.yml`.
- **AAP connection.** A "Red Hat Ansible Automation Platform" credential. The
  `ansible.controller` modules take the login from its environment variables
  (`CONTROLLER_*`, `AAP_*` or `TOWER_*`). The playbook sets `aap_hostname` and
  `aap_validate_certs` from `AAP_HOSTNAME`/`AAP_VALIDATE_CERTS` or
  `CONTROLLER_HOST`/`CONTROLLER_VERIFY_SSL`, because the CoP version check
  reads only the `AAP_*` names and otherwise targets 127.0.0.1.
- **Collections.** `dispatch` always runs the CoP version check, which uses
  `ansible.platform`; it and `ansible.hub` are dependencies of the CoP
  collections and come from private automation hub with them.

- **Trust in AAP's certificate.** The shared AutoDeploy CA path is delivered:
  `40-aap-vm-os-config.yml` installs its trust anchor and updates host trust;
  `52-aap-install.yml` supplies the protected CA to the installer through native
  `ca_tls_cert`/`ca_tls_key` inputs and verifies the Gateway using that CA.
  AAP's existing "Paths to expose to isolated jobs" setting mounts the host's
  `/etc/pki/ca-trust` into the EE. The 2026-11-19 manual trust addition and
  "decided, not built" wording described an early checkpoint; they are not
  instructions to create another CA or rebuild the EE. Later end-to-end
  deployment evidence below covers the delivered normal path. An existing or
  newly selected target still needs its actual certificate identity/trust and
  owning CaC checked; this documentation does not migrate or verify every AAP.

Command line example:

    ansible-playbook playbooks/aap-cac-apply.yml \
      -e cac_usecase=autodeploy \
      -e cac_repository_path=../aap-autodeploy-configascode-secrets \
      -e cac_repository_ref=<chosen-ref> \
      --vault-password-file <file>

## Verification

The table below records earlier baseline verification, not a new formal review
of 0.31.0. Current native core2.20 input/tree fixtures and complete content
playbook syntax passed. The GET-only live inventory checker passed all five
selected imports with zero changes; independent preservation checks passed.
The AD preparation definition is installed, but its relocated runtime execution
is unverified. Strict lint could not start in the existing host environment.

| Check | Result |
|---|---|
| `ansible-lint --profile production --strict` | pass, 0 failures, 0 warnings |
| `ansible-playbook --syntax-check` | pass |
| CaC apply: `filetree_read` of the private tree inside the EE (CoP 4.11.1 / 4.13.1) | object counts equal the previous CaC files; vaulted references render; `!unsafe` templates stay literal |
| CaC apply: run without network, AAP address pointed at a closed port | reads and decrypts the tree, stops at the CoP version check before any change |
| Syntax check inside the AAP EE (ansible-core 2.20.10, Python 3.12.15, image `ee-proj-aap-cac@sha256:e6451a10…`) | pass, no deprecation warnings |
| `reset_type: hardware` valid in community.hrobot 2.8.0 | yes (`software`, `hardware`, `power`, `manual`) |
| APME (commit `9c4372f`, core 2.20; native, opa and ansible validators) | no defects; one lead open, deviations accepted below |
| Executed against a real server | both workflows end to end on the test hypervisor (v30, 22 November 2026; 0.15.0 from bare metal with v35 and v36, 5 December 2026) |
| AAP job templates and workflows | all parts' job templates, both workflows and the job template "AutoDeploy - CaC apply" exist in AAP and the CaC |

Accepted APME deviations:

- `L081` numbered playbooks: the number is the execution order and is the
  documented naming convention.
- `L005` community collection: no certified collection covers the Hetzner Robot
  API; `community.hrobot` is the maintained one.
- `L039` possibly undefined variables: supplied by inventory and credentials,
  listed in the playbook header. `attribute` is a filter argument.
- `L049` loop variable prefix and `L078` bracket notation: style only; the
  current form is more readable and has no conflicting names.
- `R101` parameterized command on the host key scan: the only value is the
  target IP, already asserted and passed through `quote`; runs on the controller.

- `R105` outbound transfer with parameterized destination (deployment
  version): the destination is the configured private repository on GitHub.

### Historical stage checks and later acceptance

The following stage notes preserve the original implementation/APME checkpoints
from November 2026, with later additions identified in the text. Their original
"not executed" statements are historical, not the current overall deployment
status. The end-to-end workflow evidence above and the dated decision-history
entries for [0.15.0](design_decisions_history.md#0150-verified-live-from-bare-metal-v35-v36--2026-12-05-1940-cet)
and [0.19.x](design_decisions_history.md#019x-verified-live-from-bare-metal-v37-v38-all-rewritten-use-cases--2026-12-09-0400-cet)
supersede those statements for the normal paths actually exercised. Fixture-only
failure branches, unexecuted lifecycle paths and deferred formal reviews retain
their limits; a successful full workflow does not test every individual case.

Deployment version, at its initial offline checkpoint: inside the EE, a simulated contents
API response built from the real counter file rendered the expected write
(assigns v26, writes 27, keeps the file comments). Then run for real on
17 November 2026 through the AAP job template of the deployment version
(then number 01): assigned v26, committed the counter at 27 with live list [25, 26],
no token in the job output.

Host DNS, tested with GoDaddy replaced by a local stand-in inside the EE and
the public lookup run for real against an existing name: creates a missing
record, leaves a correct one alone, corrects a wrong one. At the 2026-11-17
implementation checkpoint (`ce7989dd39a9d3c3f6e4f5cfc788df5f7aa533e6`),
real GoDaddy reads/writes had not run; later workflow acceptance supersedes that
normal-path limitation. It does not establish every error branch. The GoDaddy v3 API takes the token only as a
bearer header, which Ansible does not hide; run the job template at normal
verbosity, where module arguments are not printed.

Conversion to RHEL, accepted APME findings: `R108` privilege escalation (the
stage changes the operating system); `R104`/`R106` downloads from a URL
variable (the official Red Hat repository file, fixed in the play); `R109`
signing key from a variable (the official Red Hat key URL); `R101` command with
a parameter (the kernel version from facts, read only); `L071`/`L072` inline
content without backup (a three-line credentials file that is removed again);
`L004` deprecated `rpm_key`: a false positive, ansible-core 2.20.10 shows no
deprecation for it. Live conversion had not run at the 2026-11-17 checkpoint
(`9f638e5e852024acdf09ad765e08a11476748dff`); later workflow acceptance
supersedes that normal-path limitation.

Host setup, accepted APME findings: `R108` privilege escalation, `R113`/`R114`/
`R109` package names, paths and keys from variables (inherent to host setup);
`L038` unresolved certified roles (APME cannot see them;
ansible-lint and the EE resolve them); `L068` `lineinfile` on `/etc/hosts` (keeps
the installer's other lines); `L071` inline content for the password file;
`L004` `rpm_key` false positive. Tested by lint, EE syntax check and a render
test of the firewall rules, sshd settings, jail file and network XML. Live setup
had not run at the 2026-11-17 checkpoint
(`42f09089c9447201d7dde7468f63b1905a78849f`); later workflow acceptance
supersedes that normal-path limitation. The test-hypervisor selection and erase
approval recorded on 18 November 2026 were scoped to that historical test;
they are not reusable permission for another erase.

Host access bootstrap with the move to the managed port, and the SSH listen
addresses, accepted APME findings: `L032`/`L033`/`L101` re-defining
`ansible_user` and `ansible_port` in the bootstrap (the deliberate connection
switch), `L039` the managed port and AAP inventory name (inventory
variables), `R108` and `L038` as above. APME cannot
download `ansible.controller` from public Galaxy and aborts the scan, so the
scanned copy used its upstream `awx.awx`, which has the same `host` module and
`controller_api` lookup; lint and the EE syntax check used `ansible.controller`
4.8.11 itself. Tested by a render test inside the EE of the bootstrap's
transitional and final sshd settings, the SSH stage's settings, the firewall
port item, the fail2ban `ignoreip` line and the inventory variable merge
and removal (full, port-less and empty host variables). Live execution was not
established at this original checkpoint; see the later workflow acceptance above.

Reboot and verify, accepted APME findings: `R101` parameterized command on the
root login attempt (the only values are the host address and managed port from
the inventory, passed as separate arguments; it runs in the execution
environment), `L005` for `community.libvirt` (no certified collection reads
libvirt networks and pools), `R108`, `L039`, `L049`, `L078` as above. Also
reported, on the conversion and update stages: `L012` `state: latest` (a full
update is the purpose; marked `noqa package-latest`), `L021` file mode on a
file removal (meaningless for `state: absent`), `R401` an informational list of
download sources. Tested by lint, EE syntax check and a render test inside the
EE of every assertion with simulated results, including the root login
outcome (refused passes; connection refused, timeout and a successful login
fail), and of the tuning stage's KSM file (byte-identical to before). Live
execution was not established at this original checkpoint; see later acceptance.

Image download, accepted APME findings: `R101` parameterized command (rclone
with the remote and destination from the CaC list, passed as separate
arguments; no rclone module exists); `R114` file changes with a parameterized
path (the rclone configuration path, fixed in the play); `L071`/`L072` inline
content without backup (the configuration comes from the AAP credential
and is rewritten every run); `R108`, `L039`, `L049`, `L078`, `L081` as above. Tested
inside the EE against the container itself, with rclone replaced by a stand-in
that copies a local file and the `dnf` backend stubbed (the EE has no dnf):
a fresh run downloads both test files and passes the checksums; a rerun
downloads nothing and passes; a corrupted file fails the checksum check with
its name in the message; a free-space requirement larger than the disk fails
at the free-space check before any download when one image is missing, and is
skipped, with the run passing and downloading nothing, when all images are
present. Host execution was not established at this original checkpoint;
see the later normal-workflow acceptance above. Fixture-only failure cases do
not become live-tested cases through that acceptance.

Instance retire, accepted APME findings: `R105` outbound transfer (the
configured private repository on GitHub, as for the deployment version);
`L033` re-defined variables (the `counter_` facts carry the same names and
meaning as in the deployment version stage, in a separate play); `L051` Jinja
spacing, a false positive on the `|` alternation inside the regular
expression string, gone when that string is removed; `L039`, `L049`, `L078` as
above; `M005` as the open lead below. Tested inside the EE against local
stand-ins for the GitHub contents API and GoDaddy: retiring `v24` deletes
`host.v24`, `aap.v24`, `v24` and `HOST.V24` but not `host.v240`,
`v240.host` or `host.v24x`, and writes the live list without it, comments
and the counter line unchanged, against the read SHA; `24 ,V25` is normalised
to `v24, v25`; a live version without a record deletes nothing and still
updates the list; a version not live, the next number, a malformed or an empty
input, and a rerun after a successful retire fail at the assertion before any
write; a multi-page record list fails before any delete. Real GoDaddy/GitHub
calls had not run at the original fixture checkpoint; later normal retirement
acceptance is distinct from these error-case fixtures. `all` (0.20.0), tested inside the EE with sample
counter data: live `[37, 38]` gives `v37, v38` and an empty list; an empty
live list ends before DNS; `allx` fails at the assertion; the hypervisor play
skips without connecting to an unreachable host.

Open: `M005` flags a registered value used in a template as possibly untrusted
on ansible-core 2.19 or later. The same lead appeared for the counter file
read; the real AAP run of that stage passed, so it is closed there. The values are plain strings, so this is expected to be harmless; only a real run can confirm it.
APME's gitleaks, collection health and dependency audit validators did not run.

Review requirements come from
[Agent_generated_code_review](https://github.com/kvegh/Agent_generated_code_review).
No review report exists yet; a stage cannot be accepted before it has run
end to end through AAP.

All configuration belongs in the private companion repository's CaC, never
here. There only real secrets (passwords, private keys, tokens) are Ansible
Vault encrypted; other values are plain text in that private repository.

## Catalog subtree checks

Version 0.27.0 lets the existing use-case content node read the catalog's
`content_dir`, defaulting to `aap-content`. The configuration node similarly
accepts `config_dir`, defaulting to `aap-config`. An explicit YAML
`config_dir: null` declares that the selected use case has no AAP platform
configuration: normal repository/input/target validation still runs, then the
configuration read/apply is skipped. It does not read the repository's root
configuration as a fallback. Content selection remains mandatory.

This supports a use case whose existing protected inputs and content live in a
subdirectory of its owning repository, without copying trees or introducing a
second provisioner. For example, a catalog entry may select
`secrets_file: usecases/example/env_variables.yml`,
`content_dir: usecases/example/aap-content` and `config_dir: null`.
Every selected non-null tree must be a nonempty relative path whose resolved
location stays within the downloaded repository. Absolute paths, traversal and
symlinks leading outside it fail before filetree read or dispatch. Existing
consumers retain their ordinary root paths. The infra node's existing path and
provisioning logic is unchanged.

The existing native `ansible.builtin.assert`/`realpath` check and the project's
existing filetree/dispatch roles perform the work. No custom runtime helper,
module, plugin, dependency or direct AAP API is added. Catalog/survey/workflow
registration and target-local credentials remain owning private CaC. Installing
that content makes deployment templates available; it launches no AAP or VM
provisioning workflow. See the official AAP 2.7
[workflow documentation](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.7/develop-assembly_ug_controller_workflow_job_templates)
and [extra-variable behavior](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.7/develop-ref_controller_job_template_variables).

Run the focused checks in the existing Ansible 2.20 execution environment:

```sh
python3 -m unittest discover -s tests -p test_usecase_trees.py -v
```

The existing Python/unittest/PyYAML tooling prepares owned local repository and
role fixtures, then native Ansible runs the actual content/configuration plays'
selection, boundary assertion, conditional block and role calls. Fixture
filetree/dispatch roles read and check one local value instead of contacting AAP;
only repository retrieval is replaced at the network boundary. A subprocess
driver is needed to verify exit status, selected-only reads and absence of
later task markers on rejected paths. It adds no production code or dependency.

Three tests covering thirteen native play runs passed in **14.269 seconds** on
core 2.20.10 in the existing offline execution image: both default and selected
content/configuration paths, explicit-null config skipping an existing root
configuration, and refusal of empty, absolute, traversing and escaping-symlink
paths before read/apply. These are source behavior checks; the selected-AAP registration result is
recorded below. New-AAP provisioning and formal review remain separate work.

The ordinary selected-use-case flow subsequently passed on an existing test
AAP with implementation `4a8b8565e30c67acc15a5817c88a7b9587544fc5` (source final
`639524d226592e12cb47f5f30b5ae7e1a2653154`) and private CaC final
`03a02321a7ab1feafb7db0efc5075c36f917028c`. The top-level job completed in
324.419 seconds; all three ordered nodes succeeded. The content node reported
405 OK, 74 changed, zero failures and zero unreachable hosts. Independent reads
verified exactly one matching project/inventory, all eighteen AutoDeploy job
templates, two provisioning workflows and seven declared credentials without
duplicates. The use-case selection/workflow remained available, the API
credential retained the selected AAP's own origin, and the registered CaC-apply
job retained its target-name/FQDN metadata without secret-valued fields.
The required source sync completed before all eighteen template creations.

Independent execution counts for the newly registered jobs/workflows were zero.
No AAP/VM provisioning, hypervisor action, retirement or self-CaC repeat ran.
This verifies capability registration on that selected existing AAP; it does not
establish a fresh AAP deployment or formal review acceptance.

## Standalone AAP base configuration

After installing AAP 2.7 itself, run
`playbooks/configure-aap-from-scratch.yml` with native `ansible-playbook`.
It imports the same `60-aap-platform-config.yml` and
`70-aap-base-content-config.yml` used by normal AAP deployment. Use the existing
public and private AutoDeploy checkouts and external Vault password file. No
second AAP, control-machine EE, navigator, image build or custom-image import is
required to configure the APIs. VM/host installation and use-case runtime jobs
remain separate operations.

This entrypoint selects `aap_bootstrap_image_free: true` for the shared stages.
The paired private CaC omits the origin EE registry, custom EE repository,
custom controller EE and its unused Hub registry credential. Stage 70 skips the
custom-image sync and global-default update. Base/deployer templates and project
reference the explicitly selected, **already registered vendor job EE** named by
`aap_bootstrap_job_environment`; a read-only native `state: exists` lookup checks
it before either shared stage starts. No image is imported or pulled by that
lookup. Before each configuration dispatch, image-free guards reject stale private
image definitions or project/template bindings that differ from that selection.
Do not select `control-plane-ee`: its internal project-update purpose is
not a workload-runtime compatibility guarantee. The existing vendor EE's actual
core/collections and later job compatibility remain unverified until tested.

Normal AAP-driven stages leave the flag absent/false and retain the existing
custom-image import, bindings and global-default behavior. The same shared
configuration code remains responsible for both paths.

Image-free project configuration retains `wait: true`: initial project creation
starts its normal SCM sync and the module waits for that update before dependent
templates are applied. An unchanged repeat does not force another SCM fetch
(`update_project: false` in this mode). This avoids the pinned controller
module's API timestamp fields colliding with native core 2.16 async completion.
Normal AAP-driven mode retains forced project updates. Later job launches retain
the project's existing update-on-launch/cache policy; an image-free configuration
repeat alone does not guarantee a fresh fetch after a new source commit. Use the
normal project-sync procedure when that freshness is required.

Prerequisites:

- Native Ansible with the six pinned collection packages from the private
  `deployment-from-scratch/collections/` installed locally. The package metadata
  supports core 2.16 or later; no second controller or Hub is needed to install
  those archives. Use existing Python/API dependencies, including `requests` and
  PyYAML. This entrypoint installs or upgrades no control-machine tools.
- Both current local AutoDeploy checkouts, with the matching private conditional
  CaC and prepared `deployment-from-scratch/inventory.yml` / `inputs.yml`.
  `cac_repository_path` selects the existing private checkout; it is not created,
  reset, deleted or downloaded. Inventory group `aap_bootstrap` contains exactly
  one existing AAP and its HTTPS `aap_api_fqdn`. Existing instance-name/DNS-zone
  conventions remain. The named vendor job EE must already exist on that AAP.
- The existing AutoDeploy Vault data and approved external `cac` password source.
  The VPF must be a regular, non-symlink, nonexecutable file, mode **0600**, owned
  by the local runner and outside both checkouts. **Validate this metadata before
  starting Ansible.** Native startup loads its configured password file before
  any playbook guard and executes a file marked executable as a password client.
  In-play checks repeat those controls before any AAP action; they cannot undo
  startup execution of an incorrectly supplied password client. Do not print,
  copy or put the password into Git or command arguments.
- The existing private input/Vault supplies admin, subscription/Hub and Git
  credentials. A genuinely different manual-install admin password may use an
  explicit protected override under the same Vault identity. Existing credentials,
  keys and native login histories are preserved; no new secret store is selected.
- A reachable trusted HTTPS API, existing licensing/content entitlements and
  GitHub read/write access for the existing encrypted token-registry commit.
  This is not a completely disconnected AAP installation. `aap_base_ee` and an
  independent custom-image source are not prerequisites for this entrypoint.

From the public checkout, after protected inputs and VPF metadata are verified:

```sh
export ANSIBLE_VAULT_PASSWORD_FILE=/secure/existing-cac-password
export ANSIBLE_COLLECTIONS_PATH=/path/to/existing-pinned-collections
ansible-playbook \
  -i ../aap-autodeploy-configascode-secrets/deployment-from-scratch/inventory.yml \
  playbooks/configure-aap-from-scratch.yml \
  -e @../aap-autodeploy-configascode-secrets/usecases/autodeploy/env_variables.yml \
  -e @../aap-autodeploy-configascode-secrets/deployment-from-scratch/inputs.yml
```

The local private checkout is the source of the CaC trees. On first application,
the existing stage creates and Vault-encrypts the new AAP tokens and commits them
through the same Git API mechanism as normal deployment. It first refuses a
local Vault that differs from the canonical file, and after the canonical commit
it mirrors only that unchanged selected Vault file back locally. Stage 70 and a
repeat invocation therefore see the same registry. Concurrent local Vault work
is refused, never reset or discarded. The local checkout may show the canonical
token update as an uncommitted file while its Git HEAD still precedes that commit;
reconcile it with normal Git operations without discarding other work.

The normal AAP-run path retains its existing remote download and credential
fallbacks. A stale registry identity from a previous installation is not silently
rotated: reconcile/retire it through its normal owner before treating a replacement
as a new identity.

### Standalone AAP base configuration tests

Run the direct native fixtures with the existing Python that has Ansible/PyYAML:

```sh
python3.12 -m unittest discover -s tests -p test_aap_bootstrap.py -v
python3.12 -m unittest discover -s tests -p test_aap_base_check.py -v
```

These execute the actual wrapper preflight/imports, shared-stage variables and
shared token encryption/edit/mirroring/cleanup. Only external API boundaries are
replaced with owned local fixtures. Coverage includes image-free operation with
no custom-image input, existing vendor-EE selection, unchanged normal defaults,
private checkout preservation, VPF controls, target conflicts, first/repeat token
reuse, local-Vault refusal and secret-canary suppression. Bad executable-file
metadata is introduced only after native startup in an owned fixture; no invalid
password client is executed. The final guards also reject stale custom-image
configuration and wrong template bindings while preserving normal-mode defaults.

All 12 bootstrap and 10 base-check test methods passed under native core 2.16.19
with Python 3.12.14 and the six pinned collections. These results came from the
11-method bootstrap run, the additional guard test and the 10-method checker run.
Entrypoint/shared-stage and checker syntax also passed with those same packages.
A further paired-source regression passed under the same native core in 2.929s.
It renders the actual private AutoDeploy project definition, exercises the
installed certified module's first/repeat lifecycle with local API fixtures,
and checks native async completion, including the forced-update collision as a
negative control. Run it with the existing paired checkout and collection path:

```sh
AUTODEPLOY_TEST_PRIVATE_CHECKOUT=/path/to/existing-private-checkout \
  python3.12 -m unittest discover -s tests -p test_aap_bootstrap.py -k actual_private_project -v
```

This optional check reads only the plain project definition, not Vault data,
and performs no live API operation. The existing GET-only `playbooks/check-aap-base.yml` accepts the same protected
`aap_bootstrap_image_free: true` and `aap_bootstrap_job_environment` inputs. It
checks the registered vendor EE and project/template bindings; custom-Hub-image
and global-default equality checks do not apply in that mode. The normal checker
path retains those checks. These source tests do not establish live acceptance.

The selected fresh-AAP native first application passed on 2026-12-12 CET in
7m03.679s (658 OK, zero failed/unreachable). The maintained GET-only checker then
passed 287 tasks with zero changes or failures. Independent comparison preserved
all 46 factory objects, the five original vendor EEs and null global default;
no custom image repository or origin registry was created and no workload ran.
The corrected 0.32.1 repeat then passed in 4m30.179s (641 OK,13 changed,zero failures);
its maintained checker again passed287 tasks with zero changes/failures. Independent
comparison preserved all 73 post-first object IDs/configuration fingerprints and
both canonical token identities/values. The native 13 changes include protected
credential/remote refresh and collection sync; this is not zero-write idempotency.
The private companion retains exact target, source, command and receipt evidence. This verifies configuration only. Later
job execution under the vendor EE needs its own meaningful runtime verification;
formal project review and complete recreation remain separate.

References: [Ansible core 2.16 Vault password-file behavior](https://docs.ansible.com/projects/ansible-core/2.16/reference_appendices/config.html#default-vault-password-file),
[Ansible playbook reuse](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_reuse.html),
[AAP 2.7 project synchronization/cache behavior](https://docs.redhat.com/de/documentation/red_hat_ansible_automation_platform/2.7/develop-ref_projects_manage_playbooks_with_source_control),
[AAP 2.7 EE precedence](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.7/administer-proc_obtain_images),
and [AAP 2.7 job-template execution environments](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.7/get_started-con_gs_auto_dev_job_templates).


## Project label alignment

Use the selected project labels on job templates, workflow job templates,
inventories and existing schedules. The label-only entrypoint
`playbooks/aap-project-labels.yml` consumes `aap_label_objects` from protected CaC;
it changes existing label associations without importing content or launching
workloads. Run it with the existing approved AAP credentials and TLS trust, then
use `aap_labels_verify_only=true` for a GET-only check and repeat the application
to establish convergence. Target manifests and environment results belong in the
private companion; each use case maintains its own declarations and documentation.

The generic import callers apply inventory `labels` metadata after CoP dispatch
and propagate declared template labels to their existing schedules. The installed
certified Controller inventory module does not expose labels, so the small native
API association step fills that gap. Template, workflow and schedule changes use
certified modules. Existing schedule recurrence/enabled state, unrelated resource
settings and historical run labels are preserved. No missing use case, template,
inventory or schedule is created by the label-only path.

Project names supersede earlier aliases. Sniper retains `sniper_rhel7` or
`sniper_rhel9` with `sniper_patching`. Only synthetic Dashboard workload job
templates and their schedules receive `sim_roi` alongside `automation_dashboard`;
`sim-roi` is superseded. Intelligent Assistant has no separate existing labelable
Controller object; its installation remains part of the software stage.

Source syntax and focused lint checks passed. The selected test-AAP acceptance
matched all 19 existing object label sets and all 11 intended global names.
GET-only verification and an unchanged repeat passed with zero changes, while
non-label API-visible configuration and object counts were preserved. Final
helper 0.33.1 passed same-state qualification with 229 OK, zero changed/failed
and empty stderr. Production was excluded; exact target identity, timings and
qualified coverage are recorded in the private companion.
This change is not a full application redeployment or a formal code review.

## Base boundary checks

Use the existing Python/unittest/PyYAML tooling and the paired private checkout:

```sh
AUTODEPLOY_TEST_PRIVATE_CHECKOUT=/path/to/private-cac \
  python3 -m unittest discover -s tests -p test_aap_base_boundary.py -v
```

These source-contract checks use actual CaC definitions. They require disjoint
base/optional execution-object natural keys, preserve every shared launcher and
selected-use-case workflow, and verify that full AutoDeploy retains its own
runtime source/project/inventory bindings. Python is limited to cross-file YAML
reference checks; existing CoP roles and certified controller modules still
perform configuration. No new runtime helper, custom module, API implementation
or dependency is introduced. Existing native bootstrap tests render the renamed
base project in both normal and image-free modes and exercise the certified
project module's first/repeat path.

For authorized deployed verification, run the existing
[GET-only base checker](#deployed-aap-base-checks) against the paired CaC. It
checks the AAP Base project and all nine job bindings dynamically. An optional
AutoDeploy import must then preserve those project/inventory IDs and metadata
while installing its separate objects; repeat both applies to verify convergence.
Do not launch provisioning or workloads for this registration check. Existing
legacy objects need a separately selected migration and dependency inspection.
Source checks do not establish that a deployed target has this boundary.
