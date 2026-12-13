# TODO

## CaC Erkenntnisse (user, 2026-11-23)

- Bootstrap challenge von creds
- Tokens
- External änderungen
- Tool um objecte zu löschen hinzufügen.
- Project auf absent
- Git aufräumen
- Use Cases - AAP deployment + own project too

<a id="current-qualifications-knowledge-review-2026-12-11-cet"></a>

## Deferred verification and review

These are existing selected/deferred outcomes and resume conditions, not permission
to start a campaign. Source task references and necessity scores below are agent
assessments from the 2026-12-13 review, not user priority or execution authority.
Beads supplies live ownership/status; recheck current source, targets, native
requests and user authorization before resuming. Important project context must
remain understandable from these repositories without the old tracker.

- **Formal after-rewrite review** (`bead-wd-0gnz.60`, 8/10;
  `bead-wd-72f.34`, 7/10): Review AutoDeploy, AIOps, Disconnected Windows,
  Active Directory, CCNG deployment, RHEL9 sniper and later RHEL7 under the
  [full review policy](https://github.com/kvegh/Agent_generated_code_review/blob/main/README.md).
  Publish each actual `Code_Review_<date>.md` in its owning project. Lint,
  APME, development checks and narrow functional tests do not complete this
  deferred formal campaign. The wider helper review remains joint work with
  the user: inventory standalone scripts, custom modules/plugins and executable
  code embedded in YAML, including shell/PowerShell; assess certified/native
  replacements and document concrete retained capability gaps. Migrate actual
  consumers before removing helpers or state, preserving target/production
  controls. The retired AutoDeploy helper chain is not a new rewrite target.
  Use available approved tooling; obtain approval before installing a selected
  missing tool. Do not start the broad review or choose new architecture from
  this reminder.
- **Reliable dependency evidence** (`bead-wd-uvs.5`, 7/10): During that formal
  review, require successful audit backend status and assess private/non-PyPI
  Ansible collection carriers through suitable provenance/support evidence.
  The predecessor APME adapter turned a failed audit subprocess into zero
  findings. A separate copied-cache audit reported advisories whose deployed-EE
  applicability was never established. Reassess the exact current runtime;
  neither the false clean result nor an inferred live vulnerability is valid.
- **Broad idempotency review** (`bead-wd-0gnz.58`, 8/10): Keep the repeat-run
  campaign across rewritten AutoDeploy, AIOps, CCNG deployment and Windows/AD
  deferred. At the next separately authorized scope, assess actual source,
  runtime drift and token behavior, run the intended operation twice and fix
  unexpected changes. Narrow passing fixtures/repeats do not complete this
  campaign; the standing idempotency rule is already established.
- **Fresh deployment after formal review** (`bead-wd-m1z`, 7/10): After review
  and accepted fixes, obtain the separate authorization for an unchanged fresh
  host/AAP deployment and repeat/reboot checks on the selected test target.
  Preserve original failures, actual revisions and production exclusions.
  Existing base success is not proof of reviewed full recreation or all
  application/data recovery. Do not create a deployment or reboot for cleanup.

## Capture, ownership and removal

- **Exact coverage and ownership** (`bead-wd-72f.42`, 9/10;
  `bead-wd-72v`, 8/10): Reconcile capture/apply coverage for the exact pinned
  AAP/CoP versions across Controller, Hub and EDA. Document supported objects,
  gaps, protected secret/bootstrap inputs and meaningful selected-scope
  recreation evidence. The selected lifecycle provenance/shared-consumer model
  does not classify every out-of-band object. Labels are not universal ownership
  fields; older Controller-only API/UI findings are version-specific. Preserve
  the owning project/file/private repository and shared consumers, and stop on
  ambiguous ownership. Do not revive the old unselected universal registry or
  description-marker proposals. The exhaustive scan (`bead-wd-0gnz.21`) was
  stopped for lack of authorization; bounded 2026-12-09 research did not restart
  or complete it. Consult the user before an exhaustive campaign or added
  ownership architecture. Masked API fields do not recover secret values.
- **Credential routing before independent rekey** (`bead-wd-72f.2`, 8/10):
  Assess the current extraction/capture path and any remaining repository-specific
  Git/Vault routing before independent per-project key rotation. Validate distinct
  fixture keys, one intended CaC credential per job and explicit
  manifest/catalog/bootstrap decryption boundaries. Separate credential names
  alone do not prove routing. This prerequisite selects no rekey, new credential
  source or broader extractor architecture; protected incident/consumer details
  and rotation holds belong in the private owning repositories.
- **Absent entries and Git cleanup** (`bead-wd-0gnz.56`, 8/10): The selected
  2026-12-04 procedure is to mark the owning entry `state: absent`, apply it and
  verify actual deletion/restoration, then remove that entry from private Git and
  commit. Git history retains the record; an additional timestamped archive is
  undecided. Reconcile the current five-stage Remove UseCase implementation
  before extending it. Automated absent-entry Git cleanup is unfinished;
  delete-by-omission was not selected. VM retirement retains recreation inputs.
- **Later use-case removal review** (same `bead-wd-0gnz.56`, 8/10): Verify the
  combined workflow reverses only objects, configuration and infrastructure
  created or modified by Deploy UseCase. Preserve later workload-created external
  resources, shared/base dependencies and remaining consumers; assess indirect
  deletions, later edits and restoration of prior configuration. Include a
  regression proving runtime-created external resources remain. CoP remains the
  apply choice where supported. This does not resume a deferred review or cleanup.
- **Remote Red Hat registration cleanup** (`bead-wd-0gnz.13`, 6/10): Add exact
  retired-host registration cleanup to named instance retirement only after the
  user selects the protected Red Hat API/offline-token source in private CaC.
  Check current certified/native capabilities before choosing direct API calls.
  Unregistering a reachable guest is separate from removing a remote stale
  registration. Do not request token values in chat or run cleanup from this TODO.

<a id="additional-continuation-items"></a>

## Build and configuration follow-ups

- **Deferred custom EE/artifact builds** (`bead-wd-0gnz.43`, 6/10;
  predecessor `bead-wd-72f.31.6.5.1`, 3/10): Add a repeatable
  Ansible playbook to build and publish our custom EE images ahead of deployment.
  The separate development VM/build-host location was selected on 2026-11-20;
  delivery remains deferred. Reconcile the existing development-VM capability.
  This selects no particular host, registry, new builder architecture or build
  during native image-free AAP configuration. Preserve protected runtime inputs.
- **Shared-object usage versioning** (`bead-wd-19un`, 7/10, deferred): Later review
  consumers requiring different shared-object versions, such as different EE
  image versions on the same AAP. Extend per-instance shared_by usage and
  compatibility rules then; do not implement a general resolver in this first
  lifecycle draft. Keep existing collection pins explicit and report conflicts.

- **New subscription manifest** (`bead-wd-0gnz.52`, 7/10, deferred): Reconcile whether
  the requested manifest is still needed with the current service-account
  subscription path. Follow the [private companion prerequisites](https://github.com/kvegh/aap-autodeploy-configascode-secrets#readme)
  before any portal action. A working service-account licensing path is not proof
  that the replacement-subscription request was fulfilled. Portal action remains
  deferred; never put manifests or credential material in chat.
- **Runtime Vaults to CaC** (`bead-wd-0gnz.54`, 5/10, deferred): At each use case's
  review, assess moving playbook-loaded runtime configuration into plain YAML
  with inline Vault values where its owning rules permit. Secret values remain
  Vault-encrypted and protected-input ownership stays with the existing project.
- **Outbound host SSH identities** (`bead-wd-e2s`, 6/10): If a selected host
  account must initiate SSH, first establish its connection purpose and selected
  persistent key source. Add only the required keypairs through protected owning
  CaC with restrictive ownership/modes, pair consistency and stable reruns.
  Preserve inbound/unrelated keys. Do not copy production keys, silently
  generate/rotate identities or choose credential delivery/destinations.
- **Optional external secret manager** (`bead-wd-72f.13`, 5/10): Review whether
  temporary instance-token storage needs replacement. Product, authentication,
  least-privilege model, lifecycle and migration remain unselected. Keep current
  protected native credentials/private CaC until the user selects a concrete
  design; no installation, rotation or new store is approved here.
- **External CloudCLI CaC project** (`bead-wd-9ezo`, 4/10, future planning only):
  Preserve the independent colleagues installation/account/authentication and
  existing production separation. Define repository/profile/credential ownership,
  supported installed version, generic VM/caller integration and required
  authentication/MCP acceptance when resumed. Reuse user-entered protected
  credentials; do not copy current provider/token state or select a credential
  source. Repository/design choices remain unselected; no deployment or new
  project creation is authorized by this transfer. AIOps' CCNG replacement does
  not withdraw this independent proposal.
- **Optional RHEL10 hypervisor support** (`bead-wd-2fg`, 3/10): Select a future
  installation/bootstrap path and assess supported roles, packages/services,
  libvirt/networking and hardware. Keep RHEL9 selected; prove a disposable
  target's first/repeat/reboot and required recovery checks before any production
  migration. The existing RHEL9 conversion does not implement RHEL10; no guest
  OS or application upgrade is selected.
- **Optional AAP update automation** (`bead-wd-x9a`, 5/10): Agree supported
  update paths, preflight, backup/rollback boundaries, maintenance sequence and
  post-update functional verification before implementation. This selects no
  in-place update, installation, service restart or new framework.

## Superseded proposal and current boundary

The separate generic-deployer repository proposal (`bead-wd-0gnz.39`, 2/10) was
superseded by the user's 2026-11-22 decision: the deployer stays in AutoDeploy
base, installed as the last base-content step. Its generic deployment/removal
code is implemented here. Do not split it into another repository from the old
proposal. This corrects the former TODO that called its location undecided.

The original short deletion/Git-cleanup reminders above are qualified by the
explicit absent/verify/Git sequence. Ordinary use-case catalog registration
passed on an existing test AAP (0.27.0); fresh provisioning/self-reapply and full
recreation remain distinct. Current source capability, published revisions and
actual live acceptance remain separately documented in the README and private
companion; no live deployment or formal review is established by this backlog.
