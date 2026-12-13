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

Work below remains deferred/planning until resumed within existing authority.
Scores are agent necessity estimates, not user priority. Existing permission,
installation, protected-input and production boundaries still apply.

- **Formal review** (`bead-wd-0gnz.60`, 8/10; `bead-wd-72f.34`, 7/10): Review
  AutoDeploy, AIOps, Windows, AD, CCNG deployment, RHEL9 sniper and later RHEL7 under the
  [full policy](https://github.com/kvegh/Agent_generated_code_review/blob/main/README.md),
  including all helpers/embedded code. Helper review stays joint with the user;
  publish owning review reports, not just lint/APME results.
- **Dependency evidence** (`bead-wd-uvs.5`, 7/10): Verify audit-backend success,
  exact deployed-EE applicability and private/non-PyPI collection provenance in
  the formal review. Failed audits are not zero findings; copied-cache advisories
  alone do not prove live vulnerabilities.
- **Idempotency** (`bead-wd-0gnz.58`, 8/10): For AutoDeploy/AIOps/CCNG deployment/
  Windows/AD, run the authorized operation twice and fix unexpected source,
  runtime or token changes. Record both outcomes; narrow repeats do not complete
  the deferred broad campaign.
- **Post-review fresh deployment** (`bead-wd-m1z`, 7/10): After review/fixes and
  separate test-target deployment/reboot authorization, prove an unchanged fresh
  host/AAP deployment plus repeat/reboot checks. Retain original failures and
  revisions; existing base success is not full recreation/application recovery.

## Capture, ownership and removal

- **Coverage and ownership** (`bead-wd-72f.42`, 9/10; `bead-wd-72v`, 8/10): Map
  pinned AAP/CoP Controller/Hub/EDA capture/apply coverage, owning projects/shared
  consumers and protected secret inputs; prove selected-scope recreation. Labels
  do not prove ownership. Exhaustive scanning stays stopped; extra architecture
  or audit scope needs user direction, and ambiguous ownership blocks action.
- **Routing before rekey** (`bead-wd-72f.2`, 8/10): Prove per-repository Git/Vault
  routing with distinct fixture keys, one intended CaC credential per job and
  explicit manifest/catalog/bootstrap boundaries. Credential names alone are not
  proof; retain private incident/rotation holds and selected credential sources.
- **Removal and Git cleanup** (`bead-wd-0gnz.56`, 8/10): Mark absent, apply/verify,
  then remove the owning private Git entry; omission is not deletion. Review the
  five-stage path, shared/base consumers, indirect effects and later edits/restoration.
  Regressions must preserve workload-created resources. Keep supported CoP and VM recreation
  inputs; automated Git cleanup is unfinished and an extra archive is unselected.
- **Remote Red Hat cleanup** (`bead-wd-0gnz.13`, 6/10): After user selection of a
  protected API/offline-token source and native-capability review, remove only
  exact retired-host remote registrations and verify absence. Reachable-guest
  unregistration alone does not complete this.

<a id="additional-continuation-items"></a>

## Build and configuration follow-ups

- **Structured CaC documentation** (`bead-wd-y1ut`, 5/10): Generate readable,
  structured documentation from actual CaC. Keep this idea deferred; format,
  tooling and protected-data handling require later agreement. See the existing
  [Setup TODO](https://github.com/kvegh/Setup-Agentic-Dev-Environment/blob/main/TODO.md#open-work).

- **Custom EE/artifact builds** (`bead-wd-0gnz.43`, 6/10; predecessor
  `bead-wd-72f.31.6.5.1`, 3/10): Build/publish reproducibly with Ansible on the
  selected separate development VM before deployment. Specific host/registry/
  builder design remains unselected; no build during native image-free base.
- **Shared-object versions** (`bead-wd-19un`, 7/10): Later assess consumer-specific
  EE/object versions and `shared_by` compatibility/migration. Keep pins explicit,
  report conflicts and verify differing consumer requirements; a general resolver
  remains outside the current lifecycle.
- **Subscription manifest** (`bead-wd-0gnz.52`, 7/10): Reconcile the request with
  service-account licensing when resumed; follow [private prerequisites](https://github.com/kvegh/aap-autodeploy-configascode-secrets#readme)
  before portal action. Working licensing does not prove the replacement request
  fulfilled; keep manifests/credentials protected.
- **Runtime Vaults to CaC** (`bead-wd-0gnz.54`, 5/10): At each owning review, assess
  plain CaC with inline Vault where project rules permit; verify unchanged
  consumers. Secrets stay encrypted and protected-input ownership unchanged.
- **Outbound SSH identities** (`bead-wd-e2s`, 6/10): Establish actual outbound
  purpose and user-selected persistent key source first. Apply only needed pairs
  through protected CaC; verify modes, pair consistency and stable reruns. Preserve
  inbound/unrelated keys; do not copy production keys or silently rotate.
- **External secret manager** (`bead-wd-72f.13`, 5/10): Product, authentication,
  least privilege, lifecycle and migration remain unselected. Keep the protected
  current store until user design selection and verified integration; no new
  installation or token rotation is selected.
- **External CloudCLI CaC** (`bead-wd-9ezo`, 4/10): Preserve the independent
  colleagues installation/authentication and production separation. Define repo/
  profile/credential ownership, supported version, generic VM/caller integration
  and auth/MCP acceptance when resumed. Reuse user-entered protected credentials;
  no provider/token copying, source choice, new repo or deployment is authorized.
- **RHEL10 hypervisor** (`bead-wd-2fg`, 3/10): Keep RHEL9 selected; assess supported
  bootstrap/roles/packages/libvirt/network/hardware on resumption. Prove disposable
  first/repeat/reboot and recovery checks before production migration; no guest
  OS/application upgrade is selected.
- **AAP update automation** (`bead-wd-x9a`, 5/10): Agree supported update paths,
  preflight, backup/rollback, maintenance and post-update functional acceptance
  before implementation. No in-place update or service restart is authorized.

## Superseded proposal and current boundary

The generic deployer stays in AutoDeploy base: the separate-repo proposal
(`bead-wd-0gnz.39`, 2/10) was superseded by the user's 2026-11-22 decision.

The original deletion/Git reminders follow the explicit absent/verify/Git sequence.
Catalog registration passed on an existing test AAP (0.27.0); fresh provisioning,
self-reapply and full recreation remain separate. See README/private companion
for current published/deployed evidence; this backlog establishes no live or
formal-review acceptance.
