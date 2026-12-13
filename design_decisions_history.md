# Design decisions history

## Separate repositories for the lean rewrite — 2026-12-13 CET

User decision (2026-12-13, about 19:25 CET): the second rewrite is built in a
new public repository `aap-autodeploy-configascode-next` with the private
companion `aap-autodeploy-configascode-next-secrets` (created 19:30 CET).
After the new code is tested, the names are swapped: the old repository is
renamed, made private and archived (read-only); `-next` is renamed to
`aap-autodeploy-configascode`.

Why: a clean repository without old code, while live AAP instances keep
syncing the old code until the swap. Alternative not chosen: an empty new
repository under the old name at once (would break project syncs on live AAPs)
or an `archive/` directory in the same repository.

Pending: the name of the archived old repository; handling of the old
`aap-autodeploy-configascode-secrets`; the version number of the new code;
handoff of the active v42 work before the swap; updating the
`AAP-advanced-features` submodule and all references at the swap. Earlier
decision entries are copied into the new repository when the rewrite starts.
The private companion repository was created private following the standing
rule that `-secrets` repositories stay private.

## Lean second rewrite: review findings and first decision — 2026-12-13 CET

The user asked for a second rewrite of this repository (2026-12-13, about
18:30 CET): lean, KISS, only necessary code, readable, certified collections
wherever possible. All architectural decisions go through the user.

**Review (read-only, release 0.35.7, main `4a433d7`).** Four parallel agent
reviews rated every file for necessity (0-10). Findings:

- About 26,000 lines excluding this history: YAML about 12,000, custom Python
  filter plugins 1,303, tests about 9,600, other docs about 3,000. Estimated
  after a lean rewrite: about 4,000.
- Use-case lifecycle (about 6,350 lines plus 5,700 test lines) is the main
  driver: compiler/planner filter plugins, a 910-line object observer, a
  cross-job claim and token, plan/record hash re-checks, readbacks after
  successful writes. No user decision was found for these mechanisms; they
  were agent additions.
- VM retire checks (`retire-preflight.yml`, `retire-storage.yml`, about 830
  lines) use hand-written XML regexes and run three times per retire;
  `instance-retire.yml` carries a second VM teardown.
- Platform chain 10-70: repeated asserts, readbacks (stage 21), a uri-based
  label system, a guard-heavy standalone entry point.
- Tests are bound to task names and would not survive a rewrite. No automated
  functional test of the deployed AAP exists; all check playbooks only read
  configuration back (`check-aap-base.yml`).
- Already lean: provider reinstall, SSH lockdown, hypervisor stages, `rhel_vm`
  and `windows_vm` creation, escalating shutdown, AAP install.

**Existing approved behaviour that the rewrite keeps** (earlier user
decisions): one protected per-AAP state record in private AutoDeploy CaC;
removal covers objects, configuration and infrastructure created by Deploy
UseCase, not resources later created by running its jobs; a shared VM registry
in which a VM is retired only after its last consumer, across AAP instances,
releases it.

**User decision (2026-12-13, about 18:50 CET): VM retire safety.** Retire
checks are limited to the VM UUID, its exact disks and shared backing images.
Dropped: provider host UUID check, live versus persistent XML comparison,
inode/TOCTOU recheck, snapshot lineage proofs, repeated preflight runs. Not
implemented yet.

**Open proposals, not approved** (asked one by one):

- Replace the use-case ownership machinery with a minimal per-AAP record
  (objects and `shared_by`) plus native CoP `state: absent` in reverse order;
  manual reconciliation on failure. The approved behaviour above stays.
- Configuration reversal from prior values declared in CaC instead of a
  baseline captured at deploy.
- Replace the unit tests with a live functional check (one real job launch),
  a deploy-then-remove check and lint.
- Derive the AAP VM address from the version number.
- Drop add-ons without a consuming workflow (standalone entry point, cold
  snapshots, stage-31 resume, uri label system except inventory labels,
  per-deployment Lightspeed override, explicit agentic VM retire path, trigger
  quiesce and active-run refusal, inventory hash manifest, extra docs).
- Rewrite approach (fresh rewrite with archive or stepwise), version bump and
  handoff from the active v42 work.

Live v42 work and its source changes stay with their current owner until a
coordinated handoff. Tracking: Beads `bead-wd-b7f7`.

## Hold lifecycle framework expansion for lean reassessment — 2026-12-13 CET

The user challenged the implementation as overengineered and asked whether it
was a lean rewrite. Further custom lifecycle/resume framework development is
paused. Preserve existing published code, incomplete local WIP and live failed
operation evidence; do not delete, reset, deploy or claim completed recovery.
The independently requested survey correction and base setup continue using
published code only. No paused resume implementation is included in this release.

A bounded read-only assessment found duplicated object semantics around native
CoP, generalized baseline/rollback inference and forensic recovery. A smaller
proposal is to retain native CoP present/absent definitions and explicit cleanup
order, explicit configuration reversal hooks and minimal per-instance/shared-VM
consumer records. Reduce the generic compiler/observer/recovery layers; handle
incomplete failures by explicit manual reconciliation. This is a proposal for
user review, not an approved or implemented redesign. Keep verified provisioning
and native CoP content where their existing evidence supports it.

## Correct dispatcher survey compatibility without a blank choice — 2026-12-13 CET

The installed AAP 2.7 UI initializer calls `.split()` on a missing multiselect
default. The canonical survey omitted that property, causing its launch form to
fail before execution. An explicit string default prevents that failure. The user then explicitly
selected **AIOps self-healing** as the default; implement that exact named choice
and keep the existing nine valid options. No whitespace-only choice is needed.
Choices arrays are supported by the actual served UI; replacing them was an
initial disproved lead, not the chosen correction.

Regression uses the exact attributed served initializer excerpt and pinned CoP
survey serialization, with synthetic inputs and no live action. Original shape
reproduces TypeError; the final shape initializes with only AIOps self-healing preselected and no
target value. Affected host cases passed 2/2 in 1.846s and the target core 2.20
native case passed in 2.566s. Nonblank, unique, real-catalog/workflow membership
is checked for all nine choices. Node checks run on the existing host runtime; target core 2.20 checks
native CoP serialization. No headless browser was installed and full browser
interaction remains unverified. Keep existing required target behavior; a
separate target-default proposal was withdrawn after the user clarified their
actual complaint. No target-default change was implemented or selected.
Private implementation `97f78a3e506a73bfc2cc55f9fcba40c68bcf69e1` was
pushed and independently confirmed on remote main. Live application is pending.

## Correct standalone lifecycle launcher metadata — 2026-12-13 CET

A standalone development launcher called the tracked infrastructure entrypoint
without its required lifecycle-policy path. Earlier deployed tests predated
that integration and used an existing VM; they did not verify this newer path.
Add only the same `usecase_lifecycle_file` value already supplied by the three
generic phase launchers. Leave the generic VM capability and AAP target-selection
semantics unchanged. This corrects an integration regression in the authorized
lifecycle work; no new provisioner, automatic VM retry or architectural component
is introduced.

Native regression first reproduced the original missing-input failure before
policy/state loading in 1.522s, then passed all five scenarios (three methods):
host core 2.16.19 in 7.105s and target core 2.20.10 in 13.206s. It uses actual
launcher defaults and unchanged production metadata tasks with synthetic local
policy, tests missing-input refusal and protected logging, and stops before
state/API/VM work. No live VM execution is established by these checks. The user
will be notified of retry readiness only after the corrected deployed inputs
and other blocking operations are verified. Private implementation `0d5bd8bc95fc407ca0d643256f15731e1d67ef47` was
pushed and independently confirmed on remote main. Deployed readback is pending.

## Approve explicit saved-plan continuation — 2026-12-13 CET

The user approved a guarded continuation path for the selected disposable AAP
acceptance import. This selects the existing-runner extension proposed after a
partial failure: bind the original stored plan, exact operation identity and
encrypted file version; verify partial-object identities, modification versions,
source-generated children and drift; complete only original remaining effects;
reuse native CoP application and canonical verification/completion. Keep the
original before-state and shared contributions, and stop if ownership cannot be
established. No generic adoption, claim reset, rollback or automatic retry loop
is approved. Implementation, offline regression evidence and live execution are
separate outcomes. Current unrelated user activity requires a fresh preflight
before the selected live continuation. Exact answer time was not retained here.

## Correct CoP workflow alias precedence — 2026-12-13 CET

A live integration attempt exposed parent workflow creation being skipped before
node processing. Pinned CoP 4.11.1 prefers a defined `workflow_job_templates`
legacy alias for parent management, but reads `controller_workflows` for node
schemas. The lifecycle handoff cleared all aliases, then restored only canonical
planned variables. Native offline reproduction using actual production handoff
tasks and pinned role expressions confirms parent count zero versus schema count
one for present and absent. The referenced job template was not missing.

Apply the smallest compatibility correction in the existing variables helper:
when canonical workflows are selected, emit the legacy alias with the same
planned definitions. Both callers already use this helper. Keep alias clearing,
resource selection, provenance, state claims and all validation guards unchanged;
do not reload original unfiltered definitions or modify installed CoP. This is a
routine correction within the authorized use-case implementation, not a new
architecture. The four-line helper correction and focused native regression file are qualified
as 0.35.5. Target core 2.20 passed all 49 cases in 42.604s (four new actual-CoP-task
cases, existing 43 pure guards, present and five-job removal fixtures); host core
2.16 passed the four new cases in 6.502s and the 43 pure guards separately. No
skips/errors. Actual pinned task/default control flow runs unchanged against
isolated recording modules; collection metadata dependency checks are excluded.
Native branch proof 78152 remains the red evidence; an intermediate fixture
check-mode mismatch was corrected without production changes. Independent focused
assessment found no significant findings. This is offline integration evidence,
not successful live import/removal. Public implementation `4040f890f0f75fc0d3bdcf1d9b2d1a98075ab0ec` was
pushed and independently confirmed on remote main.
Recovery of a partially applied live operation requires its own evidenced plan;
this source correction authorizes no claim reset, adoption or automatic retry.
Exact discovery/recording times were not retained in this entry.

## Verify approved native planner-copy correction 0.35.4 — 2026-12-13 CET

Implement one private container copier and three planner-boundary calls before
existing deep copies. Mapping/list structure becomes ordinary containers; keys
and scalar objects retain their values and safety tags. Initial selection and
pending-state checks plus all later ownership/identity/version/cascade guards
are unchanged. No I/O, templating, private Ansible imports or dependency added.

A red proxy test fails before the fix at deep copying lazy state. Target core
2.20 verification passed 48 cases in 69.310s; host core 2.16 passed 46 cases in
3.562s plus two actual encrypted-state/fresh-job cases in 47.961s. The final
44-resource target plan took 0.114755s with input/result hashes identical to the
ordinary plan, 44 apply/44 verify and literal content intact. These are synthetic
and scoped regression results, not a successful live use-case import/removal.
Independent focused development assessment found no significant issue; formal
review remains separate. An adjacent native 44-resource plan-to-commit probe
passed in 9.569s overall (plan 0.117s; commit 6.432s), without reproducing a
multi-minute commit stall. No broader optimization was added. That probe emitted
no deprecation warning; prior nested fixture output was not separately scanned.
Public implementation `4775d5292856ae7438bf54b7377d2ca51fe9e1d7` was
pushed and independently confirmed on remote main. Live acceptance is pending.

## Link the deferred CaC documentation idea — 2026-12-13 CET

The user asked whether automatic structured documentation from CaC is listed in
AutoDeploy's TODO. It was captured in the Setup TODO only. Add a concise linked
AutoDeploy entry to that same deferred idea, preserving the original need to
agree format/tooling/protected-data handling later. No generator design, tool
or implementation was selected or started. Existing README links already make
the TODO discoverable; runtime version is unchanged by this documentation edit.

## Approve focused native planner input copying — 2026-12-13 17:23:06 CET

The user explicitly approved the focused planner fix and native regression
checks after the synthetic core 2.20 diagnosis. Materialize input mapping/list
structure once while preserving scalar values, literal content and safety tags;
keep all lifecycle validation and ownership guards unchanged. The diagnostic
JSON round trip is not the selected implementation because it drops metadata.
Use the existing plugin and tests, without a new framework or dependency.

The user separately approved bounded read-only guest/hypervisor diagnostics
using existing protected connection details with unchanged keys and host trust.
This grants no live state change. Actual message times are unavailable; this
entry's timestamp is its recording time. Implementation/test/publication and
any later live acceptance must remain distinct and evidenced.

## Record terminal native-worker failure and held acceptance — 2026-12-13 CET

The live content retry terminated during pure present planning with Ansible's
worker-dead error. The API does not establish OOM or another underlying cause.
Fresh API/state observations show the prior base retained, no optional objects,
zero tracked content objects and no active jobs. Acceptance remains incomplete.
Offline synthetic native tests reproduce severe lazy-container copying cost;
that finding does not prove the live worker's death cause. No runtime correction
or architecture proposal has been implemented or selected. Further test runs
remain held pending the user's existing decision; source version stays 0.35.3.

## Publish shared-description correction 0.35.3 — 2026-12-13 14:58:03 CET

Implementation/release commit `8183f3b59fecd0ca0ea8c743c45be1a265d43d09` and companion
`2acbb8b7f00961be4c42481274466315cce636ad` were independently matched on their existing
remote main branches. Full selected 44-resource pure planning succeeds with
the two descriptions matching base; parsed field and whitespace checks pass.
Runtime code, strict guard and credential inputs are unchanged. Live retry is
the next authorized step, not a result established by source publication.

## Align optional shared-credential metadata with base — 2026-12-13 14:56:12 CET

Live acceptance stopped before mutation because the optional AutoDeploy CaC
requires different descriptions for two credentials already provided by base.
The strict read-only reference guard correctly refused those differences.
Align only those two private descriptions with the canonical base definitions;
keep their identity, type, inputs and the guard unchanged. This is a focused CaC
correction within the approved shared-resource design, with no credential
replacement or new architecture. Validate every selected resource in the pure
plan before retrying only the failed content stage. Runtime code is unchanged.
The corrected full 44-resource pure plan passes with both description checks
retained; parsed comparison proves all other credential fields unchanged.
The YAML parses and whitespace validation is required before publication.
No runtime code changed or live retry occurred in this validation.
Implementation and publication references follow delivery.

## Publish concise TODOs — 2026-12-13 14:42:06 CET

Documentation `458f23a188060dc35f8740c73564ae71eab2abee` reduced TODO from
1,423 words/174 lines to 768 words/109 lines, preserving 19 migration references
and both fragment aliases. Fresh SSH remote main matched that commit at the
heading time. Runtime/source capability stays 0.35.2; no work was resumed.

## Keep TODOs concise — 2026-12-13 CET

The user requested high-level TODO summaries. Condense the consolidated entries
to goals, essential constraints and completion checks; preserve all 19 migration
references, holds, existing sections and published fragment links. No work is resumed.

## Publish deferred backlog consolidation — 2026-12-13 14:33:10 CET

Documentation commit `da3d5ab42598fe86312f8d30da50548c2a484682` consolidates the
19 current/legacy migration records in the owning TODO, corrects the superseded
separate-deployer proposal and preserves both previously published TODO fragment
links. It was applied on current remote commit
`e24899dcaa8d9046e64d6e89819f9a3fef22d871`, preserving the intervening checker
patch and its publication history. SSH push was followed by an independent fresh
remote-main lookup matching the exact documentation commit; the receipt time is
the heading timestamp. The 19-record coverage, fragment aliases and whitespace
checks passed. Runtime/source capability remains 0.35.2. No live execution,
formal-review acceptance or Beads task closure is claimed by this publication.

## Publish checker cleanup patch 0.35.2 — 2026-12-13 14:29:30 CET

Implementation commit `b8a163ee9eff3697f642b249fdf0ef29e85cf21f` and paired companion commit
`f3eb2f0cacdd506dc111af48f16bdf7bd2a12ee8` were independently matched on their existing remote main
branches. Relevant native tests and strict lint passed. Live import/removal
acceptance remains in progress; source publication does not establish it.

## Verify local-source checker cleanup correction (0.35.2) — 2026-12-13 CET

Native regressions reproduced deletion of caller-owned synthetic source on both
checker success and failure. The focused cleanup-target correction now passes
all ten target-core 2.20 cases in 41.021s and the two new host-core 2.16 cases in
12.598s. It preserves local source/sentinel and removes actual invocation-created
downloads. No dependency/helper/architecture changes or unsafe live checker run
occurred. The approved base configuration job continues its separately pinned 0.35.1 source. This patch
changes only checker cleanup and its tests; live acceptance remains in progress.
Implementation and publication references follow the patch commit.


## Preserve selected local CaC during read-only verification — 2026-12-13 14:19:11 CET

Preparing the approved live checker exposed an in-scope cleanup defect: the
checker deletes cac_scratch even when the shared downloader selected a caller
local repository through cac_repository_path. That path is not a downloaded
scratch directory. Restrict cleanup to the invocation-owned usecase scratch and
cac_downloaded_scratch, with a native regression preserving a local source
sentinel and verifying actual downloaded cleanup. This is a focused correction
within the existing checker, not a new execution route or architecture. No live
checker has executed the unsafe local-path combination. The approved base configuration job runs its
unchanged 0.35.1 deployment source while this independent check-only patch is
prepared; no provisioning/workload scope is added.

## Consolidate deferred work and correct deployer ownership — 2026-12-13 CET

The user requested necessity estimates for unfinished records, transfer of
deferred TODO work into the owning repositories, and review of the remainder for
completed, duplicate or superseded work. This is repository maintenance, not a
resumption of the recorded work or approval of its proposed architecture.
The agent estimates in TODO use a 1–10 necessity scale; they are not user-set
priority. The user's standing rule requires project information rated 6–10 to
remain in its repositories continuously, without depending on old chats/Beads.
Explicitly requested deferred backlog transfers are retained even below that
threshold. Exact original user-message times are unavailable.

The existing TODO now combines the current deferred review/idempotency/removal,
artifact, subscription and runtime-configuration items with still-valid older
capture/ownership, pre-rekey routing, joint-helper-review, host-key and optional
platform follow-ups. The independent External CloudCLI CaC proposal remains
future planning, with repository/design/credential ownership unselected; AIOps'
CCNG replacement does not withdraw it. Formal review names all agreed projects,
requires actual owning review reports and preserves the joint-review/installation
boundaries.
It also retains the predecessor dependency-audit false-clean limitation and the
distinct post-review fresh-deployment acceptance. The remote Red Hat registration
cleanup gap now has a concrete TODO; reachable-guest unregistration does not
complete it. Protected incident details, consumer mappings and unresolved
credential decisions remain in their private owning repositories.

The former separate-deployer TODO contradicted the actual 2026-11-22 user
decision, already recorded in the generic framework history below: keep the
deployer in AutoDeploy base, not a separate repository. The correction preserves
that choice and subsequent implementation. The older undecided build location
is likewise qualified by the selected separate development build host of
2026-11-20, without selecting a specific host, registry or new builder.

Source references and estimates are preserved beside the deduplicated TODOs.
Historical task retirement must not be reported as completed functionality:
current lifecycle live acceptance, exhaustive capture/recreation, broad repeats
and formal reviews retain their documented limits. Existing holds, native
requests and operational owners are unchanged. No credential selection,
installation, AAP/host/VM action, new test or runtime-version change was performed.
Prepared documentation is not yet a publication or task-closure claim; the final
documentation commit/publication evidence must be recorded after integration.

## Publish AutoDeploy verification patch 0.35.1 — 2026-12-13 13:40:51 CET

Patch commit `fc9243ca2f8202ec02adb76e62e070cfd50b6d02` records the bounded AutoDeploy/base removal verification,
source-aligned regression evidence and current documentation. SSH push was
followed by a fresh remote main lookup matching that exact commit. Functional
0.35.0 production code and CaC payloads are unchanged. The prepared v41 test
proposal remains unapproved; no live application or deletion was executed.


## AutoDeploy boundary verification patch 0.35.1 — 2026-12-13 CET

Bounded comparison found no missing policy/schema/selection mapping after the
published base split. Current AutoDeploy has no infrastructure playbook and an
explicit null configuration tree; its optional objects exclude base launchers.
Keep production behavior and CaC payloads unchanged. Add source-aligned pure
regressions plus the existing native five-stage NoInfra harness, covering base
and runtime preservation, pre-existing label retention and later-child holds.
This patch is verification/documentation, not another runtime feature.

The private companion records exact source revisions and source-only evidence,
plus an explicitly unapproved first live-test proposal on v41 that preserves
all VMs and the reserved v42 fixture. No live authority, source secret handling
change, new component or general shared-object versioning is introduced.
All four focused boundary tests passed on core 2.20.10/Python 3.12.15
in 52.969 seconds (session 94699, exit 0). The actual private tree compiles to
44 descriptors; native tests intentionally use minimal source-aligned projections,
not a live full-tree import. Implementation/publication references follow.


## Verify optional AutoDeploy removal after the base split — 2026-12-13 13:33:13 CET

The user requested this follow-up after the current lifecycle implementation.
Paired0.35.0 source is now independently published, so inspect the actual0.34.0
base split and current selected resources. Preserve AAP Base execution objects,
shared credentials and generic VM capabilities; removal selects only optional
AutoDeploy deployment effects. AAP environments created later by its runtime
jobs remain outside removal. Add focused regression evidence and necessary
CaC/code corrections, with no live execution or new architecture. This records
existing user direction before any follow-up code changes; implementation and
verification outcomes follow separately.


## Publish lifecycle source 0.35.0 — 2026-12-13 13:31:07 CET

Implementation commit `47e60516d64276bac87dd3d29d324b0668db1905` delivers the approved per-instance shared-object
lifecycle and five-stage Remove UseCase workflow with the additional encrypted
VM consumer registry. SSH push was followed by a fresh remote main lookup
matching that exact implementation commit. The paired source uses AAP Base
execution objects and preserves optional AutoDeploy/runtime boundaries.

Scoped native tests and development lint evidence are documented separately.
New large-state and real failure-publication checks pass; no live AAP update,
provisioning or removal has been launched. Publication is not deployed or formal
review acceptance. Older targets require the paired base template/input update
before tracked jobs; incomplete historical provenance remains a hold.


## Final native correction verification — 2026-12-13 CET

The durable before-state/failure corrections pass seven affected present cases
on both core 2.20 and 2.16, plus the strengthened exact second-PUT-before-apply
test on each runtime. Shared failure publication/cleanup passes four native cases
on each core. The finite snapshot was independently assessed against the actual
native write/read path; this is bounded development analysis, not formal review.

The large-state native red test confirmed that an accepted encrypted write could
not be read from Contents metadata with encoding none. The same-engine blob
fallback now passes five target cases, two host compatibility cases and three
existing target literal/shared-context/CAS regressions. Original metadata SHA
continues to drive CAS. Its only source change is the native loader; no helper,
new credential, service or state store was introduced. Current operator docs
record paired source/base-CaC upgrade prerequisites and explicit live gaps.


## Preserve durable before-state and native failure publication — 2026-12-13 13:22:31 CET

Development integration found that the pending present marker did not retain the
newly captured object baselines/actions before first apply. Keep the existing
schema 1 and save the finite pre-claim plan under operation.plan before effects.
This implements the already approved durable before-state requirement; it adds
no automatic rollback, adoption or resume behavior. Pending failed applies still
require explicit reconciliation. A real Vault/Git/fresh-job regression demonstrated
the missing snapshot and then passed on host core 2.16 after the correction;
final target-runtime checks remain separate evidence.

The same native regression exposed a mutable inherited block condition: the
writer marks a submission uncertain before PUT, making an outer not-uncertain
condition skip the PUT and private scratch cleanup. Check eligibility on the
mark task and dynamic include instead of enclosing the writer in that changing
condition. Apply the same focused correction to instance and shared failure
handlers; retain no-retry behavior for operations already uncertain at entry.
This is a native correctness fix within the approved engine, not new recovery
architecture. Only synthetic tests exercised the old unpublished path; old
censored temporary paths cannot safely be attributed for deletion. New tests
check their exact registered scratch cleanup; no broad temporary-file cleanup
is selected.

Whole encrypted plans can outgrow GitHub Contents inline data. Keep the same
native engine, selected repository, credential and CAS identity, and obtain an
omitted payload by its validated immutable blob SHA rather than following an
API-provided download URL. GitHub documents the Contents representation limit
and the same-permission base64 Blob interface:
https://docs.github.com/en/rest/repos/contents#get-repository-content
https://docs.github.com/en/rest/git/blobs#get-a-blob
The focused compatibility tests and final source checks are in progress. No new
service, state store, credential source or dependency is selected.

Policy freshness: authoritative full review README revision
`ee8db41797988d4e9b9fbfdf7c7b66f4dc410a36` was fetched through the existing SSH
remote and read, preserving its checkout/branches. Browser page access failed.
Its added simplicity, helper/native rationale and functional-test criteria match
the standing requirements. This work applies relevant development criteria;
formal review, APME and live end-to-end acceptance are not claimed.


## Lifecycle delivery integration — 2026-12-13 13:00 CET

Version 0.35.0 integrates the approved five-stage removal workflow, per-AAP
consumer state and the additional encrypted shared VM registry. The fixed shared
path is state/infrastructure/vms.yml; actual provider/domain UUIDs identify VMs,
while AAP/project pairs identify their consumers. Creation proof is retained
independently of the original consumer. Only last-consumer release permits whole
volatile VM retirement. Source changes remain uncommitted at this record; the
implementation commit reference follows publication. Live acceptance is unverified.

Routine implementation choices preserve the approved design: use one native
Vault/Git compare-and-swap engine for both state documents, parse decrypted data
without evaluating embedded templates, retain uncertain claims, and generate
operation tokens from the native job ID plus fresh randomness. Explicit resume
tokens are preserved. Ansible's builtin password lookup with /dev/null supplies
randomness without a persistent password file or new dependency. Reference:
https://docs.ansible.com/projects/ansible-core/2.20/collections/ansible/builtin/password_lookup.html

The Windows VM role retains its default login wait. Its tracked deployment
caller explicitly delays that wait so it can first persist actual newly created
VM identity as an incomplete receipt, then run its existing login/OS checks.
Otherwise a login failure could hide already-created infrastructure. This is a
compatible caller option, not a new provisioning capability or credential source.

Retained cross-AAP VMs with external hooks stop before cleanup when those external
changes lack sharing proof. No shared-network registry is added. Legacy incomplete
receipts, unreadable restoration secrets, unsafe parent cascades, changed identities
and conflicting collection pins retain explicit holds. The existing Elastic
catalog's unsupported CaC layout remains blocked. Formal review, broad repeat-run
campaigns and general shared-object version negotiation remain deferred.





## Shared VM consumers across AAP instances — 2026-12-13 12:29:00 CET

The user approved one shared, whole-file Vault-encrypted VM consumer registry in
private AutoDeploy CaC alongside per-AAP records: “Add the shared VM registry and
retire VMs only after their last consumer releases them.” This addresses the
actual Sniper topology where multiple AAPs can reuse the same physical VM set.
Exact user-message time is unavailable; this is the recording time.

Record consumers as AAP-instance/project pairs bound to exact provider/domain
identities. Keep deployment-creation evidence while any consumer remains; it is
provenance, not a per-project object owner. Pre-existing/reused VMs never become
deployment-created merely because a consumer is added. Only the last consumer
may retire a proven deployment-created VM as a whole volatile unit. Preserve
separate workload-created guests and backing/base images.

Use the existing private repository, selected Vault and Git write credential.
A shared compare-and-swap claim serializes VM lifecycle changes and retains
uncertain/failed operations for reconciliation. No new service, CMDB, dependency
installation, credential source or live provisioning/removal is selected.
Per-AAP records continue to track AAP content/configuration. Unknown legacy usage
must block unsafe retirement rather than be inferred from names or labels.
Implementation, tests, publication and live acceptance remain separate outcomes.

## Deployment-created VMs include volatile workload contents — 2026-12-13 12:15:55 CET

The user explicitly selected retirement of deployment-created VMs as complete
units: “yes, retire them altogether. Workload data is volatile.” This includes
later in-guest application data and snapshots belonging to those VMs. It resolves
the earlier ambiguity about preserving all later workload effects. The exact
user-message time is unavailable; this is the decision recording time.

Pre-existing/reused VMs and separate resources created later by workload jobs
remain outside this removal scope. For example, AutoDeploy-created AAP instances
and an AIOps runtime-created TRA remain preserved. A reused Satellite is not
adopted as deployment-created. VM UUID/provenance checks, shared backing-image
protection and bounded disk/snapshot artifact selection remain mandatory; this
decision grants no blanket deletion by name or label and starts no live cleanup.

Alternative considered: block retirement after later workload state/snapshots.
The user rejected that retention requirement for these volatile owned VM units.
Implementation and source tests must cover the selected whole-VM boundary; live
acceptance and publication remain separately evidenced.

## 2026-12-13 — Keep all three cleanup areas visible

The user clarified that removal must include a distinct AAP configuration cleanup
stage, matching the three deployment areas. The selected removal order is Plan →
Infrastructure → AAP content → AAP configuration reversal → Verification. This
supersedes the earlier four-node draft, whose content stage mixed content and
configuration. Exact user-message time is unavailable; recorded during the
2026-12-13 CET implementation session.

The implementation keeps configuration resource keys from their recorded deploy
phase; it does not guess the category from native object type. Each later node
requires the same persisted operation and preceding stage completion. Consumers
are released only after all three cleanup areas and actual result verification.
The source draft includes five JTs and success-only workflow edges; registration,
publication and live acceptance remain distinct outcomes. The implementation
commit reference will be added after the code commit is known.

The user also requested a follow-up after another conversation publishes the
AutoDeploy/base separation. Review that exact published source after the current
lifecycle work, then implement the matching removal boundary. Existing runtime
AAP environments must remain outside installer removal. This is queued follow-up
scope, not authority to change the other conversation's work or launch cleanup.

## 2026-12-13 — Implement the first shared lifecycle and Remove UseCase workflow

Recorded 2026-12-13 11:13:52 CET; exact user-message time is unavailable.

The user approved implementation of the discussed first draft and explicitly
requested Remove UseCase from AAP. Document decisions first, then implement the
necessary code and CaC settings. Keep one protected state record per AAP instance
in the existing private AutoDeploy CaC repository. Use shared_object/shared_by
metadata with the selected project names, not a per-project object owner or AAP
label discovery. Use CoP roles and certified/native capabilities wherever they
support the required read/apply/removal behavior.

The workflow must validate a complete removal plan before changing anything,
combine deployment-created infrastructure cleanup with AAP-content removal,
restore applicable prior configuration, preserve remaining consumers/base and
pre-existing objects, and exclude resources created by later workload jobs.
Record partial operations honestly. The current CaC VM list alone is not evidence
of deployment creation: AIOps includes a VM created by a later runtime job.
Existing installs without sufficient creation/reversal evidence must be explicitly
reconciled before destructive removal; do not infer provenance or declare success.
Owning infrastructure reversal hooks must cover deployment effects outside VMs.

Shared Hub requirements are combined across retained consumers before CoP apply;
conflicting inputs must stop rather than silently overwrite another consumer.
The user explicitly defers general shared-object usage versioning, such as
projects needing different EE versions. Retain the later-review TODO and existing
collection version pins; do not add a version-resolution subsystem now.

Implementation must reuse existing repositories, runtime/credential sources and
Git state-write conventions. No new service, CMDB, dependency installation or
live provisioning/deletion target is selected by this implementation decision.
Preserve the user's separately reserved native-test fixture and existing pauses.
Relevant live validation needs a concrete authorized target and disposable scope.

Status at this record: approved implementation requirements documented before
code authoring. No new lifecycle code or live setting was applied yet. Existing
formal-review and broader test campaigns remain separate from this delivery.

## 2026-12-13 — Resolve only the Controller modules used for labels (0.33.1)

The first selected-test label application, GET-only verification and unchanged
repeat passed. Native Ansible nevertheless emitted a deprecation warning while
resolving every member of the certified Controller action group, including an
unused legacy role module. No deprecated role task or RBAC write ran.

Replace that broad module-default group with explicit defaults for the four used
certified modules and a shared YAML anchor. All four resolved dictionaries are
exactly equal to the old group; every other task value is unchanged. This removes
unused module metadata resolution without changing credentials, API behavior,
labels, dependencies or scope. Only the selected test AAP is authorized for the
rollout; production is excluded. Syntax and strict offline lint passed. Final
real-target same-state qualification passed with 229 OK, zero changed/failed
and empty stderr. Independent readback matched all 19 declared label sets and
11 intended global names; non-label API-visible configuration and object counts
were preserved. GET-only verification and unchanged repeat also passed. The
private companion owns exact target identity, intervals and qualified coverage.
This is label-configuration acceptance, not workload deployment or a formal
whole-project review. Implementation: `541959de6ca42c19e1031de7c34c93a5a307c9db`.


## Correct the public label-rollout scope record — 2026-12-13 11:05:12 CET

Label-only application is authorized on the selected base-configured test
AAP only. Earlier wording that included the main AAP was an agent inference,
not user authorization; production/main is excluded from all label mutations.
Public label documentation uses this generic boundary; the exact target and
actual application evidence belong in the private companion. Functional code
remains the published label implementation
`2c72b36ddc789a25372e456c3f5f1cfe0c853ee8`; this correction changes only
README/history text, with no version change, AAP operation, workload or
claim of completed test-target acceptance.

## 2026-12-13 — Keep per-instance shared state in private CaC and use shared_by

Recorded 2026-12-13 11:06:20 CET; exact user-message time is unavailable.

The user agreed to keep shared-object/deployment state in the existing private
AutoDeploy CaC repository, with one state record per AAP instance. Reusable
use-case declarations remain in their owning repositories. The user prefers
shared_by lists using the selected project-label names and rejects assigning a
shared object to one project owner as the proposed lifecycle model. This
supersedes the earlier one-project-owner recommendation; shared-object consumers
must be represented per target installation, independently of physical AAP label
attachments. No CMDB, service, separate database or new repository was selected.

A native object reference (for example a job template's execution_environment)
tells AAP which existing object a job uses. The additional shared_by metadata
tells the lifecycle workflow which deployed projects still require it. These are
different relationships; the metadata is not a native CoP module parameter.

The Hub collision resolution discussed is to combine the collection requirements
of all relevant consumers into one effective shared remote definition per source
and instance, then apply it through existing CoP roles. Track collection versions
as distinct content identities with their consumer memberships and repository/
source context. The exact schema, version-range resolution, handling of base and
pre-existing content, and aggregation/removal implementation remain proposals.
Different retained collection versions do not by themselves require choosing one
project owner. Conflicting non-combinable remote or runtime settings still need
a clear decision rather than last-writer replacement.

Pinned CoP 4.11.1 source inspection confirms the Hub remote role accepts
requirements/requirements_file and uses item.state then hub_state/ah_state; the
Hub collection role accepts namespace/name/version/repository and explicit item
state. This is not a universal platform_state override. Generated apply inputs
must use the actual supported role semantics. No role behavior was changed.

Status: chosen storage location and shared_by direction recorded; detailed design
and implementation remain pending. No new state records, inferred deployment
membership, Hub synchronization/deletion, AAP change or CMDB integration occurred.
Documentation-only work does not advance executable versions.

## 2026-12-13 — Scope removal to deployment effects and prefer CoP reversal

Follow-up user instruction on 2026-12-13 CET (exact message time unavailable):
retain this deployment-only cleanup boundary as an explicit later-review item.
The existing deferred removal record and public `TODO.md` now require checks of
scope, shared dependencies, direct/indirect deletion effects and preservation of
runtime-created external resources. This records the reminder without resuming
implementation or the deferred review campaign.

Recorded 2026-12-13 10:51:05 CET; exact user-message time is unavailable.

The user clarified that removal covers objects, configuration changes and
infrastructure created or modified by Deploy UseCase jobs. Resources later
created by executing the installed workload jobs are outside that removal scope;
for example, uninstalling deployment tooling does not retire environments that
its runtime provisioning workflows previously created. This narrows the earlier
combined-removal requirement without separating its deployment-time infrastructure
cleanup from AAP-content removal.

The user requires reversal playbooks for configuration changes so the applicable
prior AAP state can be restored. The user also directs use of CoP implementation
wherever supported, preserving the existing filetree/dispatch and native object
roles instead of replacing supported behavior with custom implementations.
Explicit reversal is needed for remaining capabilities and configuration whose
previous values cannot be expressed as object deletion.

A bounded source audit confirmed shared base objects and cross-use-case
references, including duplicate base/full-AutoDeploy declarations, shared Hub
sources and a runtime cross-project deployment-template dependency. CaC object
references identify dependencies; labels are not deletion authority. These are
source findings, not a complete live-state dependency audit. Shared-secret value
reuse does not imply that separately named credential objects are the same object.

One authoritative owner per shared object, declared cross-use-case requirements,
and guarded restoration of changed fields are proposals for discussion, not an
implemented ownership registry or a selected new storage architecture. A reversal
must preserve remaining deployments and later valid changes; an unavailable prior
value cannot honestly be claimed restored. Protected prior values must remain in
the established encrypted input architecture, not plaintext logs or API exports.

Status: requirements and source findings recorded only. No executable changes,
AAP operations, decryption, resource removal or secret capture ran for this audit.
No runtime implementation commit exists; this documentation does not advance the
executable version.

## 2026-12-13 — Apply the selected project labels through owning CaC

The user approved replacing former project labels, retaining the two sniper OS
variants and renaming the synthetic Dashboard marker to `sim_roi` only on its
workload JTs and their schedules. Eligible objects are job templates, workflow
job templates, inventories and schedules. The user required each project's own
repository documentation, CaC-first delivery, and label-only application to
the selected base-configured test AAP only. No missing use cases or runtime workloads are selected.
The Intelligent Assistant remains software-install integration with no dedicated
labelable object; this does not create one or move AutoDeploy out of base.

Version 0.33.0 adds a small label-only native entrypoint and post-dispatch metadata
handling. Certified Controller modules handle labels/templates/schedules; the
pinned inventory module lacks labels, so native URI calls handle that relationship
only. The existing generic CaC callers reuse it. This keeps declared inventory
metadata effective without a new dependency, service, custom module or alternate
credential source. Existing unrelated settings and schedule state are preserved.
Source checks passed before publication: the four integrated playbooks passed
syntax checks and focused strict production lint passed. All forty existing CaC
objects preserve non-label fields. The isolated public executable files are byte
identical to that validated source; only additive documentation conflicts were
reconciled against newer published requirements. Implementation references are
recorded below. The selected-test-AAP-only rollout and formal review remain
unverified; no production/main AAP mutation is authorized.

Label alignment implementation: `2c72b36ddc789a25372e456c3f5f1cfe0c853ee8`.


## 2026-12-13 — Combine use-case removal and infrastructure retirement

Recorded 2026-12-13 10:45:21 CET; exact user-message time is unavailable.

The user requires one workflow to remove a selected use case from AAP and retire
its infrastructure. Successful removal must not leave the selected deployment's
owned infrastructure behind. This supersedes the agent's proposal to expose
AAP-content removal and infrastructure retirement as separate operator actions.
The workflow must identify resources from the owning CaC definitions, not labels:
not every relevant object supports labels. Shared/base resources and resources
owned by another deployment are outside that removal selection.

Reason: removing the use case must include its declared infrastructure, and CaC
provides the resource definitions even where labels are unavailable. The workflow
must retain the access information needed to retire resources until cleanup has
finished, and verify both external-resource and AAP-object absence before claiming
success. Exact cleanup ordering requires each use case's dependency definitions;
a global state input alone does not establish a correct teardown.

The user is asking whether a present/absent desired-state variable makes sense;
its interface and implementation remain proposals. Verified against upstream and
the installed pinned infra.aap_configuration 4.11.1: checked object roles use an
explicit object state before platform_state, with present as the usual fallback.
The dispatch role iterates its configured role list without automatically reversing
it for absent. Mapping a workflow input to platform_state is therefore a possible
simplification, not a complete infrastructure-removal implementation. Existing
explicit states, settings without absent semantics and infrastructure-specific
retirement actions still require handling. The earlier permanent-entry cleanup
policy (mark absent, apply, verify, then remove the relevant Git entry) remains
deferred; this discussion does not authorize deleting reusable source definitions.

Status: user-selected lifecycle and ownership requirements recorded only. No
workflow, CaC object, infrastructure or running deployment was changed. No runtime
implementation commit exists; executable version remains 0.32.1.

## 2026-12-13 — Use-case label names selected (table only)

Recorded 2026-12-13 10:17:28 CET; exact user-message time is unavailable.
The user selected these six names while correcting the use-case label table:

| Use case or integration | Selected label |
| --- | --- |
| Active Directory | `windows_ad` |
| RHEL sniper patching | `sniper_patching` |
| AutoDeploy | `aap_autodeploy` |
| AIOps self-healing | `aiops_selfhealing` |
| Assistant Team | `assistant_team` |
| AAP intelligent assistant / Lightspeed integration | `intelligent_assistant` |

These replace the earlier table proposals `ad`, `sniper`, `autodeploy`, `aiops`,
`assistants` and `lightspeed`, respectively. Multiple words use underscores, as
selected by the user. Other table labels remain proposals: `windows_patching`,
`orchestrator`, `ccng`, `elastic` and `tra_dev`. The Intelligent Assistant is an
integration currently owned by AutoDeploy software installation, not a separate
catalog workflow; Elastic and TRA-dev are delivered additions without an
established legacy-rewrite claim.

The `VM lifecycle test` entry is a disposable verification fixture owned by this
project and its private companion. It exercises the existing generic VM jobs;
it is not a separate project or a normal deployable demo use case and must be
excluded from the user-facing use-case label table. Its existing private fixture
configuration and bounded verification record remain unchanged.

Scope and status: naming decision and corrected table only. No playbook, catalog,
CaC label, installed AAP object or provisioning boundary is changed. In particular,
this does not claim that the existing `aap-autodeploy` label has been renamed or
that AutoDeploy has moved out of base. Applying labels or changing that boundary
is separate work requiring its actual authorized scope. Executable version
remains 0.32.1; there is no code implementation commit for this decision.



## 2026-12-13 02:34:05 CET — Verify the clean licensed native-test fixture

The existing individual software stages and certified subscription-only role
completed. Post-readback preserved 50 factory objects, vendor EEs and global
default; only license/client settings changed. No job/workflow/token or managed
base configuration was added. The prepared inventory/command is for a separate
user-run native test; that test remains unrun. Existing guests were preserved.
Protected target identities and exact receipts stay in the private companion.
Executable 0.32.1 is unchanged; this records the earlier approved fixture scope,
not native first/repeat acceptance or a formal code review.


## 2026-12-13 01:54 CET — Separate a licensed fixture from the user's native test

The user selected another software/subscription-only AAP and approved preparing
its API inventory and exact native command. Actual platform/base configuration
remains for the user to run. Reuse individual existing 30–52 jobs, the existing
certified subscription role and selected protected inputs; preserve other guests.
Later jobs require `autodeploy_deployment_version` for the confirmed generation;
the optional stage30 `deployment_version` is a different input. No new workflow,
subscription helper, image source, credential store or architecture is selected.
The private companion owns target data/current receipts. This documents the
existing fixture path and approved boundary; executable version remains0.32.1.


## 2026-12-12 23:10 CET — Complete the selected rebuild and stop at base

The user-selected test-host retirement/reinstall and fresh normal AAP deployment
completed through base only. Every hypervisor/AAP stage succeeded. The maintained
GET-only base check passed 293 OK tasks with zero changes/failures, including actual
project dependency-install and synchronous Hub-sync outcomes. Independent target
readback confirmed no job, workflow or ad hoc runs. Existing execution-image,
credential and IaC ownership choices remain unchanged; no use-case or workload
launch follows. Protected receipts and target identities stay in the private
companion. Executable version stays 0.32.1: actual public revisions 75f2f61 and
529224f differ only in README/decision-history documentation. This records the
verified execution of the earlier approved scope, not a new architectural choice,
formal code review, later EE workload test or full production recreation.

## 2026-12-12 21:45:35 CET — Selected fresh test-host rebuild stops at base

The user explicitly selected retiring the prior test instances, a complete test
hypervisor reinstall and the next AAP through base, then stop. Reuse existing
retirement and normal hypervisor/AAP workflows; no new provisioner, image-build
architecture or use-case execution. Production-host SSH reference inspection and
a later fresh TRA backup are separate scopes. Production reinstall is not
selected. Exact private target/state/receipts remain in the owning companion.
This documentation records operation scope only; version remains0.32.1 and live
rebuild completion is not inferred from source capability or launch acceptance.

## 2026-12-12 20:34:07 CET — Complete native image-free base acceptance

Fresh native first application and the corrected 0.32.1 repeat passed. Final
maintained GET-only acceptance passed 287 tasks with zero changes or failures.
Independent comparison preserved all 46 factory and 73 post-first object
fingerprints, both token identities/values, vendor EEs, global default and Hub
state. No workload job ran. The native repeat reported 13 changes for protected
credential/remote updates and collection sync; this is scoped repeat acceptance,
not zero-write idempotency. Exact evidence and recovery remain in the private
companion. Remove the completed native item from TODO; the requested custom-image
build playbook stays in the existing deferred artifact item. Later workload
compatibility, full recreation and formal review remain separate. Version stays
0.32.1; this outcome documentation changes no code or architecture.

## 2026-12-12 20:26:18 CET documentation — Avoid native repeat project-update completion collision

The first image-free native configuration succeeded, but its explicit repeat
encountered a pinned controller 4.8.11/core 2.16 async completion collision:
the completed forced project update returned API started/finished timestamps,
while native async completion requires its own completion marker. This is a local
wait failure, not evidence that the remote update remained active. Exact target,
operation timestamps and interruption evidence remain in the private companion.

The narrow paired 0.32.1 correction disables forced project refresh only for
image-free configuration. Initial project creation retains wait:true and its
automatic sync; normal AAP-driven configuration retains update_project:true.
An unchanged native repeat does not force a new fetch. Later job source freshness
retains the existing update-on-launch/cache policy, and a configuration repeat
alone cannot guarantee fetching a newly published commit. An explicit project
sync remains available through its normal procedure. No vendor patch, dependency
upgrade, wait-error suppression or new helper is introduced.

A focused regression renders the actual paired private project definition,
executes installed certified module lifecycle/wait code against local API
fixtures and uses native core 2.16 async_status to verify first/repeat completion.
The normal forced-update response reproduces the timestamp collision as a
negative control. The check passed in 2.929s; test start wall-clock time is unknown,
and its terminal success was collected before the verified 20:25:46 CET clock
read on 2026-12-12. Existing source suites were not repeated without a new reason.
Live retry acceptance remains with the primary operator; this entry claims no
new live outcome. Public regression/metadata implementation: `3f844ba0f948201db5561702f6f4fafcb00a0579`; the paired private project flag supplies the native-only correction.


## 2026-12-12 20:16:36 CET documentation — Track a custom EE build playbook

The user requested adding a playbook that builds our custom images to the TODO.
The existing deferred custom EE/artifact-build item now explicitly includes a
repeatable Ansible playbook to build and publish custom EE images ahead of
deployment. It reuses bead-wd-0gnz.43; no duplicate task, implementation, build,
provisioning or builder/registry architecture is selected by this documentation.
README already links the backlog and needs no change for this clarification.
Original message time is unavailable; this heading records documentation time.
This documentation-only change does not advance the executable version.


## 2026-12-12 20:03:37 CET — Record selected ordinary Windows lifecycle acceptance

The user selected a disposable Windows VM for the remaining ordinary checks.
The existing generic capability passed fresh Windows2022 creation/authenticated
WinRM, graceful Windows shutdown, same-identity start, TCP listener verification
and retirement. Independent owned-resource absence and existing identity/state/
inode checks passed. Forced-fallback, other OS/UEFI profiles and broad matrix
coverage remain unperformed. Concurrent separately owned demo snapshot/revert
work prevents an unqualified XML-byte preservation claim. The private companion
retains exact source/target/job evidence. No new provisioner or test framework
was introduced; the explicit private catalog fixture reuses existing generic jobs.
This documentation changes no executable code or version.


## 2026-12-12 19:42:36 CET documentation — Configure a fresh AAP natively without importing a custom image

The user selected image-free plain-command-line base configuration, using the
existing public/private checkouts, pinned local collections and approved external
VPF. Original user-message time is unavailable; this heading records documentation
time. This supersedes the earlier current-coupling gap: the standalone entrypoint
sets aap_bootstrap_image_free, removes mandatory aap_base_ee input and validates
an explicitly named existing vendor job EE before shared stages 60 and 70.
The paired private CaC omits the unused origin registry/custom image definitions
and binds its project/templates to that existing EE only in this mode. Stage 70
skips custom-image synchronization and global-default changes. Normal AAP-driven
mode remains absent/false with its existing behavior. No duplicate configuration
implementation, new launcher, image/runtime installation or credential source
is introduced. Vendor-EE runtime/collection compatibility remains unverified.

The external VPF is regular, non-symlink, nonexecutable, runner-owned mode0600 and
outside both checkouts. Native setup/stat/file operations validate these controls
before AAP actions. Native Ansible loads the VPF before any play, so the operator
must inspect metadata before launch; playbook checks cannot prevent execution of
an executable client at native startup. The existing token encryption, canonical
save and guarded local mirror remain. Local checkouts are preserved.

Image-free pre-dispatch guards refuse stale custom-image declarations or
project/template bindings that do not name the selected vendor EE. The existing
GET-only base checker supports this mode, preserving API, project, collection and
job-binding checks while omitting custom-image/global-default equality checks.
Normal-mode defaults and checks remain.

Source version 0.32.0. Native core 2.16.19/Python 3.12.14 passed all 12 bootstrap
and 10 base-check test methods across focused runs, with the six pinned collection
packages. Exact entrypoint/shared-stage and checker syntax passed with those
packages. A pre-existing synthetic Git-save fixture now supplies the HTTP 200
status after its owned local copy succeeds; production canonical-save guards
were not changed. Live first/repeat execution is separately sequenced by the
primary operator after the selected Windows tests. No live AAP, VM, workload,
credential or global runtime change was performed by this source implementation.
The coordinated TODO documentation now records the native-bootstrap continuation
and three previously tracked deferred topics: subscription-manifest relevance,
runtime Vault/CaC placement and a separate generic CaC-apply repository proposal.
This preserves their existing deferred status; it does not select a new repository,
move protected data or authorize subscription/portal changes.
Implementation: `e930938c868c9586cd9fffe5d956269a6a664d74`.

## 2026-12-12 CET — Image-free native base configuration clarified; live test deferred

The user reconfirmed that a fresh AAP must be configurable through native
command-line Ansible using the six pinned collection packages in the private
Git companion. No custom EE is technically required to execute that API
configuration. The current bootstrap nevertheless requires aap_base_ee and
shared stage 70 imports it as desired resulting state. That coupling still exists
and must be adjusted for the clarified image-free scope; no implementation change
or compatibility of supplied EEs is claimed here. The alternative of requiring
another AAP Hub or a new image source is not required merely to run configuration.
Normal AAP deployment and future job runtimes retain their existing behavior.
The user stated the reserved fresh test target is down and testing will happen
later. No live bootstrap was run; exact message times are unavailable.


## 2026-12-12 18:38:49 CET — Verify authorized inventory imports without workload jobs

The user approved configuration-only application on the existing selected test
AAP and inventory synchronization verification. Add a GET-only native checker
using the existing certified platform lookup and builtins, following the deployed
base checker pattern. Exact update receipts, source relationships, canonical raw
variable hashes and source-owned resources provide repeatable pass/fail evidence.
No helper framework, inventory plugin or dependency is added. Sensitive target
and expectation data remain external; the public checker contains generic code.

Source version 0.31.0. Concurrent published 0.30.0 installer/README changes
were preserved through a normal merge; checker code does not change those tasks.
Offline target core 2.20 main/task syntax and literal-Jinja
hash fixtures passed. The GET-only live run completed on 2026-12-12
18:51:00.527–18:51:22.284 CET: all five sources passed, 42 tasks, zero changes
or failures. Independent preservation proof completed at 19:00:31.028 CET;
all 106 baseline objects remain, with only intended source-derived inventory counters
changed, and normal playbook-job count unchanged. Automatic job-launch dependency handling
and workloads remain outside the approved configuration-only run. Implementation
commit: `bd33bf5f9b825edd650eb0a5c1c968043f1becef`.

## 2026-12-12 18:30 CET Main AAP and installer retry (0.30.0)

Automatic installer retry (user decision 2026-12-12, bead-wd-21r3): Job 5897 —
52 AutoDeploy - AAP install (v39, 17:39–17:47 CET) failed. Red Hat's
containerized product installer recreated the gateway containers because the
redis ACL file and the gateway redis URL secret had changed (suspected:
regenerated on reruns), started them outside systemd, systemd refused the new
main PID (result `protocol`) and the installer aborted before the Lightspeed
role; systemd restarted gateway/proxy 1 s later. The immediate rerun, Job 5900,
succeeded. The user's words: "We will take note, document it, keep it in mind
and do the rerun whenever necessary. It must happen automated. If it causes
trouble we can still investigate deeper." Change: the "Run the AAP installer"
task in `playbooks/52-aap-install.yml` gets native `register`/`until: ... is
succeeded`/`retries: 1`/`delay: 30` (agent choice of the values). The task is
async with polling; ansible-core's retry loop wraps the whole async start and
poll, so a failed attempt is rerun completely (verified locally on core 2.16
with a fail-then-succeed async command). `no_log` stays. Worst case, a second
attempt can use another full `aap_installer_timeout`. This is a workaround for
vendor behaviour, documented under README "Known issues"; if the failure
recurs after the retry, investigate deeper. Not live-run.

Main AAP definition (user decisions 2026-12-12, bead-wd-jl2b): AutoDeploy's
first AAP is the main AAP (currently v39). There is no separate AD guest AAP
any more: AD and local logins work side by side in one AAP (tested on v39), and
the AD use case is deployed to the main AAP with the deployer. AutoDeploy no
longer plans a second AAP for AD; this supersedes the earlier layout with AD on
its own guest AAP (v36, 2026-12-05 entry). v40 exists only as a software-only
test of the standalone base entrypoint ("from-scratch" test) and stays for
that. The Intelligent Assistant stays part of the base install (stage 52) with
MaaS as the shared default (private repository 0.29.3). Change: README and
this history only.

## 2026-12-12 17:54 CET documentation — Git runtime inventory and AD ownership

Implementation commit for the source changes in this entry: `2b6f4914466c614959f90c8a5d2e19f3140c78fe`.

Source version 0.29.0; implementation commit reference follows publication.

The user directed starting the already selected Git-sourced inventory rollout.
Shared VM readers now consume the private standard inventory at
usecases/autodeploy/inventory/hosts.yml, selecting all.vars. The matching private
settings and downstream AD/AIOps/sniper/Assistant Team consumers must be released
together; ordinary AAP objects remain explicit manual applies. No new inventory
plugin, service, dependency or credential source was selected.

The user separately directed moving AAP-102555 runtime preparation into the AD
use-case repository, and clarified that AutoDeploy imports definitions rather
than running the workaround/tests. This supersedes the earlier integrated
content-stage placement. AutoDeploy's old implementation and automatic call are
removed; AD owns an explicitly launched preparation job, and its normal Smoke
Test stays observational. The earlier confirmed vendor issue/workaround and
successful12-user runs remain historical evidence, not proof of this relocation.

Target-core2.20 native fixtures passed2actual shared-input tests and4tree tests,
including unrelated unresolved runtime Jinja, missing-input failure and AD
import-only behavior. Local oldercore2.16 eager-template limitations are explicit.
Host strictlint could not start because its existing launcher lacks Ansible;
initial container syntax invocations did not establish execution. The final
content-playbook syntax check passed with the existing shell entrypoint and
read-only collection mounts. Review also corrected the local self-CaC example to
require its chosen private ref for the new SCM project. No tools were installed
and no live AAP apply or workload job ran. Actual AAP source-sync and
post-relocation functional verification remain unperformed.


## 60 s use case content timeout is a workaround (0.28.8) — 2026-12-12 11:15 CET

User decision (2026-12-12): the `aap_request_timeout: 60` from 0.28.7
(`d4101051`, `playbooks/usecase-aap-content.yml`) stays, as a documented
**workaround** kept in CaC. It treats the symptom — CoP status polls of
`project_updates/<id>/` exceeding the 10 s default while a use case's project
syncs run in parallel on the single-node AAP — not the cause. The cause (single
node API slowness under parallel syncs; suspected load, unconfirmed) is under
measurement with native host methods at the next deployment (bead-wd-hqp2).
Change: wording only (README, playbook comment, this entry); value unchanged.

## Longer API request timeout for use case content (0.28.7) — 2026-12-12 09:08 CET

Context: bead-wd-l92n (user request 2026-12-12: test AD and local logins on one
AAP) deploys the Active Directory use case onto the main test AAP aap27-v39.
Job 8 and its rerun Job 19 — Deploy UseCase AAP content failed identically:
the project wait of `infra.aap_configuration.controller_projects` got
`TimeoutError The read operation timed out` on `project_updates/<id>/` while the
six AD projects synced in parallel (all six updates themselves succeeded). The
roles' default `request_timeout` is 10 seconds.

Decision (agent choice, test target, pre-approved rerun): set
`aap_request_timeout: 60` in `playbooks/usecase-aap-content.yml`, the native
CoP variable every role passes as `request_timeout`. No retry wrapper, no
serialization of the project syncs, no change to the async retries. Other
playbooks keep the default until they show the same symptom.
Suspicion, not verified: the single-node AAP answers slowly while it runs
several SCM updates at once; the earlier AD content runs (2026-12-09) passed
on another AAP without this setting.

Implementation: `d4101051ad026c8014c7a1f6dbdb91add722232e`. Verified 2026-12-12:
Job 27 — Deploy UseCases to AAP successful (877.6 s) with Job 32 — Deploy
UseCase AAP content successful (486.8 s; six project syncs in parallel, no
timeout) and Job 39 — Active Directory - Smoke Test successful (106.8 s).

## Explain acceptance-check counts separately — 2026-12-12 06:50 CET

The user requested a separate explanation of acceptance-check types, counts and
representative code because the 293-task result appeared excessive. Add
`acceptance_tests.md`, linked from the README, covering the maintained deployed
checker and its local regression fixtures. Explain source definitions, per-object
expansion and supporting API/local tasks separately from the historical Ansible
recap; do not invent a per-type reconstruction of that run.

Static inspection of executable version 0.28.6 at
`c9bc90fa8b8ebe78690dae7e26849e620431bc20` found 17 assertion definitions with
63 condition expressions across 46 leaf task definitions. The local suite has
eight test methods and twelve expanded cases. Representative excerpts, protected
repeat commands, historical verification and unverified scopes are documented.
The alternative of repeating live acceptance solely to explain counts adds no
needed evidence. This documentation change adds no tests, changes no checker
behavior and does not change the executable version. Implementation:
`3901c4675d5bfe1cdfb94e1b77c83e3481baaced`. Static validation confirmed counts,
all fifteen YAML/Python excerpt blocks against maintained source, YAML-fragment
parsing, relative file/line links and whitespace checks. No new runtime
acceptance is claimed.

## Record a separate licensed software-only target — 2026-12-12 00:14 CET evidence

Documentation implementation: `dc131378216d9d45c148f9ba47090d61927f83e5`.

A second selected AAP completed normal ordered stages30–52, including fresh
lease-aware allocation/setup, software, DNS/certificate/nginx and actual public
Gateway TLS checks. No explicit setup-resume, hypervisor reinstall or accepted
first-guest recreation was needed. Original identities and disk objects of both
selected guests were independently preserved; this is selected-path acceptance,
not an unqualified generic lifecycle or conflicting-lease recreation test.

After52, only the existing certified controller_license service-account lookup
role ran natively. Safe pre/post snapshots matched object configuration
fingerprints; only LICENSE and the two subscription client settings changed.
The target stayed without managed base/deployer objects, a global custom EE or
persistent Gateway tokens. Existing installer-admin authentication used a
short-lived documented Basic-auth environment; no credential source was added.

The initial local invocation omitted explicit local transport/interpreter and
failed before licensing; the native CLI defaults and explicit inventory binding
confirmed that omission. Correcting only those bindings made the same role pass;
no server access control was bypassed. The verification launcher also needed to
handle absent license counts. Actual subscription attachment was validated
through the supported API, and both selected public Gateways/first-base
references remained healthy. Protected entitlement details stay private.

The native from-scratch entrypoint and repeat were deliberately not run. The
software-only fixture now exists, while an independently obtainable target EE
artifact/source remains a separate delivery gap. Native control runs without an
EE; that does not supply the image the configured target's jobs will require.
No registry/image choice, artifact publication or business workflow is implied.
This checkpoint changes documentation only; executable version remains 0.28.6.

## Verify the deployed base and read the actual global EE category (0.28.6) — 2026-12-11 23:19 CET

Implementation: `c540d23b80ef33bcae7d530c00e173febf7c2f73`.

The first protected live checker run failed its default-EE assertion because
`settings/jobs` omits `DEFAULT_EXECUTION_ENVIRONMENT`; the deployed setting and
project link were correct. Read it from supported `settings/all`, matching the
existing certified settings module. No AAP configuration change or relaxed
assertion is needed. This is the only executable correction in this checkpoint.

The same maintained checker then passed against one newly provisioned AAP 2.7:
293 tasks OK, zero changed, zero failed and twenty skipped. Its selected normal
base-job evidence confirms completed EE and all three collection syncs; the new
deployer project's actual update installed collections successfully with rc=0.
Named objects, own-API host/TLS, global EE, surveys and workflow links passed.
Focused strict offline production lint passed all seven traversed YAML files.
No additional mocked fixtures are claimed to establish this live result.

Use the documented regular protected target file for native core 2.16: an initial
stdin-pipe invocation failed before tasks because the data loader resolved it to
an unreadable pipe path. A placeholder-only syntax check confirmed the transport
cause. Temporary runtime input used owner-private directory/file permissions and
was removed on normal exit; no credential source was changed.

A conditional native localhost ping was rejected before launch because a machine
credential was required, despite optional metadata; no ad hoc object was created.
No credential or inventory was added for testing. The successful project update
used the control-plane EE, so default-EE job execution and business workflows
remain separately unverified. These limits do not invalidate the actual
content/dependency and configuration-relationship checks above. This is scoped
functional acceptance, not formal full-project review or unqualified recreation.

## Diagnose protected canonical token-save failures safely (0.28.5) — 2026-12-11 23:00 CET

Implementation: `41e1c77f0f16f27a9f9b2f698dc766277b54686b`.

During the authorized base deployment, new Gateway tokens were created but the
canonical Vault-save task failed under protected logging. Read-only canonical
Git and token metadata established that the selected token block was absent and
the newly created tokens existed; their one-time secret values were unavailable.
Do not repeat creation without reconciling those exact failed-run resources.

Keep the existing authenticated, SHA-guarded GitHub Contents request and chosen
credential unchanged. Register its protected result, then fail explicitly unless
the HTTP status is 200. Only the numeric status is reported; authentication,
encrypted-file content, response bodies and token values remain hidden. This
preserves failure behavior while distinguishing a server error from an opaque
protected task. It adds no credential source, retry loop or access bypass.

A synthetic conflicting-SHA write diagnostic was rejected by automatic approval
review as potentially creating a commit outside read-only diagnostic scope. It
did not execute and was not retried. The source correction applies to the actual
normal deployment operation already in scope; it does not authorize synthetic
writes or establish the underlying failed HTTP cause before runtime evidence.

The focused native assertion fixture covers HTTP 200 success, 403/409 failures
and transport-status -1 failure while checking that secret-canary data
never appears. It passed core 2.20.10 in 4.418 seconds and native core 2.16.19 in
2.274 seconds. Focused offline production lint passed with zero findings across
the two traversed YAML files. No live request, token cleanup or configuration
change is performed by these local checks; actual recovery remains pending.

## Record checker publication and selected setup recovery — 2026-12-11 22:31 CET

Checker implementation `1fa40685b1bb0159f1bb5dd663c00047a49393c6` and tested
checkpoint `c2c5ab754112972c689fdf829661fcfa0447a055` were published through the
normal SSH remote; independent remote readback matched the complete checkpoint.
Live checker execution remains pending after normal base deployment.

The reviewed explicit existing-guest setup recovery from 0.28.3 completed its
normal registration, root growth, package update, required reboot and login/sudo
checks. Independent read-only checks preserved the original guest identity,
persistent definition and disk inode. Its later normal OS-preparation, DNS and
certificate stages passed; installation/base acceptance remains unfinished.
This verifies the selected setup recovery, not a new address allocation or full
rebuild. No executable behavior changes in this publication/outcome update.

## Maintain read-only deployed AAP base acceptance (0.28.4) — 2026-12-11 22:28 CET

Implementation: `1fa40685b1bb0159f1bb5dd663c00047a49393c6`.

Add a repeatable native Ansible checker for the actual deployed base. Process
health and configuration registration do not establish content/dependency
functionality. Reuse the canonical private base/deployer definitions through
the existing local filetree reader and the selected certified platform API
lookup for authenticated Controller/Galaxy GETs. Do not copy deployment logic,
introduce an API helper/framework or repeat a sync or use-case execution.

Assertions cover the own-API credential host and TLS setting, pinned/default EE
and project links, named Hub publication/content and image digest, named template
surveys and workflow edges, and a successful actual project update with a native
collection-install rc=0 event. Optional explicitly selected normal stage-70 job
evidence checks actual synchronous EE/collection results. Protected input stays
hidden; static checkpoints identify progress. A skipped/cache-only project task
and a launched/started Hub task are not success evidence. A caller may explicitly
select the same project's historical dependency-install update; that does not
establish changed requirements at a later cached revision.

Eight native fixtures passed on Ansible core 2.20.10 in 18.913 seconds. These
include actual owned local CaC reading, selected installed lookup response
shapes for Controller/Pulp/Galaxy and pagination forwarding, complete control
flow, and rejection of missing dependency outcomes, started syncs, empty content,
wrong edges and wrong API host/disabled TLS. Strict offline production lint
passed seven YAML files with zero findings; all 19 API lookup expressions parsed.
Three initial compatibility checks passed in the existing native core 2.16.19
environment in 5.994 seconds; the full eight focused fixtures then passed there
in 13.385 seconds, matching the runtime selected for live execution. No dependencies were installed, credentials decrypted or deployed targets
contacted by these checks. Existing selected modules' source confirms waited
sync results report `name`, `sync_status: Complete` and task reference; actual
live event/API compatibility and deployed acceptance remain pending execution.
EE job execution and business use cases remain separate scopes. Publication and
formal full-project review acceptance are not implied by local fixtures.

## Retry only explicitly selected interrupted AAP VM setup (0.28.3) — 2026-12-11 22:07 CET

Resume implementation: `2d2b5e3826740eb542b30464b367968a49383770`;
allocator implementation: `b5ae8e964a5e5908c6555032bb1f65f5f4f44fea`.

The authorized initial deployment reached domain creation but failed before
registration, root growth or package setup. Preserve the domain and counter;
add a false-by-default, launch-only `aap_vm_resume_setup` flag instead of
recreating the guest or silently changing default existing-guest behavior.
The caller must also supply the independently verified expected domain UUID.
Before provisioning can run, selected existing libvirt/XML reads require that
UUID, domain name, one expected disk, the expected network MAC and named
reservation. Only that validated profile enters the normal shared setup group.
Creation and resume reuse one profile; the generic VM roles stay unchanged.
The retry can register, update and conditionally reboot the selected guest, so
it remains an explicit failed-stage operation, not an ordinary repeat default.
No marker store, helper, service, credential or provisioning path is added.

All 13 final address/resume tests passed on native Ansible core 2.20.10 in
26.896 seconds, including four actual XML identity-mismatch subcases and the
default skip, explicit resume and one-selection new-guest paths. Existing six
VM-parameter fixtures passed separately. Strict offline production lint passed
five encountered YAML files with zero findings; the older local lint runtime's
collection compatibility notice remains separate from target-core execution.
Initial resume fixtures identified a missing collection search path in the
network-disabled test container; streaming the already-installed public XML
collection supplied it without installation. Negative fixtures require the
intended identity guard to run, so a missing module cannot establish rejection.
No live target, private configuration, counter or credentials were changed by
these checks. Parent inspection and publication remain pending; live retry is
separate and formal review acceptance is not claimed.

## Exclude current DHCP leases from new AAP address selection (0.28.3) — 2026-12-11 22:01 CET

Implementation: `b5ae8e964a5e5908c6555032bb1f65f5f4f44fea`.

A normal replacement deployment exposed a retained lease after its old static
reservation was removed. Select a new address only when both reservation and
current IPv4 lease views are free. Preserve reuse of the selected MAC's existing
reservation, default existing-guest behavior and the configured address range.
Do not delete leases, relocate guests or restart networking. This is a focused
repair within the authorized deployment; live repair and live acceptance are
separate operations.

The selected libvirt collection module has no lease query. Use one bounded,
read-only native `virsh net-dhcp-leases` command with stable locale and native
Ansible filters; libvirt excludes expired leases, while infinite leases remain
occupied. An added helper, address registry or collection would add maintenance
without filling another gap. The query fails closed and is skipped for an
existing same-MAC reservation.

Seven native address-expression fixtures and six existing VM-parameter fixtures
passed on Ansible core 2.20.10. The first fixture run caught and corrected a
regex escaping error. Strict offline production lint passed five encountered
YAML files with zero findings, using a temporary synthetic required-version
input; its existing local core 2.16.19 emitted a collection compatibility notice.
No dependencies were installed and no target was changed by these checks.
Live allocation, full deployment and formal review acceptance remain unverified
by this source-only correction. Publication is pending parent inspection.

## Record native standalone implementation and verification — 2026-12-11 18:58:14 CET

Public implementation: `3c8569408c3e647e11dd0f90a07f8b3176825916`;
private CaC/package implementation: `ba40b02b01a0d266f44538ee5b8163ae726f0980`.
Version 0.28.0 preserves the newer README clarification commits while adding
one native entrypoint to the existing platform/base stages. Focused independent
development review completed; this is not formal review acceptance.

Eight final native fixtures passed in 17.494 seconds. Actual six-package syntax,
strict production lint on five changed public YAML files (zero findings), ten
private CaC default/override renders, archive checksums and native offline
collection installation also passed. Fixture failures found and corrected a
skipped-register local-root issue and password-file whitespace parity. The
normal remote-source branch and installer-password fallback were exercised.
Existing shared/TRA Vault files were unchanged. No tools, Python dependencies,
AAP target, VM or use-case execution were installed or changed by these checks.

Independent target EE artifact availability and fresh manually installed AAP
first/repeat acceptance remain unverified. Publication/readback follows the
actual SSH result; implementation alone does not establish deployment.

## Native standalone entrypoint reuses the AAP base stages (0.28.0) — 2026-12-11 18:49:05 CET

The user selected a plain `ansible-playbook` entrypoint after manual AAP
installation: two repository checkouts, one explicit target inventory, existing
Vault data/password source and locally installed collections. No runner EE,
navigator or another AAP is selected. Import the existing platform/base stages
60 then 70; do not mirror their deployment implementation.

The shared source accepts a local private checkout and an explicit manual admin
password while preserving normal remote-download/installer-password behavior.
Keep the existing canonical encrypted-token Git API commit, verify the local
base before new tokens and mirror only the unchanged selected Vault afterward.
Retain current-run tokens for stage 70 so native extra-variable precedence cannot
hide the just-created registry. A repeat reuses the committed encrypted tokens;
local work is never reset. The same external native Vault password file supplies
the transient token-encryption/target-credential secret, without a new Git secret.

Existing CaC accepts an explicit independent target job-image origin/pin rather
than inventing a registry service or pretending the runner needs a container.
Collection packages belong in the user-selected private
`deployment-from-scratch/collections/`; their original metadata/licenses and
advertised signatures are preserved. The current custom EE's independently
available artifact/build source remains unverified. First-version target
identity follows the existing private catalog naming/zone convention.

Native tests caught and corrected conditional tempfile registration replacing a
selected local path. Independent development review also found whitespace
normalization must match native Vault password-file reading; the native lookup
now trims both ends. Narrow direct-module defaults avoid loading unused
legacy controller RBAC code and its deprecation warning; CoP roles already pass
their authentication explicitly. No warning suppression was added.

No manually installed AAP or production target was changed. Actual cold-bootstrap
and repeated target acceptance remain unverified; native fixture/syntax evidence
and implementation references follow publication. This is development delivery,
not completed formal review or a claim that the entire environment is recreatable.

## Reconcile historical README checkpoints with delivered behavior — 2026-12-11 18:27:04 CET

The repository-only reader identified three misleading current-status claims.
Correct the README using existing source/history: shared CA delivery already
exists in stages 40/52 and the installer template; November offline/APME stage
notes predate later full-workflow acceptance; generic lifecycle availability does
not establish adoption by every consumer. Sniper and Windows lifecycle integration
remain owning-project work. The original implementation checkpoints are dated and
linked to their revisions; later normal-path evidence does not establish every
fixture-only failure case, current-target readiness or formal-review completion.
The old test-target erase approval is historical and cannot be replayed.

This is a documentation correction derived from published source and existing
acceptance records, not a new design, live test or deployment.
Implementation commit: `f677c570d56bf427656f752f37efa91bed233b53`. README and this
history are the only changed files; executable version remains 0.27.0. No new CA,
consumer migration, runtime operation or protected configuration is selected.


## Record the documentation recovery implementation — 2026-12-11 18:17:23 CET

Documentation implementation commit: `5c86c196125d07504c10e757c0cbb0e805feedf3`. It records the
withdrawn central-Dolt design, restored continuation qualifications and README
corrections described below. Only documentation changed; version remains 0.27.0.
Focused documentation-path, local-link/anchor, whitespace and public/protected
placement checks passed before commit. SSH publication/readback is recorded
separately after its actual result. No deployed functionality was retested.


## Recover repository continuity and withdraw central Dolt — 2026-12-11

Recorded 2026-12-11 18:15:12 CET; exact decision-message time is unavailable.
The user explicitly selected owning Git repositories plus established protected
inputs for fresh-agent continuation without restoring chats or the previous
Beads database, and withdrew central shared Dolt. This supersedes **Central native
Dolt placement and first-deployment CaC — 2026-12-10**, originally published in
public `319c543411948c99b5424a5d950665770500d13f` and private
`ef13d9bcec7d1581f6cbe73fab6cf8e7f1c9734a`. Both placement and its conditional
CaC requirement are withdrawn. Local Beads remains live task tracking. No backup
framework, shared service, migration, deletion of records, credential selection
or new deployment follows from this documentation decision. The earlier entry
is preserved as history, not current direction.

Approved outcome and verified implementation are separate: repository sufficiency
is the goal; no fresh-agent/recreation exercise was performed here. The reason is
to preserve project knowledge in its owning versioned source instead of requiring
chat/database restoration or another shared service. Earlier selected shared task
state would have added a development-host dependency; that design is withdrawn.
Current-task ownership, exact native requests and external job state must be
checked through their existing supported controls. Historical approvals are not
replayable permissions. Documentation-only work preserves version 0.27.0.

## Restore missing continuation qualifications — 2026-12-11

Recorded 2026-12-11 18:15:12 CET. These are reconstructed prior decisions and
attributed results, not newly approved designs or a completed formal review.
Dates below are original decision dates where known; exact times are unknown.

- **Approved then deferred, 2026-11-20:** EE/artifact builds belong on a separate
  development VM and publish before AAP deployment. This supersedes the old
  statement that the build location is undecided; no specific host or delivered
  build service is established. Source: recorded original user requirement.
- **Approved future procedure, 2026-12-04:** mark a resource absent, apply and
  verify actual deletion, then remove its entry from private Git and commit.
  This is deferred automation, not the current effect of omission. Manual cleanup
  and delete-by-omission were alternatives; omission risks unrelated manual
  objects. An extra archive directory was undecided. VM-retire preservation of
  recreation inputs is a separate, implemented contract.
- **Deferred, reconfirmed 2026-12-10:** the broad rewritten-project repeat-run
  campaign remains separate from narrow successful existing-guest repeats and
  the standing idempotency rule. Formal after-rewrite reviews were separately
  deferred on 2026-12-07; lint/APME/fixtures are not their completion.
- **Stopped, 2026-11-18:** the exhaustive API/CoP coverage scan was not authorized
  by the original question. Bounded read-only research on 2026-12-09 did not
  complete or silently restart it. Newly authorized bounded research remains
  possible within its own scope.
- **Research qualification, 2026-12-09; online references rechecked 2026-12-11:**
  filetree layout compatibility does not establish exhaustive export/apply or
  recreation for the pinned CoP releases. Upstream moving-branch capture docs
  describe supported objects and secret placeholders; Red Hat AAP 2.7 documents
  that controller REST API secret fields are unreadable. Protected inputs remain
  necessary, snapshots miss intervening changes, and deletion needs handling.
  This is a coverage limitation, not a newly demonstrated product defect.
- **Derived continuation procedure:** check actual effects/targets, terminal job
  result and executed source revision before resuming; a production controller
  can operate on a test target and project cache can run older source. Preserve
  the production reference and every current native request. No old approval
  is transferred by documentation.

The current catalog-registration result supersedes the earlier just-received
AutoDeploy-catalog requirement: source executable `4a8b8565e30c67acc15a5817c88a7b9587544fc5`
(final `639524d226592e12cb47f5f30b5ae7e1a2653154`) and private configuration
`bb60adda19967c47e964777623d72afe29437965` (final
`03a02321a7ab1feafb7db0efc5075c36f917028c`) passed registration on an existing
test AAP. Acceptance is already recorded above; it did not run provisioning or
self-CaC repeats. No code change or version increment accompanies this review.

Sources: current owning README, TODO, collection pins and earlier history;
original dated requirements and bounded research reconciled from accessible
Codex/Claude conversations and live Beads records. The review extends the earlier
importance-above-5 audit to necessity 4–10: short workflow navigation, stage/name
conventions and historical presentation pointers were checked alongside safety,
architecture and verification evidence. Existing correct material was retained;
obsolete visual styling choices were not made current requirements. No raw
transcript, task database or protected value is copied into these documents.
Read the README's capture qualification for the direct official/upstream links.


## Verify AutoDeploy registration through the ordinary catalog — 2026-12-11 01:18:56 CET

The user-required catalog capability was tested once on the selected existing
test AAP through the ordinary top-level use-case deployer, with only AutoDeploy
selected. Public source implementation `4a8b8565e30c67acc15a5817c88a7b9587544fc5`,
final `639524d226592e12cb47f5f30b5ae7e1a2653154`, and private CaC final
`03a02321a7ab1feafb7db0efc5075c36f917028c` were the tested baseline. Exact target
identity, job IDs and protected evidence remain in the private owning records.

The top-level registration job succeeded on 2026-12-11, 01:11:45.996 through
01:17:10.414 CET (324.419 seconds). The ordered workflow completed in 275.748
seconds; infra/config/content nodes all passed. Explicit no-config behavior skipped the platform-configuration tree, and
absence of an infra playbook skipped guest infrastructure while registering
full content. The content result was 405 OK, 74 changed, zero failed, zero
unreachable and 243 skipped. The required normal project sync completed first;
all eighteen new job-template creation times were later than that completion.

Independent API reads verified exactly one matching project/inventory, eighteen
full AutoDeploy job templates, two provisioning workflow templates and seven
declared credentials. The ordinary menu/workflow remained present once. The
existing API credential retained the selected AAP's own origin, and registered
CaC-apply metadata retained the selected target name/FQDN without secret-valued
fields. This verifies the private companion's context-binding integration too.

Execution counts of every newly registered job/workflow were zero. No new AAP,
VM, hypervisor deployment, erase, retirement or self-CaC repeat was run. No
credential source, token rotation, production modification, dependency install
or additional framework was introduced. Registration acceptance passes within
this selected existing-test-AAP scope; new-AAP provisioning and full formal
review remain unperformed. This documentation-only update preserves version
0.27.0 and every tested executable byte; it supersedes the earlier missing-live-
registration evidence without extending its acceptance scope.

## Select existing use-case CaC subtrees (0.27.0) — 2026-12-11 01:09:00 CET

The user requires AutoDeploy to be selectable through the ordinary use-case
catalog so an existing AAP can receive its full deployment capability. Reuse the
existing generic infra/config/content workflow and owning private AutoDeploy
configuration rather than copying the content into another tree or provisioning
an AAP while registering its jobs. Exact user-message time is unavailable; this
is the implementation note time. Private catalog/survey/workflow and target-local
credential bindings are implemented in their owning companion repository.

The content node now honors the existing catalog `content_dir` convention. The
configuration node accepts `config_dir`; omitted values preserve `aap-config`,
while explicit null declares no platform-configuration stage. One small native
YAML assertion shares the existing resolved-path boundary rule between these two
nodes. All non-null paths remain relative and inside the downloaded repository.
The existing infra path logic, source download, Vault loading, target validation,
credential source, dispatch roles and guest provisioning are unchanged. This is
routine integration of the user-selected catalog design, not another provisioner
or a new installation target. No credential value is introduced into source.

The three native fixture tests passed in 14.269 seconds (thirteen play runs,
core 2.20.10, existing offline image). They verify ordinary defaults, selected
subtree reads, explicit null-config preservation and rejection of empty,
absolute, traversal and escaping-symlink paths before read/apply. Local fixture
roles replace only external filetree/dispatch effects and network retrieval;
no AAP, guest, external API or new dependency was used. Source behavior is
verified; live catalog application, a new-AAP deployment and formal review are
not claimed. Implementation commit: `4a8b8565e30c67acc15a5817c88a7b9587544fc5`.

## Guard cleanup of a skipped legacy SSH-key task (0.26.1) — 2026-12-11 CET

A protected diagnostic of the selected existing-guest continuation exposed the
actual general-engine failure: final cleanup accessed a path missing from the
legacy key task's registered result. Ansible registers a skipped static-import
task in explicit-connection mode, so checking only whether the mapping exists
was insufficient. The skipped VM-creation stages were not the failure.

Require the registered path to be defined before removing the engine-owned key.
Keep caller-owned connection files untouched. No provisioning, existing-guest
selection, connection, trust, target or credential behavior changes. Extend the
existing native fixture to register a real tempfile in legacy mode and exercise
its skipped result in explicit mode; check legacy cleanup and preservation of
the caller-owned key. This is a focused correction within the authorized TRA
deployment, not a new provisioning path. Three existing native fixtures passed
in 5.299 s on the offline core 2.20 execution environment: explicit-mode caller
key preservation, existing-guest no-create/no-setup selection, and actual legacy
tempfile removal. AST comparison confirms the cleanup condition is the only
production semantic change; diff checks pass. No remote operation was used by
these checks. Implementation commit: `bf88fc61e450b89ed2295caa4261e5f39c1bf9f6`.

## Reuse the generic RHEL entrypoint with explicit parameters (0.26.0) — 2026-12-10 CET

The user selected general AutoDeploy RHEL VM deployment with parameters, followed
by applying saved TRA configuration. Development job/configuration ownership
stays in private AutoDeploy; demo automation job/configuration ownership stays
in private AIOps. Reusable guest bootstrap stays in Setup. This supersedes any
assumption that a development caller supplies another provisioning implementation.
Exact decision-message time is unavailable; this record documents source work.

Add an optional `rhel_vm_parameters` input to the existing generic playbook.
Normalize explicit VM/platform/connection/identity/RHSM values into its existing
shared creation/setup contract. Preserve the catalog default, existing-VM skip
semantics and role defaults when optional directory/network values are absent.
Missing or invalid explicit inputs fail without falling back to another target.
Connection maps carry supported native fields and caller-owned key-file paths;
no raw-key source, trust-bypass flags or new secret storage is selected.

The full authoritative review policy and official core 2.20 add_host/set_fact/SSH
interfaces guided the change. Builtin input/data operations are sufficient; the
existing shared role and dependency choices remain unchanged. Core's argsplat
warning led to explicit connection fields instead of a whole templated args map.
Six native offline fixtures passed in 8.117 seconds after correcting optional
values to persistent localhost facts. Existing-VM selection exposes no created
hosts to the real setup play; no libvirt/remote operation was tested or executed.
Source syntax/whitespace checks passed. This is component evidence, not formal
full-project review or live new-mode acceptance.

The shared role starts first-boot SSH without exporting the new host key.
Caller-provided authorized trust remains a real runtime prerequisite; this
source neither changes that policy nor claims it verified. The validation play
uses any_errors_fatal so invalid input also stops a pre-existing hypervisor host
in later plays; the native fixture verifies that boundary without a remote call.

Parent review requested forwarding only the existing AutoDeploy source directory
to the nested caller as autodeploy_source_dir. This file identity adds no secret,
new source choice or staging framework. The focused metadata fixture passed in
5.695 seconds.

The approved private owner repository can also contain unrelated base/deployer
content. Let only the infra runner select optional catalog content_dir, retaining
aap-content as its default and requiring a relative path resolving within that
same downloaded repository before filetree_read. This avoids applying an owner's
unrelated root tree. Config/content deploy paths remain unchanged. One bounded
native test passed in 5.496 seconds for the default, nested directory and refusal
of absolute, parent-traversing and escaping-symlink paths.

Complete two-phase caller/template wiring remains separate. Implementation:
`4949b56a05204627fbc33a7e128cdacb9d591032` (0.26.0), published after parent
review. Concurrent documentation `319c543` was preserved through a normal rebase;
all reviewed executable/test hashes remained identical, so successful native
checks were not repeated solely for that documentation integration. Independent
SSH remote readback matched the implementation. No live AAP, hypervisor or guest
operation was launched by this source delivery.


## Verify the deployed native assistant repair — 2026-12-10 13:22:04 CET

The selected normal AAP installation completed with public implementation
`cc215611fc8e25c94ea8fe339997953a5140d597` (0.25.0) after separately authorized
vendor-storage recovery and a native Gateway startup transient. Production was
unchanged. Real WF5 functional source 0.0.3, implementation
`d4e2bad5e8fa5ee4bd306de8a9d9b3a2ddbc1f15`, passed both documentation/reference
and exact read-only Controller MCP/result/model-answer workflows; independent
before/after Controller reads remained stable. The successful result was
collected by 2026-12-10 13:18:46 CET. Exact process start/end were not returned.

Test-client defects were corrected against the installed API: default Accept
negotiation, completed-turn final answer instead of status/token concatenation,
actual completion events instead of a deprecated history field, and one requested
JSON block within normal narrative. Exact content/provenance checks remain.
Earlier sanitized runs did not record their question label; their case order
must not be inferred. No runtime/model change was used to make these tests pass.
The existing native source fixtures and their limitations remain as recorded.
This is deployed functionality evidence, not the deferred formal full review.
Native core-2.20.10 check-mode replay of the exact published repair task against
actual deployed configuration bytes passed with copy skipped and changed=0,
unreachable=0, failed=0; result collected by 13:27:43 CET. The actual target file
hash before/after matched. This was an owned-temporary-copy replay, not remote
Ansible execution or a full vendor run. Owned quarantine removal succeeded with
identity/inode/empty-data/no-reference guards; native maintenance stayed healthy.
The known full-vendor-stage repeat/restart limitation remains explicit.


## Reconcile native Lightspeed model registration (0.25.0) — 2026-12-10 11:01 CET

The user asked to recover the existing working production intelligent-assistant
solution, fit it to the selected test AAP and implement it as lean Ansible/CaC,
while leaving production unchanged. Read-only evidence established aligned
provider/model registration, tools-filter and both pipeline IDs. The newer
vendor installer already reproduces both pipelines through its native inputs;
copying the older Python override would duplicate that configuration.

The confirmed missing operation is non-RHOAI inference registration in vendor
bundle 2.7-12.5. After the ordinary stage-52 installer, native YAML data operations
add only a missing selected inference model. Preserve existing valid bytes and
unrelated/provider/embedding fields; refuse conflicting registrations. An
Ansible user-service handler restarts only the chatbot when its file changes.
No vendor collection patch, parallel installer, custom script or dependency is
introduced. The existing stage and target boundaries remain authoritative.

A small private deployment-keyed map overrides only the six existing native
Lightspeed inputs; other deployments retain shared defaults. The key stays in
the existing private Vault source. This routine CaC selection was coordinated
before implementation; it selects no new backend or credential source.

The selected map is loaded from the existing trusted private `env_variables.yml`,
not controller inventory or user-supplied launch Jinja. This avoids changing
production controller configuration to fit one test deployment. The existing
Vault file remains the only protected input source. Parent review also required
protected installer output and explicit `ansible_facts` access for the service
identity and configuration path.

The isolated repair skips an already valid file byte for byte. A complete stage
repeat still lets the vendor installer overwrite that file, then restores the
missing model and restarts the chatbot. This known vendor limitation is retained
rather than silently introducing a vendor-template patch or a second installer.

Final nine native fixture methods passed in 21.488 seconds on core
2.20.10/Python 3.12.15, including the trusted direct-input protected-reference
fixture. Whole-stage syntax passed on existing local core 2.16.19 with a
synthetic deployment version, retaining its community.general support warning.
The existing core 2.20 offline EE lacks `community.libvirt` and cannot complete
whole-stage syntax through the unchanged VM import; nothing was installed.
YAML/Python/whitespace checks passed. Live functional acceptance remains open.

The complete authoritative review policy and official core 2.20 module interfaces
were consulted. Native fixture and live outcomes are recorded separately; this
source increment is not a formal full-project review or a claim that the actual
chatbot/provider/MCP workflow has passed.

Implementation: `cc215611fc8e25c94ea8fe339997953a5140d597` (0.25.0).
Parent and independent source review found no blocking issue after the recorded
corrections. Normal non-force SSH publication and a separate exact remote
readback verified the implementation on main. The isolated worktree was clean;
the original owner working tree and local main were preserved. No live apply,
model request, production change or release tag was performed in this stream.


## Support explicitly private infra source (0.24.0) — 2026-12-10 09:20 CET

The approved development-host design keeps its setup code private and uses the
existing AutoDeploy base caller and generic VM role. The current infra runner
can clone only public source. Extend that existing runner with an optional
`infra_token_variable`, naming the existing protected repository read token.
Keep the public native Git path unchanged when the field is absent.

Use native get_url/unarchive with the established authenticated archive pattern;
no certified collection or custom helper is needed for these builtin download
and extraction operations. Validate the selected token, require verified TLS,
ignore netrc and prevent forwarding Authorization on redirects. A missing token
or denied access fails without public fallback. This selects no token value,
new credential source, target or repository visibility change.

The full authoritative review policy and official core 2.20 get_url/unarchive
interfaces were read before implementation. Focused native fixtures passed on
core 2.20.10/Python 3.12.15 in 11.004 seconds: private extraction/redirect-header
protection, missing or empty token, rejected authentication, and unchanged public
clone. Tests used local synthetic data in the existing offline EE with no host
mount, pull or installation. YAML/whitespace checks passed; this is component
verification, not a formal review or complete live caller acceptance.

Parent review accepted the optional source path and requested two metadata
arguments for the existing nested process: the validated relative input path
and the same temporary Vault-password filename. These expose existing selected
file identities, not new values or credential choices. No automatic @file
injection, application-specific source staging or new job architecture is added.
A separate core 2.20.10 fixture passed in 6.008 seconds for both legacy/default
and explicit encrypted input paths, including explicit nested decryption and
proof that the runner did not auto-load those values. Existing public consumer
playbooks contain neither metadata name. Prior source-fetch fixtures were not
repeated because their tasks were unchanged.

Implementation: `64b4d030c2b60a8ad861dacf9b084a5fc3222e5e` (0.24.0).
Parent reviewed the source path and approved the metadata follow-up before
publication. Normal SSH publication and an independent exact remote readback
verified the implementation. Original owner working files and local main were
preserved through an isolated detached worktree. No live AAP job or development
deployment ran. The complete base launcher, protected bindings and development
functional acceptance remain unfinished.


## Support encrypted use-case input paths (0.23.0) — 2026-12-10 CET

The user authorized source implementation of the received development-host
capability while its protected Vault binding and MCP profile choices remain
unanswered. Generic provisioning stays in AutoDeploy and development bootstrap
stays in Setup; this component selects no target, credential or caller design.

Agent implementation choice: let the existing trusted catalog set an optional
`secrets_file`, keeping `env_variables.yml` as the legacy default. Native
`include_vars` can already read whole-file Vault YAML. Selecting that existing
encrypted file avoids plaintext mirrors and a second configuration store.
The path must be relative and resolve within the downloaded repository. An
explicit missing file or decryption key fails without a fallback. Secret-bearing
checks and loading remain protected; no Vault ID/password default is introduced.

Implementation: `1a8f0739250eaffcb8667740a758ed6bf8eb3903`, based on current
0.22.0 source and versioned 0.23.0. Five native Ansible/Vault fixtures passed
under core 2.20.10 and Python 3.12.15 in 9.778 seconds: legacy path, custom
whole-file Vault, missing key, missing explicit file despite an existing legacy
file, and absolute/traversing path refusal. Only temporary synthetic inputs
were used, with no new dependency or network access. The tested loader and
fixture were transferred byte-identically onto current source.

This verifies the independent input-loading component. The complete base
launcher, protected bindings, cross-project flow and development deployment
remain unfinished; source publication does not establish those outcomes.

## Receive standalone development-host requirements — 2026-12-09 23:43:48 CET

Recorded at the time above; exact user-message times are unavailable. The user
required the development capability through fresh-AAP base content: a standalone,
unversioned guest on the selected hypervisor, initially 2 vCPUs, 8 GiB RAM and
20 GiB disk, with the existing automation CLI/Linux/Zabbix/AAP MCP capabilities
and CCNG `main`. The separately selected development HTTPS pattern is unchanged.

Retain the existing ownership: generic provisioning in AutoDeploy, development
bootstrap/protected inputs in Setup, and CCNG as an existing-target application
installer. This avoids a second VM provisioner and keeps the development guest
independent of a demo instance's lifecycle. Receipt is confirmed. Guest-only
Setup bootstrap source is now implemented separately; the complete base launcher
and protected integration remain unfinished. No actual environment identities,
credentials, MCP profile choices or live deployment are introduced by this
record. Existing native Vault-binding and MCP-profile questions remain open.

## Temporary AD deployment readiness (0.22.0) — 2026-12-09 22:44 CET

The user authorized a temporary, version-specific AAP-102555 workaround so
the AD demo is ready after deployment, with removal after a vendor fix is
verified. Exact approval time is unavailable; this is the documentation time.

Add one AD-only include after the content node applies team grants. On the
verified gateway 2.7/controller 4.8.14 pair, authenticate the twelve configured
demo users, run native resource/assignment reconciliation, and then run the
existing expanded functional test. Other versions run the functional test
without reconciliation. Reuse existing protected connection metadata, vault
values, SSH key and collections; preserve normal authentication, native
permissions and vendor packages. Reject incomplete user lists, unexplained
controller users and command output lacking error-free terminal completion.
The temporary SSH key is always removed.

This is a bounded deployment recovery step, not a correction of the vendor
first-login implementation or support for arbitrary future users. Alternatives
of vendor patching, a timer/service, a new credential source and full infra
replay were not adopted. Removal requires authorized cold-login,
membership-change/revocation and complete matrix verification without sync.
The standalone regression and earlier manual repair do not establish that
condition. Source integration and deployment acceptance remain separate.

Local checks: content-playbook syntax and strict offline production lint
passed using installed core 2.16.19; lint's environment diagnostics note
community.general/core incompatibility and unresolved job-launch FQCN
metadata. Twenty-one evaluations of the actual Ansible expressions passed,
including native completion followed by the finish marker, exit-zero errors,
partial/missing resource data, version mismatch/blank values and unexplained
users. These checks do not replace the required normal-job run in the target
core 2.20 EE. An initial fixture exposed backslash ambiguity in regex
templating; plain pipe character classes corrected it before the passing run.

Implementation commit: pending main-agent commit. No Git mutation or live
execution is performed by this implementation stream.


## Target nested infra tasks with native tags (0.21.3) — 2026-12-09 20:00:39 CET

The user requested correction of a frontend login and its configuration as code.
A full infra replay now also includes appliance account administration, which
is outside that login repair. Preserve the existing job and allow its nested
playbook to select the use case's tagged repair tasks.

Add optional `usecase_infra_tags` as standard `ANSIBLE_RUN_TAGS` on only the
nested `ansible-playbook` command. Its default is `all`, preserving ordinary
full runs. Outer preparation and cleanup remain unchanged. No helper, job,
service, collection or credential mechanism is added. The use case declares
its own tagged prerequisites and cleanup.

The existing EE reports Ansible-core 2.20.10 and supports `ANSIBLE_RUN_TAGS` via
its native `TAGS_RUN` list setting. Target-core syntax and local `--list-tasks`
checks passed: `all` includes ordinary tasks, while a selected tag excludes an
unrelated task. A benign local play using the exact wrapper environment mappings
also verified that task-level tag selection preserves both block-level role and
collection paths, with the input omitted and explicitly selected. The environment
is attached only to the nested command. The coordinated AIOps target-core
`--list-tasks` check also passed with exactly the thirteen intended setup, auth
copy and cleanup tasks; appliance, VM, DNS, certificate, vhost and reload tasks
were excluded. Deployed login verification remains pending. Implementation:
`1cac08afe54917fba0f1b80d46579c00479cca49`.
Exact user-message time is unavailable.

## Publish generic VM lifecycle changes — 2026-12-09 19:30 CET

The user explicitly approved publication of the prepared AutoDeploy and AIOps
public/private repositories before live testing. The normal SSH push published
0.21.2 at `8e735ae`; an independent remote-reference read matched that commit.
Implementation references remain `9d2876d` (retirement selection) and `cdf142c`
(Python-independent Linux shutdown). All thirteen focused target-core offline
checks passed before publication. Live generic lifecycle acceptance remains
pending; publication does not establish deployed behavior.

## Shut Python-less appliances down through the shared account (0.21.2) — 2026-12-09 CET

User decision: configure the Zabbix appliance with the current shared automation
account/key and matching passwordless sudo during deployment, so generic guest
shutdown can use the same login as the other VMs. The user explicitly approved
the required `NOPASSWD: ALL` privilege. No account or sudo rule is installed by
this role; the AIOps deployment owns that guest configuration.

Confirmed capability gap: the tested appliance has Python 3.6.8, unsupported by
Ansible core 2.20. Agent choice: keep `command` with async for `rhel` entries,
use native `raw` without async only for `linux` appliances, and preserve the
Windows path and escalation behavior. No interpreter, dependency or helper is
installed. This corrects the already-declared Linux-appliance support.

Thirteen offline lifecycle regression checks passed under core 2.20.10: eight
retirement checks and five shutdown checks. They verify OS dispatch, selection,
async compatibility and unchanged escalation; they do not prove live shutdown.
Implementation commit: `cdf142ce55c4c2247c5b4f6ee9cd94dac3a43cf0`.

## Correct generic VM retirement selection (0.21.1) — 2026-12-09 CET

User decision: correct the inventory cleanup and Windows filename-selection
issues found during the receiving session's focused sanity check, before
publication and live tests. The original implementation remains local.

Inventory cleanup previously searched only VM names and their fully qualified
names, missing an explicitly configured inventory alias. It now includes only
aliases declared by the selected VMs and deduplicates the exact names.

Agent choice: replace the broad Windows `<name>-*` filename glob with anchored,
escaped names for the base disk and existing stage-1–8 `.qcow2`/`.nvram` naming
contract. The old glob matched another VM's disk in a synthetic reproduction.
This keeps the existing demo layout without adding metadata files or helpers.
Arbitrary snapshot names and VM names colliding with another VM's stage-file
stem are outside this bounded contract. Live snapshot-metadata enumeration was
considered but would add reads and recovery complexity for this correction.

Added offline regression checks using the playbooks' expressions and Ansible's
file filter. They also exposed that an empty native find pattern list matches
every file; an empty VM selection now uses a nonmatching filename expression.
All eight regression checks passed inside the existing EE with ansible-core
2.20.10 and Python 3.12.15 (image digest `e6451a10cf50ed78db85282ecbd89bce6639dafeadb185124d7b743d9f7c495b`).
No dependencies were installed. Full playbook syntax validation remains pending
because the local base image lacks the project's certified collection runtime;
live retirement and AAP inventory deletion remain unverified. Implementation
commit: `9d2876d35657b6076bb3a852f453b871e50202d6`.

## Generic VM job templates (0.21.0) — 2026-12-09 08:40 CET

User decisions (Karoly Vegh, 2026-12-08 and 2026-12-09 CET, in chat; recorded
in Beads bead-wd-4gak): deploy stays per OS ("AutoDeploy - Deploy RHEL VMs",
"AutoDeploy - Deploy Windows VMs"); ONE generic OS-independent "AutoDeploy -
Shutdown VMs" (guest shutdown via SSH or WinRM, wait at most 1 min, ACPI, wait
at most 1 min, power off; login failures do not stop the escalation) and ONE
generic "AutoDeploy - Retire VMs" (RHEL: rhc unregister if reachable; then
power off at once and remove disk(s), Windows NVRAM and stage snapshot files
`<name>-*`, DHCP entry, AAP inventory hosts and DNS records if any); retire
never touches the Git CaC (the architecture defines the VMs; retire is for
redeploy); they replace the projects' own shutdown/destroy jobs, removed in
the same release; the job templates come from AutoDeploy's base content.

Change: new playbooks `vm-deploy-rhel.yml`, `vm-deploy-windows.yml`,
`vm-shutdown.yml`, `vm-retire.yml` with the shared loader
`tasks/usecase-vms-load.yml` (downloads the use case through
`tasks/usecase-repository-download.yml`, loads its `aap-infra/*.yml`, picks
the VMs the catalog names, adds hypervisor and VMs in memory); new role
`libvirt_vm` (`tasks_from: shutdown` with the escalation, `tasks_from: retire`
with power off, undefine with metadata and NVRAM, disk and Windows stage
files, DHCP entries by MAC); `usecase-repository-download.yml` checks the use
case name against the catalog; `ansible.windows` 3.8.0 in
`collections/requirements.yml` (WinRM shutdown). The four job templates are
defined in the private repository's deployer tree (base content). Supersedes
the per-OS retire templates of the 2026-12-08 entry "Shared deploy and retire
job templates per OS".

Agent choices (not user decisions): one new generic role `libvirt_vm` for
shutdown and retire instead of task files in `rhel_vm`/`windows_vm` (the
escalation is OS-independent; the roles keep creating); catalog key
`vm_variables` with the kinds `rhel`, `windows` and `linux` (other Linux VMs
such as the Zabbix appliance: shutdown and retire only, never deployed by
`rhel_vm`); survey = use case (free text) + VM names or `all`,
`usecase_target_aap` templated to the AAP itself (the job reaches the
hypervisor it runs on); retire deletes `<name>-*` only for Windows VMs (for
others the pattern could hit another VM's files, e.g. zabbix-legacy for
zabbix); no separate DNS removal: the internal DNS name comes from the DHCP
entry, and no use case publishes per-VM public records; AAP inventory hosts
matched by name = VM name or `<name>.<internal domain>`, deleted through this
AAP's MCP token; guest-step failures shown and ignored (`ignore_errors`,
`ignore_unreachable`) because the next step works from the hypervisor; WinRM
user `Administrator` with the base image password; the deploy templates create
bare VMs only (no evaluation rearm, no guest setup). Alternatives considered:
per-project lists in AAP inventories (rejected: copies of the private
configuration); `ansible.builtin.raw` for the Windows shutdown (rejected:
certified `ansible.windows` exists and the production hub has 3.8.0).

Removed code: none in this repository; the replaced project jobs are removed
in AIOps, sniper patching, Windows patching and assistant team in the same
release. Verification and commit IDs: see the entries below this one when
recorded.

## Hypervisor deploy retires all instances first (0.20.0) — 2026-12-09 06:12 CET

User decision (Karoly Vegh, 2026-12-09 CET, in chat): "the hypervisor workflow
should retire all instances first in future" — yes.
Why: after the hardware reset of 2026-12-08 the reinstall erased the AAP VMs
v35 and v36, but they stayed in the live list, in DNS and in the vault,
because the reinstall does not retire; they were retired by hand on
2026-12-09 with Job 5728 (AutoDeploy - Instance retire).
Change: `playbooks/instance-retire.yml` accepts `retire_versions: all`, every
version in the deployment counter's live list (read as before). The workflow
"AutoDeploy - Hypervisor deploy" (private CaC) gets "AutoDeploy - Instance
retire" as its first node with extra data `retire_versions: all` (node extra
data answering the job template's survey, accepted by AAP when the job
template has a survey asking that variable); 10 Provider reinstall runs on its
success. Named versions keep the full behaviour.
Agent choice (explained to the user before implementation): in `all` mode the
hypervisor steps (snapshots, VM, DHCP reservation, vhost, certificate) are
skipped: the reinstall erases them, and a broken hypervisor must not block its
own reinstall. DNS A records, vault token blocks and live list entries are
removed as for named versions; an empty live list ends the run without a
change (also guards against an empty version pattern).
Tested inside the EE ee-proj-aap-cac:2.0.0: syntax check; sample counter data
(see README, instance retire tests). Not run against GitHub, GoDaddy or a host.
Production workflow 203 and job template 205 not yet changed (pending per-run
approval).

## 0.19.x verified live from bare metal (v37, v38), all rewritten use cases — 2026-12-09 04:00 CET

User-approved full test (Karoly Vegh, 2026-12-08 CET, approval card "Approve
all"; bead bead-wd-1lp9). All on the production AAP against hactar-ng, then
on the guest AAPs; no production object changed except the standing-approved
Inventory 10 variable sync. Times CET.
- Workflow job 5679 (AutoDeploy - Hypervisor deploy) 18:08-18:18: 5680 (10
  Provider reinstall) 8 min, 5683 (11), 5684 (12) ok; 5685 (13 RHEL convert)
  and rerun 5686 failed on lagging Rocky mirrors. Fix: Rocky repositories
  from one pinned mirror (0.19.2, `104b442`, private `180cc5f`, user
  decision). The rest as single job templates (a workflow relaunch would
  erase again): 5691 (13) 19:13-19:28, 5697 (14), 5698 (20) 4 min, 5699
  (21), 5700 (22 Images download) 19:37-19:47.
- Workflow job 5701 (AutoDeploy - AAP deploy) v37, 19:48-20:28, first pass:
  31 with the new role `rhel_vm` (RHEL 9.9, bundle copy-in) 6 min, 52
  (bundle 2.7-12.5) 25 min. The role's host name default was fixed before
  the run (0.19.1, `5585663`).
- Workflow job 5713 (AutoDeploy - AAP deploy) v38 for Active Directory,
  00:39-01:16: 5721 (60 AAP platform config) failed on a hub HTTP 503 right
  after the install (suspected transient); reruns 5722 (60) and 5723 (70)
  with `autodeploy_deployment_version: v38` ok by 01:26.
- v37: Job 2 (Deploy UseCases to AAP: CCNG, AIOps self-healing) 19 min;
  workflow 18 (AIOps - Deploy and test) 9 nodes ok 20:48-20:57; agent down:
  EDA Job 49 (AIOps - Run Claude analyse and fix) 282 s, 81 turns, about
  5.06 USD, launched Job 53 (AIOps - Deploy Zabbix Agent), alarm recovered.
- v37: Job 57 (Deploy UseCases to AAP: Disconnected Windows, role
  `windows_vm`) 11 min; workflow 63 (Disconnected Windows - Deploy and test,
  snapshots) stages 1-8 ok 21:18-00:34; proof: win2022 20348.169 ->
  20348.5020 (KB5082142), win2025 26100.1742 -> 26100.32690 (KB5082063),
  apps baseline -> upgrade.
- v38: Job 2 (Deploy UseCases to AAP: Active Directory) 25 min; Smoke Test
  Jobs 14, 16, 18 failed (the NZ executor's gateway memberships had not
  reached the controller; DK reader correct), Job 20 ok at 02:07 after a
  10 minute pause with no change: delayed gateway-to-controller claims sync
  on AAP 2.7-12.5 (suspected caching), no code change.
- v37: Job 124 (Deploy UseCases to AAP: RHEL sniper patching) 16 min;
  workflow 131 (RHEL sniper patching rhel9 - Deploy and test) 18 nodes ok
  02:27-03:24.
- v37: Job 156 (Deploy UseCases to AAP: Assistant team) failed in Job 159
  (infra): tasks delegated to localhost connected by SSH. Fix: nested run
  inventory with a local localhost (0.19.3, `c9802e2`); Job 161 ok
  03:40-03:53; Job 168 (Assistant Team - Functional Test) ok.
Tested VMs were shut down between use cases (job templates where they exist,
else `virsh shutdown` by ad hoc on hactar-ng). End state: aap27-v37 and
assistant-team running; aap27-v38, AIOps, Windows, win-ad and sniper VMs
off. v35 and v36 stay in the live list and DNS (not retired; their VMs went
with the reinstall).

## Nested infra run: localhost with local connection (0.19.3) — 2026-12-09 03:50 CET

Found in the full test (bead bead-wd-1lp9): v37 Job 159 (Deploy UseCase AAP
infra, Assistant team -> aap27-v37) failed in the nested run at the selinux
system role's "Get checksum" of `ac_agents_codex.cil`: "assistant-team ->
localhost: UNREACHABLE ... connect to host localhost port 22: Connection
refused". Cause (confirmed): the nested `ansible-playbook` got the host list
`--inventory localhost,` (entry of 2026-11-23); an explicitly listed
localhost has no local connection, unlike the implicit one, so every task
delegated to localhost from a remote host connects by SSH. The use cases
that passed before delegate nothing to localhost. Fix: the infra node writes
the one-line inventory `localhost ansible_connection=local` into its scratch
directory and passes that file. Reproduced and verified in the AutoDeploy EE
(ansible-core 2.20.10) with a play delegating `stat` to localhost: host list
unreachable, inventory file ok. Rerun: the failed deployer step.

## Rocky Linux repositories from one pinned mirror (0.19.2) — 2026-12-08 19:05 CET

User decision (Karoly Vegh, 2026-12-08 CET, in chat, relayed during the full
test bead bead-wd-1lp9): pin one Rocky mirror verified current for BaseOS and
AppStream instead of the mirrorlist, configured in the private CaC.
Problem: jobs 5685 and 5686 (13 AutoDeploy - RHEL convert, workflow job 5679
AutoDeploy - Hypervisor deploy) failed in "Update Rocky Linux to the latest
packages": "nothing provides python3 = 3.9.25-17.el9_9.1 needed by
python-unversioned-command-3.9.25-17.el9_9.1 from appstream". Cause (ad hoc
5687-5689 on hactar-ng, mirror indexes): the build was released upstream on
2026-12-08 04:31Z; the mirrorlist ordered mirror.rabisu.com (provider
network, the stale mirror of the 2026-12-03 entry) and ftp.fau.de first,
whose BaseOS lacked it, while AppStream came from a current mirror; fresh
metadata did not help. Change: new task file `tasks/rocky-mirror-pin.yml`
(`ansible.builtin.yum_repository`, one entry per repository of the CaC list
`host_rocky_repos`, baseurl from `host_rocky_mirror_baseurl`, no
mirrorlist), imported first in stage 12 (its system roles install firewalld
and the SELinux tools) and in stage 13 after the RHEL check. Private 0.19.2
`180cc5f` holds the values (RWTH Aachen mirror).
Verified: the task in the AutoDeploy EE against copies of the host's repo
files (sections rewritten with baseurl, other sections kept, second run
unchanged); syntax check of stage 13. Live: rerun of JT 198 in this test.

## Shared deploy and retire job templates per OS (decision, not implemented) — 2026-12-08 19:01 CET

User decisions (2026-12-08 CET, in chat): VM removal moves into the shared roles
too (RHEL: unregister from Red Hat if registered, then delete VM, disk and
DHCP entry; Windows: VM, disk, UEFI NVRAM and stage snapshot files
`<name>-*`), and AutoDeploy's base configuration creates four job templates on
every AAP, separate per OS like the roles: "AutoDeploy - Deploy RHEL VMs",
"AutoDeploy - Retire RHEL VMs", "AutoDeploy - Deploy Windows VMs",
"AutoDeploy - Retire Windows VMs" (rejected: one shared pair calling both
roles). They replace the projects' own destroy/retire jobs (AIOps
`destroy.yml`, sniper `vms-destroy.yml`, `windows-vms-destroy.yml`, assistant
team "Retire VM"). Fits the separate decision recorded in the private history
(AutoDeploy owns generic guest provisioning). Timing: built after the running
full test; until then the assistant team's own Retire also unregisters (user
decision). Status: decided, not implemented.

## rhel_vm: host name default evaluated only without fqdn (0.19.1) — 2026-12-08 18:35 CET

Found during the user-approved full test of hactar-ng (bead bead-wd-1lp9),
before stage 31 ran. Problem: `rhel_vm` set the host name with
`item.fqdn | default(item.name ~ '.' ~ rhel_vm_domain)`. Jinja evaluates a
filter argument before the filter, so a caller with `fqdn` in every entry and
no `rhel_vm_domain` (stage 31) fails with "'rhel_vm_domain' is undefined",
contrary to the role README ("required unless every entry has `fqdn`").
Confirmed in the AutoDeploy EE (ansible-core 2.20.10) with a one-task play.
Fix: inline `if ... is defined else ...`, which evaluates the domain branch
only when `fqdn` is missing; checked in the same EE for both cases.
Commit: see git log (this entry's commit).

## Shared RHEL and Windows VM roles implemented, AAP VM on RHEL 9.9 (0.19.0) — 2026-12-08 13:40 CET

User decisions (Karoly Vegh, 2026-12-08 CET, in chat; entries "Shared VM
roles: detailed decisions", "Shared Windows VM role", "Shared VM role
narrowed to RHEL guests", private "Address plan per project"), implemented
by an agent, committed locally, not pushed, not run:
- Role `rhel_vm` (`playbooks/roles/rhel_vm/`, on the hypervisor): for each VM
  of the caller's list that is not defined: DHCP host entry
  (`community.libvirt.virt_net` `modify`), image copy (default
  `/opt/images/rhel-9.9-x86_64-kvm.qcow2`, per-VM `image`) to
  `<vm_dir>/<name>.qcow2`, `qemu-img resize`, `virt-customize` (user, keys,
  sudoers, machine-id, `subscription-manager clean`, cloud-init removed,
  relabel), `virt_install`. Entry point `setup` (second play, group
  `rhel_vm_created`) for VMs created in this run only: rhc, root growth,
  `dnf` update, reboot only if `dnf needs-restarting -r` says so; per-VM
  `register: false` skips registration and update. Exposes fact and group
  `rhel_vm_created`.
- Role `windows_vm`: skip existing VMs; DHCP entries per NIC; `qemu-img
  convert -S 4k` full sparse copy (no overlay); `community.libvirt.virt_install`
  with q35, SATA, e1000e, VNC on 127.0.0.1, UEFI per entry, 1..n NICs; waits
  for a WinRM login; exposes fact and group `windows_vm_created`. AD's NIC
  check dropped, activation unchanged.
- `usecase-aap-infra.yml`: the nested use case run gets `ANSIBLE_ROLES_PATH`
  = this checkout's `playbooks/roles` (then AAP's own roles path).
- AAP VM (option A): stage 31 calls `rhel_vm` with the allocated MAC/address
  (allocation from `net_internal.aap_address_range` kept in the stage), so
  registration, root growth and update run once at creation; stage 40 loses
  registration, update (import of stage 14) and root growth, and gains the
  installer account (user, sudoers, linger) the golden image provided;
  stage 52 unpacks the setup bundle 2.7-12.5. Stage 14's `rhel_update_hosts`
  override and the network template's fixed reservations and DNS hosts are
  removed as dead code; the pre-0.15.0 reservation adoption and the
  DHCP-only VM check of stage 31 are removed.
Why: one VM implementation instead of copies in four projects and stage 31
(analysis `~/claude-wd/vm-roles-analysis/00-overview.md`); no golden image to
maintain; setup only at creation, a newer patch level means a rebuild.
Agent choices:
- The bundle reaches the VM by `virt-customize --copy-in` at creation (role
  key `copy_in`), not by `ansible.builtin.copy` in stage 52: the bundle is on
  the hypervisor, and `copy` would move 4.7 GB through the execution
  environment; stage 52 only unpacks (`unarchive remote_src`).
- The roles rely on the caller for connection variables (`add_host`); the RHEL
  role sets only `ansible_host` = `ip` and the host variable `rhel_vm`.
- DHCP entries are written only for new VMs (existing VMs keep their entries
  until rebuilt, matching "address changes take effect when the VMs are
  rebuilt").
- Root growth only when `disk_size` is set, device from the mount facts (no
  `rhel_vm_root` parameter); OS type `rhel9.0` and autostart fixed in the
  RHEL role; Windows VMs not autostarted (as today); NIC `ip` optional.
- `windows_vm` uses `community.libvirt.virt_install` instead of raw
  `virt-install`: 2.4.0 covers `boot: uefi`, `machine`, disk `bus`, NIC
  `model`, `graphics listen` (command line rendered locally from the module's
  builder, equal to the projects' argv).
- Stage 40: installer account kept as `aap_service` with
  `community.general.sudoers`; `loginctl enable-linger` added (the installer
  runs through become_user without a login session); `acl` and `passt` added
  to `vm_packages` (private).
- JT 31 gets the credential "AutoDeploy - Red Hat Subscription", JT 40 drops
  it (private).
Verified: YAML load of all changed files; `ansible-playbook --syntax-check`
in the AutoDeploy EE (ansible-core 2.20.10) for stages 14, 20, 22, 31, 40,
52, retire, the deployer infra node and a static import of both roles;
Jinja expressions of the roles evaluated in the EE with sample lists (new-VM
selection, copy_in arguments, NIC list, DHCP loop, root device split); the
virt-install command lines rendered by community.libvirt 2.4.0's builder;
network template rendered with the new private values. ansible-lint not run
(not functional on the workstation).
Not tested (full hardware reset test planned by the user): every role and
stage step on libvirt; free space for the 4.7 GB copy-in in the 9.9 image's
root filesystem before growth (about 8 GiB expected); bundle top directory
name `...-bundle-2.7-12.5-x86_64`; root partition layout of the 9.9 image;
installer on the plain image (linger, firewalld, podman/passt); WinRM wait
by delegation; `virt_install state: absent` deleting `<name>.qcow2` in the
retire job (the module deletes the domain's volumes by path, as before).
The use case callers (AIOps, sniper, Windows patching, AD, assistant team)
are not switched yet; existing AAP VMs (v35, v36) cannot rerun stage 52
with the new `aap_installer_dir` (no bundle copied in).

## Shared VM roles: detailed decisions (not implemented) — 2026-12-08 13:22 CET

User decisions (2026-12-08 CET, in chat), based on the agent analysis
`~/claude-wd/vm-roles-analysis/00-overview.md` (local, not in Git):
- Roles come from this repository's main branch; no pinning or version
  mechanism (all use case catalog refs are `main`); role changes land together
  with the use case adjustments.
- VM setup (Red Hat registration, root disk growth, package update with reboot
  if needed) runs only for VMs created in the same run, detected by the
  existence check; no stored flag; a newer patch level means rebuilding the VM.
  Exceptions as values: sniper demo clients never registered or updated (RHEL
  9.4); the Satellite is updated only at creation (afterwards only through
  `satellite-maintain`), so the separate update in sniper's
  `satellite-prepare.yml` goes away. AIOps guests are now updated at creation.
- Disk files are named `<VM name>.qcow2` in both roles; the projects' destroy
  jobs follow in the same release.
- Windows role: waits for a successful WinRM login; AD's NIC check of existing
  VMs is dropped.
- The AAP VM (stage 31) moves to the RHEL role with the RHEL 9.9 image and the
  new installer bundle 2.7-12.5 (Drive `aap-backups/2026-12-08/installers/`) in
  the same round (option A), replacing the golden image; stage 52 copies and
  unpacks the bundle.
Removal (destroy/retire) stays in each project.

## Shared Windows VM role for all Windows VMs (decision, not implemented) — 2026-12-08 12:43 CET

User decision (2026-12-08 CET, in chat): all Windows VMs (disconnected Windows
patching and Active Directory) are created by one shared "Windows VM" role in
this repository, next to the RHEL VM role, instead of the two current copies
(`disconnected-windows-patching/playbooks/aap-infra.yml:277-340`,
`AAP-ActiveDirectory/playbooks/aap-infra.yml:177-237`): full sparse copy of
the image (no thin overlay, user prefers the cost at install time over
copy-on-write at runtime), virt-install with UEFI and OS type, wait for WinRM;
image, VM count, MAC, memory, disk and network are parameters from each
project's private configuration. Project steps after creation (evaluation
rearm, domain setup) stay in the projects. Windows activation stays as it is
(evaluation with rearm; no research on pre-activated images, user decision).
Status: decided, not implemented.

## Shared VM role narrowed to RHEL guests (decision, not implemented) — 2026-12-08 12:31 CET

User decision (2026-12-08 CET, in chat), supersedes "Shared VM role covers all
images" of the same day: the shared role builds RHEL guests only (AIOps TRA and
testserver1, sniper Satellite and clients with their image as a parameter, the
assistant team VM; the AAP VM possibly later). Reason (agent analysis of the
code): AIOps `aap-infra.yml:153-290`, sniper `aap-infra.yml:123-266` and stage
31 `31-aap-vm-create.yml:90-177` use the same steps (DHCP entry, resize,
virt-customize, virt_install, wait, rhc), while Windows and AD differ (raw
virt-install, UEFI, WinRM; `aap-infra.yml:277-340` and AD `:177-237`), so one
role for all would mainly add switches. Windows and AD keep their own code for
now; the Zabbix appliance gets its own playbook in AIOps. Status: decided, not
implemented.

## Target AAP as free text, checked against the current vault (0.18.0) — 2026-12-08 12:19 CET

User decision (2026-12-08 CET, in chat, option A of three): the deployer
survey's "Target AAP" was a fixed list rendered at the base configuration run
(stage 70), so later AAPs were missing and retired ones stayed. Now it is a
free-text field; the shared download step of every use case workflow asserts
the name against `vaulted_aap_instance_tokens` right after loading the vault
and lists the available AAPs when it is unknown (nothing has changed yet at
that point). Rejected: refreshing the list on every AAP from stage 60 and
retire (cross-AAP writes, fails on stopped AAPs); re-running stage 70 by hand.
Agent choice: the check sits in the workflow step, not in the launcher job,
because the launcher has no access to the private repository (no extra
credentials). Existing AAPs keep the old list until stage 70 runs again there.

## Token store as marked blocks in the inline-vault file (0.17.0) — 2026-12-08 09:52 CET

User decisions (Karoly Vegh, in chat, 2026-12-08 CET): the AutoDeploy vault
file in the private repository becomes plain YAML with inline `!vault` values
(private 0.17.0, same format as RHEL-sniperpatching and Disconnected Windows
since today), and the two playbooks that write AAP instance tokens stop
decrypting and re-encrypting the whole file: they insert or remove the
encrypted token lines with `ansible.builtin.blockinfile`; no helpers, native
modules only, no overengineering.
Change: `60-aap-platform-config.yml` keeps the GitHub contents API GET and the
blob-SHA guarded PUT; in between it writes the downloaded file into a job-local
`ansible.builtin.tempfile`, encrypts each token with the `ansible.builtin.vault`
filter (vault ID `cac`, password `vaulted_cac_vault_password | string`),
makes sure the bare key line `vaulted_aap_instance_tokens:` exists
(`lineinfile`; also turns a former `{}` into the bare key), inserts the block
`# BEGIN/END tokens of <vm_name>` after that line (`insertafter`), reads the
copy with `slurp` and PUTs it. `instance-retire.yml` removes each retired
AAP's block by its marker (`state: absent`) and writes only if a block was
removed. Readers keep `vaulted_aap_instance_tokens[vm_name].hub/.mcp`; the two
membership checks now use `default({}, true)` because a key line without
blocks loads as null. Every task carrying secrets keeps `no_log: true`.
Why: the whole-file round trip (`unvault | from_yaml | combine | to_nice_yaml |
vault`) dropped comments and ruled out `!unsafe` and inline vault values.
Alternatives rejected: a separate token file (option A, more files and loader
changes for one mapping); keeping the whole-file round trip (loses comments,
needs a whole-file vault).
Agent choices: the encrypted lines are built in a `set_fact` before
`blockinfile`, so rerunning the insert with the same fact is a no-op (the
`vault` filter salts every call); a missing key line is appended at the end of
the file; marker indented by two spaces under the key; the temporary copy is
not deleted (it holds only encrypted values and goes away with the EE);
`| string` is required on ansible-core 2.16, where an inline vault value is
not a string for the `vault` filter (2.20 accepts both).
Verified locally, no GitHub and no AAP: the tasks were extracted from the
playbooks into a throwaway play and run on sample files (key missing, `{}`,
existing marked block) on ansible-core 2.16.19 (local) and 2.20.10 (AutoDeploy
EE): insert changed, second lineinfile and blockinfile unchanged, the result
loads with the vault secret with the expected structure, retire removes only
that block (second run unchanged; the file with an existing block is
byte-identical to the original afterwards). Removing `aap27-v36` from a copy
of the converted private file left exactly `aap27-v35` and all 24 keys.
Not tested: stage 60 and the instance retire job against GitHub; they run at
the next AAP deploy or retire (the user tests later).
Commit `c8f038f`, pushed right after private 0.17.0 `ebce30e`: the new
tasks cannot edit the old whole-file vault and the old tasks cannot read the
new file, so both landed back-to-back with no AAP run in between.

## 2026-12-08 — AutoDeployer owns generic guest provisioning

Recorded 2026-12-08 09:24:03 CET; the exact user-message time is unavailable. The user
explicitly approved this ownership boundary in the current discussion.

- Decision: the CCNG deployer installs the application into an existing VM and
  never provisions its own VM. Both demo automation and development guests use
  a generic VM-deployment capability owned by AutoDeploy.
- Base configuration provides and registers the callable AAP provisioning job;
  it does not automatically create the demo or development guests. Callers
  request provisioning separately, before guest setup and application install.
- Responsibility: AutoDeploy owns VM provisioning, existing setup/project
  repositories own application-specific and development setup, and CCNG owns application
  installation. AutoDeploy owns registration of the reusable provisioning job
  and the VM-provisioning implementation. The current base configuration does
  not yet register that generic guest job.
- Reason and tradeoff: one generic provisioning capability serves both guest
  roles without duplicating VM lifecycle logic in the application installer;
  callers must arrange the VM prerequisite before deploying the application.
  This supersedes any interpretation that CCNG should create its own VM.
- Preserved decisions: separate local agent backends, private browser origins
  and approved resource choices in protected inputs. CloudCLI remains until
  clean CCNG redeployment on a new demo VM and successful AIOps demo
  functionality testing with it; existing code/runtime stay until both hold.
  No endpoint, host value, credential or permission is changed.
- Status: approved requirements only. Generic-job registration and integration,
  implementation testing and deployment remain pending. No runtime
  implementation commit exists for this decision; no code or runtime change is
  implied by this documentation record.

## Shared VM role covers all images, with project-specific parameters (decision) — 2026-12-08 09:19 CET

User decision (2026-12-08 CET, in chat), resolves the open point below: the
shared VM role builds all VMs (RHEL 9.9, Windows guests, Zabbix appliance);
RHEL-only steps run only for RHEL. Requirement: every VM-specific setting the
current project playbooks apply (for example firmware/UEFI, OS info, MAC and
DHCP reservation, disk size, CPU/memory, network, snapshots) must be available
as a role parameter and set from the project's private configuration, so no
behaviour is lost. Before implementing, the settings of the AIOps, Windows, AD
and sniper VM code are inventoried. Status: decided, not implemented.

## Shared VM role replaces all own VM deployments (decision, not implemented) — 2026-12-08 09:18 CET

User decision (2026-12-08 CET, in chat), extends the entry below: the shared
VM role also eliminates every project's own VM-deployment playbooks and job
templates (for example the VM parts of the AIOps and sniper `aap-infra`
playbooks and the assistant team's "Generic Linux VM Deployment" and "Deploy
AIOps Linux Demo VM"). Open: whether non-RHEL VMs (Windows guests, Zabbix
appliance) also go through the shared role or stay exceptions. Status: decided,
not implemented.

## Standard RHEL VM deployment as one shared role (decision, not implemented) — 2026-12-08 09:17 CET

User decisions (2026-12-08 CET, in chat, WF6 assistant team review): all use
cases build their RHEL VMs the same standard way, from the RHEL 9.9 KVM image,
updated at install. Exceptions so far: the AAP VM (golden image with installer,
may be separated later) and the sniper demo clients (RHEL 9.4). Implementation
choice (option A of two): one shared VM role in this public repository (copy
image, register with Red Hat, update, start), used by the use cases' `aap-infra`
playbooks, which the deployer already runs with this repository checked out;
each use case only lists its VMs in its private configuration. Rejected:
option B, a copy of the VM code in every use case (AIOps 543 and sniper 313
lines today). Tradeoff: use cases depend on this repository's version; AIOps
and sniper patching are to be switched over. Status: decided, not implemented.

## Production AAP stays as the reference — 2026-12-08 06:23 CET

User decision (2026-12-08 CET, in chat): production AAP stays as it is,
including its older objects that still use the archived repository
`kvegh/aap_autodeploy_configascode` (for example Job template 80 "Deploy AAP
Autodeploy Configascode CaC" and Inventory 8 "AAP AutoDeploy - Rebuild
Hypervisor"). It serves as the functional reference; the goal is to be able to
rebuild its functionality from scratch with AutoDeploy and the use case
repositories. No cleanup of production objects is planned.

## Old repository archived, umbrella points here — 2026-12-08 06:21 CET

User decision (2026-12-08 CET, in chat): the replaced repository
`kvegh/aap_autodeploy_configascode` is archived on GitHub (read-only, history
kept); the umbrella AAP-advanced-features uses this repository as its AutoDeploy
submodule (umbrella `666bbd0`). Documentation only, no version change.

## AutoDeploy prefix naming, NGNG suffixes removed (0.16.0) — 2026-12-08 ~05:35 CET

User decisions (Karoly Vegh, in chat, 2026-12-07 evening CET): remove every
NGNG / NG-NG / "hactar-ng" suffix-style object name and give all AutoDeploy
AAP objects an "AutoDeploy" prefix; "try not to break anything, but don't
overengineer; we test later". Why: the NG/NGNG suffixes are leftovers of the
parallel rebuild next to the old implementation; sensible names with one
common prefix, and labels where AAP allows them.
Naming scheme (README Parts, TLDR): stage job templates `PS AutoDeploy -
<what>` (for example "30 AutoDeploy - Deployment version"), other job
templates and workflows `AutoDeploy - <what>` ("AutoDeploy - CaC apply",
"AutoDeploy - Instance retire", "AutoDeploy - Hypervisor deploy",
"AutoDeploy - AAP deploy"), inventory and project "AutoDeploy", credentials
"AutoDeploy - <what>" ("AutoDeploy - CaC repository", "AutoDeploy -
Hypervisor SSH", "AutoDeploy - AAP API", ...). Job templates, workflows and
the inventory carry the new label `autodeploy_aap`; AAP has no labels for
projects and credentials. Change (`36ffa83`): docs and playbook comments
only; the objects themselves are defined in the private CaC (private 0.15.0,
which also renames the vault keys atomically, without transition keys).
Agent choices (approved by the user): the credential names "AutoDeploy - CaC
repository" and "AutoDeploy - Hypervisor SSH". Agent choice: the README's
17 November 2026 test record now names the job template by function ("the
deployment version job template, then number 01") instead of its old name.
Alternatives: an "AAP AutoDeploy" prefix (rejected by the user for now);
dual vault keys for a transition (rejected as overengineering).
Status: prepared locally, not pushed and not applied live; the live rename
of the production and v35 objects needs the user's per-run approval, then
push. Real host names and DNS labels ("hactar-ng") are configuration and
unchanged.

## fail2ban default ban port limited to the web ports (0.15.1) — 2026-12-07 ~13:05 CET

User decision (2026-12-07 ~12:55 CET): nginx fail2ban jails must ban only
HTTP/HTTPS, in both hactarconfig and this hypervisor setup, in CaC style.
Trigger: on the production hypervisor an nginx jail without its own port
inherited fail2ban's built-in all-ports default; a ban of the user's own
address for unknown-Host requests blocked SSH as well for an hour and
survived a reboot. Change: the CaC's `host_fail2ban_jails.DEFAULT.port` is
now the web edge's HTTP and HTTPS ports (private 0.13.0, `7bbc2fc`), so any
use-case jail without its own port bans only those; the sshd jail keeps its
own port. Docs: README and `09-web-edge.yml` header (`76f56d4`). Agent
choice: set the default once in the DEFAULT section instead of a port per
use-case jail (AutoDeploy defines no nginx jails itself; use cases add
them). Verified by a local render of the jail template. Not applied to
hactar-ng (no web edge stage run).

## sshd non-local bind confirmed for the hypervisor setup — 2026-12-07 ~12:45 CET

User decision: the boot-order fix for sshd's internal bridge listener belongs
in both hactarconfig and this repository's hypervisor setup. No code change
here: `playbooks/12-hypervisor-access-bootstrap.yml` already sets
`net.ipv4.ip_nonlocal_bind = 1` in `/etc/sysctl.d/80-sshd-nonlocal-bind.conf`
before sshd binds its listeners. Trigger: after a reboot of the production
hypervisor (managed by hactarconfig, which lacked the setting) sshd failed
to bind the bridge address and internal SSH was refused. hactarconfig now
uses the same setting and file (private repository, commit `8218f73`).

## 0.15.0 verified live from bare metal (v35, v36) — 2026-12-05 19:40 CET

User request (2026-12-05 CET, bead bead-wd-0gnz.59): complete end-to-end test. No decision and no code change; recorded as evidence. All on the production AAP against hactar-ng at `6507bf8`, every job on its first attempt:
- Job 5610 (AutoDeploy-NGNG Instance retire, v34): VM, reservation, vhost, certificate, DNS and live-list entry removed (private counter `9d63bb7`), 92 s.
- Workflow job 5613 (AutoDeploy-NGNG Hypervisor deploy), 11:27-12:05 CET: first clean run of the whole workflow (the 2026-12-03 run needed reruns after the convert2rhel fix).
- Workflow jobs 5624 (v35, 41 min) and 5634 (v36, 44 min) (AutoDeploy-NGNG AAP deploy): stage 31 gave each AAP VM its own reservation from `net_internal.aap_address_range`; no job wrote into Inventory 10 (bead bead-wd-0gnz.50 verified).
- Use cases through the deployer on v35 (CCNG, AIOps self-healing, Disconnected Windows) and v36 (Active Directory, its own guest AAP): all functional tests passed (AIOps workflow and agent-down scenario, Windows stages 1-8 with patching proof, AD smoke test); details in bead bead-wd-0gnz.59 and the use case histories.
Observed, not changed: production job template "AutoDeploy-NGNG Instance retire" still carries the credential "AAP API-NGNG" that the CaC removed in 0.10.0 (CaC apply needs the user's approval).

## Fixed address per AAP VM from a DHCP reservation (0.15.0) — 2026-12-04 18:58 CET

User decision (2026-12-04 CET): every AAP VM gets a fixed address through a libvirt DHCP reservation, not only the main AAP; no AAP depends on a DHCP lease. Range `net_internal.aap_address_range` .125–.134 (user confirmed; the first AAP keeps .125), DHCP pool moved from .100–.199 to .200–.254 (private CaC `f782155`, effective at the next network definition, i.e. hypervisor reinstall; user: no live change of the running network). Implementation `52969e4`.
- Stage 31 reads the running network (`virt_net get_xml`, `community.general.xml`) and adds the reservation with `community.libvirt.virt_net` `command: modify` (live and persistent, matched by MAC) before the VM exists: name `vm_name`, the lowest range address no reservation holds, MAC `52:54:00` + `community.general.random_mac` seeded with hypervisor and `vm_name` (agent choice: deterministic, so a rerun after a partial failure reuses the reservation). Leases are not checked (agent choice): the range is outside the new pool.
- Adoption (agent choice): for a defined VM the reservation is found by the VM's MAC and named `vm_name`, keeping its address, so the pre-0.15.0 main AAP entry (`aap`, on hactar-ng already `aap27-v34`) needs no change; a defined VM without a reservation (DHCP-only AAP of an older version) stops the run with "retire and recreate".
- `tasks/aap-vm-host-add.yml` reads the reservation by name; the lease read and `vm_address_retries` are gone; `aap_main_deployment_version` is no longer used by any playbook (removal proposed to the user, kept in the CaC).
- Instance retire deletes the reservation with `virsh net-update <network> delete ip-dhcp-host "<host name='vm_name'/>" --live --config`. Stated gap: `virt_net` `modify` only adds or changes host entries (checked in community.libvirt 2.4.0 source), no module deletes one.
- The split DNS clean-up task of 0.14.0 is dropped: the main chat removed both NetworkManager files on hactar-ng by hand (ad hoc 5604), and no other host ever ran 0.11.0–0.13.0.
- Checked: syntax check in `localhost/aap-autodeploy-ee-v1:1.0.0` with community.libvirt 2.4.0 / community.general 13.5.0 / ansible.posix 2.2.2 (31, 40, 52, retire, hypervisor setup); ansible-lint 26.11.1 production profile: no findings besides the known syntax-check of 40/52 without `autodeploy_deployment_version`; the selection logic run offline against sample network XML (v34 defined -> .125; new VM -> .126; fresh host -> .125; adopt `aap` -> .125; defined VM without reservation -> stop). Not run live yet.

## Hypervisor split DNS withdrawn, AAP VMs by address again (0.14.0) — 2026-12-04 18:47 CET

User decision (2026-12-04 CET, bead bead-wd-0gnz.57): the split DNS decision of 16:51 is reversed. AAP VMs are reached by address again (0.10.0 behaviour); NetworkManager's dnsmasq configuration leaves the hypervisor; the internal network 192.168.42.0/24 and its reservations stay. Why: a guest AAP whose DHCP name expired would make `nginx -t` fail and nginx stop reloading or starting for all sites; addresses avoid that. Implementation `39eb5cd`: functional revert of `d1b71f0` (lease/reservation address derivation, nginx upstream and `/etc/hosts` by address, FQDN as VM host name, no live reservation modify, README split DNS section removed) plus an idempotent clean-up of `/etc/NetworkManager/conf.d/dns-dnsmasq.conf` and `/etc/NetworkManager/dnsmasq.d/internal-domain.conf` with a NetworkManager reload (dropped again in 0.15.0). Main AAP reservation name: back to the CaC entry `aap` (nothing depended on `aap27-v34`; checked AutoDeploy, its CaC, AIOps rewrite and the use case repos); superseded in 0.15.0 by one reservation per AAP VM named `vm_name`. AIOps: no code depends on the hypervisor resolving `*.demo.internal` (its vhost upstreams and SSH targets are addresses); only its TODO.md/history wait for split DNS.

## Use case deployer: one CoP dispatch call with the default list per step (0.13.0) — 2026-12-04 17:56 CET

User decision (2026-12-04 CET): the use case deployer uses the CoP way. Each step (`usecase-aap-infra.yml` hub part, `usecase-aap-config.yml`, `usecase-aap-content.yml`) makes one `infra.aap_configuration.dispatch` call with the role's default object list; the sync waits are `aap_configuration_async_retries: 300` and `aap_configuration_async_delay: 5` (1500 s) as extra variables of the deployer job templates in the private CaC (`38bde33`, v0.10.0). Why: the explicit per-step lists, the hand-made hub sync and project update tasks and the 30 s project poll interval were workarounds for the CoP wait (50 polls of 1 s, about 50 s), which is configurable; the lists also silently skipped object types they did not name (inventory sources, fixed only in 0.12.0). Implementation `0752ef2`.
- Removed: the role lists of all three playbooks, the hub collection and EE repository sync tasks (infra, content), the project update task (content), `controller_configuration_projects_async_delay: 30` and the `module_defaults` only those tasks used.
- Kept: one `filetree_read` per step (config reads `aap-config/`, infra and content read `aap-content/`); the infra node's hub dispatch before its collection install (the install reads from the target hub, so the use case collections must be synced first), with the default hub list `hub_configuration_dispatcher_roles` because the full list would apply the controller and EDA objects before the infra playbook.
- Agent choice (harm in the default order): the default list runs `gateway_role_team_assignments` with the gateway objects, before the projects, inventories, credentials and job templates they refer to (Active Directory); the content playbook excludes it from the dispatch call and includes the role right after. `controller_job_launch`/`controller_workflow_launch` run only with `controller_launch_jobs`/`controller_workflow_launch_jobs`, which no use case tree defines (checked AIOps, Windows, AD, CCNG, sniper, assistant, orchestrator). New in the content step: `controller_inventory_source_update` (default list) updates each inventory source once.
- Use case projects: `update_project: true` (Windows and AD also `wait: true` instead of false), so a rerun re-syncs them before the job templates.
- Open (data, not changed here): the use case hub collection repositories (AIOps, Windows, AD) set `sync: false` from the time the playbooks synced them, so the CoP sync role skips them; sniper's EE repositories need `sync: true` and `hub_ee_repository_sync` defined. The CoP async job limit (`aap_configuration_async_timeout`, default 1000 s; projects fixed 1000 s) caps each sync below the 1500 s poll window.
- Checked: YAML parse; syntax check in `localhost/aap-autodeploy-ee-v1:1.0.0` with infra.aap_configuration 4.11.1 (the project's pinned version; its dispatch order equals 4.10.0 for these roles except `gateway_role_definitions` first), infra.aap_configuration_extended 4.13.1, ansible.controller 4.8.11; ansible-lint 26.11.1 production profile, no findings.

## Use case deployer applies inventory sources — 2026-12-04 17:39 CET

Follows the user decision of 2026-12-04 (inventory values from Git-sourced inventories). The deployer's content step passes an explicit list of object types to `infra.aap_configuration.dispatch`; `controller_inventory_sources` was missing, so a use case's Git-sourced inventory (first: AIOps) would have stayed empty. Added at the start of the third step (after the projects are synced, before the job templates). Commit `25288d5` (v0.12.0). Checked: YAML parse; full syntax check needs ansible.controller, which is only installed at job runtime.

## Hypervisor split DNS and AAP VMs by internal name implemented (0.11.0) — 2026-12-04 17:22 CET

User-approved change (2026-12-04 CET, bead bead-wd-0gnz.57), implementing the
decision "Hypervisor split DNS with NetworkManager + dnsmasq" below.
Implementation commit: `d1b71f0` (private CaC `8656f3f`).
- Split DNS in the libvirt network stage (`hypervisor/05-libvirt-networks.yml`),
  following the RHEL 9 procedure "Using dnsmasq in NetworkManager to send DNS
  requests for a specific domain to a selected DNS server": `dns=dnsmasq` in
  `[main]`, NetworkManager reload, `server=/<net_internal.domain>/<net_internal.address>`
  in `/etc/NetworkManager/dnsmasq.d/`. Agent choices: the setting is a conf.d
  drop-in (`dns-dnsmasq.conf`) instead of an edit of `NetworkManager.conf`
  (user brief named conf.d; equivalent per NetworkManager.conf(5)); the
  procedure was not readable online at implementation time (docs.redhat.com
  answered 403 to automated fetches), steps taken from its search excerpts;
  `dnsmasq` added to the CaC base packages (already installed as a libvirt
  dependency). Stated gap: no system role sets NetworkManager's `[main]`
  options (the network role manages connection profiles), so
  `ansible.builtin.copy`.
- Unique internal names: the main AAP's reservation is named after its
  `vm_name` (`aap27-v34`, CaC template on `aap_main_deployment_version`), same
  MAC and address; stage 31 finds it by `vm_name`. Every other AAP VM gets the
  short `vm_name` as host name (virt-customize), sends it with its DHCP
  request and is registered by libvirt's dnsmasq. The public FQDN stays
  `aap27.vXY.<zone>`. The stage applies the CaC reservations to the running
  network (`virt_net` `command: modify`, matched by MAC), so the rename needs
  no network restart.
- By name instead of address: `tasks/aap-vm-host-add.yml` sets
  `ansible_host: <vm_name>.<domain>`; the lease read and
  `vm_address_retries` are removed (agent choice: stage 31's
  `wait_for_connection` already waits until the name resolves and SSH
  answers). nginx resolves a static `proxy_pass` host name with the system
  resolver when it loads its configuration, so the vhost upstream is the name.
  `/etc/hosts` on the VM needs an address: agent choice, the VM's own
  `default_ipv4` from a network-only fact gathering.
Open (agent finding, not decided): a DHCP-only AAP VM whose lease expired
(off for more than 1 hour) has no name in dnsmasq; then `nginx -t` fails for
the whole configuration, so nginx neither reloads nor starts until the VM is
back. Also open: nginx at boot needs libvirt's network up for the main AAP's
name. Inventory 10 still holds the reservation name `aap` until the CaC is
applied (or the inventory becomes Git-sourced).

Live on hactar-ng (2026-12-04 CET): project 193 synced to `06c3d1c`
(update 5598); job 5599 (JT 200, extra variable `net_internal` = the CaC value
with the rendered name `aap27-v34`, because Inventory 10 is not reapplied in
this run) changed the reservation, both NetworkManager files and reloaded
NetworkManager; job 5602 rerun: changed=0. Ad hoc 5601: `/etc/resolv.conf`
has only `nameserver 127.0.0.1`, NetworkManager's dnsmasq listens on
127.0.0.1:53, `getent hosts aap27-v34.demo.internal` -> 192.168.42.125, the
old `aap.demo.internal` no longer resolves, `www.redhat.com` resolves, v34's
lease stays 192.168.42.125 (now hostname `aap27-v34`), `nginx -t` ok.

## Hypervisor split DNS with NetworkManager + dnsmasq (decided, not implemented) — 2026-12-04 16:51 CET

User decision (2026-12-04 16:51 CET): the hypervisor resolves the internal libvirt names
through split DNS: NetworkManager's dnsmasq plugin (`dns=dnsmasq`) with
`server=/demo.internal/192.168.42.1`; all other names keep using the normal
resolvers. Goal: VMs, including the AAP VMs, are reached by internal DNS name
instead of addresses. Each AAP needs a unique internal name (for example
`aap27-vXY`).

Why: checked live on the test hypervisor (ad hoc commands 5595, 5596): its
`/etc/resolv.conf` lists only the provider's resolvers, so `*.demo.internal`
does not resolve there although libvirt's dnsmasq answers it directly
(`aap.demo.internal` -> the main AAP); the main AAP is registered as `aap`,
not by version; DHCP leases last 1 hour (dnsmasq default).

Alternatives: keep addresses (agent choice in 0.10.0: reservation address or
DHCP lease read at run time; works without changes), `/etc/hosts` entries
(names, but entries for DHCP AAPs can go stale), systemd-resolved (to the
agent's knowledge only a Technology Preview in RHEL 9; to verify). Chosen:
NetworkManager + dnsmasq, supported and already installed. Exact RHEL 9 doc
procedure to be checked at implementation.

## Inventory 10 holds only Git values: connection values derived, not written — 2026-12-04 12:05 CET

User decision (2026-12-04 11:55 CET, bead bead-wd-0gnz.50; design approved
by the user): AutoDeploy jobs no longer write into the AAP inventory
AutoDeploy-NGNG (production Inventory 10). Why: prerequisite for the
Git-sourced inventory with "update on launch" (entry "How CaC values reach
AAP" below); AAP replaces such an inventory from Git before every job, so
job-written state would be lost, and a full CaC apply already reset it
(`ansible.controller.host` replaces the whole variables field). Replaces the
job-written state of the stages 10, 12 and 31.
Writers removed (file:line before the change, v0.9.1):
- `10-provider-reinstall.yml:79-88` removed `ansible_port` from the
  hypervisor's host (`ansible.controller.host`).
- `12-hypervisor-access-bootstrap.yml:215-226` recorded `ansible_port` on it.
- `31-aap-vm-create.yml:149-155` created/updated host `vm_name` with
  `ansible_host` and `vm_connection`.
- `instance-retire.yml:173-192` deleted the retired versions' hosts.
Readers adapted: the VM plays of `40-aap-vm-os-config.yml` and
`52-aap-install.yml` (`hosts: aap*-<version>`), `tasks/vm-cold-snapshot.yml:48`
(`delegate_to: vm_name`), `40-aap-vm-os-config.yml:101` (`ansible_host` into
`/etc/hosts`), `templates/aap-vhost.conf.j2:30,34`
(`hostvars[vm_name].ansible_host` as nginx upstream); every hypervisor stage
read the written `ansible_port`. Not affected: 30 (counter in Git), 60, 70
and the use case deployer (AAP API by public URL, `localhost` only).
Change (`8076d5c`, v0.10.0; private `50a2002`, v0.8.0):
- Port: the CaC host hactar-ng sets `ansible_port: {{ host_ssh_port }}`.
  12 sets `ansible_port` from the new CaC value `host_bootstrap_port` (22)
  next to `ansible_user` in its play vars and switches itself as before.
  10 runs on localhost only and needed nothing.
- AAP VMs: new `tasks/aap-vm-host-add.yml`, imported by 31, 40 and 52 on the
  hypervisor before anything targets the VM: address = reservation `aap`
  for the main AAP, else the VM's libvirt DHCP lease (the same sources 31
  used), then `add_host` with `vm_connection`. `/etc/hosts` and the nginx
  upstream use that address.
- The retire job no longer touches the inventory; 10, 12, 31 and the retire
  job no longer get the AAP API credential; `aap_inventory_name` and
  `aap_inventory_host_name` left the CaC.
Agent choices (labelled; review welcome):
- Address instead of the approved internal DNS name `<vm_name>.<domain>`.
  Why (code analysis, not verified live): the SSH jump (`ProxyCommand ssh -W`
  in `vm_connection`) and nginx resolve on the hypervisor; no stage points
  the hypervisor's resolver at libvirt's dnsmasq (`net-internal.xml.j2:14`
  only sets the domain, localOnly); and nothing registers `vm_name` in
  dnsmasq: the reservation is named `aap` (CaC), a DHCP-only VM sends the
  host name of its FQDN `aap27.vXY.<zone>` (31 `--hostname`), so at most
  `aap27`, the same for every version. The address comes from the
  sources 31 already used, so no new technology.
- One shared task file instead of three copies (layout rule of
  `playbooks/tasks/`).
- `host_bootstrap_port` as a CaC value instead of a literal 22 (config rule).
Checked: syntax check of all changed playbooks in
`aap-autodeploy-ee-v1:1.0.0` (ansible-core 2.20.10; `community.hrobot`
installed to a scratch path for 10, missing from the EE and the local
collections); ansible-lint 26.11.1 on the changed files: 0 failures,
production profile; render test in the EE: hactar-ng port 2222 in a normal
play, 22 in the bootstrap play, 2222 after its switch; main AAP added as
`aap27-v34` at 192.168.42.125 and matched by `aap*-v34`; lease expression on a
sample lease. Not run: no live job, no AAP or host change.

## How CaC values reach AAP: Git-sourced inventories, manual apply for objects — 2026-12-04 11:47 CET

User decisions (2026-12-04 11:47 CET, recorded in all affected repositories; not yet implemented):
- Format: configuration as plain YAML; each sensitive value as an inline
  `!vault` value (vault IDs unchanged); secrets only in credentials, never in
  inventory variables.
- Inventory values that jobs read come from AAP inventories with a Git source
  on the private repository and "update on launch", so jobs always use current
  Git values without an apply. These values move into standard Ansible
  inventory files.
- AAP objects (job templates, credentials, projects, EDA objects) keep coming
  from a manual CaC apply / deployer run for now; no webhook.
- Prerequisite: state written by jobs leaves the Git-sourced inventories
  (bead-wd-0gnz.50).
Alternatives considered: manual apply only (drift until someone applies),
webhook-triggered apply. Research: CoP aap_configuration_template, Red Hat
"controller config as code pipeline" blog, AAP 2.7 docs (local notes).

## Installer inventory settings documented — 2026-12-04

User request (2026-12-04 CET): record why each setting of the AAP installer
inventory exists. Documentation only, no behaviour change. Every group and
variable of `aap-installer-inventory.j2` got a comment: purpose per the AAP
2.7 install/extend guide (PDF pages) and the project reason with its source
(this history, the private history, wf2-analysis `03-aap-install.md` and
`04-build-plan.md`, the AIOps archive `docs/01-aap-mcp.md`,
AAP-advanced-features `intelligent-assistant-setup.md`). The README got the
section "AAP installer inventory settings" with the same table; the private
CaC's `aap_installer_*` values got matching comments.
No project source records the reason for: `controller_percent_memory_capacity`
(golden image; its value matches the install guide's growth example, which
does not describe it), `gateway_extra_settings` RUNTIME_FEATURE_FLAGS
(golden image; the guide says it enables the feature flags UI page), the
choice of the growth over the enterprise topology, `redis_mode` and
`postgresql_admin_username` beyond "as in the guide's growth example", the
controller/hub/EDA admin passwords beyond the guide example, and the choice
of the chatbot model.
Checked: template rendered with dummy values; the ansible-inventory JSON is
identical to the v0.9.0 render; parsed in `aap-autodeploy-ee-v1:1.0.0`.
Commits: `b3bd318` (v0.9.1); aap-autodeploy-configascode-secrets `a594e8c`
(v0.6.1). No deployment, no AAP change.

## Installer settings of the golden image baseline restored — 2026-12-03

Finding (bead bead-wd-0gnz.49; Ad hoc 5580-5582, read-only, production AAP
against hactar-ng, secrets filtered): the golden image's baked installer
inventory carried settings that the rendered template of `4ff9e5b`
(v0.0.47; section "AAP install stage, port-80 ACME challenge, retire of
vhost and snapshots — 2026-11-20", item "Installer inventory") does not: the `[ansiblelightspeed]` group with `lightspeed_*` chatbot and
MCP settings, `mcp_allow_write_operations=true`,
`mcp_extra_settings` (DEFAULT_PAGE_SIZE 25),
`controller_percent_memory_capacity=0.5` and `gateway_extra_settings`
(RUNTIME_FEATURE_FLAGS). The loss was an unlabelled consequence of the
template switch, not a decision. User decision (2026-12-03 CET): restore the
settings lost against the golden image baseline.
Change: template lines for all of them; values as plain CaC
(`aap_installer_*` in AutoDeploy-NGNG), secrets from `vaulted_aap_installer`
(`lightspeed_admin_password`, `lightspeed_pg_password`,
`lightspeed_chatbot_model_api_key`, already in the vault). The bundle holds
the Lightspeed, chatbot, MCP server and MCP tools images.
Kept different on purpose: hostnames (`vm_fqdn` instead of the golden
image's name), `bundle_install`/`bundle_dir` instead of `registry_username`/
`registry_password` (offline bundle install), `ca_tls_cert`/`ca_tls_key`,
`controller_extra_settings` (job container networking).
Checked: template rendered with dummy secrets and parsed by
ansible-inventory (JSON lists, lowercase booleans).
Commits: `a2185d5` (v0.9.0); aap-autodeploy-configascode-secrets `8e9f5c6`
(v0.5.0).
Live (2026-12-03 CET, production AAP against hactar-ng): project 193 synced
(update 5584, 4e91679); Job 5586 (52 AAP install, v34, the new values as
launch variables because production Inventory 10 is not yet updated)
succeeded in 16 min. v34: Gateway ping 200; MCP container
`ALLOW_WRITE_OPERATIONS=true`, `DEFAULT_PAGE_SIZE=25`; Gateway
`RUNTIME_FEATURE_FLAGS` true; Lightspeed API health good, chatbot models ok;
license still enterprise, so stage 60 was not rerun.

## convert2rhel kernel currency check overridden — 2026-12-03

First bare-metal run of the rebuild (bead bead-wd-0gnz.48): Job 5551 (13 RHEL
convert, production AAP against hactar-ng) and its reruns 5552, 5553 stopped
at convert2rhel's inhibitor IS_LOADED_KERNEL_LATEST. Cause (Ad hoc 5554-5556,
read-only): the Rocky mirrorlist orders by ASN, so the stale mirror
mirror.rabisu.com in the provider's network comes first (BaseOS repomd
2026-12-02 06:06 GMT, kernel 741.28), while the update had installed and
booted 741.29 from a current mirror. User decision (2026-12-03 CET): the
mirror lag of about a day does not matter; make convert2rhel accept the
installed kernel. Change: `/etc/convert2rhel.ini` gets
`[inhibitor_overrides] skip_kernel_currency_check = true`, the override the
installed convert2rhel 2.2.0 itself names in its inhibitor message.
Checked: syntax check. Commit: `267ac29` (v0.8.1).
Live (2026-12-03, production AAP against hactar-ng): Job 5562 (608ac64)
converted to RHEL 9 successfully; 14, 20, 21, 22 followed (Jobs 5564-5567).

## Main AAP on a fixed address, other AAPs on DHCP — 2026-12-03

User decision (2026-12-03 CET; bead bead-wd-0gnz.48): the main AAP on a
hypervisor gets a fixed address, additional AAPs keep DHCP (0.4.0). Option B,
the user's choice: an explicit CaC variable `aap_main_deployment_version`
selects the main AAP. Change: if the deployment version being created equals
it, stage 31 creates the VM with the MAC of the reservation `aap` in
`net_internal.reservations` (as before 0.4.0, ab36391), skips the lease wait
and records the reserved address as `ansible_host`; otherwise the DHCP path
is unchanged. Later stages still read `ansible_host` from the inventory host.
Agent choice: the reservation is found by its name `aap` in the playbook
(the name the CaC has used since 0.0.42), so only one new CaC variable is
needed. Checked: syntax check in `aap-autodeploy-ee-v1` (ansible.controller,
installed only at job runtime, stubbed), and both branches of the
expressions (main: .125 + MAC, other: lease address) in the same EE.
Commit: `a213c53` (v0.8.0); inventory: aap-autodeploy-configascode-secrets
`f2bcd69` (v0.4.8, `aap_main_deployment_version: v34`).
Live (2026-12-03): production Inventory 10 got the variable by one approved
PATCH; WF Job 5568 (AutoDeploy-NGNG AAP deploy, 608ac64) drew v34, Job 5570
(31) skipped the lease wait and reached aap27-v34 on 192.168.42.125, the
rest up to 70 succeeded; the v34 Gateway ping answered.

## Public zone as an allowlist (supersedes the closed-services list) — 2026-11-30

User decision (2026-11-30 CET; bead bead-wd-0gnz.47): on the public IP only
80, 443 and the managed SSH port (2222) may be open; everything else blocked,
without naming the services to block. This supersedes the named list of
0.7.2 (below), which the user rejected before it was applied.

Change: the firewall stage opens `host_firewall_public_services` and
`host_ssh_port`/tcp with the certified `redhat.rhel_system_roles.firewall`,
reads the public zone with `ansible.posix.firewalld_info`, and closes every
other service and port found there with `ansible.posix.firewalld` (loops;
empty on a converged rerun, so nothing runs). Inputs are existing inventory
variables; the 0.7.2 variable `host_firewall_public_closed_services` is
removed from the private inventory. Agent choice: `firewalld_info` reads the
runtime zone; runtime and permanent match on the host because every task
writes both. Alternatives not taken: the role's `previous: replaced` restores
RHEL's shipped zones (cockpit back) and resets the libvirt zone and the
bootstrap's settings; a templated zone file needs a firewalld reload, which
drops fail2ban's runtime bans. Checked so far: syntax check (YAML only, see
correction below) and the port filter expression in `aap-autodeploy-ee-v1`.
Commit: `2f8eff0` (v0.7.3); inventory: aap-autodeploy-configascode-secrets `889b4e0` (v0.4.7).
First live run (2026-12-03, Job 5534 — AutoDeploy-NGNG 20 Hypervisor setup,
production AAP against hactar-ng) failed at "Close every other service": the
playbook read `firewalld_info.collected_zones`, but the module returns
`collected_zones` at the top level of its result (agent error). Nothing was
closed. Fixed in v0.7.4.
Job 5536 ran the old revision (sync on launch reused its cache). Job 5538
(59a6fb0) failed again: `collected_zones` is only the list of zone names; the
settings are in `firewalld_info.zones.<zone>` (read from the module source of
ansible.posix 2.2.2, the version pinned in collections/requirements.yml).
Nothing was closed. Fixed in v0.7.5 (d7c9caf).
Live apply (2026-12-03 ~11:40 CET, test hypervisor only): Job 5541
successful, closed dhcpv6-client and cockpit, no extra ports found. From
outside: 80, 443, 2222 connect; 9090 rejected by the firewall ("No route to
host" = filtered). Second run Job 5543: changed=0, close loops skipped.
Side observation (not addressed): stage 02 reported `virtstoraged` changed in
Jobs 5534 and 5538 but not in 5541/5543.

## Public zone: RHEL default cockpit and dhcpv6-client closed — 2026-11-30

User decision (2026-11-30 ~21:50 CET; bead bead-wd-0gnz.47): the rebuilt
hypervisor's public zone must match production hactar, where port 9090 is
filtered. Finding: RHEL's shipped public zone
(`/usr/lib/firewalld/zones/public.xml`, read on production) opens ssh,
dhcpv6-client and cockpit. Production closed cockpit by hand (no repository
records it); the firewall stage only added services, so hactar-ng kept
cockpit and dhcpv6-client open (nmap: 9090 "closed" instead of "filtered";
nothing listens there).

Change: the firewall stage disables the services in the new inventory
variable `host_firewall_public_closed_services` (cockpit, dhcpv6-client) on
the public zone with the certified `redhat.rhel_system_roles.firewall`, in
the same role call that opens the web ports. dhcpv6-client is not needed:
hactar-ng's IPv6 is static (`ipv6.method=manual`, Ad hoc 5531 on production
AAP). Configuration lives in the private repository's inventory
(aap-autodeploy-configascode-secrets c4b2ec9, v0.4.6). Checked: syntax check
in `aap-autodeploy-ee-v1` (correction 2026-11-30: the role is installed only
at job runtime, so this check proved YAML validity only, not the role call).
Commit: `0e9c05a` (v0.7.2). Not applied live: superseded by the allowlist
entry above before any apply.

Correction of the entry below (2026-11-30): its decision time "~01:20 CET"
cannot be right; the implementation commit is from 00:49 CET and the live
apply from ~00:55 CET. The decision was made before 00:49 CET on 2026-11-25;
the exact time is unknown. The change was made in a separate chat (DNS demo,
bead bead-wd-j639), not in the AD/v33 work.

## Internal libvirt networks trusted: libvirt zone reject rule removed — 2026-11-25

User decision (2026-11-25 ~01:20 CET; bead bead-wd-j639): on the hypervisor,
remove the internal firewall blocking between the VMs and the hypervisor;
blocking on the public IP / public interface stays exactly as it is. Reason:
demo VMs such as Zabbix must reach the hypervisor's nginx and public name
(before, e.g. 443 from 192.168.42.141 got "connection refused"). This
supersedes "No firewall rule VM to hypervisor" (2026-11-19).

Change: the firewall stage (`playbooks/hypervisor/07-firewall.yml`, part of
`20-hypervisor-setup.yml`) removes the rich rule `rule priority="32767"
reject` from the libvirt zone with `ansible.posix.firewalld` (already a
collection dependency), permanent and immediate. The public zone task is
unchanged.

Agent choice: the requested change was `target: ACCEPT` on the libvirt zone,
but the live zone (libvirt's shipped `/usr/lib/firewalld/zones/libvirt.xml`)
already has target ACCEPT, which only governs forwarding; its lowest-priority
reject rule is what blocks traffic to the host. Setting the target would have
changed nothing, so the rule is removed instead (same effect as the user's
decision, one native task, no handler: `immediate` applies it at runtime).
Checked: syntax check with ansible.posix 2.2.2 in `aap-autodeploy-ee-v1`.
Commit: `2d58276` (v0.7.1).

Applied live on the test hypervisor (2026-11-25 ~00:55 CET, v32 ad hoc
commands, inventory host `hypervisor`): `--permanent --remove-rich-rule`, then
`firewall-cmd --reload`. Libvirt zone after: target ACCEPT, no rich rule; the
nft chain `filter_IN_libvirt` ends in accept. Finding: the reload dropped
fail2ban's runtime ban rule in the public zone (fail2ban still listed the
address as banned); the agent re-added the identical runtime rule, so the
public zone matches its earlier state. That is why the task uses `immediate`
and no reload handler. Production hactar not changed.

## Infra node installs use case collections from the target AAP's hub — 2026-11-24

User decisions (2026-11-24, CET; bead bead-wd-0gnz.45.10): (B) the infra node
installs the public repository's `collections/requirements.yml` from the
target AAP's own hub instead of galaxy.ansible.com, with the hub token stage
60 stores in the vault (`vaulted_aap_instance_tokens[<AAP>].hub`); (2) the use
case's hub sync (`hub_collection_remote`, `hub_collection_repository`, sync)
runs in the infra node before the nested infra playbook, so the hub has the
collections on a first deploy. Before, Disconnected Windows and Active
Directory runs installed ansible.windows, microsoft.ad and community.crypto
from Galaxy (bead bead-wd-0gnz.45.8).

Change: the infra node reads the use case's `aap-content/` tree, dispatches
only the two hub collection roles and syncs the repositories (same code and
login as the content node, MCP token); then clones the public repository and
installs with `ANSIBLE_CONFIG` pointing to a 0600 galaxy configuration file
in the scratch directory: `server_list` = the catalog's
`usecase_hub_distributions` (private repository v0.4.5: rh-certified,
validated, community), each `https://<target FQDN>/api/galaxy/content/<distribution>/`
with the hub token; no other server. The file is removed in `always`, like
the vault password file.

Agent choices: the token goes through a file, not environment variables
(at -vvv the local connection logs the environment of the module command)
and not `no_log` on the install (its errors stay visible); only the file
write is `no_log`. The content node keeps its hub step: idempotent (a sync
adds and removes nothing that is already there), and a content-only rerun
stays complete; removing it would save one sync per remote. TLS verification
stays on with the system trust: the target's public name has a Let's
Encrypt certificate on the hypervisor's nginx, as for the AAP nodes. The hub
step runs whenever the catalog declares `infra_playbook`; without hub
variables in the tree, dispatch skips the roles and the sync loop is empty;
without `requirements.yml` the configuration file and install are skipped.
Use case side unchanged: the Windows and AD hub requirements already list
every collection their public requirements need beyond the base hub
(ansible.windows, microsoft.ad in rh-certified; community.windows,
chocolatey.chocolatey, microsoft.iis, community.crypto in community).
Checked: syntax check of both use case playbooks in `ee-proj-aap-cac`
2.0.0 (ansible-core 2.20.10) with ansible.hub 1.1.2 and the CoP collections
mounted read-only; the rendered configuration makes ansible-galaxy query
only the three hub URLs. Not yet run against an AAP.
Commit: `642aa25` (v0.7.0).

## Deployer applies role definitions and team role assignments — 2026-11-24

User approval (2026-11-24, CET). The use case deployer's config node now also
dispatches `gateway_role_definitions` (after the teams) and the content node
`gateway_role_team_assignments` (after the job templates and workflows they refer
to). Both roles exist in infra.aap_configuration 4.11.1. Needed by the Active
Directory use case: without them its 12 teams have no permissions. Use cases
without these variables are unaffected (dispatch skips undefined variables).
Commit: `9d41746` (v0.6.0).

## AutoDeploy private repository as shared storage for use cases — 2026-11-24

User decisions (2026-11-24, CET): no copies of shared values into use case repos
(user: "I don't like copies"); a use case reads them from the AutoDeploy private
repository (option B over "the deployer passes only the CA"), and that repository
is the shared storage (option A over a new shared repo). The infra node passes
`autodeploy_secrets_dir` (the AutoDeploy private checkout it already downloads)
to the nested infra playbook; the use case vault password (cac) also opens the
AutoDeploy vault. First user: the Active Directory use case (AutoDeploy CA signs
the domain controller's LDAPS certificate). Tradeoff accepted: every use case infra
playbook can read all AutoDeploy secrets. Commit: `944a138` (v0.5.0).

## Several AAPs on one hypervisor: AAP VMs get DHCP addresses — 2026-11-23

User decisions (19 November 2026, CET; bead bead-wd-0gnz.42): the hypervisor
may host two AAPs at once, each with its own deployment version; additional
AAP VMs get counter-incremented names and DHCP-assigned MAC and address. User
approval to implement: 23 November 2026, CET.

Change: the AAP VM stage creates the VM without a MAC (libvirt generates
one), waits for its DHCP lease with `community.libvirt.virt`
(`get_ifaddresses`, source `lease`; `vm_address_retries` times 10 s, CaC) and
records the IPv4 address as `ansible_host` on the VM's AAP inventory host,
which already existed. That host is the one place later stages read the
address from: the VM plays connect through it, the VM OS configuration writes
`ansible_host` into `/etc/hosts`, the vhost proxies to
`hostvars[vm_name].ansible_host`. `vm_connection` keeps only `ansible_fqdn` and
the jump host; `vm_mac` is gone.

Checked, unchanged: names already carry the deployment version (VM, disk,
inventory host, AAP name and DNS record, certificate, vhost file; snapshots
are per VM; vault tokens per VM name), so the counter-incremented name is the
existing vXY name; the retire job finds everything by version and needs no
address; the version handover (set_stats of the version stage) is untouched;
the login rate limit zone is shared by all vhosts on purpose.

v32: its VM keeps the fixed MAC of the reservation `aap` and its inventory
host already records that address, so nothing changes live. The reservation
stays in the private CaC until v32 is retired, also so that no DHCP VM gets
its address meanwhile.

Agent choices: the native `community.libvirt.virt` command instead of
`virsh domifaddr`; the lease source (no guest agent in the image); no sticky
DHCP host entry for new VMs (a renewed lease keeps the address; see open
point). The Disconnected Windows infra playbook, which had the reserved
address as configuration, now reads the AAP VM's address the same way by its
name `usecase_target_aap`.

Open point: dnsmasq leases expire (libvirt default one hour); a VM that is off
longer while another VM takes its address would come back with a new address
and a stale inventory host and vhost. Rerunning the AAP VM stage records the
new address; a permanent fix (infinite lease time in the network, or a DHCP
host entry per VM) needs a decision.

Not run on AAP or the hypervisor. Syntax check (ansible-core 2.16.19) passes
for the VM OS configuration and installation stages; the AAP VM stage needs
ansible.controller, not installed locally, and passes with that module
stubbed. The address expression was tested locally against a sample
`get_ifaddresses` result.

Implementation commit: `ab36391` (v0.4.0).

## Nested infra run: explicit localhost inventory — 2026-11-23

Found in Job 35 — Deploy UseCase AAP infra on v32: the nested
`ansible-playbook` stopped with "No inventory was parsed"; the job
environment treats an empty inventory as an error. Agent choice (routine
fix): the nested run gets `--inventory localhost,`; the use case playbook
adds its other hosts itself.

Implementation commit: `69f2cbf` (v0.3.3).

## Nested infra run: vault password from a file, output visible — 2026-11-23

Found in the first v32 run of the Disconnected Windows deployer (Job 30 —
Deploy UseCase AAP infra): the nested `ansible-playbook` failed and the job
showed only the no_log censor, because the vault password was the task's
stdin. Agent choice (routine fix, within the task-level no_log rule): the
password is written to a 0600 file in the job's scratch directory by a
protected task, passed with `--vault-id cac@<file>` and removed in an
`always` block; the nested run no longer needs `no_log` and its output,
including errors, is visible. The use case playbook protects its own
secret-bearing tasks.

Implementation commit: `19e20d8` (v0.3.2).

## Task-level no_log on every secret-bearing task — 2026-11-23

User decision (23 November 2026, CET; shared AGENTS.md rule): Ansible content
run from job templates sets `no_log: true` on every task that carries or could
print secrets, and keeps all other task output, including debug output and
errors, visible. Blanket play- or block-level `no_log` is replaced by
task-level protection; when unsure, a task stays hidden with a one-line
comment.

Review of every playbook and task file: 14 `no_log` before, all on tasks that
handle secrets (vault `include_vars`, the convert2rhel and rclone credential
files, the CA key, the installer inventory, the Gateway token creation, the
nested infra playbook with the vault password on stdin), so none was removed.
No play- or block-level `no_log` and no `no_log` toggle variable existed.
Newly protected, 22 tasks: the six community.hrobot and Robot webservice calls
of the provider reinstall, the two GoDaddy writes and reads of the DNS stage,
the GitHub counter read and write, the GitHub vault read and write of the
platform stage, the seven GitHub, GoDaddy and AAP API calls of the retire job,
the two `get_url` downloads with a GitHub token, and the rhc role include with
the activation key (kept hidden as a precaution: the role's own masking was not
reviewed). 36 `no_log` after; 0 tasks un-hidden.

Agent choices: tasks that reach AAP through `module_defaults` or the AAP
credential's environment variables stay visible — the password or token is not
in the task's own arguments, the collections mask it, and the results hold no
credential. The infra.aap_configuration roles keep their own masking through
`aap_configuration_secure_logging: true`. The AAP installer run stays visible:
it reads its secrets from the protected inventory file and its output is the
only diagnosis of a failed install.

Implementation commit: `20fd656` (v0.3.1). Syntax check passes for every
changed playbook whose collections are installed locally (ansible-core
2.16.19); the provider reinstall, platform, base content and use case content
playbooks need community.hrobot and ansible.controller, which are not
installed here.

## Use case infra playbooks live in the public repository — 2026-11-23

User decision (23 November 2026, CET): a use case's -secrets repository holds
only secrets and configuration; playbooks (code) live in the use case's
public repository. This supersedes the agent choice of the section rule
entry below (the infra node ran `infra_playbook`, a path inside the -secrets
repository).

Change: `usecase-aap-infra.yml` still downloads the -secrets repository
(configuration and vault). When the catalog entry declares `infra_playbook`,
it clones `https://github.com/<infra_repository>.git` at `infra_ref` (public,
no token) into a scratch directory and runs `ansible-playbook --vault-id
cac@/dev/stdin -e usecase_target_aap=… -e usecase_secrets_dir=<-secrets
checkout> <infra_playbook>` from that checkout. Catalog keys
`infra_repository`, `infra_ref`, `infra_playbook` (path from the public
repository root), agreed with the Windows use case; Disconnected Windows
declares `playbooks/aap-infra.yml`.

Agent choices: collections — the deployer EE (`ee-proj-aap-cac`,
ansible-core 2.20.10) contains none, and AAP gives a job no galaxy server
configuration (organization galaxy credentials reach project updates only;
the EE has no ansible.cfg, so ansible-galaxy uses galaxy.ansible.com). If the
public repository has `collections/requirements.yml`, the node runs
`ansible-galaxy collection install -r … -p <scratch>/collections` with
`ANSIBLE_COLLECTIONS_PATH` = scratch + the job's inherited value; collections
already on that path (the deployer project's, e.g. the certified
`ansible.controller`, `ansible.platform`, `redhat.rhel_system_roles`) are
skipped (checked locally in the EE: "Nothing to do"), the rest come from
galaxy.ansible.com. The nested run gets the same path. `ansible.builtin.git`
for the clone (git 2.52.0 is in the EE). Rejected: pointing ansible-galaxy at
the target AAP's hub (the use case's collections are synced only by the
content node, which runs after infra).

Unverified until the first live run: that AAP sets `ANSIBLE_COLLECTIONS_PATH`
in the job environment (otherwise certified collections are looked up on
galaxy.ansible.com and fail); that job containers reach github.com and
galaxy.ansible.com; that the nested playbook finds everything it needs.

Implementation `146c2e3` (v0.3.0), private `2d918b6` (v0.2.0). Validated
with `ansible-playbook --syntax-check`; not run on AAP.

## Job container network set at AAP install time — 2026-11-23

User decision (23 November 2026, CET; bead bead-wd-0gnz.46): set the job
container network permanently at AAP install time in the base, test on v32.

Evidence: slirp4netns (AAP's default `DEFAULT_CONTAINER_RUN_OPTIONS`) stalls
large downloads in job containers, so ansible-galaxy gets an early EOF and
reports "Mismatch artifact hash" (v32 deployer project updates 3, 5, 6). Repro
on v32 (ad hoc 5442-5445 from the production AAP): slirp4netns stalled 5/20
and hung other runs, pasta with its own container address 80/80 clean. The
installer's `settings.py.j2` (bundle 2.7-8, read with ad hoc 5448/5449) sets
the slirp4netns default on line 20 and renders `controller_extra_settings`
after it (line 81), so the extra setting wins.

Agent choices: `aap-installer-inventory.j2` renders
`controller_extra_settings` with `DEFAULT_CONTAINER_RUN_OPTIONS` from
`aap_installer_container_run_options` (private CaC, Inventory 10 variables),
JSON so the installer's INI parser reads a list. `e9aad1e` (v0.2.2), private
`07de8d3` (v0.2.1).

Rejected: the controller API / CoP `controller_settings` (the installer's
settings file wins, `defined_in_file`; Job 5446 changed nothing, reverted in
private `18c258e`); plain `--network pasta` (the container gets the VM's
address and the AAP FQDN resolves to itself: connection refused);
slirp4netns with retries (hides the stall, every large download stays slow
or fails).

Proof: Job 5451 — JT 209 AutoDeploy-NGNG 52 AAP install (v32) successful
10:48-10:59 CET (snapshot after the install kept, skipped). v32 settings:
`['--network', 'pasta:-a,10.0.2.100,-n,24,-g,10.0.2.2', '--security-opt',
'label=level:s0:c100,c200']`. On v32: Project 7 AAP AutoDeploy-NGNG updates
16-21 6/6 successful with the collection fetch (job_args show the pasta
option), Job 22 Demo Job Template successful, ad hoc 25 from a job container
(address 10.0.2.100): AAP Gateway ping, hub API and GitHub all 200.

## Base trees on the section rule; v31 retired, v32 deployed — 2026-11-23

User decision (23 November 2026, CET; bead bead-wd-0gnz.39): the section
rule applies to the base trees too (hub tokens and sync sources in config,
credentials the jobs use in content).

Agent choices: the trees moved in the private repository (`06fc466`); the
playbook code stays, 60 now applies organization Default with its Galaxy
credentials, the hub remotes and the EE registry, 70 the repositories,
default EE and the deployer's credentials. Comments and README only,
`aca94b1` (v0.2.1, 07:40 CET). Checks: ansible-lint production strict 0/0 on
60 and 70.

Proof: Job 5418 — JT 205 AutoDeploy-NGNG Instance retire (v31) successful;
Workflow Job 5420 — WFJT 211 AutoDeploy-NGNG AAP deploy drew v32 and
succeeded on the first run (Jobs 5428 and 5429 applied the moved trees). On
v32, JT 11 Deploy UseCases to AAP deployed AIOps self-healing with Job 8 after
three deployer project updates failed on a hub artifact hash mismatch.

## Use case deployer on the section rule: infra, config, content — 2026-11-23

User decisions (23 November 2026, CET; bead bead-wd-0gnz.39): `aap-infra/` =
outside AAP (hosts, VMs, hypervisor, RHEL under AAP, client machines), done by
the use case's own playbook, run only if the use case declares one;
`aap-config/` = AAP itself (settings, authentication and maps, hub tokens and
sync sources, organizations, teams, local users, shared credential types);
`aap-content/` = what AAP uses (inventories, hosts, groups, credentials,
projects, collections, EEs, JTs, workflows, schedules, surveys, EDA,
credential types of one use case). Order infra → config → content. Deploy =
ready to demonstrate: rulebook activations enabled, no use case JT launched.

Agent choices: the infra node reads the optional catalog key `infra_playbook`
(a path in the use case's -secrets repository) and runs it with
`ansible-playbook` and the use case vault, otherwise does nothing; none
declares one, the playbooks are a separate review (bead-wd-0gnz.45). Hub
collection remotes are in both AAP nodes: a remote with a token is a sync
source (config), a remote whose requirements add a use case's collections is
content. The content node runs three dispatches (hub content and its syncs;
objects up to projects; JTs, workflows, schedules, EDA) with the JT project
update between, so trees that create projects with `wait: false` still work.
`tasks/usecase-tree-read.yml` became `tasks/usecase-repository-download.yml`
(download only; each AAP node reads its own tree).

Implementation `d26d9d3` (v0.2.0, 06:30 CET), private `e24aed6` (v0.1.5,
workflow order). Applied to v31 by Job 5415 — JT 213 AutoDeploy-NGNG 70 AAP
base content config (successful); Job 5413 failed with "Cycle detected" when
relinking the existing workflow nodes, fixed by deleting the 21 old nodes of
workflows 12–18 on v31 (one-time; fresh AAPs are not affected). Use case
re-maps: AIOps `f7faaaa` (v0.2.0, EDA objects and OAuth application added),
sniper `8b3904a` (v0.17.0), CCNG `fcacb0d` (v0.6.0). On v31, JT 11 Deploy
UseCases to AAP: Job 58 (AIOps) and Job 65 (sniper, CCNG, Windows, Assistant
team, Orchestrator) successful; v31 project update 56 had failed on a hub
artifact hash mismatch, the retry 57 succeeded. Verified: every object of the
six trees exists, all projects synced, both AIOps activations enabled and
running; no use case JT launched; nothing written to the private repository.
Checks: ansible-lint production strict 0/0 on the changed playbooks.
## First use cases deployed to v31: AIOps, sniper, CCNG — 2026-11-22

User decisions (22 November 2026, CET): convert AIOps self-healing, RHEL
sniper patching and CCNG into the three sections and deploy them (never run)
to v31 with "Deploy UseCases to AAP"; fix what breaks, smallest fix.

Agent choices: the infra part also applies labels (the captured job templates
reference them), `1b46e5e` (v0.1.3, 22:33 CET). Private: GitHub read tokens
`90b736f`; the registry credential uses the admin password `fa8751c` (the new
AAP's registry refuses Gateway tokens), applied by Job 5396 — JT 213
AutoDeploy-NGNG 70 AAP base content config (v31, successful). Use case repos:
AIOps `1febc85`/`9f2e291`, sniper `5de35b1`/`cfff7c7`, CCNG `426e565`.

Runs on v31 (JT 11 Deploy UseCases to AAP): Job 3 (CCNG) failed on the EE
pull; Job 5 (CCNG) successful; Job 12 (sniper, AIOps) failed on four surveys
and the AIOps project wait; Job 23 (sniper, AIOps) successful. Nothing of the
use cases launched. Checks: ansible-lint production strict 0/0 on
`usecase-aap-infra.yml`.
## Tree sections aap-infra/aap-content/aap-config, retire v30, v31 from bare metal — 2026-11-22

User decisions (22 November 2026, about 20:40 CET, relayed during the v31
run; they override the plan's `aap-platform/` + `aap-base-content/`):
- Private repository: `aap-config/` = AAP platform configuration (part 6),
  `aap-content/` = AAP content incl. the use case deployer (part 7),
  `aap-infra/` = hypervisor and OS configuration (parts 1–4); the new AAP's
  trees stay outside `usecases/autodeploy/`.
- Every use case -secrets repository has the same three sections
  `aap-infra/`, `aap-content/`, `aap-config/` instead of one `aap/` tree;
  `usecase-aap-infra/-content/-config.yml` read their own section.

Agent choices:
- `aap-content/base/` and `aap-content/usecase-deployer/` as two trees: one
  recursive `filetree_read` of `aap-content/` would create the deployer
  project before its collections are synced. JT extra vars
  `aap_config_cac_dir` (60) and `aap_content_cac_dir` (70) follow the names.
- No `aap-infra/` for the base (conflict reported): the configuration of
  parts 1–4 is the variables of Inventory 10, which JT 204 applies from
  `usecases/autodeploy/`; nothing of it lives in a directory of its own.
- Use case repositories: one vault `env_variables.yml` at the root for all
  three sections; the catalog drops `path`. The config node updates the
  projects its job templates use (the projects now come from `aap-infra/`).
Commits: `c015258` (v0.1.1), private `d86269b` (v0.1.1); Project 193 synced
(5366), JT 210 and 213 extra vars patched.

Retire v30: Job 5354 — JT 205 AutoDeploy-NGNG Instance retire, 19:52–19:53
CET (64 s), successful without changes; VM, snapshots, vhost, certificate,
DNS, inventory host, vault tokens and live list entry verified gone.

v31 from bare metal (test hypervisor only, target checked in Inventory 10
before the erase):
- Workflow job 5357 — AutoDeploy-NGNG Hypervisor deploy, 19:54–20:53 CET
  (58m56s), successful, no fixes.
- Workflow job 5367 — AutoDeploy-NGNG AAP deploy (empty version, drew v31),
  20:55–21:51 CET, failed at 70 (job 5376): the deployer project's first
  sync on the fresh AAP took 13m55s (confirmed in v31's database), the CoP
  wait 750 s. Fix `836179b` (v0.1.2): poll every 30 s (1500 s). Rerun of JT
  213 alone (job 5381, v31) successful in 4m33s.
- Workflow job 5383 — AutoDeploy-NGNG AAP deploy (`deployment_version`
  v31), 22:00–22:15 CET (15m45s), successful: final proof.
- Verified read-only: hypervisor host name as configured, DNS of both names to the
  hypervisor, Let's Encrypt certificate (YE1, to 2027-02-20), public ping
  200, subscription Premium attached, default EE `ee-proj-aap-cac` (id 6),
  hub remotes rh-certified/validated/community, the 3 generic JTs, 7 use
  case workflows and "Deploy UseCases to AAP" with its two survey questions
  (target choices [aap27-v31]); live list [25, 31]. The deployer was not
  launched.

## Restructure into seven parts (v0.1.0) — 2026-11-22

Planned 22 November 2026 18:28 CET (`restructure-plan.md`, bead
bead-wd-0gnz.44), implemented 19:38–19:50 CET. Commit `04e964d` (v0.1.0);
private CaC `7c80baa` (v0.1.0). Live AAP changed only by single-object API
calls, no CaC apply.

User decisions:
- Seven parts (2026-11-20): 1 hypervisor install, 2 hypervisor OS config,
  3 AAP VM deploy, 4 AAP VM OS config, 5 AAP software deployment, 6 AAP
  platform config, 7 AAP base content config; parts 5–7 AAP-specific.
- Naming PS = part + order: playbooks `PS-<subject>-<action>.yml`, job
  templates `AutoDeploy-NGNG PS <what>`; Workflow 203 becomes
  "AutoDeploy-NGNG Hypervisor deploy", 211 keeps "AutoDeploy-NGNG AAP
  deploy"; `host/` → `hypervisor/`; private `aap-base/` → `aap-platform/` +
  `aap-base-content/`; 11 → 40 + 52, 12 → 60 + 70.
- Parts 3–4 use generic `vm_*` variables instead of `aap_vm_*`.
- The use case deployer stays in this repository and is the last step of
  part 7, after the hub content and the default EE; it logs in with the
  existing MCP token (credential "AAP API-NGNG"), no third token.
- No numbered workflow labels in code, CaC or this repository.

Agent choices:
- Split at the existing play boundaries: 40 = registration, update (imports
  `14-rhel-update.yml`), snapshot before the install, CA trust, root
  filesystem, `/etc/hosts`, packages (no vault; credentials machine and
  subscription); 52 = download, installer, snapshot after, vhost, public
  ping (credentials machine, GitHub, vault; subscription dropped).
- 60 = tokens into the vault, subscription, platform tree (credential type,
  vault, Git and own-AAP credentials) with `filetree_read` + `dispatch`;
  70 = base content tree, EE sync, global default EE, collection syncs,
  deployer tree. 70 reads the tokens from the vault 60 wrote
  (`aap_base_tokens` keeps its name, both trees use it).
- `vm_*` renamed everywhere, also the names parts 5–7 read (`vm_name`,
  `vm_fqdn`) and the task file (`tasks/vm-cold-snapshot.yml`, variable
  `vm_snapshot`). The VM plays keep the host pattern
  `aap*-<deployment version>`: a play's `hosts` cannot read inventory
  variables.
- `aap-cac-apply.yml` and JT 204 "AutoDeploy-NGNG CaC apply" keep their
  names: the plan's rename to `usecase-deploy.yml` is taken by the deployer.
- Workflow node identifiers follow the job template numbers
  (`10_provider_reinstall` … `70_aap_base_content_config`).
- Workflow labels in this history replaced by "hypervisor workflow" / "AAP
  deployment" (old job template names quoted generically).

Live (production AAP, 19:42–19:47 CET): Project 193 synced (update 5352);
JTs 194–202, 195, 206–210 renamed and repointed; 207 extra vars `vm_fqdn`;
209 description, Credential 65 removed; 210 description, extra vars
`aap_platform_cac_dir: aap-platform`, timeout 1800; new JT 212 —
AutoDeploy-NGNG 40 AAP VM OS config (Credentials 62, 65) and JT 213 —
AutoDeploy-NGNG 70 AAP base content config (61, 19); Workflow 203 renamed;
Workflow 211 description, new nodes 116 (40; 111 → 116 → 112) and 117 (70;
115 → 117); all node identifiers renamed; Inventory 10: `vm_*` added, then
`aap_vm_*` removed (CaC compared equal to live).

Checks: ansible-lint production strict 0/0 on all 32 playbooks and task
files (local collection caches, temporary lint config with the deployment
version as extra variable, removed after the run).

## Generic use case deployer framework — 2026-11-22

Designed by the user on 22 November 2026 (CET; bead bead-wd-0gnz.39),
implemented the same day, 19:00–19:35 CET. Commits `0b3c249` (v0.0.55) and
`c1d822b` (v0.0.56); private CaC `2f3a2b7` (v0.0.62). The use cases' own CaC
is not converted yet; nothing of a use case was deployed.

User decisions:
- Three generic playbooks for all use cases, AAP infra (credentials,
  inventories, hosts, projects), AAP content (hub collections, EEs) and AAP
  config (job templates, workflows, surveys); each reads the chosen use
  case's CoP filetree from that use case's -secrets repository and applies
  only its own object types to the chosen target AAP.
- Per use case a 3-node workflow infra → content → config whose only
  difference is the use case; repository and path come from configuration in
  the private repository.
- Job template "Deploy UseCases to AAP" with two survey questions: the use
  cases (multiple choice) and the target AAP; it launches the chosen use
  cases' workflows against that target.
- The deployer objects are the base configuration's last step on every new
  AAP, after the hub content and the default EE; they stay in this repository.
- Login to the target AAP with its existing MCP token
  (`vaulted_aap_instance_tokens[<instance>].mcp`), no third token.
- Repository access: one GitHub read token per use case -secrets repository
  (answer to open question 1).
- Use cases are deployed as captured and not run; their own infra part
  creates what their job templates reference (question 2).
- Use cases use `ee-proj-aap-cac` where it suffices; own images (sniper
  patching, orchestrator) are pulled from the deploying AAP's hub the same
  way as the base's (question 3).
- RHEL ConfigAsCode is left out of the survey for now: seven use cases
  (question 4).

Agent choices:
- Playbooks `usecase-aap-infra.yml`, `usecase-aap-content.yml`,
  `usecase-aap-config.yml`, `usecase-deploy.yml`, unnumbered (outside the
  deployment workflows); shared reading in `tasks/usecase-tree-read.yml`;
  variable prefix `usecase_`. Object types per part through the CoP
  `dispatch` with a per-playbook `aap_configuration_dispatcher_roles` list.
  Infra also applies credential types and groups (needed by credentials and
  inventories); inventory sources, schedules and EDA objects are not part of
  any list yet (not settled).
- Catalog in the private repository (`usecase_catalog`, keyed by the survey
  names): repository, ref, tree path (convention `aap/` with
  `env_variables.yml` there) and the *name* of the vault variable holding the
  token. A name, not a template: on ansible-core 2.16 reading one entry
  templated the whole catalog and failed on the missing tokens of other use
  cases (render test). One shared token instead would only point several
  entries at one variable; no code change either way.
- Target AAP: survey choices are the vault token keys at base time; its name
  follows the naming scheme in the private catalog
  (`aap27-vXY` → `aap27.vXY.<zone>`).
- The deployer job template logs in to its own AAP with a new credential "AAP
  API-NGNG" in the base tree holding this AAP's MCP token (same token), so
  `usecase-deploy.yml` is one task; the credential lives in the base tree
  because a second `filetree_read` accumulates credentials and would
  re-apply the base ones. Workflows run one after the other; the first
  failure stops the job.
- Content: collection and EE repository syncs run as explicit
  `ansible.hub` tasks without the CoP 50 s limit; syncs add, never remove.
  Config: the tree's projects are updated (`project_update`, wait) before
  the job templates, because infra creates them before their collections are
  in the hub (trees set `wait: false` on such projects).
- Base: the deployer's collections go to the existing remotes as
  `requirements_file`s (exactly `collections/requirements.yml` plus
  dependencies, per remote; versions and dependencies read from the
  deploying AAP's hub), `sync_dependencies: false` (every dependency listed;
  a remote would look for dependencies on itself), explicit repository sync
  with timeout. The deployer tree is a sibling of the base tree; only its
  four object types are dispatched (the second `filetree_read` keeps the
  first one's facts).
- Fix (job 5345 of JT 210, v30, failed): the project's first sync on the new
  AAP installs its collections (366 s) and the CoP project wait gave up after
  50 polls of 1 s; poll interval 15 s (750 s) in the base and the infra part
  (`c1d822b`).

Live: JT 210 extra variable `aap_deployer_cac_dir` and description patched
(single-object change, mirrored in the private CaC). Project 193 synced
(5344, 5347). Job 5348 of JT 210 (v30) successful, 18:21–18:26 UTC. On v30:
12 collections in the hub, project "AAP AutoDeploy-NGNG" synced (update 1
successful; update 2 failed on a transient artifact hash mismatch of
rhel_system_roles, as seen on the deploying AAP before; update 3
successful), the three generic job templates, "Deploy UseCases to AAP" with
both survey questions (seven use cases; target `aap27-v30`), seven
workflows, credential "AAP API-NGNG". The deployer was not launched.
Checks: ansible-lint production strict 0/0 on the five playbooks and both
task files (ansible-core 2.16); syntax check; render test of both trees and
the catalog inside the EE (ansible-core 2.20.10).

Open: the use cases' CaC conversion to `aap/` trees; the per-repository
tokens in the vault (existing and valid: aiops, sniper, CCNG; expired:
Windows, Assistant, Orchestrator; none: Elastic); a use case that sets
requirements on a shared remote replaces the base's requirements list there
(content stays, the next base run restores the list).

## Retire job without the disk removal — 2026-11-22

22 November 2026, CET, user authorization (cleanup before v30). Cause: the
retire job removed the AAP VM disk as a separate step, but undefining the VM
through `community.libvirt.virt_install` with `state: absent` already deletes
its disk from the pool, so the step never found anything (seen at the v29
retire). Fix: the step and its variable are gone. Commit `2a45e38` (v0.0.54).

## Host names without the deployment version — 2026-11-22

Decided by the user on 19/20 November 2026 (CET; bead bead-wd-0gnz.41),
implemented 22 November 2026, 17:07 CET. The hypervisor is named from its DNS
label alone (`<label>`, `<label>.<zone>`) and the hypervisor workflow no
longer runs the deployment version stage; the AAP deploy workflow draws the
version. The change itself is in the private CaC; here only the comments of
the host DNS and base stages and the README. Commit `1cec12d` (v0.0.53).

## Retire job: vault tokens and inventory hosts — 2026-11-22

22 November 2026, 17:05 CET, user authorization (retire of v29).
- Known gap: the retire job left the instance's Gateway tokens
  (`vaulted_aap_instance_tokens['aap27-vXY']`) in the private vault. Fix: it
  loads the vault, drops the keys whose AAP VM name carries a retired version
  and writes the vault back re-encrypted against the read blob SHA (same
  pattern as the base configuration job), before the live list. The tokens
  die with the destroyed AAP and are not revoked. Commit `2d77a60`
  (v0.0.51); the job template needs the vault credential and the private
  repository variables (private `89fcc1b`).
- Cause (job 5315 of JT 205): AAP refuses to delete a host while any job runs
  on its inventory, and the retire job itself runs on that inventory. Fix:
  the host is removed through the inventory's host list (documented
  `disassociate`, which deletes the host); hosts are found by the version as
  a whole part of their name, like the DNS records. Commit `8ca3f85`
  (v0.0.52).
- Result: job 5318 of JT 205 successful (17:04-17:05 CET).

## Platform token login through module_defaults — 2026-11-20

20 November 2026, 15:28 CET, fix along the way (v29 step run, job 5279 of
JT 210). Cause: `ansible.platform.token` is in neither the controller nor
the hub action group, and the collection's action plugin then reads the
login from the raw play variables, so it got the untemplated
`https://{{ aap_vm_fqdn }}` as host. Fix: `group/ansible.platform.gateway`
in the play's `module_defaults` with the same login anchor. Commit
`ac2062a` (v0.0.50).

## nginx reload after a web edge configuration change — 2026-11-20

20 November 2026, 14:45 CET, fix along the way during the v29 step run (user
authorization, bead bead-wd-0gnz.41). Cause: the web edge handler only ran
`nginx -t`, so a running nginx kept serving the old catch-all server and the
port-80 ACME challenge fix did not take effect. Fix: two more handlers,
`service_facts` and a `systemd_service` reload when nginx runs; a stopped
nginx stays stopped (the certificate stage starts it). Commit `8069ccf`
(v0.0.49). Step job templates 195, 200, 206, 207, 208 now prompt for extra
variables (private `663b0f3`).

## AAP base configuration stage, RHEL update of the AAP VM, snapshot rerun skip — 2026-11-20

Decided by the user on 20 November 2026 (CET; bead bead-wd-0gnz.41),
implemented the same day. Public implementation commit `4689292` (v0.0.48);
private CaC commit `31fb2a7` (v0.0.56). Job template 210 — AutoDeploy-NGNG
12 AAP base config created through the API (inventory AutoDeploy-NGNG,
project 193, EE ee-proj-aap-cac, Credentials 61 and 19, extra variables
prompted at launch). Inventory 10 variables merged with `aap_base_user`.
Project 193 synced (update 5269). No workflow changed, no job launched, no
CaC apply.

User decisions:
- Base content: subscription through a Red Hat service account (vault
  `vaulted_redhat_subscription_client_id`/`_secret`), no manifest in Git,
  force false; hub collection remotes rh-certified and validated
  (console.redhat.com, one content token) and community (galaxy.ansible.com,
  no token); which collections to sync belongs to the use cases.
- Default EE: our ee-proj-aap-cac (ansible-core 2.20), transferred by a hub
  container remote pulling it from the deploying AAP's hub; DEFAULT_EXECUTION_
  ENVIRONMENT set globally. No EE build on the target.
- Controller to hub: one Gateway token of the new AAP, owner a CaC parameter
  (admin for now), used by three Galaxy credentials (rh-certified,
  validated, community on the new hub).
- Base includes MCP access (a Gateway token for MCP clients, stored in the
  private vault), the vault credential and the Git write credential.
- Route timeouts: defaults; set only if a test shows the need.
- No snapshot after the base configuration.
- Fixes along the way authorized: `05-rhel-update.yml` hosts overridable by
  an extra variable (default `autodeploy_target`) and imported by the install
  stage after registration and before snapshot 1; the snapshot task file
  skips the shutdown/start cycle when the snapshot exists.
- Defaults given by the user for the agent (recorded as listed): origin
  registry pulled without credentials; vault password stored inside the
  vault (`vaulted_cac_vault_password`) for the vault credential and the
  re-encryption; Git write credential from its existing vault variable;
  tokens created only when missing; hub repositories with sync false; an
  explicit EE sync; the new AAP pulls from its own hub with the controller to
  hub token; the base tree in a new top-level directory of the private
  repository.

Agent choices:
- F1: `hosts: "{{ rhel_update_hosts | default('autodeploy_target') }}"` and
  `import_playbook` with `vars` in 11 (tested: the play-level variable
  reaches the hosts pattern on ansible-core 2.16 and 2.20), so no separate
  workflow node.
- F2: a `stat` of libvirt's snapshot metadata file and a block with
  `when`; the `creates:` guard on `virsh` is replaced by `changed_when: true`.
- Playbook `12-aap-base-config.yml`, one play on localhost; tree directory
  `aap-base/` (job template extra variable `aap_base_cac_dir`), aligned with
  the later restructuring (bead-wd-0gnz.44); the vault stays the use case's
  `env_variables.yml` (one vault file).
- "Missing" means: no entry for the AAP VM name in the vault dict
  `vaulted_aap_instance_tokens`. Both tokens (hub and MCP) are created and
  written together in one vault write, so one condition covers both and no
  API readback is needed. The hub token is therefore stored in the vault
  too (not requested).
- Vault write: GitHub contents API GET (content and blob SHA at the ref),
  `unvault` with the vault password from the vault, `combine` of the new
  key, `to_nice_yaml`, `vault` with vault ID `cac`, PUT with the SHA to the
  ref's branch (`cac_repository_ref`). Consequence: comments and key order
  in the vault file are lost on such a write.
- Token scopes: read for the hub token (pull only), write for the MCP token
  (as the old implementation's MCP admin token; the MCP server is installed
  read-only by default).
- The token module sets the fact `aap_token`, which the CoP roles would use
  as their login; a play variable `aap_token: ""` outranks it (tested on
  2.20).
- Login and token owner `aap_base_user` (inventory, `admin`) with
  `vaulted_aap_installer.gateway_admin_password`; another user needs its
  own password source.
- Subscription: CoP `controller_license` included directly, settings in
  `aap-base/controller_license.yaml` (loaded by `include_vars`, not a
  filetree_read variable), filters product_name "Red Hat Ansible Automation
  Platform" and support_level "Premium" (the deploying AAP's subscription);
  the service account mapped to `redhat_subscription_client_id`/`_secret` as
  play variables.
- Hub: repositories carry their distribution (`distribution.name`), sync
  false. The EE sync is a direct `ah_ee_repository_sync` task with the
  tree's `timeout` (1800 s): the CoP sync roles wait only about 50 s
  (`collect_async_status` 50 retries of 1 s), too short for a 1 GB image.
  Registry name `autodeploy-origin-hub`, include tag `2.0.0` (the tag of the
  pinned digest on the deploying hub); the EE object pins the digest.
- Default EE id: `ansible.controller.execution_environment` with
  `state: exists`, then `ansible.controller.settings`; the tree's only EE is
  the default.
- Credential names on the new AAP equal those on the deploying AAP (vault
  credential, GitHub AutoDeploy CaC Secrets-NGNG, credential type), so use
  case CaC works on both; new names "Automation Hub rh-certified/validated/
  community/registry"; all in organization Default.
- The job template carries no AAP credential: every task logs in to the new
  AAP, so nothing mixes with the deploying AAP's environment variables.
  Timeout 3600 s.
- Retire does not remove the AAP's vault entry yet (open; a redeploy of the
  same version after a retire would find stale tokens and skip creation).

Checks: ansible-lint production strict 0/0 on 05, 11, 12 and both task files
(temporary config with the deployment version as extra variable and the rhc
role mocked; ansible-core 2.16); syntax check of 05 and 12 on ansible-core
2.20.10; the token condition, the `aap_token` override and the
unvault/combine/vault chain tested on 2.20.10; `filetree_read` of `aap-base/`
tested (CoP extended 4.10) with dummy values.

Open before the first run: `vaulted_cac_vault_password` is not in the vault
yet (the user adds it); the subscription filter assumes a Premium AAP
subscription is available to the service account.

## AAP install stage, port-80 ACME challenge, retire of vhost and snapshots — 2026-11-20

Decided by the user on 20 November 2026 (CET; bead bead-wd-0gnz.41),
implemented the same day. Public implementation commit `4ff9e5b` (v0.0.47);
private CaC commit `be8572c` (v0.0.54). Job template 209 — AutoDeploy-NGNG
11 AAP install created through the API (inventory AutoDeploy-NGNG, project
193, EE ee-proj-aap-cac, Credentials 62, 65, 61, 19, extra variables
prompted at launch). Inventory 10 variables merged with the 11 new keys.
Project 193 synced (update 5267). No workflow changed, no job launched, no
CaC apply.

User decisions:
- Port 80: the catch-all server serves `/.well-known/acme-challenge/` from
  the certbot webroot for every name; everything else unchanged (444).
- Targeting: the deployment version is an extra variable; VM plays use
  `hosts: "aap*-<version>"` against the inventory host of the AAP VM stage,
  hypervisor plays the existing group. No add_host.
- Registration with `rhc` (SCA), the activation key and organization of the
  conversion stage; no AAP RPM repository.
- RHEL update by reusing `05-rhel-update.yml` unchanged. Not built: it
  targets `autodeploy_target` only and cannot reach the VM unchanged (open).
- Cold snapshots before and after the install: shut down, snapshot
  (`virsh snapshot-create-as`, no module), start, wait for SSH; names from
  the CaC.
- The VM trusts the shared CA (anchor plus `update-ca-trust`); growpart and
  XFS growth with disk and partition from the CaC; the AAP name in
  `/etc/hosts`; ansible-core only.
- Installer secrets: option B, the private repository downloaded with the
  GitHub credential and its vault file decrypted with the vault credential,
  as the CaC apply job does; the download is one task file shared by both.
  One shared set of secrets, the vault dict `vaulted_aap_installer` (KISS).
- Installer inventory: a template in this repository, written from the AAP
  2.7 containerized install guide (growth topology, bundle install,
  `hub_seed_collections=false`, `ca_tls_cert`/`ca_tls_key`), with the
  `[ansiblemcp]` group for the MCP server; no `hub_gunicorn_timeout`.
- Installer as `aap_install_user`, async 7200 s, poll 30 s; Gateway ping on
  the VM against the shared CA; public ping through the hypervisor's nginx.
- AAP vhost written only here: Let's Encrypt certificate, upstream verified
  with the shared CA, login rate limit, `nginx -t` before the reload.
- Retire: removes the AAP vhost and the VM snapshots.

Implementer choices: playbook `11-aap-install.yml` with task files
`tasks/aap-vm-cold-snapshot.yml` (imported twice) and
`tasks/private-repository-download.yml`; templates in `playbooks/templates/`;
power-off wait on the QEMU pid file (libvirt reports "shutdown" while the
guest is still stopping); snapshot idempotency through libvirt's snapshot
metadata file; `community.general.filesystem` for the XFS growth; the CA
anchor file doubles as `ca_tls_cert`, the CA key goes into the bundle
directory (0600); the rate limit zone in its own `conf.d` file (shared by all
AAP vhosts), zone size 10m; `redis_mode` and the PostgreSQL admin user from
the guide's growth example as CaC values; no `mcp_*` variables (all
optional); retire deletes snapshots before undefining the VM (libvirt refuses
otherwise). Checks: ansible-lint production strict 0/0 on the changed
playbooks and task files (deployment version given as a lint extra variable
for the templated hosts pattern); template render test.

## Environment names removed from the public repo — 2026-11-20

20 November 2026 (CET), approved by the user: the public repo must not name hosts.
20 hostnames in this history and one in the README were replaced with generic terms
("the test hypervisor", "the deploying AAP's URL", `<label>.vXY.<zone>`). Older Git
revisions still contain them. v0.0.46.

## Shared AutoDeploy CA confirmed, given to the AAP installer — 2026-11-20

20 November 2026 (CET), decided by the user (confirms the decision of 19 November).
Every AAP deployed by AutoDeploy gets its service certificates from one shared
AutoDeploy CA: the installer receives it through `ca_tls_cert`/`ca_tls_key` (AAP 2.7
install guide, custom TLS certificates: "the installation program automatically
creates TLS certificates for each Ansible Automation Platform service using your
provided CA certificate"). The test hypervisor trusts that CA so its nginx verifies the AAP VM's
certificate (`proxy_ssl_verify on`), and hubs in a deployment chain trust each other
without exchanging CAs.

Alternative considered: each installer's own CA (key stays on its VM, never in Git,
smaller blast radius) with a CA exchange after every install and in every chain link.
Accepted trade-off: a leaked shared key affects all AAPs; the key is vault-encrypted in
the private repo and decrypted only during install; the CA secures only internal
connections (the public side uses Let's Encrypt). For real production an
intermediate CA per environment from a real PKI would be used. CA material not
generated yet (validity to be decided). v0.0.45.

## AAP DNS record and certificate stage, retire of the certificate — 2026-11-20

Decided by the user on 19 November 2026 (CET; bead bead-wd-0gnz.41),
implemented 20 November 2026. Public implementation commit `8da24c5`
(v0.0.44); private CaC commit `c8545e0` (v0.0.45). Job templates created
through the API: 207 — AutoDeploy-NGNG 02 AAP DNS publish (Credential 64) and
208 — AutoDeploy-NGNG 10 AAP certificate request (Credential 62); inventory
AutoDeploy-NGNG, project 193, EE ee-proj-aap-cac. Project 193 synced once
(update 5266). No inventory variable added, no CaC apply, no job launched, no
workflow changed.

User decisions:
- AAP DNS record: `02-host-dns-publish.yml` reused unchanged through its own
  job template; its extra variables set `host_dns_record` and `host_fqdn` to
  the AAP name. The record points to the hypervisor's public address.
- Certificate: enable and start nginx, then `certbot certonly --webroot` for
  the AAP name into the webroot the web edge stage created. Account address
  from the CaC. No temporary nginx configuration, no placeholder vhost: the
  AAP vhost is written once, after the AAP install.
- Retire: the certificate of a retired version is removed by the instance
  retire job.

Implementer choices: playbook name `10-aap-certificate-request.yml`; job
template names with the playbook numbers 02 and 10; JT 208 timeout 900 s;
the CaC variable name `host_certbot_email` (hypervisor certbot account); the
webroot path fixed in code as in the web edge stage; retire uses `certbot
delete` guarded by `removes:` on the live directory, in the hypervisor play
before the inventory, DNS and live list changes. Checks: ansible-lint
production strict 0/0 on 02, 10 and instance-retire; syntax check.

Open before the first run: `host_certbot_email` is not in the CaC (no value
known). The web edge stage's catch-all port-80 server answers every unknown
name with 444 and nothing serves `/.well-known/acme-challenge/`, so the
HTTP-01 challenge for the AAP name fails until a port-80 server for that name
or the challenge path exists; the user's decision is pending.

## AAP VM inventory host and login proof, retire of the host — 2026-11-19

Decided by the user on 19 November 2026 (CET; bead bead-wd-0gnz.41),
implemented 19 November 2026. Public implementation commit `a7e7a0a`
(v0.0.43); private CaC commit `eb33799` (v0.0.43). AAP changes through the
API: Credential 66 AAP API-NGNG attached to JT 206, Credential 62 (hypervisor machine
credential) attached to JT 205; Inventory 10 variables merged with the 13
missing CaC keys (`aap_version_short`, `aap_vm_*`, `aap_vm_connection`),
existing keys unchanged, live equal to the CaC; Project 193 synced once
(update 5265). No CaC apply, no job launched.

User decisions:
- Step 09 creates the AAP VM's host `aap27-vXY` in the AAP inventory
  AutoDeploy-NGNG at run time (`ansible.controller.host`), with
  `ansible_host` from the reservation `aap`, `ansible_fqdn`
  `aap27.vXY.<dns_zone>` and `ansible_ssh_common_args` with a ProxyCommand
  through the test hypervisor's managed port as the automation account. The values are
  defined once, in the CaC dict `aap_vm_connection`; the same run reaches the
  VM with `add_host` from that dict.
- After the VM starts: `wait_for_connection` through the jump, then `ping`
  with become. Credential 62 covers both hops.
- Only the first AAP VM (fixed reservation `aap`); further VMs with DHCP
  addresses are future work (bead-wd-0gnz.42).
- Retire: one `ansible.controller.host state: absent` per retired version.

Implementer choices: the dict name `aap_vm_connection`; the jump address
`robot_expected_server_ip` and port `host_ssh_port`; the wait and the ping
run in the same play, delegated to the added host; the inventory host is
recorded right after the VM is created, before the wait; in the retire job
the host removal runs before DNS. Checks: ansible-lint production strict 0/0
on both playbooks; render test of `aap_vm_connection` for v29.

## AAP VM create stage, deployment version input, retire of the VM — 2026-11-19

Decided by the user on 19 November 2026 (CET; exact times in bead
bead-wd-0gnz.41), implemented 19 November 2026. Public implementation commit
`470b68d` (v0.0.42); private CaC commit `d778bd3` (v0.0.42). Job template 206 —
AutoDeploy-NGNG 09 AAP VM create created through the API (inventory
AutoDeploy-NGNG, project 193, EE ee-proj-aap-cac, Credential 62); Project 193
synced once (update 5259). No CaC apply, no job launched, no workflow changed.

User decisions:
- Image: the golden image `/opt/images/goldimg-vm-1.disk.qcow2` (step 08),
  copied into the vms pool.
- Old baseline technologies only: copy (`remote_src`), `qemu-img resize`
  (60G), `virt-customize`, virt-install (here through
  `community.libvirt.virt_install`). No cloud-init. Filesystem growth stays in
  the later installation step.
- virt-customize: FQDN as host name; the automation account with the key of
  Credential 62 (public key from `host_authorized_keys`) and its sudo rule as
  in the host access bootstrap; empty machine-id, `subscription-manager
  clean`, SELinux relabel. No host-key generation or pinning (host-key
  checking off).
- virt-install: sizes from the CaC (4 vCPU, 20480 MiB, 60G), network
  `internal`, fixed MAC read from the reservation `aap` in
  `net_internal.reservations`, autostart, RHEL 9 OS type (virtio).
- Naming: `aap27-vXY`, FQDN `aap27.vXY.<dns_zone>`; the AAP version
  (`aap_version_short`) is CaC config.
- Deployment version: optional launch variable `deployment_version`
  (neutral name, chosen by the implementing agent); set, it must be live and
  is published without drawing; empty, step 01 draws as before.
- Access: static CaC inventory host with ProxyCommand through the test hypervisor and
  the same credential for both hops. Not built: a static host name cannot
  carry the version (open question to the user).
- No firewall rule VM to hypervisor.
- Retire: AAP VM (destroy and undefine) and its disk removed per retired
  version, before DNS and the live list; the play stops the whole run on
  failure.
- After create: wait for the connection through the jump and a login plus
  sudo check. Not built, depends on the inventory host above.

Implementer choices: playbook name `09-aap-vm-create.yml`; reruns skip resize
and virt-customize once `/etc/libvirt/qemu/<name>.xml` exists; disk keeps the
image's mode (`mode: preserve`); osinfo `rhel9.0` (not checked against
the test hypervisor's osinfo-db); JT timeout 3600 s. Checks: ansible-lint production
strict 0/0; render tests of the version expression, the virt-customize
arguments and the CaC templates under loop variables.

## AAP host CA trust playbook removed — 2026-11-19

19 November 2026, approved by the user. The CA was added to the AAP host's
trust store once by hand over SSH (user's permission), so
`playbooks/aap-host-ca-trust.yml` (commit `0522679`) and the inventory host
`aap-platform` were never used. Removed both. Future AAPs (AAP deployment) get the shared
CA through the installer instead; the need recurs there, but not in this form.

## Reboot check: libvirt daemons need not be running — 2026-11-19

19 November 2026, 11:30 CET, within the user's run authorization; found by reading
step 07 before its first run. RHEL 9's modular libvirt daemons are socket-activated
and exit after 120 s idle, so asserting them "running" after the reboot could fail
on a healthy host. Step 07 now requires them enabled only; its network and pool
reads already prove they answer.

## CaC apply uses a fixed async dir — 2026-11-19

Implemented 19 November 2026, 10:22 CET. Public commit `b9b6312` (v0.0.39).
Cause: JT 204 (job 5175) failed in `collect_async_status` with "could not
find job": `aap_configuration_async_dir` defaults to empty and ansible-core
2.20 in the EE did not find the async results. Fix: `aap-cac-apply.yml` sets
`aap_configuration_async_dir: /tmp/.ansible_async`.

## AAP host trusts the AAP installer CA — 2026-11-19

Decided by the user on 19 November 2026 (CET; exact time not recorded),
implemented 19 November 2026, 09:57 CET. Public commit `0522679` (v0.0.38); private CaC commit
`596dbaa` (v0.0.37). Cause: JT 204 — AutoDeploy-NGNG CaC apply (job 5146)
failed with CERTIFICATE_VERIFY_FAILED on the deploying AAP's URL, whose
certificate the AAP installer's own CA signed; neither the AAP host's RHEL
nor the EE trusted that CA.

- The RHEL host under AAP trusts AAP's CA: `playbooks/aap-host-ca-trust.yml`
  copies the installer CA, already on the host, into the trust anchors
  (`remote_src`, so it stays out of Git) and runs `update-ca-trust` in a
  handler (no module exists for it).
- Jobs see it without change: AAP's "Paths to expose to isolated jobs"
  already holds `/etc/pki/ca-trust:/etc/pki/ca-trust:O` (installer value),
  so the planned extra read-only mount of `extracted` was not added.
- Fewest objects: host 51 — aap-platform in the existing inventory
  AutoDeploy-NGNG, in no group; the hypervisor workflow plays target only `autodeploy_target`
  and `localhost`, so no hypervisor workflow job can reach it. Variables
  `ca_trust_source_path`, `ca_trust_anchor_name` are its host variables.
- Not done: the job template and SSH credential. No AAP credential is known
  to hold a key authorized for `aap_service` on the AAP VM; it must be added
  by the user first.
- Future AAPs (AAP deployment): one shared AutoDeploy CA, certificate plain and key
  vault-encrypted in the private repository, given to the installer as
  `ca_tls_cert`/`ca_tls_key`; the VM setup trusts it before the installer
  runs. Decided, not implemented; no CA generated.
- Rejected: EE rebuild with the CA; routing AAP calls via the public address
  (Let's Encrypt certificate); copying the Let's Encrypt certificate every 90
  days; merging a CA bundle at run time from a credential.

## Remaining self-defined configuration moved to the CaC; two simplifications — 2026-11-19

Decided by the user on 19 November 2026 (CET; exact time not recorded),
implemented 19 November 2026, 06:51 CET (v0.0.37). Implementation commit
`01d5ec5`; the private repository's CaC commit is `2c0c96a` (v0.0.36). Settles the points the previous entry left open.

- Moved into the CaC (inventory AutoDeploy-NGNG, plain), no defaults in code:
  - automation account name: `host_automation_user` (`ansible`, the user of
    the AAP machine credential, unchanged); used for the account, its key
    lookup, its sudoers file, the connection switch and, as a job-time
    template, in `host_ssh_allow_users`
  - sudo rules: `host_automation_sudo_rule` (job-time template on
    `host_automation_user`) and `host_wheel_sudo_rule`
  - host naming: `host_short_name`, `host_dns_record`, `host_fqdn` as job-time
    templates from `dns_host_label`, the deployment version and `dns_zone`;
    one definition for the base and DNS stages
  - counter file path: `counter_file_path` (deployment version, instance retire)
  - internal network: `net_internal.forward_mode`, `nat_port_start`,
    `nat_port_end`
  - rclone retries: `images_rclone_retries`, `images_rclone_low_level_retries`
  - nginx catch-all ports: `host_web_edge_http_port`, `host_web_edge_https_port`
  - `cac_usecase` and `cac_repository_ref`: removed from `aap-cac-apply.yml`,
    set in the extra variables of job template "AutoDeploy-NGNG CaC apply"
    (CaC and AAP, id 204); command line runs pass them with `-e`.
- Kept in code: third-party facts (EPEL and convert2rhel repository and GPG
  key URLs).
- Simplified: the internal network's `<bridge>` drops `stp='on' delay='0'`
  (libvirt's defaults, same result); the image download's free-space check
  reads `df --output=avail -B1G /opt` instead of matching mount candidates,
  still only when an image is missing (`df` rounds up to whole GiB).
- Rollout: as before, the AAP inventory gets the new variables only when the
  CaC is applied; until then hypervisor workflow jobs of this version fail on undefined
  variables. Job template 204's extra variables were updated in AAP directly
  (only that change), so the CaC apply job itself works before the next apply.

Checks: `ansible-lint --profile production --strict` 0 failures, 0 warnings;
syntax check of all playbooks in `ee-proj-aap-cac@sha256:e6451a10…`;
`filetree_read` of the private tree: every variable the playbooks reference is
defined, the job-time templates render (`<label>-v26`, `<label>.v26.<zone>`),
a list element template in inventory variables renders at job time (EE test);
`net-internal.xml.j2` and `00-default.conf.j2` render with the CaC values;
job template 204 from `filetree_read` matches AAP. Not executed in AAP.

## Configuration separated from execution code; only secrets encrypted — 2026-11-19

Decided by the user on 19 November 2026 (CET; exact time not recorded),
implemented 19 November 2026, 06:20 CET (v0.0.36). Implementation commit
`e7b2bf2`; the private repository's CaC commit is `540a2e2` (v0.0.35). Supersedes the 2026-11-19 choice of a fixed
play variable for `/opt/images` in `04-storage.yml` and the shared
`playbooks/vars/` files.

- Rule: all configuration lives in the private CaC; this repository holds
  execution code only. Playbooks read CaC inventory variables (inventory
  AutoDeploy-NGNG) directly and carry no defaults for configuration values;
  a missing value fails where Jinja uses it. No extra asserts were added.
- `playbooks/vars/` is removed (4 files) with every `vars_files`
  reference; its 10 values are inventory variables now
  (`host_selinux_default_state` became `host_selinux_state`, no default).
  The post-reboot check still reads the same variables as the setup stages;
  it derives the list of boot services from them plus `firewalld` (started
  by the firewall role).
- Moved from code into the CaC as well: `host_bootstrap_user` (root),
  `images_min_free_gib` (80), `images_download_timeout` (21600), `dns_ttl`
  (600), the base, virtualization and web edge package lists, SELinux policy
  and booleans, `host_storage_plain_dirs` (`/opt/images`), the firewall's
  public services, the fail2ban jails (whole dict, including ignoreip and
  the sshd port as job-time templates) and the bridge SSH port
  (`host_ssh_internal_port`, 22): 13 more variables. `AllowUsers` is no
  longer a stored template: the bootstrap adds it from
  `host_ssh_allow_users`, as it adds Port and ListenAddress.
- Kept in code as mechanics: module parameters, retries, reboot and wait
  timeouts, API endpoints, file locations of drop-ins, port 22 of a fresh
  installation and of the firewalld ssh service, the rasdaemon workaround,
  SELinux type `virt_image_t`, modes of root-only secret files, defaults for
  optional data keys or API answers.
- Left open for the user (not decided here): the automation account name
  `ansible` and the passwordless sudo policy for it and wheel; the software
  source URLs (EPEL, convert2rhel repository and GPG keys); the nginx base
  configuration and catch-all vhost (ports 80/443) and the internal network
  template's fixed values (NAT, port range, STP); the host naming scheme
  `<label>-<version>` / `<label>.<version>.<zone>`; the rclone retry counts
  and the `/opt` mount candidates of the free-space check; the counter file
  path in the private repository; `cac_usecase` and `cac_repository_ref`
  defaults of `aap-cac-apply.yml`, which are bootstrap inputs of the job that
  applies the CaC itself.
- The private repository now encrypts only real secrets; its non-secret
  values became plain text there (same decision, recorded there).
- Rollout: the AAP inventory gets the new variables only when the CaC is
  applied; until then hypervisor workflow jobs of this version fail on undefined variables,
  because the project updates on launch.

Checks: `ansible-lint --profile production --strict` 0 failures, 0
warnings; syntax check of all playbooks in `ee-proj-aap-cac@sha256:e6451a10…`
(ansible-core 2.20.10); `filetree_read` of the private tree in the same EE:
every variable the playbooks reference is defined by inventory variables,
credential injectors, surveys, job template extra variables or the
workflow artifact, and the inventory's job-time templates render. A
script-inventory test in the EE showed templates in inventory variables
render at job time. APME not run (not installed). Not executed in AAP.

## CaC apply job template — 2026-11-19

Requested by the user on 19 November 2026 (CET; exact time not recorded),
implemented 19 November 2026, 06:05 CET (v0.0.35). No playbook change; the
job template is defined in the private repository's CaC, commit `22b887e`
(v0.0.34).

- JT 204 — AutoDeploy-NGNG CaC apply runs `playbooks/aap-cac-apply.yml`
  from project AAP AutoDeploy-NGNG in EE ee-proj-aap-cac, inventory
  AutoDeploy-NGNG (holds `localhost` with a local connection), timeout
  3600 s, no simultaneous runs. Not a hypervisor workflow step.
- Only `cac_repository` (owner/name) is set as an extra variable;
  `cac_usecase` and `cac_repository_ref` keep the playbook defaults.
- Credentials: GitHub AutoDeploy CaC Secrets-NGNG, AAP API-NGNG and the
  deploying AAP's existing vault credential "aap_autodeploy_configascode-secrets
  CaC vault cred" (vault ID `cac`), whose password decrypts the private
  `env_variables.yml`. The vault credential is not part of the CaC: its value
  would have to be stored in the vault it unlocks.

## Hypervisor workflow template — 2026-11-19

Requested by the user on 18 November 2026 (CET; exact time not recorded),
implemented 19 November 2026, 06:05 CET (v0.0.34). Record commit
`9088373`; no playbook change. The workflow is defined in the private
repository's CaC, commit `e44b5cf`.

- Workflow 203 (now AutoDeploy-NGNG Hypervisor deploy) chains the job templates 00 to 08
  strictly on success, no failure or always branches: no playbook header asks
  for a cleanup step, and the reinstall stage must never be retried
  automatically. Simultaneous runs are not allowed.
- The workflow carries the same three-question survey as the reinstall job
  template (server number, IPv4, `ERASE <number>`). Workflow survey answers
  reach every node as extra variables, so the operator confirms once per run;
  storing answers on the node would remove the confirmation. The reinstall
  playbook still checks them against the configured target.
- The deployment version passes from node 01 to later nodes as a `set_stats`
  artifact (`autodeploy_deployment_version`), used by the host DNS stage and
  the base host stage inside host setup. This is the documented interface:
  after node 01 the counter holds the next number and all live versions, so
  later nodes cannot tell this run's version from it. No other node
  publishes or consumes artifacts.
- Project 193 — AAP AutoDeploy-NGNG was updated to `9f3e5d3` (project update
  5145, successful) before the workflow was created. The workflow was not
  launched: node 00 erases a live server.

## Hypervisor workflow: login rate limit moves to the AAP deployment, storage stage creates /opt/images — 2026-11-19

Decided with the user on 19 November 2026 (CET; exact time not recorded),
implemented 19 November 2026, 06:00 CET (v0.0.33). Implementation commit
`7d270c5`. No CaC change; the private repository records the decision too.

- The nginx login rate limit leaves the hypervisor workflow: it protects AAP's login, so it
  comes with the AAP deployment, like starting nginx. `09-web-edge.yml` no longer renders
  `conf.d/limits.conf`, `templates/limits.conf.j2` is removed, and
  `nginx_rate_limit_zone` / `nginx_rate_limit_rate` are no longer required.
  This closes the open item that these two were not set in the CaC.
  `nginx.conf.j2` never referenced the zone; the remaining base config
  (`nginx.conf`, `00-default.conf`) passes `nginx -t` (nginx 1.24, UBI 9).
  the AAP deployment must bring back: `/etc/nginx/conf.d/limits.conf` with
  `limit_req_zone $binary_remote_addr zone=<zone>:10m rate=<rate>;` and the
  AAP vhost's `limit_req zone=<zone> burst=<burst> nodelay;` plus
  `limit_req_status 429;` on the login locations, as the old production
  templates do. A host already set up by an earlier hypervisor workflow run keeps its
  `limits.conf`; the hypervisor workflow does not delete it.
- The storage stage also creates `/opt/images` as in production: `root`,
  group `libvirt`, mode `2775`, SELinux type `virt_image_t` (label rule and
  directory, in the same two tasks as the pool directories). It is a plain
  directory, not a libvirt pool. Simplest form chosen: a fixed play variable
  in `04-storage.yml`, no new CaC setting, since the path and owner are fixed
  production layout. The libvirt group comes with the virtualization
  stage's packages. The task count is unchanged (32 tasks, 5 handlers).
  `08-images-download.yml` already says the directories, label and owner
  come from the storage stage; its CaC destinations are under `/opt/images`.
  `07-host-reboot-verify.yml` checks pools, not directories; unchanged.
- Not in scope: production's `/opt/vmbackups` (`root:root`, `0755`,
  `virt_image_t`) is not created.

Checks: `ansible-lint --profile production --strict` 0 failures, 0 warnings;
syntax check of 06, 07 and 08 inside the AAP EE (`ee-proj-aap-cac@sha256:e6451a10…`)
pass without warnings.

## Credential type renamed to "AAP CaC repo read-write token" — 2026-11-19

Decided with the user on 19 November 2026 (CET; exact time not recorded),
implemented 19 November 2026, 05:55 CET (v0.0.32). The change is in AAP and
in the private repository, commit `fe897b7` (v0.0.31); this record is
commit `ae36704`. No playbook change.

- Credential type 50 — "GitHub Counter Writer-NGNG" is now "AAP CaC repo
  read-write token". Credential 61 — GitHub AutoDeploy CaC Secrets-NGNG uses
  it. The injected variables stay `counter_git_username` and
  `counter_git_token`, so `01-deployment-version-assign.yml`,
  `aap-cac-apply.yml` and `instance-retire.yml` are unaffected.
- Older entries below keep the old type name as history.

## Hypervisor workflow base host trimmed: accounts and all SSH in the bootstrap, nginx installed but not started — 2026-11-18

Decided with the user on 18 November 2026 (CET; exact times not recorded),
implemented 19 November 2026, 05:50 CET (v0.0.30). Implementation commit
`230076f`; the CaC values that go with it are in the private repository,
commit `08561d1` (v0.0.29).

- Accounts and SSH: the personal account (`host_users`, keys, `wheel` with
  passwordless sudo) is created by `03-host-access-bootstrap.yml` next to
  `ansible`. All SSH configuration lives in that stage: `AllowUsers`
  (`host_ssh_allow_users`, exactly `ansible` and the personal account) is in
  the shared SSH settings from the first sshd change, so the login proof on
  the managed port runs with it; `net.ipv4.ip_nonlocal_bind` is set before
  sshd uses any address; the final listen addresses are the public address on
  the managed port and the internal bridge address on port 22. The interim
  `0.0.0.0` listen is gone: with nonlocal bind sshd listens on the public
  address on 22 and the managed port plus the bridge during the transition;
  the dual-port proof is unchanged. The bridge sits in firewalld's libvirt
  zone (ssh allowed); the public zone still closes port 22.
- `aap_hypervisor` leaves the hypervisor workflow (user, keys, `AllowUsers` entry); it comes with
  the AAP installation in the AAP deployment.
- The host setup stages `06-users.yml` and `08-sshd.yml` are removed; the
  other stage files keep their numbers. The host setup has eight stages,
  32 tasks and 5 handlers; the bootstrap has 20 tasks.
- Web edge: nginx is installed and configured (base config, shared
  dhparams) but neither enabled nor started; the AAP deployment starts it. The reload
  handler is gone (a reload of a stopped unit starts it); `nginx -t` stays.
  The shared basic-auth file (`host_nginx_htpasswd`) is no longer installed:
  the AIOps project, its only user, installs it with its own vhost.
- fail2ban keeps only the sshd jail (journal backend, no log file needed).
  The nginx jails and the `nginx-444` filter move to the AIOps project.
  Checked before removing: the EL9 nginx package ships its log files as
  `%ghost` (not created on install), and fail2ban 1.1.0 (EPEL 9) refuses its
  configuration when a jail finds no log file, so those jails would have
  broken fail2ban on a host where nginx never ran.
- Reboot and verify: nginx is no longer an expected running service, and the
  check that ports 80 and 443 answer from outside is removed, since nothing
  listens there until the AAP deployment. It has 14 tasks.
- Open: `nginx_rate_limit_zone` and `nginx_rate_limit_rate` (nginx base
  `limits.conf`) are still not set in the CaC; a hypervisor workflow rerun after the AAP deployment changes
  the nginx base config without reloading nginx.

Checks: strict ansible-lint (production profile) 0 failures, 0 warnings on
the whole repository against the pinned collections; syntax check of the
bootstrap, host setup, web edge and reboot verify playbooks inside
`ee-proj-aap-cac@sha256:e6451a10…`, no deprecation warnings; render check of
the CaC in the same EE (accounts, `AllowUsers`, transitional and final
listen addresses). APME was not rerun. Not executed against a server.

## Hypervisor workflow job templates named `AutoDeploy-NGNG <workflow tag> NN <step>` — 2026-11-18

Decided with the user on 18 November 2026 (CET; exact time not recorded),
implemented 19 November 2026, 05:42 CET. Version v0.0.29, no playbook change;
the job templates live in AAP and in private CaC commit `83c18a6` of the
companion repository.

- One job template per playbook, named `AutoDeploy-NGNG <workflow tag> NN <step>`, NN
  the playbook number: 00 Provider reinstall, 01 Deployment version, 02 Host
  DNS publish, 03 Host access bootstrap, 04 RHEL convert, 05 RHEL update,
  06 Host setup, 07 Host reboot verify, 08 Images download.
- Credentials follow each playbook header: 02 the DNS credential; 03 the
  machine credential and the AAP credential; 04 the machine credential and
  the subscription credential (which injects `rhsm_org_id` and
  `rhsm_activation_key`); 05 to 07 the machine credential; 08 the machine
  credential and the rclone credential.
- The image download job template's timeout (111600 s) exceeds the per-image
  `images_download_timeout` (default 21600 s) times the number of images
  (5) plus an hour for the checksums, so it never cuts off a download that
  is still inside its own limit.
- The GitHub credential is renamed from "GitHub Counter Writer-NGNG" to
  "GitHub AutoDeploy CaC Secrets-NGNG" (user decision, 18 November 2026,
  CET): it is the general read/write token for the private repository; the
  deployment version step writes the counter with it and
  `playbooks/aap-cac-apply.yml` reads the tree with it. The playbook's
  header and the README refer to the new name (v0.0.31); private CaC commit
  `3f39469` (v0.0.30). The variables `counter_git_username` and
  `counter_git_token` keep their names.

## Managed SSH port set in the host access bootstrap, public NIC detected, test hypervisor chosen — 2026-11-18

Decided with the user on 18 November 2026 (CET; exact time not recorded,
implemented 15:56 CET). Implementation commit `1593726` (v0.0.28), private
CaC commit `9abb493` of the companion repository.

- The managed SSH port value is set in the private vault (`host_ssh_port`).
- The switch to the managed port moves from the SSH stage of the host setup
  (`playbooks/host/08-sshd.yml`) into `playbooks/03-host-access-bootstrap.yml`,
  still on Rocky Linux, right after root and password login are turned off.
  The conversion (in place, keeps the setting), update, host setup, reboot
  check and image download then run on the managed port. Reason: one port for
  every stage after the bootstrap, set where the access is created.
- Kept from the earlier design: the dual-port safety net (22 and the managed
  port, login and sudo proven on the managed port, then 22 dropped), port 22
  closed on the public zone only, the managed port open to everyone, the port
  recorded as `ansible_port` on the AAP inventory host and removed by the
  reinstall. The bootstrap's job template therefore needs the AAP API
  credential; the host setup no longer does.
- Added for Rocky Linux: SELinux enforces on the fresh installation, so the
  sshd role labels the port `ssh_port_t` (`sshd_manage_selinux`, which calls
  the certified selinux role) before sshd binds it. Whether firewalld is
  installed and running on the provider's image is not proven by the old
  repository or its analyses (the old access step accepted it active or
  absent, and the old firewall stage installed it), so the bootstrap runs the
  certified firewall role, which installs, enables and starts it, binds the
  public interface to the public zone and opens the managed port. Its default
  public zone keeps ssh open until the proof.
- In the bootstrap sshd listens on all IPv4 addresses, not on the public
  address: `net.ipv4.ip_nonlocal_bind` is set only in the host setup, and
  without it sshd could start at boot before the address is up during the
  conversion and update reboots.
- The SSH stage of the host setup keeps what needs the libvirt bridge and the
  users: `net.ipv4.ip_nonlocal_bind`, the final listen addresses (public
  address on the managed port, bridge address on 22) and `AllowUsers`; 3 tasks
  instead of 10. The firewall stage keeps the web ports only. The reboot
  check is unchanged apart from comments: its checks stay correct. The
  conversion and update stages make no port assumption; they use the
  inventory port.
- `host_public_interface` is dropped. The host has a single NIC; the public
  interface is the gathered `ansible_facts['default_ipv4']['interface']`,
  used where the public zone is bound, now in the bootstrap.
- `net_internal` (bridge, MAC, domain, address, netmask, DHCP range,
  reservations, DNS hosts, UUID) is copied unchanged from the old hypervisor
  repository's vault into the private CaC. The source holds no deployment
  version or a name derived from one; the old per-deployment renaming only
  added versioned names at run time and is not carried over.
- The test server for the hypervisor workflow end-to-end run is the test hypervisor; its current AAP
  instance may be erased for it.

Open, not decided: `AllowUsers` is applied in the host setup without its own
login proof (a missing `ansible` entry would only show at the reboot check);
the SELinux port label is expected to survive the in-place conversion, which
only a real run can show.

## Collections resolved only from private automation hub — 2026-11-18

Decided with the user on 18 November 2026 (15:38 CET). The project keeps
`collections/requirements.yml` without a source: every pinned collection and
its dependencies are added to private automation hub instead, Red Hat
certified and validated content from the hub's Red Hat remotes and community
content from Galaxy through the hub's community remote. The list the hub needs
is `pah_requirements_autodeploy` in the private repository; it is merged into
the shared hub remotes, never replacing them.

## Hypervisor workflow credentials carried over from the old repositories — 2026-11-18

The remaining hypervisor workflow stage secrets were taken unchanged from the frozen old
sources and added to the private `env_variables.yml`: the GoDaddy API token,
the public DNS zone and host label, and the Red Hat subscription organization
ID and activation key from the old hypervisor repository, and the AAP API
token the old CaC used for the production AAP. Nothing was regenerated.

Three credentials carry them, each injecting only the variables its stage reads:

- `GoDaddy DNS-NGNG` (custom type of the same name, secret `api_token`,
  injects `dns_godaddy_token`) for `AutoDeploy-NGNG 02 Host DNS`.
- `Red Hat Subscription-NGNG` (custom type of the same name, `org_id` and
  `activation_key`, both secret because the organization ID is an environment
  detail; injects `rhsm_org_id` and `rhsm_activation_key`) for
  `AutoDeploy-NGNG 04 RHEL convert`.
- `AAP API-NGNG` (built-in type `Red Hat Ansible Automation Platform`, host
  and OAuth token, `verify_ssl` true) for the stages that call
  `ansible.controller`: `AutoDeploy-NGNG 00 Provider reinstall` and
  `AutoDeploy-NGNG 06 Host setup` (its SSH step records the managed port).

The DNS stage's non-secret inputs are inventory variables of
`AutoDeploy-NGNG`: `dns_zone` and `dns_host_label` from vaulted values, and
`dns_host_ipv4` from the same `vaulted_robot_expected_server_ip` as
the test hypervisor's `ansible_host`, so the address is stored once.

The AAP token belongs to a personal admin token of the old automation and has
an expiry date; replacing it with a dedicated service account token is a
follow-up, not part of this change.

## CaC in the Community of Practice layout, applied by aap-cac-apply.yml — 2026-11-18

Decided with the user on 18 November 2026. The CaC in the private repository
uses the layout, variable names and secret convention of the Ansible
Community of Practice (CoP) collections `infra.aap_configuration` and
`infra.aap_configuration_extended`, at the latest versions 4.11.1 and 4.13.1.
Where a layout or naming choice comes up, the CoP defaults win over earlier
conventions of this project.

Why: the CoP export (`filetree_create`) and the CoP apply (`filetree_read`
followed by `dispatch`) then use the same tree and the same names, so an
export of the live AAP compares one to one with the repository, and the
standard CoP tooling, including `object_diff` for removing objects that are no
longer in the CaC, works without translation.

It supersedes two earlier decisions: the `_<use case>` suffix on CaC
variables (now plain CoP names such as `controller_credentials` and
`controller_templates`, the name `dispatch` reads for job templates) and the
`vault_` prefix (now `vaulted_`).

The tree: each use case is one directory, `usecases/<use case>/`, laid out as
`filetree_create` writes it with `omit_id: true`.
Organization-less objects (credential types) are files at its root;
everything else is under `<organization>/controller_<type>.d/`, one file per
object named after it, with inventories, hosts and groups in a subdirectory
per inventory. `filetree_read` reads it with
`controller_configuration_filetree_read_layout: create` and `dir_orgs_vars`
set to the use case directory. That role takes one root per run, so use cases
stay separate and are applied one at a time. Only `autodeploy` exists today.

Secrets: one vault-encrypted `env_variables.yml` per use case, the CoP env
variables file, holding `vaulted_*` values. Credential inputs use the name
`filetree_create` generates, `vaulted_controller_credentials_<credential
name>_<input>`; values that feed inventory variables keep a short name with
the new prefix (`vaulted_robot_expected_server_ip`). The values were carried
over unchanged; only the names changed. `secrets_vault.yml` is gone.

`pah_requirements_autodeploy` stays as it is, in `pah_requirements.yml` at the
use case root. It is not a CoP variable: the PAH stage of
`aap_autodeploy_configascode` reads `pah_requirements_<use case>` and merges
it into shared hub remotes, while the CoP `hub_collection_remotes` would
replace a remote's whole requirements list. `state/deployment_counter.yml`
stays where it is; the counter playbooks read that path.

The apply job is the public repository's `playbooks/aap-cac-apply.yml`,
unnumbered and started by hand. It downloads the private repository as a
GitHub API tarball (`cac_repository`, `cac_repository_ref`) with the existing
"GitHub Counter Writer-NGNG" credential, because an AAP job only sees its own
project; on the command line `cac_repository_path` points at a checkout
instead. The vault password comes from an AAP vault credential, the AAP
connection from a "Red Hat Ansible Automation Platform" credential. The
playbook sets `aap_hostname` and `aap_validate_certs` from `AAP_*` or
`CONTROLLER_*` environment variables, because the CoP version check reads
only the `AAP_*` names.

## Drive access as an AAP credential — 2026-11-18

Decided with the user on 18 November 2026. The Google Drive rclone
configuration is an AAP credential, never an inventory variable: the
credential type "Google Drive rclone-NGNG" (one secret, multiline field
`rclone_conf`) injects it as the extra variable `images_rclone_conf`, and the
credential "Google Drive rclone-NGNG" holds the value from the vault
(`vault_images_rclone_conf`). AAP stores it encrypted and hands it only to
the job that uses the credential. The image download stage reads
`images_rclone_conf`; playbooks do not read `vault_` names.

The earlier wiring, an inventory variable `vault_images_rclone_conf` read
directly by the playbook, was a mistake and was corrected before the CaC was
ever applied.

## Test hypervisor in the AutoDeploy-NGNG inventory — 2026-11-18

Decided with the user on 18 November 2026. The test hypervisor host is added to
the new inventory `AutoDeploy-NGNG`, in the group `autodeploy_target` that
the host stages target. Its `ansible_host` is the expected server address
from the vault (`vault_robot_expected_server_ip`); the SSH port is the
default 22, so no `ansible_port` is set at first.

The SSH stage records the port it manages as `ansible_port` on this host
entry, and the provider reinstall removes it again. The inventory variables
`aap_inventory_name: AutoDeploy-NGNG` and `aap_inventory_host_name` name the inventory and host for those two tasks.

The test hypervisor's entry in the old inventory is untouched.

## Images the test hypervisor downloads — 2026-11-18

Decided with the user on 18 November 2026. The test hypervisor downloads exactly five
images: `/opt/images/rhel-9.8-x86_64-kvm.qcow2`,
`/opt/images/goldimg-vm-1.disk.qcow2`, `/opt/images/windows-server-2022.qcow2`,
`/opt/images/windows-server-2025.qcow2` and `/opt/vms/zabbix-disk.qcow2`.
The disks of tra, the AAP VM and the test server (`tra-disk`, `aap-disk`,
`testserver1-disk`) are not downloaded. The five images are about 45 GiB
(44.9 GiB), within the 80 GiB free space the stage requires.

The list is the plaintext CaC `images_download` in the AutoDeploy inventory
variables of the private repository. The checksums were taken from the old
capture 20261101T205024Z. The remote path keeps the old capture layout:
`<remote root>/<capture id>/<destination without the leading slash>`.

The rclone configuration was copied unchanged from the old vault into the
new vault as `vault_images_rclone_conf`: the same Drive access production
uses, kept on purpose because this is a demo environment.

## Host accounts, SSH access and fail2ban trusted addresses — 2026-11-18

Decided with the user on 18 November 2026. The host has exactly three
accounts that can log in: `ansible` (created by the bootstrap),
`aap_hypervisor` (the AAP VM logs in with it through internal port 22) and
the owner's personal account. No other accounts are created. sshd
`AllowUsers` lists exactly these three. `aap_hypervisor` and the personal
account are in `wheel`, which has passwordless sudo. The personal account
name is an environment detail and lives in the vault.

The authorized public keys of `aap_hypervisor` and the personal account were
taken from their current `authorized_keys` on the production hypervisor, option
prefixes included, and stored in the vault.

The fail2ban trusted addresses (`host_trusted_public_ips`) reference
the production and the test hypervisor's addresses that are already in the vault
for the provider stages. AAP reaches the hosts through those addresses via
NAT, so they cover AAP too, and no address is stored twice.

## Let RHEL assign user IDs — 2026-11-18

Decided with the user on 18 November 2026. Fixed UIDs and GIDs only matter
when files owned by an account move between machines or rebuilds (restores,
copied data, NFS). None of that applies to the reinstalled hypervisor. The
fixed IDs were carried over from the old design without need; dropping them
leaves one value less per user. `host_ansible_uid` is gone, and `host_users`
entries are `{name, groups}`.

## New machine credential for the ansible account — 2026-11-18

Decided with the user on 18 November 2026. The old credential 30
The old hypervisor SSH key credential holds a key that AAP cannot export, and its public half
is unknown, so a reinstall could not install the matching key. The new
the hypervisor machine credential is built from the vault key, so CaC can
recreate it, and its public key is already in the provider key list.
Credential 30 stays for the old repositories. The bootstrap job uses the new
credential but logs in as root with the same key.

## Drop the aap.yml dispatcher — 2026-11-18

Decided with the user on 18 November 2026. In the old implementation every
job template ran `aap.yml` first. It checked the requested playbook against
an allow-list (which even named a playbook that does not exist), repeated the
same pre-checks every stage already does, and then imported the actual
playbook. 2 of 39 rated items reached Necessity 5; both are covered because
each new job template points directly at its own playbook. There is no
dispatcher in the new design.

## Free-space check only when an image is missing — 2026-11-18

Decided with the user on 18 November 2026, in
`playbooks/08-images-download.yml`, now 9 tasks. A first task reads which
images of `images_download` already exist (no checksum). The mount facts and
the 80 GiB check on `/opt` run only if at least one is missing. Before, a
rerun after a complete download failed, because the downloaded images use
the 80 GiB the check asks for.

## Old hypervisor workflow step 15 dropped — 2026-11-18

Decided with the user on 18 November 2026. Step 15 of the old host rebuild
workflow ran the old `playbooks/03-replacement.yml` on its own as the last
node. It is not carried over.

- In the old flow it switched on VM isolation: an nft rule dropped guest
  traffic leaving the guest bridges, so the VMs could not reach the internet.
- It made 12 libvirt units depend on that firewall service, so libvirt would
  not start if the firewall service failed.
- Its identity step only set facts, which vanish when the job ends.
- None of it reached Necessity 5 in the review rating; the isolation and the
  libvirt dependency are harmful in the new design.

## Image download with pinned checksums, no worker on the host — 2026-11-18

Decided with the user on 17 and 18 November 2026, built as
`playbooks/08-images-download.yml`, 8 tasks instead of 68 rated items in the
old download job (3 tasks, two included task files, two filter plugins and a
bash worker).

- The 80 GiB free-space check on `/opt` lives here, where the space is used.
  It reads only the mount facts and checks the longest mount point that holds
  `/opt`, before anything is downloaded. The threshold is
  `images_min_free_gib`, default 80.
- rclone is installed here, where the images are pulled, not in host setup.
- The Drive configuration (`vault_images_rclone_conf`) is the same Drive
  access production uses. Kept on purpose: this is a demo environment. It is
  written to `/root/.config/rclone/rclone.conf`, mode 0600, without logging.
- Each image is downloaded on its own with `rclone copyto`, `creates:` the
  destination, async with a 30 second poll (`images_download_timeout`,
  default 21600 seconds per image). No rclone module exists.
- Every image's SHA-256 is computed and compared with the pin in the CaC list
  `images_download` (`{remote, dest, sha256}`). A mismatch fails with the file
  name and the instruction to delete it by hand and rerun, instead of an
  automatic delete: `creates:` would otherwise skip the corrupt file.
- No per-file owner or mode. The old worker set `qemu:qemu 0640`; the files
  now stay root-owned 0644, readable by qemu. The image directories, their
  `virt_image_t` label and owner come from the storage stage, new files
  inherit the label, and libvirt's dynamic ownership takes over a VM's disks
  when it starts.
- The image list and its checksums are required CaC and are not in the
  private repository yet.
- Dropped: the empty-host proof, the restore-manifest resolution, the bash
  worker on the host, job-ID and marker files, both locks, the
  save-and-reconnect machinery the hypervisor workflow never used, and `set_stats`, which had no
  consumer.

## Instance retire as a separate job, explicit versions only — 2026-11-17

Decided with the user on 17 November 2026, built as
`playbooks/instance-retire.yml`, 6 tasks instead of 69 rated task lines in the
old host DNS retire.

- Retiring is a separate job template, started by hand, never part of a
  deployment workflow: several instances may be live in parallel, and only a
  person decides which one is finished. The playbook is unnumbered for that
  reason.
- Explicit versions only: the survey field `retire_versions` takes text such
  as `v24, v25`. Every version must be in the live list, at least one is
  needed, and the counter's next number is never accepted.
- The automatic wiped-server mode is dropped. After a reinstall the previous
  version stays live and in DNS until it is retired by hand; this is intended.
- Version 1 cleans two things: every A record in the zone with the version as
  a whole label (`host.v24`, later also `aap.v24`, never `host.v240`), then
  the version in the live list of `state/deployment_counter.yml`, written with
  the same SHA-guarded contents API call as the counter job, comments and the
  next number unchanged. DNS goes first, so a failed delete leaves the version
  live and a rerun finds its names again. Missing records are fine.
- Every later stage that creates something per instance (VMs, vhosts,
  certificates, AAP inventory entries, generated secrets, monitoring) adds its
  own cleanup step to this job when it is built.
- Removing the Red Hat registration is planned once a Red Hat API token
  exists.
- Everything is found by the version in its name; there is no extra registry.
- The list write has no skip condition: the assertion already guarantees that
  every named version is live, so the list always changes. A rerun after a
  successful retire is refused at the assertion, before any write.

## Reboot and verify in one playbook, no pre-reboot verify — 2026-11-17

Decided with the user on 17 November 2026, built as
`playbooks/07-host-reboot-verify.yml`, 15 tasks instead of about 78 (the old
verify, 66 task lines run twice and counted once, plus the old reboot, 12).

- The verify before the reboot is dropped. Host setup proves login and sudo
  itself, and every module reports its own success; reading the same state
  back a minute later adds nothing. Only the run after the reboot shows
  something new.
- The final reboot is kept as the real persistence test. Service enablement,
  the rasdaemon drop-in, sysctl.d, tmpfiles.d, libvirt autostart, the sshd
  drop-in, permanent firewall rules and the SELinux configuration only take
  effect at boot. The rasdaemon start race was only visible after a reboot.
- Reboot and check are one playbook. It runs as `ansible` on the port the SSH
  stage wrote to the AAP inventory, without a fallback to port 22 or root: a
  fallback would hide a broken SSH stage.
- Checks after the boot: SELinux mode, services running and enabled, the
  certificate renewal timer, libvirt networks and storage pools in their
  configured state with autostart, sysctl and KSM values, then from the
  execution environment: ports 80 and 443 answer, port 22 is closed on the
  public address, and a real root login on the managed port is refused (only
  "Permission denied" passes; a successful login, a closed port or a timeout
  fail). The root attempt runs last; our own public addresses are in
  fail2ban's `ignoreip`, so it cannot get AAP banned.
- Expected values are shared so setup and check cannot drift: sysctl and KSM
  values, the services and timers, and the default SELinux mode moved from the
  setup stages into `playbooks/vars/host-tuning.yml`, `host-services.yml` and
  `host-selinux.yml`, read by the setup stages and the check. Networks and
  pools are already inventory variables. The setup stages behave as before;
  the web edge starts nginx, fail2ban and the renewal timer in one task, so
  host setup has 48 tasks instead of 50.
- The 80 GiB free-space check on `/opt` moves to the image download step,
  where the space is used.

## Generate an SSH keypair for the ansible account — 2026-11-17

Decided with the user on 17 November 2026.

- No keypair for the automation account existed in the new repositories. The
  old AAP machine credential's key cannot be exported and belongs to the old
  setup, so a new keypair is generated.
- Type ed25519.
- The private and the public key are stored in `secrets_vault.yml`
  (`vault_ansible_ssh_private_key`, `vault_ansible_ssh_public_key`).
- The public key is also in the provider key list (`vault_robot_ssh_keys`), so
  the reinstall installs it for root and the bootstrap stage can connect.
- The same key later fills the AAP machine credential for user `ansible` and
  the `ansible` user's authorized keys.

## Host access bootstrap, two SSH addresses, port in the AAP inventory — 2026-11-17

Decided with the user on 17 November 2026.

- New stage `03-host-access-bootstrap.yml` right after the reinstall; the
  conversion, update and host setup move to 04, 05 and 06. It runs as root on
  port 22 (keys only), creates the `ansible` account (fixed uid, exclusive
  keys, `NOPASSWD` sudo), proves login and sudo as `ansible`, then turns off
  root, password and keyboard-interactive login. Reason: the host is exposed to
  the internet from the first minute, and the old hypervisor workflow ran as root through most
  of its run. Everything later runs as `ansible`, the AAP machine credential
  user. `NOPASSWD`, because with key-only access a sudo password adds little
  and would be one more secret to store and inject.
- `host-connect.yml` is removed. The SSH stage records the managed port as
  `ansible_port` on the AAP inventory host (`ansible.controller.host`, merged
  with the existing host variables read through the `controller_api` lookup),
  and the reinstall stage removes it again before the erase, after the
  confirmations. Reason: the inventory states the port instead of every job
  probing for it.
- The users stage no longer proves an admin login (the bootstrap did);
  `host_admin_user` is gone.
- sshd listens on exactly two addresses: the public address on the managed
  port and the internal libvirt bridge on port 22. Reason: VMs on the internal
  network, AAP's among them, reach the hypervisor on internal port 22, which
  production shows in active use. The dual-port safety net stays: public 22 is
  dropped and closed on the public zone only after login on the managed port is
  proven. The libvirt firewalld zone allows ssh by default.
  `net.ipv4.ip_nonlocal_bind = 1` lets sshd bind the bridge address when it
  starts at boot before libvirt has created the bridge. The hardening settings
  are defined once and shared by the bootstrap and the SSH stage.
- The managed SSH port is open to everyone (the user logs in from changing
  addresses); `host_management_sources` is gone.
- fail2ban ignores our own public addresses (`host_trusted_public_ips`).
  Reason: a real check that root login is refused attempts that login from AAP
  and must not get AAP banned.
- `ansible.controller` 4.8.11, the version proven with the previous
  implementation, is added to the collection requirements.
- The post-reboot verification is still under discussion and not built.

## Host setup in ten native stages — 2026-11-17

Decided with the user on 17 November 2026, stage by stage, and built as
`playbooks/05-host-setup.yml` importing `playbooks/host/01-base.yml` to
`10-tuning.yml`, 53 tasks and 6 handlers instead of about 368 tasks.

- Dropped: the replacement safeguards stage (its data became variables), every
  repeated profile, target and empty-host proof, the old rclone stage (rclone
  moves to the image download), CodeReady Builder (no package needs it),
  the outbound production block, the production-only half of nginx,
  `python3-certbot-nginx`, rsync and zstd, the timesync role (RHEL default) and
  host-side Python for libvirt networks.
- Base: EPEL, short hostname `<label>-vXY`, `/etc/hosts`, timezone, SELinux
  tools, admin tools (the user is their use case), sysstat, smartd and
  rasdaemon. The rasdaemon start is serialized with a drop-in because RHEL 9
  still ships 0.6.7 with the start race of upstream issue 74, which was seen on
  the rebuilt host.
- SELinux stays permissive (demo environment). Storage pools and the internal
  libvirt network come from plain variables and templates; the Windows network
  and NTFS packages move to the Windows use case; internal DNS names carry no
  version.
- Users: the run switches to the admin user and proves login and sudo before
  SSH is hardened. SSH: sshd first listens on 22 and the managed port, the run
  proves login and sudo on the managed port, then 22 is removed and closed.
  The managed port is private and comes from the vault. `host-connect.yml`
  chooses port and user per run, so nothing passes between workflow nodes.
- Web edge: nginx base, certbot and fail2ban in one playbook; use cases bring
  their own vhosts and jails. One shared public Diffie-Hellman file.
- Tuning: byte-based write limits (2026-10-29 incident) and KSM through
  tmpfiles.d, not TuneD, so nothing can override the write limits.
- Firewall rules removed from CaC are not removed from hosts yet; handling
  removals is a separate to-do.

## RHEL update in two tasks, as its own playbook — 2026-11-17

Decided with the user on 17 November 2026. The update stage updates all
packages from fresh metadata and reboots through a handler if anything changed.
It is its own playbook so it can be reused as a plain update job. Dropped: the
facts re-read and the final RHEL, kernel vendor and address check (the
conversion stage has just proved RHEL 9 with a Red Hat kernel, and an update
from Red Hat repositories cannot change that; a failed reboot fails the reboot
module itself), three more empty-host proofs, two more registration checks and
set_stats bookkeeping.

## Conversion to RHEL in fourteen native tasks — 2026-11-17

Decided with the user on 17 November 2026. The stage checks for Rocky Linux 9
or RHEL 9 on x86_64 (the check carried over from the dropped preflight), ends
on a host that already runs RHEL, updates Rocky and reboots if anything
changed, adds the official convert2rhel repository and signing key, installs
convert2rhel, runs `convert2rhel -y` with credentials in a temporary root-only
file that is always removed, reboots, reads facts again and requires RHEL 9
with a Red Hat kernel.

Dropped: the separate `convert2rhel analyze` run (the conversion runs the same
checks first), the EULA acceptance flag (the project's own gate; convert2rhel
has no such argument, and launching the job template is the decision), the
subscription registration check (convert2rhel fails if registration fails, and
the following update stage needs the RHEL repositories anyway), and around a
hundred task lines of repeated empty-host proofs, VM isolation code the hypervisor workflow never
ran, cleanup of files a reinstall had already wiped, and saved-approval logic.
`infra.convert2rhel` 1.2.1 selects only EL7 and EL8 repositories, so native
tasks are used.

Kept on purpose: the kernel vendor check. Facts report RedHat as soon as the
release files are swapped, but the kernel is a separate package that only
takes effect after the reboot. A conversion that broke in between, or a boot
menu still defaulting to the old kernel, would show RHEL 9 in facts while the
Rocky kernel runs. The kernel version cannot tell them apart, since both end in
`.el9`; only the vendor of the running kernel's package can. It is one
read-only query that catches a half-finished conversion where it happens,
instead of as odd behaviour in later stages. convert2rhel normally sets the
RHEL kernel as default and rolls back on failure, so this is rare.

## The counter also lists the live instances — 2026-11-17

Decided with the user on 17 November 2026. Several instances may be live at
once, and DNS is not to be the single source of truth for which ones. The
counter file therefore has two fields: `autodeploy_deployment_counter_next` and
`autodeploy_deployment_instances_live`, seeded with `[25]`. The deployment
version job adds the number it assigns to the list in the same write that
advances the counter, so no value passes between jobs. The separate job that
retires an instance removes it. A version stays listed if a deployment fails
after the counter ran, until it is retired. The check task refuses to assign a
number the list already contains.

This replaces the earlier rule that the counter is the only runtime state
with no stored history.

## Host DNS publishes only; deleting old names is separate — 2026-11-17

Decided with the user on 17 November 2026. The host DNS stage has four tasks:
build `<label>.vXY.<zone>` from the deployment version, read the A record at
GoDaddy, create or update it when address or TTL differ, and wait until Google
public DNS returns exactly the host address. It never deletes a name. Several
instances may be live at once, so deleting an older name is a separate job and
must never assume that the previous version is obsolete.

Dropped from the old stage: three repeated derivations of the name, four
repeated target checks, a second provider read after the write, the wait for
the authoritative name servers (a 425-line script; the retrying public lookup
covers it) and the refusal to overwrite a record pointing elsewhere (the
counter never reuses a version). GoDaddy has no maintained Ansible module, so
`ansible.builtin.uri` calls the v3 API.

## The counter job writes its own counter file — 2026-11-17

Decided with the user on 17 November 2026. The deployment version job reads
`state/deployment_counter.yml` in the private repository through the GitHub
contents API, publishes the number as `autodeploy_deployment_version` and
writes the number plus one back in the same job. It does not hand the number to
the "Store generated secret" job template: the only-one-writer rule covers
generated secrets, and the counter is not a secret. One job avoids passing a
value between workflow nodes, where every failure on 16 November 2026 occurred.
The cost is that the Git write credential is attached to a second job template.

Five tasks: read the file and its blob SHA, take the number, require 1 to 99
and the expected line format, write the next number against the read SHA, then
publish the version. The version is published only after the write succeeded.
The SHA makes GitHub reject a concurrent change instead of losing an update. A
rerun after a successful write skips a number, which is harmless. A missing
file fails the read; the playbook never recreates the counter.

## Separate secrets from plain CaC definitions — 2026-11-17

Decided with the user on 17 November 2026. Each use case keeps all secrets and
environment details in one encrypted `secrets_vault.yml`, with `vault_`
prefixed names. All other CaC files are plaintext and reference those names.
Environment details (IP addresses, hostnames, server numbers, usernames) count
as sensitive under the owner's rules and are encrypted even though they are not
secrets in the narrow sense.

Reasons: plaintext definitions can be read and reviewed without decrypting,
encrypted files stay small, and Git stores readable deltas instead of a full
new copy on every change, which is what bloated the previous repositories. The
cost is one indirection per sensitive value; Ansible decrypts vault files
transparently, so applying the CaC is unchanged. A leak check for addresses and
server numbers in plaintext files runs before commits.

Converting the files exposed a latent bug that encryption had hidden:
credential type injectors and a runtime host variable used `{{ }}` templates
meant for AAP, which applying the CaC would have evaluated. They are now marked
`!unsafe`.

The deployment counter is plaintext too, in `state/deployment_counter.yml`,
seeded with 26: v25 was taken by the last deployment and the old counter
reads 26. The number is public anyway through DNS names, and keeping it plain
removes the need to expose the vault password to a playbook for re-encryption.
How the counter job writes it was decided later the same day (see above).

## Prove the installation finished by matching host keys — 2026-11-17

Decided with the user on 17 November 2026. The old trust stage
(the old trust playbook) and prerequisites stage (the old prerequisites playbook) were
analysed and dropped entirely, and with them the planned identity stage.
Standard Ansible and AAP do not pin host keys; AAP jobs run with host key
checking disabled by default. No known_hosts pinning or key publication is
therefore carried over.

Instead the reinstall stage ends with three tasks: read the host keys the
provider reports for the last installation, read the host keys the server
presents, and assert that both sets of SHA256 fingerprints are equal. The
rescue system has different host keys, so this also definitively tells the
rescue system from the finished installation.

`ansible.builtin.uri` is used because no `community.hrobot` module returns the
host keys of the last installation; the call is read-only.
`ansible.builtin.shell` runs `ssh-keyscan | ssh-keygen -lf -` because no module
reads a server's host key without connecting to it. Both run on the
controller; nothing runs on the managed node.

## Wait for the provider to consume the installation request — 2026-11-17

Decided with the user on 17 November 2026. The provider installs from its
rescue system, which also runs OpenSSH on port 22, so the `wait_for` on SSH
could succeed while the installer was still running. Hetzner documents the
automatic installation only as activate, reset, completes automatically; the
manual installimage flow boots the rescue system, installs, then reboots, and
the previous implementation guarded against exactly this. In the last real run
the server was ready about six minutes after the reset.

A tenth task now polls `community.hrobot.boot` with `regular_boot: true` in
check mode until it reports no change, meaning no installation configuration is
still active. Check mode makes no provider change. No helper code was needed.

Whether the provider clears the configuration when the installer starts or when
it finishes is not documented. The identity stage therefore remains the real
proof: it must compare the server's host keys with the keys the provider
reports for the last installation, retrying until they match.

## Agree the repository structure and deployment layers — 2026-11-17

Decided with the user on 17 November 2026. This is a demo environment;
safeguards are added only where they fix an actual problem.

**Layers.** An AAP deployment is: bootstrap RHEL, configure that RHEL from
CaC, bootstrap-install AAP, configure the AAP base from CaC, then deploy use
cases onto that AAP from CaC. Use cases include the jobs that run the demos.

**Two repositories.**

- Public `aap-autodeploy-configascode`: playbooks, execution environment
  definitions, examples. No values.
- Private `aap-autodeploy-configascode-secrets`: all CaC, meaning AAP objects
  together with their values, as many small Ansible Vault files split by
  target and use case rather than a few large ones, plus the deployment counter.

**Naming link.** A use case uses one short name in both repositories, for
example `usecases/aiops/` in each, and the same suffix on its CaC variables.

**State.** The only runtime state kept is the deployment counter (vXY), marked
as written by automation. The current host keys and machine ID are
automation-maintained but belong to CaC. Everything else is derived. The old
install journal is not carried over: the survey ERASE confirmation guards the
wipe, and destructive workflow nodes are never retried automatically.

**PAH and collections.** PAH configuration is AAP CaC, split into base and
per-use-case parts. Collections are not stored in any repository. Certified
collections from Red Hat Automation Hub are preferred, synced into PAH;
community collections only where no certified one fits. Base collections sync
at base configuration; use-case collections come from that use case CaC.

**Execution environments.** EE definitions live in the public repository with
documented build instructions. Images are built ahead of time, stored next to
the VM images on the shared drive, downloaded with pinned checksums, and
imported into the PAH container registry once PAH is up. Nothing is built at
deployment time. Where the build runs is not decided yet; a later use case will
rebuild all EEs.

**Generated secrets.** Base configuration holds the vault credential and a Git
write credential for the secrets repository. Only one job template, "Store
generated secret", uses the write credential; use cases call it rather than
pushing themselves. The active AAP is the only writer; a newly built AAP is a
passive configuration target until it takes over.

**AutoDeploy is a use case.** Deploying an AAP is itself a use case, installed
like any other, so every new AAP can build its successor.

## Refactor the provider reinstall stage — 2026-11-17

Decided with the user on 17 November 2026, after a rated review of all 439 task
lines in the existing host rebuild workflow.

The provider reinstall was 24 tasks across `playbooks/00-hetzner-robot.yml` and
two included files. Seven did essential work. The rewrite in
`playbooks/00-provider-reinstall.yml` has nine tasks and uses only
`community.hrobot` and `ansible.builtin`.

Removed, with the reason for each:

- The rescue and regular-boot branches. The workflow only ever used
  `install_linux`, so both were always skipped.
- The supported-operation and credential assertions. They validated a menu of
  four actions that no longer exists, and emptiness the modules report anyway.
- Seven of the nine write guards. Key syntax and duplicate-name checks tested
  static vault data that the provider API validates. The server number was
  confirmed three separate times.
- The installation readback and its eleven assertions. They re-read what the
  preceding module call had just set and returned.
- The closing debug message. The job result already reports the outcome.

Kept and merged: the ERASE phrase confirmation became a third condition on the
target confirmation assertion rather than its own task. A `when` condition was
rejected for this, because a false condition skips an assertion silently and
would fail open.

Hardcoded: `reset_type: hardware`. The variable defaulted to `software` in
group variables, which this hardware does not support, and a run failed on
exactly that. With the value fixed in the task, the mistake cannot recur, and
the separate reset-method availability check was dropped with it.

Added: an explicit `wait_for` on SSH. The old implementation hid this wait
inside a custom Python script in a later stage. Answering on SSH does not prove
the installation is fresh; the identity stage still has to verify the changed
host keys and machine ID.

Implementation commit: `6678bd1`.

Collection requirements name no source, so private automation hub resolves them
through AAP rather than the repository pinning a public endpoint.

Not yet validated against a real server. Strict lint passes against local
ansible-core 2.16.19. A syntax check passes inside the AAP execution
environment used by the old workflow, `ee-proj-aap-cac` at digest
`sha256:e6451a10…`, on ansible-core 2.20.10 with Python 3.12.15, with
deprecation warnings enabled and none reported. `reset_type: hardware` is a
valid choice in community.hrobot 2.8.0.


## 2026-12-09 20:15 CET — Verify existing-guest repeats and limited infra selection

- The authorized generic base integration is applied: the project source
  update finishes before dependent generic VM templates are managed, and
  all four templates are available with their selected-target bindings.
- Two consecutive RHEL deployment jobs selected only the same existing
  guest. They succeeded in 14.459 and 13.152 seconds, each with empty
  new/created lists, all six provisioning loops skipped, no guest setup
  and zero hypervisor changes. Temporary local preparation still changes.
- Read-only snapshots before and after the runs match UUID, inactive XML,
  disk capacity, CPU, memory, running state, autostart and DHCP reservation.
  This is safe repeat verification, not fresh or destructive lifecycle
  acceptance. The wider shared VM implementation keeps its separate scope.
- The limited frontend authentication apply also succeeded with exactly
  thirteen nested preparation/auth-copy/cleanup tasks. No VM, appliance,
  DNS, certificate, vhost or nginx reload task ran. Live protected-file
  comparison and unchanged automation login passed; human browser login
  remains pending. The optional native tag filter did not expand scope.
- Executed public source: `f5f66b710d99bcece1d5beeab3297a87568c1f39`;
  tag forwarding implementation: `1cac08afe54917fba0f1b80d46579c00479cca49`.
  This entry documents evidence only and changes no executable content.

## AD readiness implementation reference

Implementation reference: `92e8ae6060ccab7f980e4fcda31c07c287e3b24d`
(AutoDeploy0.22.0). Matching AD source `ab678e9` and private smoke expectations
`b5a0766` were published before the live content deployment. Native packaged
code remains unchanged. Live acceptance is recorded below after completion.

## 2026-12-09 23:09:03 CET — Verify the deployed AD readiness workaround

Two normal AD content deployments and both expanded 12-user smoke jobs passed
on AAP 2.7/controller 4.8.14 with Python 3.12.15/core 2.20.10 in the existing
immutable EE. A separately owned first-login reader had no controller record
after gateway authentication. The integrated reconciliation completed before
the periodic fallback, and its exact scoped access then passed eight API checks.

The unchanged repeat preserved all identity and role-assignment IDs in both
components. The temporary identity was removed from AD, gateway and controller;
the original identities, resources and grants were preserved. Transient job
history, project synchronization and temporary-key tasks are expected changes.

The tested executable revisions are AD `ab678e9` and AutoDeploy `92e8ae6`,
with private AD smoke inputs `b5a0766`. Later documentation commits do not
change that tested behavior. This acceptance covers the content stage with
working infrastructure/configuration, not a fresh infrastructure rebuild or
a formal full-project audit. No vendor files, service restarts, new timer,
credential source or permission policy were changed. The upstream first-login
bug and the limitation for later users remain as documented.


## Central native Dolt placement and first-deployment CaC — 2026-12-10

**Superseded on 2026-12-11:** the user withdrew both placement and its
conditional CaC requirement. See the repository-continuity entry at the top.

Recorded 2026-12-10 14:39:35 CET; exact user-message timestamps are unavailable.

The user explicitly selected the existing development VM for the central
native Dolt server, with live deployment conditional on its owning provisioning
task being marked done. The follow-up explicitly requires adapting the
development AutoDeploy CaC when the first shared-server deployment is selected
and performed.

Reason: CCNG instances need shared Beads task state across redeployments, and
rebuilding the development guest must retain its declared service setup.
Independent local databases would not provide the selected shared task state.
The user selected central hosting on the development VM, which creates a
dependency on that host; no cluster, automatic failover, replication layer,
offline-write policy or custom synchronization/locking service is selected.

Status: approved placement and declarative configuration requirement only.
Beads task bead-wd-0ysz retains its existing provisioning dependency. No code,
CaC values, credentials, permissions, native runtime, production client or live
service changed. No runtime implementation commit applies yet. Authentication,
migration, client cutover and meaningful native concurrency/recreation tests
remain unfinished. Task claims do not make external AAP/native actions atomic;
service-configuration recreation does not establish database-content recovery.


## 0.28.1 — Allow documentation beside VM infra YAML — 2026-12-11

During an authorized exact-guest retirement, the shared VM loader failed before
any guest mutation because `aap-infra/README.md` was rejected as a non-YAML file.
The loader already limits variable files to `.yml`; the native include_vars
`ignore_unknown_extensions` option now permits documentation in that directory.
Malformed selected YAML still fails. This changes neither VM selection nor
retirement behavior, target routing, credentials or recreation configuration.

The same loader serves deployment, shutdown and retirement. A focused native
fixture checks mixed YAML/documentation and malformed YAML; existing selection
regressions remain applicable. Live repair acceptance is the exact previously
failed normal retirement run, followed by the remaining authorized cleanup.
Full formal project review remains separate. Implementation reference and actual
validation/outcome are recorded after the code commit and live result.

Focused validation: ten existing/new native regression checks passed on the
installed target EE's ansible-core 2.20.10/Python 3.12.15 in 2.582 seconds.
Strict production lint passed with zero failures/warnings across three traversed
files, using the existing Python 3.12 tooling in offline mode. The default lint
wrapper selected an interpreter without Ansible; its dependency-resolution attempt
failed before installation. No tool or collection was installed. Native target
fixtures and the subsequent normal AAP retirement provide the runtime evidence.


## 0.28.2 — Preserve existing Windows lifecycle profiles — 2026-12-11

After the documented-directory load was corrected, the authorized exact-guest
retirement reached a separate compatibility error before guest mutation: the
catalog-selected Windows lifecycle profile defines a flat `ip`/`mac` pair,
while the shared connection loader required a deployment-style `nics` list.
The existing retirement role already handles the flat NIC form. The connection
loader now selects the first NIC address when `nics` is present and the existing
flat address otherwise. This preserves current definitions instead of changing
private VM configuration or adding another retirement mechanism. Protected output,
VM selection, credentials and targets remain unchanged. Two target-core native
expression regressions cover the flat form and first-NIC precedence.

The preceding documented-directory correction was implemented at
`b303f34cd151a912a8a190e165bbf9ede9ac9bac`; its actual AAP retry passed that load
and exposed this independent profile-shape issue. Only the failed selected
retirement is repeated; completed destructive cleanup is retained.

The same authorized cleanup found that an already-off RHEL guest reached later
role fact handling because play-wide unreachable suppression kept the role
running. Hypervisor cleanup completed, but the job correctly retained a failure.
The unregister play now probes that registered guest once and uses native
`meta: end_host` when it is unreachable. The certified role is unchanged;
reachable-guest failures are not suppressed, and later hypervisor cleanup runs.
A native loopback-only unreachable fixture verifies the role is not entered and
cleanup continues. No deleted guest is recreated merely to repeat this check.

The combined correction passed thirteen target-core 2.20.10 regression checks
in 3.565 seconds. Initial broader strict lint traversal exposed six existing
findings in three unchanged files: shutdown ignore-errors conditions, and long
lines in the Lightspeed/VM-parameter loaders. These remain outside this repair;
no blanket ignore file or rule suppression is added. The focused changed loader
passes strict lint. The final targeted retirement check explicitly excludes only
those three unchanged files while retaining module/role resolution through the
already installed certified collection directory. No dependency is installed.

Final targeted production-profile strict lint passed with zero rule failures and
zero rule warnings across thirteen traversed files with those explicit unchanged
file exclusions. The local lint interpreter remains core 2.16 and emits an
existing community-collection compatibility warning; the functional fixtures ran
on the actual target-core 2.20.10 image. This is focused development validation,
not a completed formal review or an unqualified repository-wide lint pass.


### 0.28.2 implementation and scoped live acceptance — 2026-12-11 21:07 CET

Implementation: `5465bff01fa88cc775b7094d5b4ecc3eb338c1d3`, following the
documented-directory fix `b303f34cd151a912a8a190e165bbf9ede9ac9bac`. Normal AAP
source refresh completed at the exact implementation revision. The previously
failed selected Windows retirement then succeeded in 60.048 seconds through
variable loading, flat-profile connection setup and actual metadata/disk/DHCP/
inventory cleanup. Independent hypervisor checks verified the selected resource
removal while retaining the controller needed for remaining operations.

Other authorized normal Linux/RHEL/Windows cleanup outcomes and the later
controller retirement are recorded privately. One initially-off guest's rhc role
failed after the older broad unreachable suppression, although disk/DHCP/inventory
cleanup completed; its deletion was independently verified. The native correction
is fixture-tested, and that deleted guest is not recreated solely to repeat
unregistration. This scoped repair acceptance is not a full formal review or
complete lifecycle portability/repeat acceptance. No code change occurs in this
implementation-reference and outcome entry.

## 2026-12-13 11:31:03 CET — Separate shared base execution objects from optional AutoDeploy

The user explicitly directed moving AutoDeploy-specific content out of base,
while retaining everything needed to deploy all supported use cases and their
shared resources, including VM management. Exact user-message time is unknown;
this is the recording time. The full eighteen-job/two-workflow capability was
already selected through the ordinary catalog. The remaining defect was the
shared Project/Inventory natural key AutoDeploy: optional import could overwrite
the base object's metadata and attach runtime inventory data to its empty
localhost inventory.

The shared Project and Inventory now use AAP Base; their nine jobs are rebound.
Optional AutoDeploy definitions and source repository ownership stay unchanged.
This naming detail implements the approved separation without another repository,
provisioner, credential source or lifecycle framework. Keeping the old shared
name and renaming all optional deployment bindings was considered; naming base
explicitly keeps AutoDeploy's existing full-installation identities intact and
makes fresh-base ownership clear. Shared credentials, canonical labels and all
base launchers remain available. Existing objects are not implicitly deleted;
a live migration needs an explicitly selected target and reference checks.

Version 0.34.0 records the paired CaC capability. Source checks and live evidence
are recorded in the README. Public implementation/test/documentation commit:
`67e63d021c1c0b70dc68b19c8c82eb4229ce189d`. Paired private CaC implementation
commit: `c030450201893dc71a96785aa35f4c6783eee888`.
No live target, provisioning, removal or workload execution is authorized by
this decision record. The separately owned removal workflow and deferred
documentation generator remain outside this task.

Verification: three paired-CaC boundary cases passed (0.199s) and the existing
native actual-project first/repeat regression passed (2.966s, core2.16.19,
Python3.12.14, certified controller4.8.11; fixture API only). Independent diff
review found no blocking issue. Changed/new YAML parsing and whitespace checks
passed. The first test-reader attempt rejected an existing !unsafe tag before
running cases; inert YAML loading fixed that local test gap. No production code,
secret value or dependency was changed to fix it. Live migration and end-to-end
AAP acceptance remain unverified; no target has been selected. Active test time
was seconds; exact wall time from first test failure was not captured. The delay
was the test-reader correction, not an external operation.

The actual pinned CoP filetree reader also loaded the renamed base objects:13 OK,
zero changed/failed/unreachable. No API or dispatch task ran in this local check.

## 2026-12-13 12:15:49 CET — Verify the explicitly selected base-only migration

An explicitly selected existing base-only AAP was migrated through native
certified project/inventory renames and the same deployer CoP definitions.
Project/Inventory IDs and all nine shared job bindings were retained; full
AutoDeploy content remained absent and separately selectable. The maintained
GET-only base checker passed289OK/0changed/0failed; the repeat passed336OK/
0changed/0failed. Actual configuration, labels, credential metadata, workflow
objects and IDs were preserved. Inventory modified-time bookkeeping advanced
while its host_filter value remained null; this qualified metadata exception
is recorded rather than claiming zero API writes. No source update occurred on
repeat, and no provisioning/workload/use-case import ran. Other targets were
excluded. Detailed protected evidence is in the private companion.

Native invocation corrections retained secure logging, pinned collections and
existing protected inputs: preserve distinct reader paths, supply aap_base_user,
request the paginated count envelope, and verify exact successful SCM source
before skipping a redundant native fetch affected by completion timestamp
collision. The unused empty legacy object-role path was disabled without RBAC
changes. Published desired-state code/CaC and capability version0.34.0 are unchanged.
Implementation references remain67e63d021c1c0b70dc68b19c8c82eb4229ce189d and paired
privatec030450201893dc71a96785aa35f4c6783eee888. This follow-up records operational
verification and invocation documentation, not formal review/workload acceptance.
