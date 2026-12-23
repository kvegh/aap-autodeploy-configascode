# Design decisions history

## Fix: Windows firewall without a new hub collection (2.13.1) — 2026-12-23 CET

2.13.0 added `community.windows` to `collections/requirements.yml` for
"Configure Windows OS". The AAP Base project sync installs these requirements
from the AAP's own hub, which does not serve that collection yet, so every
project sync on the existing AAPs failed ("Could not satisfy community.windows").
Confirmed on aap27-v48 (project updates 741, 742). Fix: the requirement is
removed; the firewall step uses the certified `ansible.windows.win_powershell`
and changes only enabled profiles (idempotent, reports the change). The
private hub list keeps `community.windows`; it does no harm. Agent choice
within the user decision of the same day (no guest firewall).

## No guest firewall on internal and disconnected-network VMs (2.13.0) — 2026-12-23 12:50 CET

User decision (2026-12-23, Beads ccng-wd-q40b), verbatim: "internal networks
and disconnected network VMs should have no firewall at all. The hypervisor
firewall protects."

Change:
- "Configure RHEL OS" (role `rhel_vm`, setup entry point) stops and disables
  `firewalld` on every RHEL guest, also on guests with `register: false`.
  The package stays. AAP VMs get the same step, because they run "Configure
  RHEL OS" before stage 40.
- "Configure Windows OS" (`vm-setup-windows.yml`) turns off the Windows
  Defender Firewall for the Domain, Private and Public profiles
  (`community.windows.win_firewall`).
- `community.windows` 3.3.0 is added to `collections/requirements.yml`; the
  private CaC 1.79.0 adds it to the Hub community requirements.
- The hypervisor firewall and fail2ban stay unchanged. AutoDeploy had no
  guest firewall rules to remove (stages 40 and 52 open no guest ports).

Why: all guests sit on the hypervisor's internal NAT network or on a
disconnected network without a route out; the hypervisor firewall is the
protection.

Agent choices: `service_facts` decides whether the `firewalld` unit exists,
because the guest image may not ship it and `systemd_service` fails on a
missing unit. `community.windows.win_firewall` because `ansible.windows`
(certified) has no firewall profile module.

Verification: YAML parse. Not run: live "Configure RHEL OS" and "Configure
Windows OS".
Implementation commit: `eedfd5276772a91097af81dbefed0b70cba4dd27`.

## PyPI tools on RHEL guests: ansible-core 2.20, ansible-lint, yamllint (2.12.0) — 2026-12-23 12:48 CET

User decision (2026-12-23): "Configure RHEL OS" installs `ansible-core` 2.20,
`ansible-lint` and `yamllint` from PyPI. Reason: RHEL 9.9 BaseOS/AppStream
offer only `ansible-core` 2.14.18 and neither `ansible-lint` nor `yamllint`;
the AAP 2.5–2.7 RPM repositories offer `ansible-lint` 26.x and `yamllint` 1.38
but only `ansible-core` 2.16, while the AAP execution environment runs 2.20
(checked 2026-12-23 with read-only repository queries). Alternative discussed:
`ansible-navigator` with the execution environment image.

Change: the `rhel_vm` role (setup entry point) installs `python3.12` and
`python3.12-pip` (AppStream), creates the virtual environment
`/opt/ansible-tools` with the pinned `rhel_vm_pip_packages` from the private
CaC, and adds it to the PATH of login shells (`/etc/profile.d/ansible-tools.sh`).
Default: no PyPI tools. Agent choices: one shared virtual environment under
`/opt` instead of per-user installs; PATH through `/etc/profile.d`;
`ansible-core` 2.20 needs Python 3.12 or later.

Verification: ansible-lint `--strict` passed. Not run: live "Configure RHEL OS".
Implementation commit: `ad7eb57d32448ec4a703364b9aba7c3e104b0e9d`.

## Use-case components: deploy creates AAP objects only (2.11.0) — 2026-12-23 CET

User decision (2026-12-23, Beads ccng-wd-bzjy): each use-case repository has
up to three component directories, `aap-content/`, `aap-config/` and
`usecase-infra/` (the existing names, so no repository is renamed).
- **Update Deployable AAP UseCase Catalog** lists the root directory of each
  catalog entry through the GitHub API and writes `components` (present
  component directories, fixed order) into the `usecase_catalog` entry. It
  commits the CMDB only on change. Other directories are not components.
- **Deploy defined UseCases to AAP** applies `aap-content/` and the objects
  of `usecase-infra/` and launches no job. The infrastructure job or
  workflow must be named **Deploy <use case> Infrastructure** (catalog key);
  it replaces **Deploy External Prerequirements: <label>**. When
  `aap-config/` exists, the deployer creates **Deploy <use case> AAP
  config**, which reruns the deployer with `usecase_only_stage: aap-config`.
- Stage 80 deploys objects only. A full setup runs the component jobs
  explicitly; there is no automatic trigger.
- Why: deploying a use case must create only AAP objects; infrastructure and
  AAP config run only when an operator or agent starts them.

Agent choices: the CMDB write of the deployer moved into the shared
`tasks/cmdb-commit.yml`, which the catalog update reuses (no duplicate API
code). The deployer no longer checks the `deployment_version` input of the
infrastructure job, because it no longer launches it. AutoDeploy's own use
case is read under `usecases/<key>/` of this repository, as the deployer
does. **Retire AAP UseCases** now also deletes **Deploy <use case> AAP
config** and removes every present stage, so the new job has a removal
path. The former objects on existing AAPs are not deleted automatically;
the README describes manual deletion.

Verification: YAML parse, `ansible-playbook --syntax-check` with stub
collections, and a local test of the new stage selection, component and
name expressions. Not run: live jobs, AAP writes.

Implementation commit: `c8dbf67e4b92c677ec1c53f538c24c1c24439173`.

## Generic use-case removal: Retire AAP UseCases (2.10.0) — 2026-12-23 11:25 CET

User decision (2026-12-23, through the coordinator): retire the assistant-team
setup completely and remove the use case `assistant_team` from aap27-v49 (it
stays on aap27-v57). No removal path for use cases existed (deferred since
2026-12-17, TODO.md), so build a generic one, source only, no live run.

Implementation:
- New `playbooks/usecase-retire.yml` (Base job template **Retire AAP
  UseCases** in the private CaC, same survey and credentials as the deploy
  template). It drops the key from the target's CMDB `usecases` list first
  (blob SHA write, as the deployer records intent), then removes the stages
  in reverse order with `tasks/usecase-remove.yml`.
- Per stage: the CoP reader loads the stage exactly as for a deployment; each
  declared object is reduced to its identity (name, organization, parent)
  with `state: absent` and deleted through `infra.aap_configuration.dispatch`
  (per-item `state` checked in 4.11.1) in reverse creation order: schedules,
  workflows, job templates, groups, hosts, inventory sources, inventories,
  projects, credentials, credential types.
- Shared code moved without behaviour change: `tasks/usecase-prepare.yml`
  (survey checks, CaC download, assignment plan, target login, project read,
  CMDB write; was inline in `usecase-deploy.yml`) and `tasks/usecase-read.yml`
  (stage reader; was the first half of `usecase-apply.yml`).
  `tasks/usecase-assign.yml` drops the key when `usecase_retire` is true.
- **Update Deployable AAP UseCase Catalog** also refreshes the retire survey.

Reasons and evidence (from the collection and `awx.awx` 24.6.1 module source):
- With `state: absent` the modules still resolve some references before the
  lookup (job template: execution environment; credential: credential type;
  host, group, source: inventory; schedule: its template). Passing only the
  identity and skipping children whose parent is removed in the same stage
  (AAP cascades; the CoP hosts role does the same for hosts) keeps a rerun
  idempotent.
- The label module has no `absent` and the API has no label delete; AAP
  deletes a label itself only when it is detached from its last object and
  no job carries it. Labels therefore stay, and job history keeps them.
- AAP refuses to delete a credential type in use. A declared credential type
  is deleted only when no credential outside the removal uses it (looked up
  at run time, no stored ownership table, as the 2026-12-17 TODO note
  allowed); credentials whose type no longer exists are skipped.

Agent choices:
- Allowlist of removable types; any other declared type (execution
  environments, notifications, EDA, organizations) stops the stage before it
  changes anything. Settings and role assignments are kept; setting reversal
  stays open work.
- CMDB first, then AAP objects (same order as the deployer); a failed run
  leaves objects that a rerun removes.
- Reverse stage order (`aap-content`, `aap-config`, `usecase-infra`).
- Job template name "Retire AAP UseCases" as named in the brief.
- The shared preamble and reader were moved into task files instead of
  copying about 100 lines into the new playbook.

Verification: `ansible-playbook --syntax-check` (stub collections) for
usecase-retire, usecase-deploy, usecase-survey-update, 70, 80 and
configure-aap-from-scratch; offline run (ansible-core 2.14, filetree output
simulated, controller lookup replaced by a test double) of the removal lists
for the assistant-team CaC, the rerun case (type gone, type shared), the
unsupported-type stop and the CMDB plan (v49 list without `assistant_team`,
v57 unchanged). Not run: a live retire or deploy job; the CoP reader itself
(needs ansible-core 2.15 or later).

Implementation commit: `89f7eb58e07c48fa59d479aceb918e14311d0ae6`; private
CaC job template: `c81ec8d` (1.76.0, published first).

## CMDB Codex login keys: ccng_codex_login and assistant_team_codex_login (2.9.0) — 2026-12-23 CET

User decision (2026-12-23, explicitly approved): the CMDB key `codex_login` is
renamed to `ccng_codex_login`, because a TRA VM now carries two Codex pool
slots: CCNG's and the assistant team's (`assistant_team_codex_login`). The
generic VM entry check (`tasks/vm-cmdb-plan.yml`) allows `ccng_codex_login`,
`assistant_team_codex_login`, `kb` and `kb_release_date`. Finding: the check
allowed only `codex_login`, so `assistant_team_codex_login` on `tra-dev-v57`
(private CaC 1.73.0) made Base VM jobs refuse that VM. Pairs with private CaC
(renamed keys in `cmdb_state.yml`) and the TRA and assistant-team use cases.
Verification: syntax check; not run live.

## Remote Codex login for assistant-team profiles (2.8.2) — 2026-12-23 CET

User input (2026-12-23): the assistant-team Codex profile runs under its own
account, so the tool must differ by account too. `tools/codex-login-remote.sh`
takes an optional fifth argument, the assistant-team model environment (for
example codex-work). It then runs that profile's own Codex wrapper, which
keeps HOME and CODEX_HOME inside the profile, with the browser login and file
storage. Reason: the profile's `./login` uses device auth, which work accounts
may not allow. Quoting through both SSH hops checked with a local simulation;
the real browser login is untested.

## Fix the remote Codex login tool for the TRA account (2.8.1) — 2026-12-23 CET

`tools/codex-login-remote.sh` (Codex sign-in through a chained SSH tunnel:
laptop → hypervisor → VM, callback port 1455) still used the old AIOps
account and failed with "sudo: unknown user". Since the TRA consolidation
(2026-12-22) every TRA uses one fixed account. The script now uses that
account by default, takes an optional fourth argument for another account,
and sets CODEX_HOME from the account's home. Reported by the user. Routine fix.

## Shared job template "Record Windows KB" (2.8.0) — 2026-12-23 09:19 CET

User decision (2026-12-23): after patching only the KB record is needed, so a
small shared job "Record Windows KB" (`playbooks/vm-windows-kb-record.yml`)
reads the installed cumulative update of the named tracked VMs and updates
their CMDB records. It includes the same `tasks/windows-kb-record.yml` as
"Configure Windows OS", so the logic exists once. Alternatives: rerun
"Configure Windows OS" after patching (more steps than needed), or copy the
CMDB code into the use case's patch playbook (rejected: duplicate code and the
use case would need AutoDeploy's repository write token).

Verification: ansible-lint `--strict` (production profile, `vm_names` supplied
as an extra variable) passed. Not run: live job. Implementation commit: `cc86e735d8ba02a1a246b42ae97a33afae5b3ae3`.

## Shared job template "Configure Windows OS" with KB record (2.7.0) — 2026-12-23 03:42 CET

User decisions (2026-12-23, through the coordinator, Beads ccng-wd-gurc):
- New shared Base job template **Configure Windows OS** next to Configure
  RHEL OS (`playbooks/vm-setup-windows.yml`, input `vm_names`, checked with
  `tasks/vm-check-selection.yml`): wait for WinRM, rearm the evaluation once
  per VM with a marker file and a reboot (moved from the Windows use case's
  `windows-basics.yml`), check the Windows Server version, set the host name
  to the inventory name.
- For VMs with `vm_track_kb: true`, read the installed cumulative update
  (newest installed `Package_for_RollupFix`, as in the Windows proof report)
  and write `kb` and `kb_release_date` into the VM's CMDB record. Dates come
  from `windows_kb_levels` in the private `cmdb_state.yml`. No readable KB:
  KB `unknown`; KB not in the table: date `unknown`; both show a visible
  failed task (`ignore_errors`) and the record is still written.
- Coordinator design note: the read-and-record logic is its own task file,
  `tasks/windows-kb-record.yml`, so a later separate job can reuse it.

Implementation: `tasks/vm-cmdb.yml` and `tasks/vm-cmdb-plan.yml` are
reused, with one optional input `vm_cmdb_extra` (only `kb`,
`kb_release_date`, only Windows, only into an existing record). Registration
keeps the two keys; retirement drops them with the entry. Writes run one VM
after the other from the first play host (blob SHA check unchanged).

Agent choices (not user decisions):
- The version comes from the image file name (`windows-server-<year>`).
- One reboot covers both the rearm and a pending host name change; before,
  the Windows use case left the host name reboot to its repository setup.
- The KB table entries also carry `build` and `level`.
- The commit message of a KB write is "Record the KB of VM ...".

Credentials: Windows secondary login and CaC repository; no Hypervisor SSH.
Removal: the job creates no AAP object other than the Base template (removed
with Base) and two CMDB keys (removed by Retire VMs).

Verification: ansible-lint `--offline --strict` (production profile) passed
on the changed playbooks and task files; yamllint (relaxed) without errors;
a local offline run of `vm-cmdb-plan.yml` showed the expected record and the
refusal for a missing record. Not run live; no job launched.

KB table sources (looked up once on 2026-12-23 from official Microsoft pages
and the Microsoft Update Catalog):
- Server 2022 before patching, build 20348.169: KB5005039, 2021-08-10.
  https://support.microsoft.com/help/5005039 (page metadata "OS Build
  20348.169"; filed under Azure Stack HCI 21H2) and
  https://www.catalog.update.microsoft.com/Search.aspx?q=KB5005039 ("2021-08
  Cumulative Update for Microsoft server operating system version 21H2",
  8/10/2021). The Server 2022 update history page starts at 20348.230, so
  this row rests on the KB page and the Catalog.
- Server 2022 after patching, build 20348.5020: KB5082142, 2026-04-14.
  https://support.microsoft.com/help/5082142,
  https://support.microsoft.com/en-us/topic/windows-server-2022-update-history-e1caa597-00c5-4ab9-9f3e-8212fe80b2ee,
  https://www.catalog.update.microsoft.com/Search.aspx?q=KB5082142
- Server 2025 before patching, build 26100.1742: KB5043080, 2024-09-10.
  https://support.microsoft.com/help/5043080 (title "September 10,
  2024—KB5043080 (OS Build 26100.1742)", page applies to Windows 11 24H2) and
  https://www.catalog.update.microsoft.com/Search.aspx?q=KB5043080 (server
  24H2 package of the same KB).
- Server 2025 after patching, build 26100.32690: KB5082063, 2026-04-14.
  https://support.microsoft.com/help/5082063,
  https://support.microsoft.com/en-us/topic/windows-server-2025-update-history-10f58da7-e57b-4a9d-9c16-9f1dcd72d7d7,
  https://www.catalog.update.microsoft.com/Search.aspx?q=KB5082063
Whether the base images list KB5005039 / KB5043080 as an installed RollupFix
package is not verified; if not, the job records KB unknown (by design).

Implementation commit: 82cc5a1.

## Wait for the negative DNS cache before the proxy check (2.6.1) — 2026-12-22 CET

First live CCNG publication on a new AAP: "Publish HTTPS reverse proxy" failed
right after "Publish DNS A record", because Google's resolver still answered
NXDOMAIN (Status 3) from its negative cache; the authoritative server and
another resolver already returned the new record. The zone's negative TTL is
600 s and cannot be removed from our side, so the A lookup now retries on
Status 3 only (25 × 30 s). Every other answer is still judged by the existing
check. Routine fix within the agreed design.

## Roles restructuring dropped — 2026-12-22 CET

User decision (2026-12-22): the planned move of the loose playbooks and task
files into about 8–10 topic roles will not be done. History: approved and
started on 2026-12-21, stopped the same day ("we will restructure the roles
later"); no commit from that work was pushed. Documentation only; no version
change.

The review covered the 42 shared task files, their callers, and the existing
`rhel_vm`, `windows_vm`, and `libvirt_vm` roles. The current split is
intentional and proportionate: roles own VM lifecycle capabilities, while
task files express orchestration stages and small caller-context workflow
steps. No reviewed task file had a clear material benefit from conversion.

The closest future candidate is an `aap_installer` role that could combine
the installer host preparation and installer execution task files. Do not
create it now. Reconsider it only when it has more callers or owns a stable
input contract, defaults, handlers, or other role-local artifacts.

Alternative considered: move every reusable task file into a role. Rejected:
this would add role structure and variable-scope complexity without reducing
the current workflow complexity. No runtime, test, or release change was
made for this decision.

## Extra repositories of RHEL guests from CaC (2.6.0) — 2026-12-22 CET

User decision (2026-12-22, assistant-team chat): EPEL belongs to the CaC
repositories, and `ripgrep` (only in EPEL) goes into the CaC package list of
"Configure RHEL OS". The `rhel_vm` setup step now trusts the key and defines
each entry of `rhel_vm_extra_repositories` (role default `[]`) with the
builtin `rpm_key` and `yum_repository` modules, before the update and the
package installation. Red Hat repositories stay with the certified `rhc` role.
Backward compatible: without the variable nothing changes. Verification:
syntax check; not run live.

## Base package list of RHEL guests from CaC (2.5.0) — 2026-12-22 CET

User decision (2026-12-22, assistant-team chat): the package list of
"Configure RHEL OS" is configuration, not code. The `rhel_vm` setup step now
installs `dnf-plugins-core` (needed by its needs-restarting step) plus
`rhel_vm_base_packages` (role default `[]`). The private CaC 1.65.0 sets the
former list (skopeo, unzip, wget, vim-enhanced, tmux, mlocate) for the group
`rhel_vms`. Use runtime 2.5.0 only with private CaC 1.65.0 or later, else a
guest gets only `dnf-plugins-core`. Verification: syntax check; not run live.

## Stage 52 installs under a hypervisor-only workflow limit (2.4.0) — 2026-12-22 CET

Found in a live run: **AutoDeploy - Deploy AAP VM through Base**, launched
as documented with the limit `<hypervisor>`, passed that limit to stage 52.
The three guest plays (download, install, publish) matched no hosts and were
skipped. The job still reported success, and the cold `before_aap_config`
snapshot was taken of a VM without AAP. Stage 60 then failed. Confirmed from
the job's limit and output. Earlier runs worked only because the limit also
named the expected guest (`<hypervisor>:aap27-vNN`), an older workaround.

What changed: job template 52 no longer accepts a limit (private CaC
1.64.0). The playbook puts the guest's `vm_hypervisor` into the in-memory
group `aap_install_hypervisor`; the target check and the snapshot play run on
that group. A wrong VM name still fails in the first assert.
Agent choice (rollout authority "fix stuff along the way"): remove the cause
instead of adding a guard for an empty play, and keep the hypervisor plays
over delegating them, so the shared target check stays unchanged.
Alternatives: document the combined limit (needs the next number in
advance; caused this failure), or delegate all plays from the guest.
Verified: syntax check; local run of the preflight plays against a stub
inventory (right group for a valid VM, assert failure for a wrong one).
Live install pending.
Implementation commit: `4f91f93`.

## Generic host names in older history entries — 2026-12-22 CET

User decision (2026-12-22, "yes"): older entries of this public history named
environment hosts, a private DNS zone and the internal network. They now use
generic words (production hypervisor, `hypervisor-a`, `<zone>`,
`<internal network>`). The meaning of the decisions is unchanged. The Git
history still contains the old wording; rewriting it is a separate decision
and was not done. Generic defaults (libvirt `192.168.122.0/24`, Podman
`10.88.0.0/16`) and public GitHub repository links stay.

## Hypervisor login file for BasicAuth logins (2.3.0) — 2026-12-22 CET

User decisions 2026-12-22 (coordinator relay; exact time unavailable):

- No BasicAuth in front of the AAP vhost (`aap27.vXY`); it keeps only the
  login rate limit. Unchanged.
- Every AAP deployment through Base installs the AutoDeploy htpasswd line on
  its hypervisor in one hypervisor-wide file. Stage 52 now does this in the
  play that already writes `aap-login-limit.conf`.
- The CCNG publication copies that line into its guest login file and owns
  no logins itself. AIOps adds its own extra users later.

What changed: `playbooks/52-aap-install.yml` adds one `lineinfile` task for
`/etc/nginx/autodeploy-logins.htpasswd` (root:nginx 0640). Removed the
orphaned `playbooks/tasks/https-proxy-login-select.yml` (no caller found by
`grep`). README section "Hypervisor login file" documents owner, source and
removal. Needs private CaC 1.63.0 (new Vault value
`vaulted_autodeploy_hypervisor_htpasswd`).

Agent choices: the file path `/etc/nginx/autodeploy-logins.htpasswd` (the
user gave it as an example); `lineinfile` keyed by user name, so a changed
hash replaces the line and lines of other owners stay; no nginx reload,
because nginx reads the file on each request and no vhost uses it directly;
no automated removal, because the file is shared by all AAPs and CCNG logins
of the hypervisor (documented as an open gap).

Validation: YAML parse; `ansible-playbook --syntax-check` with stub
collections. No live run.

Implementation commit: `79d480a` (rewritten; originally `31c98e0`). The
original commit named an environment login user in this public README and
history, which breaks the rule that environment user names never go into
public repositories. On 2026-12-22 the user approved a history rewrite: the
three affected commits were rewritten with a placeholder and force-pushed
once (old head `e5b7b8e`, new head `209cc21`). Only the user name was
exposed, no password hash. GitHub may still serve the old commits by ID
until GitHub Support purges them.

## Drop the unused TRA access fields (2.2.1) — 2026-12-22 CET

Coordinator relay of the modular TRA design (user decisions 2026-12-22).
`playbooks/tasks/access-inputs.yml` no longer expects `tra_admin` and
`tra_service_user`; private CaC 1.62.1 removed them from `access.yml`. A
`git grep` across AutoDeploy, AIOps, CCNG and ai-dev-environment found no
consumer. Runtime 2.2.1 needs private CaC 1.62.1 (the exact-key check fails
with an older `access.yml`). Validation: YAML parse only; no live run.

## Modular TRA use case — 2026-12-22 CET

User decisions (2026-12-22, exact times unavailable): split the TRA work into
generic Base infrastructure here and one TRA use case in the new repositories
`kvegh/ai-dev-environment` and `kvegh/ai-dev-environment-secrets`. The user
approved the MAJOR version 2.0.0 for this runtime. This supersedes the entry
"Consolidate the TRA deployment in AutoDeploy Base" below, which was never
implemented.

What changed in runtime 2.0.0:

- New generic removal paths of the publication jobs:
  `playbooks/retire-dns-a-record.yml` (**Retire DNS A record**) and
  `playbooks/retire-https-proxy.yml` (**Retire HTTPS reverse proxy**). Both
  take a one-hypervisor limit; inputs `dns_record_name`, and `proxy_guest`
  for the proxy. They replace the TRA-dev-only retirement code.
- Removed the whole TRA-dev path: `tra-dev-deploy.yml`, `tra-dev-retire.yml`,
  all `tasks/tra-dev-*.yml` and `tasks/tra-retire-*.yml`,
  `vars/tra-dev-align-reference.yml`, `tests/check-deployed-tra-dev.yml`.
- Removed the TRA-dev hostname special case (`roles/rhel_vm/tasks/tra-domain-check.yml`
  and the `tra-dev` hostname rule in `tasks/vm-definition.yml`). Every guest,
  also every TRA (`tra-<x>-vXY`), uses its own name as hostname.
- Removed the fixed `tra-dev` catalog check in `tasks/usecase-survey-read.yml`.
- `tasks/vm-cmdb-plan.yml` accepts the CMDB key `codex_login` on a generic VM
  entry (Codex login pool slot); deployment keeps it, retirement drops it.
- Removed `containers.podman` from `collections/requirements.yml`; nothing in
  this runtime uses it any more.
- Runtime 2.1.0, stage 80 (user decision 2026-12-22, coordinator relay): a new AAP deploys
  its assigned use cases on itself. `playbooks/80-aap-usecases-deploy.yml`
  reads the AAP's CMDB `usecases` list and launches the new AAP's own
  **Deploy defined UseCases to AAP** for each entry in list order, waits,
  and stops at the first failure. An empty list does nothing. It is the
  last node of **AutoDeploy - Configure AAP through Base** (private CaC).
  Agent choices: a separate stage 80 job instead of the end of stage 70, so
  a standalone Base refresh (stage 70) does not redeploy every use case;
  the launch uses the AAP's MCP token, as the stage 70 launcher check.
- Runtime 2.2.0 (Agent choice, closes a gap of the user-requested stage 80,
  coordinator relay 2026-12-22): stage 30 takes the optional launch variable
  `aap_usecases` (comma-separated, ordered catalog keys, default empty),
  validates each key against `usecase_catalog` once where it writes, and
  stores the list in the new reservation. Existing reservations (reruns)
  keep their list. A comma-separated text keeps the AAP survey simple
  (a survey cannot return an ordered list).
- README: Base offers, removal paths, shared agent credentials, deploy order
  Base -> tra -> command_center_ng -> aiops_selfhealing (no dependency
  mechanism; user decision). TODO and review notes updated.

Why: Base should hold only generic infrastructure; the TRA flavours (dev,
aiops) become one use case; publication must have a generic removal path.

Agent choices (no explicit user decision):

- **Retire DNS A record** deletes a record only while it points at this
  hypervisor's address, does not remove the publisher's optional alias and
  does not wait for public DNS. Simplest safe counterpart of the publisher.
- **Retire HTTPS reverse proxy** refuses a virtual host without the
  publisher's marker for the same name and guest, does not need the guest in
  the inventory (rerun after VM retirement), and keeps the guest login file
  when another enabled site still refers to it. The old TRA-dev retirement had
  many more preflight checks; they were not carried over (complexity rule).
- The new retire playbooks have no automated functional test yet; they were
  only syntax-checked.

Validation: YAML parse of the changed files and `ansible-playbook
--syntax-check` of both new playbooks passed. Syntax checks of playbooks
that need `community.libvirt` or `ansible.controller` cannot run locally
(collections missing; same before the change). ansible-lint is not
installed. No live run.

Implementation commits: `1863aef095feb72f25d7fc7f603e0e7c81aef528` (2.0.0;
it contained conflict markers from a concurrent change, an agent error),
`a21fb4d66b635204c4f621cd0bc1987125a7ba9b` (markers resolved),
`25ae35ab509a9b2d74787d22123cfb0a93ea3789` (2.1.0, stage 80),
`5944e22f0d61e65be0c41792edf137dc4ae6e569` (2.2.0, `aap_usecases`). Private CaC:
`49bb4bd`, `ddef0a2`, `d59940e`, `946109f`.

## Resize VM (cold) and the assistant-team marker — 2026-12-22 CET

User decisions (2026-12-22, assistant-team chat; recorded in the private
CaC history): assistant-team runs on a TRA VM that AutoDeploy grows with a
cold resize; only newly deployed TRA VMs may receive it. Runtime 1.66.0:

- **Marker.** Define new VM (`tasks/vm-definition.yml`) writes
  `vm_assistant_team_allowed: true` beside `vm_hypervisor` for a new RHEL
  entry named `tra-<flavour>-vNN`. Agent choice: the marker is derived from
  the TRA name pattern in the single VM entry writer, instead of a new
  survey field that every TRA flow must pass. Define new VM never rewrites an
  existing entry, so the existing TRA entries stay without the marker.
  Tradeoff: a manually defined VM with a TRA-style name also gets it.
- **Resize VM (cold)** (`playbooks/vm-resize.yml`): refuse without the marker
  (read from Git), check `MemAvailable` on the hypervisor against the memory
  increase, shut down with the Shutdown VMs escalation, set the maximum and
  current vCPUs and memory with `virsh ... --config` (community.libvirt has
  no resize module), grow the qcow2 with `qemu-img resize` only when larger,
  start, wait for SSH, grow the root partition and file system, and record
  the new size in `inventory/vms/<name>.yml` through the GitHub Contents API
  (the same API as the CMDB write). Agent choices: the job only grows
  (smaller targets fail before any change, which avoids ordering and file
  system shrink risks); it always leaves the VM running; live values, not
  the Git entry, decide whether a shutdown is needed, so a rerun after a
  failed Git write only records the values.
- The root growth moved from `rhel_vm/tasks/setup.yml` to
  `rhel_vm/tasks/grow.yml`, shared by Configure RHEL OS and the resize job.
- Paired removal: the job creates no resources, so it has no retire path.
- Known gap: after a resize, the TRA-dev profile still names the old size,
  and the TRA-dev deployment refuses to reuse the guest until it matches.
- Checks: `ansible-playbook --syntax-check` with stub collections for
  vm-resize, vm-define, vm-setup-rhel and vm-shutdown; local evaluation of
  the XML, meminfo, marker and entry-update expressions. Not run live.
- Implementation commit: `3b7db0aededc61a64acce725eaa4cfcda258f651`;
  private CaC 1.59.0 job template: `77c19a9b256efd07949b05764ac583aaa6a5a517`.

## Install mlocate on configured RHEL guests — 2026-12-22 CET

User decision (2026-12-22, time unknown): add `mlocate` to every RHEL guest
configured by **Configure RHEL OS**. Runtime 1.65.0 adds it to the existing
idempotent `ansible.builtin.dnf` package list. This preserves the shared Base
ownership of generic RHEL guest configuration and adds no service, timer, or
new configuration source. Red Hat's RHEL 9 package manifest lists `mlocate`.
Implementation commit: `dc20d2140a41061091a30d06bb6d676da93bb42c`.

## Website restore as the last rebuild step — 2026-12-22 CET

User decision (2026-12-22): "website restore MA" runs automatically as the
last node of the rebuild workflow. Runtime 1.64.0: `restore_custom_website.yml`
ends at once on hypervisors without `custom_website_name`, so the job template
can take the workflow's launch limit (the rebuilt hypervisor) instead of a
fixed limit (Agent choice: data-driven selection instead of a hard-coded host
in the job template). Tradeoff: the node runs after the AAP deployment, so a
failed AAP deployment also skips the website.

Verified 2026-12-22: Job 637 — website restore MA, launched without a limit,
run on all hypervisors: the one with website settings reported 0 changes, the
other ended at once; the site answered HTTPS 200. Host key refresh (1.63.2):
Jobs 617/620, the second run on both hypervisors, reported no known_hosts
change, and the automation accounts logged in to each other in both
directions.

## Consolidate the TRA deployment in AutoDeploy Base — 2026-12-22 CET

Approved design (user decisions 2026-12-22, exact times unavailable). Not
implemented yet; the agent recorded it before implementation.

- Problem: the development TRA (AutoDeploy) and the AIOps TRA (AIOps) install
  Claude, Codex and the MCP servers on separate paths. tra-dev runs the Setup
  repository as a nested `ansible-playbook`; AIOps keeps its own MCP jobs and a
  pinned copy of a Setup task file. Both already use the same Base VM jobs.
- Jobs: Base keeps "Deploy RHEL VM" and "Configure RHEL OS". A new shared TRA
  deployment job in AutoDeploy Base ("it is a basic service") starts, in order:
  the selected agent jobs, then "Deploy Command Center NG", then the Base jobs
  "Publish DNS A record" and "Publish HTTPS reverse proxy".
- Agent jobs: two new job templates in AutoDeploy Base, one for Claude and one
  for Codex (names not chosen yet). Each installs its agent and registers the
  AAP MCP for it. Each TRA selects which agents it gets. This replaces the
  same-day idea of one `Setup_AI_Agents` job.
- The agent code moves out of Setup-Agentic-Dev-Environment ("they should not
  have been in Setup in the first place").
- "Deploy Command Center NG" stays software only, so that other users can
  deploy CCNG without our environment. Public DNS and HTTPS are a step of the
  TRA deployment. Names: `ccng-aiops.vXY.<zone>` and `ccng-dev.vXY.<zone>`
  (replaces `ccng.vXY`; the old record must be retired).
- The AIOps use-case deployment keeps Zabbix, testserver1 and the websites,
  and then adds the Linux and Zabbix MCPs (proposal: start the MCP containers
  once, register them for each installed agent). Order: TRA deployment, then use
  case, then its MCPs. The use case does not create the TRA.
- Codex logins: one per TRA, because a token refresh on one machine can
  invalidate a shared copy. The AIOps login lives Vault-encrypted in AIOps CaC,
  the development login in AutoDeploy CaC. A deployment restores a login only
  when the TRA has none. An expired login needs a manual login and a new
  vault value.
- Rejected alternatives: TRA job in Setup-Agentic-Dev-Environment; DNS/HTTPS
  inside the CCNG installer (an earlier answer the same day, superseded);
  one shared Codex login; both logins in CCNG CaC.
- Still open: agent job names; whether Codex on the AIOps TRA needs the MCP
  servers before the Codex job exists (prepared, uncommitted AIOps change);
  the retire path of the new jobs.

## Refresh peer host keys at setup time — 2026-12-22 CET

Problem: after a hypervisor reinstall, the other hypervisor's automation
account still trusted the old SSH host key (found during the 1.62.0
verification). Options discussed: store public host keys in the CMDB, keep
the same host keys across reinstalls (vaulted private host keys), or scan the
current key during setup. User decision (2026-12-22): "3 is good. Do it."
Runtime 1.63.0: `hypervisor/01-base.yml` scans every other CMDB hypervisor's
ed25519 host key on the managed port and replaces the automation account's
`known_hosts` entry; the CMDB read moved into `tasks/cmdb-hypervisor-ips.yml`,
shared with the web edge stage. Tradeoff: trust on first use at run time; no
stored host keys, no CMDB write. Implementation commit: 264dd84.

Fix 1.63.1: Job 589 — 20 AutoDeploy - Hypervisor setup failed before any play
because four new comment lines in `hypervisor/01-base.yml` lacked `#` (YAML
parse error). Cause: the local syntax check could not run (a collection is not
installed on the development host) and no plain YAML parse was done instead.
All changed playbooks are now also parsed with a YAML parser before commit.
The rerun (Job 595) still failed the same way because AAP reused the cached
project revision (one-hour update cache); a manual project sync fixed it.

Test 2026-12-22: a wrong host key for one hypervisor was put into the other's known_hosts
(simulated reinstall). Job 600 — 20 AutoDeploy - Hypervisor setup (second hypervisor,
1.63.1) replaced it; the login worked again. Jobs 605 and
608 (both hypervisors) succeeded, but the known_hosts task reported a change on every
run: ssh-keyscan prints a "# <host> SSH-2.0-..." comment line on stdout, and
the task passed it as part of the key, so the module re-added the entry.
Fix 1.63.2: pass only the key line. The duplicate lines were removed once
from both hypervisors' known_hosts before the verification rerun.

## Rewrite the README without historical noise — 2026-12-21 CET

User decision (2026-12-21): rewrite the READMEs of both AutoDeploy
repositories — "make sure no really important information gets lost.
Historical noise can go from the readme". The decision histories stay
complete; only this entry is added.

- The README is restructured into purpose, quick start, design overview,
  repository layout, entry points, procedures, testing, and current state
  and open work, with one current-version line (about 1,320 to about 790
  lines).
- Removed as historical noise: the per-version change chain, the dated
  rewrite status diary, superseded switch instructions (configuration 1.29.0
  with Setup 0.12.0, Setup 0.11.0 availability before AutoDeploy 1.26.0, CMDB
  `aap_vms` to `vms` migration steps) and repeated text.
- Kept in the README in short form: all operating procedures (bootstrap
  including the podman runner with offline collections and the SSH tunnel,
  rebuild, configure, retire, cold checkpoint, Define new VM, DNS and HTTPS
  publication, use cases, TRA-dev deployment and retirement), inputs and
  credential names, functional and acceptance tests, verified and unverified
  state, open work and next steps.
- Agent choice: the example hypervisor name in the data layout examples is
  replaced by the placeholder `hv1`, and the example IP by `192.0.2.80`, to
  keep the public README free of environment names. Agent choice: an HTML
  anchor `hypervisor-access-to-new-rhel-guests` is added, because
  `playbooks/roles/rhel_vm/README.md` links to it and the old README had no
  such heading.
- Removed content remains in the Git history of `README.md` (last long
  version at commit `332b218`) and in this decision history.
- Documentation only; no version change (Agent choice, consistent with
  earlier documentation-only commits).

Merged on 2026-12-22 with the later main changes (1.62.0 hypervisor peer
access and custom website, 1.63.0 RHEL base tools), which the rewritten
README now includes. User go-ahead 2026-12-22.

## Install unzip, wget, vim and tmux on RHEL guests — 2026-12-22 CET

User request (2026-12-22, in chat): add `unzip`, `wget`, vim and `tmux` to the
packages that Configure RHEL OS installs. Runtime 1.63.0 adds them to the role's
package task next to `dnf-plugins-core` and `skopeo`. For vim the agent chose
the RHEL package `vim-enhanced` (Agent choice). Validation: YAML parse; no live
run.

Implementation commit: `559b97d`.

## Shared hypervisor key, CMDB fail2ban addresses and custom website — 2026-12-22 CET

User decisions (2026-12-22, in chat):

- The hypervisors must reach each other on the managed SSH port, and
  fail2ban must ignore the IPs of both hypervisors, read from the CMDB
  (`cmdb_state.yml` in the private repository). Finding: the firewall stage
  already opened the managed port to all sources; the ignored addresses were static
  inventory values. Runtime 1.62.0: `hypervisor/09-web-edge.yml` reads the
  CMDB through the GitHub API and trusts `hypervisors.*.public_ipv4`.
- Both hypervisors' `ansible` accounts get the same private and public key,
  so `ansible` logs in to `ansible` on the other host ("I know it is
  suboptimal, we will clean up credentials later"). The key is delivered as
  an optional field of the existing collective credential `AutoDeploy -
  External Services` ("Use AutoDeploy - External Services - yes"), from the
  vaulted key the machine credential already uses. Alternative considered: a
  separate new credential type (more objects, same exposure). The public key
  is derived on the host with `ssh-keygen -y`, so only one secret is stored
  (Agent choice).
- A small playbook `restore_custom_website.yml` with the job template
  "website restore MA" sets up the custom website on its
  hypervisor. The site is cloned from Git, not restored from backup; certbot
  issues a certificate only when none exists ("sure"); the Git credential of
  the old deploy account is stored Vault-encrypted in the private CaC ("put it
  into cac secrets encrypted"); no removal playbook for the website ("not
  necessary"). The old cron job is replaced by a systemd timer (user request).
  certbot's `options-ssl-nginx.conf` is not used, consistent with the web edge
  stage (Agent choice, explained to the user).

Implementation commit: 2412cf8 (private CaC dc50567).

Verification: website playbook run twice locally against the production
hypervisor (second run: 0 changes, HTTPS 200). AAP runs on 2026-12-22: the
website job template reported 0 changes; hypervisor setup on both
hypervisors installed the shared key and the CMDB-based fail2ban addresses;
live checks passed (same fingerprint, login in both directions after removing
one stale known_hosts entry left from the rebuild, both IPs ignored, managed
port open). AAP refused to add fields to the in-use credential type (HTTP
403); user decision: keep one collective credential, so the credential and
its type were deleted in the target AAP and recreated by the use case apply.

## Remove the unused aap_hypervisor_ssh_public_keys — 2026-12-21 CET

User decision (2026-12-21, answer to the open part of review finding 25):
remove `aap_hypervisor_ssh_public_keys` "if it is truly unused". Evidence: the
key was defined in the private `credentials/access.yml`, listed in the exact
field set of `tasks/access-inputs.yml` and copied into the variables of the
AAP inventory "AutoDeploy"; no playbook, template or other local project
reads it. Runtime 1.61.0 drops it from the field set. The private CaC drops it
from the inventory variables and from the re-encrypted `access.yml` (other
content verified unchanged). Both repositories must be updated together,
because the field set must match the file exactly.

## Keep full decision entries in each affected repository — 2026-12-21 CET

User decision (2026-12-21, answer to review finding 21): "no, each repo has
full of its impacts". Cross-repository decisions keep a full entry in every
affected repository, covering that repository's impacts. Short pointers to
the other repository are not used, and the existing entries stay as they are.
No code change.

## One snapshot switch for stage 52 — 2026-12-21 CET

User decision (2026-12-21, answer to review finding 10): "one snapshot switch
is enough". `aap_checkpoint_before_base` is the only input that requests the
cold `before_aap_config` snapshot in stage 52. The VM-through-Base workflow
sets it; the rebuild workflow reaches stage 52 only through that nested
workflow. The `resume_rebuild_version` mode (survey field, recovery asserts,
README procedure) is removed: a direct stage 52 launch now installs without a
snapshot. Stage 52 no longer imports `tasks/rebuild-inventory.yml`; the strict
"hypervisor owns no other guests" check runs once in the rebuild path, in
`vm-deploy.yml` where the guest is created (stage 10 keeps its
empty-inventory check before the reinstall). `autodeploy_rebuild` remains
for stages 10 and 30 and the VM job. Tradeoff: an interrupted rebuild can no
longer take the cold snapshot from a standalone stage 52 run. Runtime 1.60.0,
private CaC 1.53.0. Validation: YAML parse; `ansible-playbook
--syntax-check` stops at the missing local `community.libvirt`; no live run.

## Reduce the stage 21 reboot checks — 2026-12-21 CET

User decision (2026-12-21, answer to review finding 15): after the hypervisor
reboot, stage 21 keeps only the checks that port 22 is closed and that a root
login is refused. The re-reads of SELinux, services, timers, libvirt networks,
storage pools, sysctls and KSM are removed (about 100 lines). Tradeoff: the
file header noted that a service start race was once found by these checks;
such a race would now show up only in later stages. Runtime 1.59.0.
Validation: YAML parse; no live run.

## Remove unused secrets and launch-prompt defaults — 2026-12-21 CET

User approval (2026-12-21, relayed by the coordinator): implement finding 25
of `Important_REVIEW.md`, removing only items proven unused. Private CaC
1.52.0; no runtime change.

- Removed `credentials/aap27-v41-creds.yml` and `aap27-v42-creds.yml`: both
  instances are absent from `cmdb_state.yml` and `inventory/vms/`.
- Removed six inline vault values from `credentials/all_creds.yml`: the
  GitHub read tokens for the not-yet-ported Active Directory, automation
  orchestrator, Command Center NG, disconnected Windows patching and RHEL
  sniper patching secrets repositories, and the old
  `vaulted_controller_credentials_aap_api_oauth_token` (the AAP API
  credential uses this AAP's MCP token). Evidence: no reference in either
  repository (including the decrypted `tra-dev.yml` and `access.yml`, by
  key name only), in `cmdb_state.yml` `token_variable` entries or in the
  other local project checkouts. Add a token back when its use case is ported.
- Removed 147 `ask_*_on_launch: false` lines from the job and workflow
  templates. False is the AAP default, and the CoP roles leave an omitted
  value unchanged, so deployed templates keep their current prompts.
- Kept `vaulted_tra_machine_ssh_keypairs` although no code reads it yet: the
  TRA rule requires one persistent keypair per installation, never rotated.
- Not done: `aap_hypervisor_ssh_public_keys` has no consumer, but it lives
  in the whole-file encrypted `credentials/access.yml`, and the public
  `tasks/access-inputs.yml` requires its exact key set. Removal needs an
  approved re-encryption of that file together with the public field list
  and the AutoDeploy inventory variable.

Validation: YAML parse; the remaining inline vault values still decrypt
(checked by length only). No live run.

## Move the VM image catalog to the private inventory — 2026-12-21 CET

User approval (2026-12-21, relayed by the coordinator): implement finding 17
of `Important_REVIEW.md`. Runtime 1.58.0, private CaC 1.51.0.

- The Define new VM image catalog (operating system choice, image path and
  Windows libvirt settings) moved from `playbooks/tasks/vm-definition.yml`
  to `vm_os_images` in the private `inventory/group_vars/all/images.yml`.
  `vm-definition.yml` reads it from the selected hypervisor's host variables
  of the same validated revision. Public code keeps no image paths.
- Agent choice: the name `vm_os_images` and its place next to
  `images_download`, which lists the same image paths.
- Order: publish the private change first; runtime 1.58.0 fails on Define
  new VM without it.

Validation: YAML parse of both repositories; no live run.

## Remove the unused windows_vm_created fact and group — 2026-12-21 CET

User approval (2026-12-21, relayed by the coordinator): implement finding 26
of `Important_REVIEW.md`. Runtime 1.57.1.

- The `windows_vm` role no longer sets the fact `windows_vm_created` or adds
  the in-memory group `windows_vm_created`. The WinRM wait loops over the
  names of the new VMs directly.
- This supersedes the 2026-12-08 port note that kept the fact for the
  Windows patching and Active Directory projects: a fact or in-memory group
  exists only inside the **Deploy defined VMs** job, whose playbook does not
  read it, and no other local repository references it (checked by grep).

Validation: YAML parse; no live run.

## Simpler DNS publication check — 2026-12-21 CET

User approval (2026-12-21, relayed by the coordinator): implement finding 16
of `Important_REVIEW.md`. Runtime 1.57.0.

- The nine-condition assert in `tasks/dns-publication-target.yml` is
  replaced by two conditions inline in `11-dns-record-publish.yml`: at most
  one A record, and an existing record must already point to the selected
  address. The GoDaddy query already filters by type and name, so the type,
  name, pagination and record ID conditions re-checked the API.
- Agent choice: the review suggested only the address condition; the
  at-most-one condition stays because the replace targets the first record.

Validation: YAML parse; no live run.

## Survey updater relies on the job_template module — 2026-12-21 CET

User approval (2026-12-21, relayed by the coordinator): implement finding 14
of `Important_REVIEW.md`. Runtime 1.56.0.

- **Update Deployable AAP UseCase Catalog** (`usecase-survey-update.yml`)
  updates the survey with `ansible.controller.job_template` and stops. The
  lookup of the template, the pre-check of its playbook, project, inventory
  and repository settings, the read-back after the update and
  `tasks/usecase-survey-verify.yml` are removed: the module applies the
  survey or fails, and stage 70 applies the template from the same CaC.
- Agent choice: the template name comes from the CaC file the job already
  reads (`controller_templates[0].name`), not from public code.
- The deployed Base check no longer includes the verify file; its generic
  per-template survey check (variables and required flags from the CaC)
  covers the selection form. The exact choice list is no longer compared.

Validation: YAML parse; no live run.

## Define new VM drops its AAP re-checks — 2026-12-21 CET

User approval (2026-12-21, relayed by the coordinator): implement finding 11
of `Important_REVIEW.md`. Runtime 1.55.0.

- `vm-define.yml` no longer re-checks the AAP inventory source and project
  settings (stage 70 applies them from the same CaC values as the job's
  repository and branch), no longer syncs the AutoDeploy inventory and no
  longer reads the imported host back. **Deploy defined VMs** imports the
  definition, because its inventory syncs from Git on launch. The input
  regex checks on the CaC-supplied repository and branch are removed.
- Kept: the offline-mode check, the validation in `tasks/vm-definition.yml`,
  the existing-file refusal and the branch-head check of the commit.
- Deploy TRA-dev VM (`tasks/tra-dev-provision.yml`) now always refreshes the
  inventory after registration, because Define new VM no longer does. The
  `vm_refresh_required` switch in `tasks/vm-inventory-refresh.yml` is gone.
- Re-check against current main: the size and range asserts that the review
  cited in `vm-definition.yml` were already replaced by survey choice lists
  (1.38.0). The remaining address checks also serve the TRA-dev profile
  path, which calls `vm-definition.yml` without the survey, so they stay.
- Follow-up, not done: the private job template still attaches
  **AutoDeploy - AAP API** to Define new VM; the playbook no longer uses it.

Validation: YAML parse; no live run.

## Deployed Base check reads its expectations from the CaC — 2026-12-21 CET

User approval (2026-12-21, relayed by the coordinator): implement finding 12
of `Important_REVIEW.md`. Runtime 1.54.0.

- `tests/tasks/check-deployed-base.yml` no longer names CaC objects (job
  templates, credentials, inventories, projects, the execution environment).
  It loops over the `controller_*` facts that filetree_read loaded from the
  private trees and compares each deployed object with its CaC entry.
- Agent choice: stage 70 keeps running the check after it applies Base
  (current behavior). Removing the gate is not simpler: stage 70 already
  has the CaC facts, and a separate job would have to load them again.
- Agent choice: the standalone `tests/check-deployed-base.yml` now loads the
  same trees from a local private checkout (`cac_repository_path`, private
  inventory and Vault ID), because the expected names live only there.
- Agent choice: the inventory variable check is a subset check (every CaC
  variable saved with its value), so the standalone run also performs it.
  The hard-coded `min == 1` survey check and the project credential and
  SCM type checks are dropped; the CoP module applies them from the CaC
  and the project sync status shows a working Git credential.

Validation: YAML parse; no live run. The next stage 70 run verifies it.

## Simplify the cold snapshot in stage 52 — 2026-12-21 CET

User approval (2026-12-21, relayed by the coordinator): implement the remaining
`Important_REVIEW.md` findings, finding 3 first. Runtime 1.53.0.

- Bug fix: the installer may retry once (`tasks/aap-installer-run.yml`), but
  the checkpoint asserted `attempts == 1`, so a successful retry blocked the
  snapshot. The assert is removed: an installer failure already stops the
  earlier play.
- The checkpoint is now: graceful shutdown, wait for `shut off`,
  `virsh snapshot-create-as --disk-only --atomic` with an external overlay,
  and start the VM again in `always`.
- Removed: about 20 asserts before and after the snapshot, the two
  administrator logins and the files `aap-cold-snapshot.yml`,
  `aap-snapshot-check.yml` and `aap-admin-login.yml`. virsh refuses an
  existing snapshot name or overlay file; `--atomic` leaves the guest
  unchanged on failure; stage 60 already waits for the Gateway and Hub.
- Agent choice: `--diskspec` names the disk by its source path instead of
  the target read from `domblklist`; libvirt accepts either. No post-start
  login: stage 60 waits and fails clearly on a wrong password.

Validation: YAML parse; no live run. The next rebuild through Base verifies it.

## Local Define new VM refresh uses the runner's Python — 2026-12-21 18:10 CET

Finding (live, bootstrap AAP, v55 deployment): **Deploy defined VMs** created
the VM, then failed in its last play "Refresh the Define new VM choices on
this AAP" with "The module interpreter '/usr/bin/python3.9' was not found".
The play runs with `connection: local` on the hypervisor host, so it reused
the Python that the first play had discovered on the hypervisor.
Fix (Agent choice, routine bug fix): that play sets
`ansible_python_interpreter` to `ansible_playbook_python`, the same pattern
as the other mixed local and remote plays. Runtime 1.52.1. Validation: YAML
parse; the local syntax check lacks `community.libvirt`; live rerun pending.

Runtime commit: `23cbcd03add6c117a28e6d1b0771070ad597b87c`.

## Reach the bootstrap AAP through an SSH tunnel — 2026-12-21 CET

User decision (2026-12-21, in chat): "SSH tunnel is a good idea. Let's stick
to that. Lets avoid complexity and effort." The bootstrap AAP keeps no public
DNS name, no CMDB entry and no nginx vhost. This withdraws the same day's
proposal to register `aap27.bootstrap.<zone>`, a CMDB entry and a vhost,
which would have needed a new installation and changes to the AAP name checks.
The README describes the tunnel. Documentation change only; no version change.

## Install skopeo on hypervisors and RHEL VMs — 2026-12-21 CET

User decision (2026-12-21, in chat): "Add installing skopeo to the Configure
RHEL OS job", then "For both hypervisor setup job as well as the VM setup
job". Runtime 1.52.0: the Configure RHEL OS role installs `skopeo` next to
`dnf-plugins-core`. Private CaC 1.50.0: `host_base_packages` includes
`skopeo`. Stage 70 keeps its own `skopeo` install on the AAP host (Agent
choice), because a bootstrap host from `configure-aap-from-scratch.yml` does
not run Configure RHEL OS. Validation: YAML parse; no live run.

Runtime commit: `e3bc2b52eac05c1e6b9d281633e7ad0d5d6c89f6`. Private commit: `388efafaa310d19f8295ccd266c891193208ffda`.

## Command-line bootstrap test fixes — 2026-12-21 CET

User-approved command-line test of `configure-aap-from-scratch.yml` inside
the Base execution image with podman on a hypervisor (2026-12-21).

- Finding: the Base execution image contains no collections, no `rclone`
  and not the AutoDeploy CA. User decision (2026-12-21): the pinned
  collection archives are stored on Google Drive and installed offline in
  the container; the host's `rclone` is mounted read-only. README documents
  the runner preparation.
- Fix 1.51.1 (routine bug, Agent choice for the fix): the local plays
  discovered the runner's Python 3.12 on the AAP host's inventory name, so
  the installation play failed over SSH. The play now pins the remote RHEL
  system Python, as the Base image transfer does.

- Fix 1.51.2 (routine bug, Agent choice for the fix): the AutoDeploy
  binding needed the filetree reader's resource type list, but the shared
  stage 70 reads keep the reader's defaults private. The bootstrap now
  reads the deployer tree once more publicly, as `usecase-apply.yml` does,
  without changing the shared stage 70 tasks.
- Outcome: the full run passed, including the stage 70 Base checks; the
  Gateway admin login works over verified HTTPS.

Implementation commits: 1.51.1 `4d437f1755f2d16ef53b5f673a74b6d5858a339d`,
1.51.2 `e28e45604a6efacbd57dc971169b3a05bec9ffb9`.

## Withdraw the Python 3.12 install — 2026-12-21 CET

User decision (2026-12-21, in chat): "remove the python change". This
withdraws the decision "Install Python 3.12 on all new RHEL installs" of the
same day. Reason: the AAP jobs and the command-line bootstrap run inside the
execution environment, which brings its own Python and `ansible-core` 2.20;
the managed hosts are only targets, and the RHEL 9 system Python 3.9 serves
them. Runtime 1.51.0 and private CaC 1.49.0 remove the package again. Hosts
that already got `python3.12` keep it; nothing removes it.

Runtime commit: `56803cbdd3a15252dfa3aaba5f2239ee1e1c0afc`. Private commit: `0aff6b52512cf6dde1d501380cbe10fe08a185cf`.

## Keep the bootstrap AAP out of the CaC — 2026-12-21 CET

User decisions (2026-12-21, in chat): no public DNS for the bootstrap AAP
("Public DNS for Bootstrap: nah"), and "Make sure it doesn't show up in CaC
either". This supersedes the token storage in `credentials/<vm_name>-creds.yml`
from 1.47.0 for the bootstrap AAP.

- Runtime 1.50.0: stage 60 writes the bootstrap AAP's Vault-encrypted tokens
  to `aap_bootstrap_creds_file` on the runner, outside Git (Agent choice for
  the location; repeat runs still reuse them). Managed AAPs keep their creds
  file in the private repository.
- The Git login needs read access only again and is optional with
  `cac_repository_path`.
- Access to the bootstrap host is the user's own task.
- Validation: YAML parse. No live run.

Implementation commit: `214145a8ec8cec5dce17688749cddfbe0251d15b`.

## Install Python 3.12 on all new RHEL installs — 2026-12-21 CET

User decision (2026-12-21, in chat): every new RHEL install, hypervisors and
RHEL VMs, gets `python3.12`, because `ansible-core` 2.20 (the version in the
AAP execution environment) needs Python 3.12 or newer. RHEL 9.9 has Python
3.9 as the system Python and offers `python3.12` in AppStream. The RHEL 9.9
repositories offer only `ansible-core` 2.14.

- Runtime 1.49.0: the shared Configure RHEL OS role installs `python3.12`
  next to `dnf-plugins-core` on every new RHEL guest, including AAP VMs.
- Private CaC 1.48.0: `host_base_packages` includes `python3.12` for new
  hypervisors.
- Approved scope: new installs (user wording: "include python 3.12 in all
  new RHEL installs. Both hypervisor and rhel vms."). Extended the same day:
  "3.12 may go to existing installations too", so a rerun of these stages
  on an existing host may install it. No active rollout to existing hosts
  was requested. No live run yet.

Runtime commit: `16c2ab3bace856b250d6ba93ce08a2fa771c809d`. Private commit: `c523bf066663304aa1421614c87b3c8d5b25907c`.

## Stable alias in the shared DNS job — 2026-12-21 CET

- **Decision (user, 2026-12-20 and 2026-12-21):** implement the stable AIOps
  website alias `redhat.<zone>` in the shared Base job **Publish DNS A record**.
  It points to the vXY being deployed and moves if it already exists. The user
  explicitly approved this implementation on 2026-12-21.
- **Change (1.48.0):** optional input `dns_alias_name`. After the A record, the
  job creates, moves or keeps the CNAME `<alias>.<zone>` -> `<dns_record_name>.<zone>`
  and waits for the public answer. An A or AAAA record on the alias name stops
  the job. Without the input, behavior is unchanged. The deployed Base check
  expects the new optional survey field.
- **Agent choice:** check A and AAAA on the alias name explicitly and rely on the
  provider to reject a CNAME beside rarer record types. Compare targets without a
  trailing dot and in lowercase, because the v3 answer format is not verified.
- **Verification (2026-12-21 09:12 CET):** syntax check on core 2.14; the task file's actual
  assert and write conditions evaluated against mocked answers (create, move,
  no-op, TTL, two conflicts) and the input validation against seven samples, all
  passed. No GoDaddy call, AAP call or live run.
- **Commit:** implementation `bc8d729`.

## SSH host certificates recorded as future work — 2026-12-21 CET

- **Decision (user, 2026-12-21 09:09 CET):** use an SSH certificate authority for host-key
  verification later. Recorded as a future to do in `TODO.md`; nothing changes now.
- **Alternatives discussed:** saved host keys per host (TRA-dev method) and
  fixed host keys from the vault.
- **Change:** documentation only; no version change.

## The first AAP is a minimal bootstrap tool — 2026-12-21 CET

User decision (2026-12-21, in chat): `configure-aap-from-scratch.yml` sets up
only a minimal first AAP, as a tool to deploy the first managed AAP. Users do
not use it; they deploy AAPs with a managed AAP. The user proposed to
remove features that are not a prerequisite. The choices below are the
agent's proposals; the user has not confirmed them yet.

- The bootstrap AAP gets no inventory file, CMDB entry, DNS name or proxy
  entry. This answers the open question about full registration.
- Kept (Agent choice): stage 60 token storage from 1.47.0, so a failed first
  attempt can be repeated; remove the bootstrap AAP after the first managed
  AAP works.
- Kept (Agent choice): the full shared stage 60 and Base trees. The playbook
  itself already contains only prerequisites (install, platform, Base for the
  VM jobs, the AutoDeploy use case for the workflow; no Lightspeed, MCP
  service or TRA-dev). Leaving out further objects such as the publication
  jobs or the MCP token would need exclusions in the shared task files, which
  adds code instead of removing it.
- Change: README and playbook header describe the bootstrap purpose. Comment
  and documentation change only; no version change.

## The first AAP is no longer temporary; store its tokens — 2026-12-21 CET

User decision (2026-12-21, in chat): the first AAP that
`configure-aap-from-scratch.yml` sets up is no longer temporary. This
supersedes the 2026-12-16 and 2026-12-18 decisions that it stores nothing.
The user also wanted repeat runs to continue past the existing tokens; the
agent advised against `ignore_errors` (it would leave a forgotten second
token pair and hide real errors) and the user agreed to token storage.

- Runtime 1.47.0: stage 60 stores the first AAP's two Gateway tokens in
  `credentials/<vm_name>-creds.yml`, like for a managed AAP, and a repeat
  run reuses them. The stop on existing tokens is removed. The managed
  stage 60 path is unchanged.
- New input `vm_name`; the Git login file is now always required and needs
  write access.
- Pending user decision (Beads ccng-wd-xjk): whether the first AAP also
  gets an inventory file, a CMDB entry, DNS and a certificate.
- Validation: YAML parse. No live run of the playbook.

Implementation commit: `d8d568d7922d4c1b4cab4725c8a4f66e04aba100`.

## Use the remote system Python for the Base image — 2026-12-21 00:08 CET

The fresh deployment failed before DNF could install Skopeo. Local
tasks used Python 3.12. That interpreter was absent from the SSH host,
where the RHEL system Python already had the required DNF bindings.

Agent choice — In runtime 1.46.1, select the system interpreter only
inside the shared SSH transfer block. This keeps local tasks on their
own interpreter and avoids installing another Python on the remote host.
The approved package sources and image transfer method stay unchanged.

Implementation `c4569a1` passed eleven isolated transfer cases and six
inventory cases. The tests used simulated tools and an invalid runner
Python path. They did not install a package or push to a real registry.

## Port the first-AAP setup playbook to main — 2026-12-21 CET

User decision (2026-12-21, in chat): "I dont want a feature branch. I want
that playbook to be able to set up AAP. In main I want it." This brings
`configure-aap-from-scratch.yml` from the old branch `standalone-bootstrap-jpyi`
onto main as a port, not a replay. The earlier user decisions of 2026-12-16
and 2026-12-18 on that branch apply: temporary first AAP on a supplied RHEL
host outside inventory, CMDB, DNS and proxy; direct SSH and HTTPS; local Git
file and the existing Vault password file; prompted Gateway password; shared
installer passwords and CA; registration only without package sources;
explicit installation flag; Base image from Drive; no token rotation.

Runtime 1.46.0:

- The bodies of stages 40, 52 (installer run), 60 and 70 move into shared
  task files (`aap-installer-host.yml`, `aap-installer-run.yml`,
  `aap-platform-config.yml`, `aap-base-content-config.yml`). The stage
  playbooks keep their target checks and the download. No task is copied.
- The new playbook downloads the private repository once, optionally
  installs AAP, then runs the shared stage 60 and 70 tasks and applies the
  AutoDeploy use case with the existing use case tasks.
- The installer inventory omits Lightspeed and MCP for the first AAP and
  takes the prompted Gateway password.
- Removed: the image-free mode of stage 70 and the Base check (replaced by
  the Drive image), the `aap_cac_vault_secret` input and the local creds
  file write of stage 60 (the first AAP stores no creds file).
- Not ported from the branch: its 13 offline tests, its input and file
  permission guards, its repository and clean-host checks, its token
  preservation on repeat runs and its separate runner-side Skopeo upload.

Agent choice — The runner downloads the installer and the Base image
archive with rclone; the Drive configuration exists only during the
download. The host runs the existing stage 70 Skopeo upload. Alternative:
rclone from EPEL on the host, which changes the supplied host further.

Agent choice — Stage 60 refuses a repeat on the first AAP when its two
AutoDeploy tokens exist. Gateway shows tokens only once and nothing stores
them; a repeat would add a second pair. Alternative (the branch): keep the
stored credential inputs on a repeat, which needs conditional inputs in four
private credential files. Pending user confirmation.

Agent choice — Registration uses the certified `rhc` role, as for managed
VMs, when no BaseOS repository is enabled.

Validation: YAML parse of all files; `ansible-playbook --syntax-check` of the
new playbook and stages 40, 52, 60 and 70 with local stub collections
(names only, no module argument checks). ansible-lint and the real
collections were not available. Not verified live: a run needs a supplied
temporary RHEL host and separate approval. The managed stages were not rerun.

Runtime implementation `48b38bd` pairs with private implementation `581bbff`.

## Preserve the target AutoDeploy inventory during Base — 2026-12-20 23:09 CET

The user requested a fix after a repeat Base run removed the SSH port.
The inventory role writes the complete variables field. A project update
alone cannot restore the synchronized settings.

Agent choice — Runtime 1.45.0 reads the target inventory before dispatch.
It preserves unmanaged values and replaces each declared field in full.
A recursive merge could retain removed SSH keys. A forced source update
could wait on the running job and would leave a gap before import.
The source settings and the empty AAP Base inventory stay unchanged.

Isolated Ansible checks covered first creation, empty and populated
inventories, a repeat, template text and removal of old keys. Malformed
YAML and a missing field on readback both failed as expected. The live
Base check compares the stored variables with the merged definition.
These local tests used simulated controller responses. Runtime commit
`add1d82` implements this change.

## Remove code that only the deleted source AAP used — 2026-12-21 CET

User decision (2026-12-21, in chat): remove this code "if no one else is
using it". Runtime 1.44.0 deletes the primary-secondary acceptance test and
its progress checker (10 files), the retirement DNS review job (2 files) and
the test retirement mode of `instance-retire.yml` with its 3 task files
(review findings 4, 5 and 9; about 710 lines).

- Evidence of no use: no job template with these playbooks on the live AAPs
  v48 and v49 (AAP API search), no declaration in the private CaC, which also
  configures v52, and the live **AutoDeploy - Retire AAP instance** template
  sets only `cac_repository` and `cac_repository_ref`. Their job templates
  existed only on the deleted manually installed source AAP.
- The private README rebuild steps no longer mention the test mode.
- Validation: YAML parse passed. The syntax check stops at the same missing
  `community.libvirt` collection before and after the change. No job ran.

Implementation commit: `656471947c971f18f0b51ef9c1f6b61d9118b66e`.

## Transfer the stored Base image with Skopeo — 2026-12-20 CET

The user approved Skopeo from RHEL repositories and the existing
hypervisor SSH credential. Runtime 1.43.0 and private CaC 1.44.0
replace the earlier sync from a deploying AAP. They retain CoP for
controller objects and collection syncs. A second registry would add
another dependency. Rebuilding the stored image could change its digest.
See [Base execution image](README.md#base-execution-image) for tool choices.

Agent choice — Check the target tag before downloading. Preserve matching
images, including existing synced ones. Stop on conflicts and access
errors. Stage 70 removes only its private temporary files. It does
not migrate or delete Hub repositories. The vendor bootstrap skips
the transfer. The controller test compares the configured image to the pin.

Local Ansible tests with simulated transfer tools covered a missing
repository, repeat, image-free, digest conflicts, corrupt input, access
errors and upload failures. The full playbooks need the AAP collections,
which were unavailable locally. Live transfer and retirement remain unverified.

Runtime implementation `1f0c9ea` pairs with private implementation
`2dc107a` in release commit `c32b91c`. A concurrent catalog change
used private version 1.43.0 before publication of this change.

## Allow image layers on the registry path — 2026-12-20 22:38 CET

The user approved a 512 MiB request body limit on the AAP proxy's
`/v2/` path only. A single layer in the stored execution environment
exceeds the NGINX default of 1 MiB. Raising the server limit would
also affect unrelated requests. Runtime 1.42.0 keeps the existing
upstream, TLS checks and login rate limit. Live rollout and an upload
test remain pending.

The user wants Base to retrieve the approved image from Google Drive
and push it to the target Hub without another AAP registry. The image
can be downloaded before the push. The transfer method remains open.
This template change does not replace the stage 70 sync.

Implementation `67ab592`. Two test addresses produced repeatable
renders. Removing the new location and its comment gave the original
configuration byte for byte. NGINX was unavailable locally.

The project pins `infra.aap_configuration` 4.11.1. Its Hub image role
manages tags and its sync role needs a registry. The separate CoP EE
Builder role runs a build before pushing. None accepts the extracted
image directory as an upload input. Keep the existing CoP object
configuration. Skopeo with digest preservation remains a proposal.

## Install the TRA-dev Podman collection through the Base project — 2026-12-20 21:42 CET

The user approved simplification 2b, review finding 8, on 2026-12-20:
"The simpler way is one line in collections/requirements.yml of the project
that needs the collection. AAP then installs it automatically when it
synchronizes the project." The user also said "always use standard tools".
Runtime 1.41.0 (private 1.41.0).

- `collections/requirements.yml` pins `containers.podman` 1.21.2. The
  **AAP Base** project sync installs it from the private automation hub.
  The private `aap-config/hub_requirements/community.yml` (stage 60 remote,
  stage 70 sync) lists the same pin, so every Base hub serves it.
- The nested Setup CLI inherits the job's `ANSIBLE_COLLECTIONS_PATH`.
  Evidence: AAP 2.5 "Using automation execution", section Collections
  support: collections from `collections/requirements.yml` "are installed
  for any job template using this project"; the AWX job environment
  (`awx/main/tasks/jobs.py`) puts `requirements_collections` first in
  `ANSIBLE_COLLECTIONS_PATH`. Child processes inherit that variable.
- Removed: `tasks/tra-dev-hub.yml`, `tra-dev-hub-plan.yml`,
  `tra-dev-hub-action.yml` (remote PATCH, additive sync, task polling,
  digest check) and the job-local artifact download, SHA-256 check and
  `ansible-galaxy` install in `tasks/tra-dev-setup.yml`, with the private
  `usecases/tra-dev/usecase-infra/hub_requirements/community.yml`.
- The TRA-dev Codex binding check was removed with finding 13 (runtime
  1.39.0) before this change reached main.
- Tradeoff: every Base hub now syncs Podman, not only hubs with TRA-dev.
  The collection is small and has no dependencies.
- Agent choice: the pin stays on the community remote, as before. Red Hat
  certified availability of `containers.podman` was not verified (the
  certified index needs a token).
- Live rollout order: refresh the community remote and sync on each live
  hub (stages 60 and 70 with private 1.41.0) before the Base project
  syncs this runtime. Otherwise the Base project sync fails because the hub
  does not serve the new pin.
- Validation: YAML parse of the changed files; `ansible-playbook
  --syntax-check` of `tasks/tra-dev-setup.yml` in a wrapper playbook. The
  full playbooks could not be syntax-checked, because `ansible.controller`
  is not installed locally. No live run.
- Commits: runtime `13a5a1691347fb09e3eeddf0486c68ba8a25f82d` (rebased onto 1.40.0 as runtime 1.41.0), private `7fbe037`.

## Keep TRA-dev special cases in the use-case deployer for now — 2026-12-20 21:42 CET

The user approved review finding 13 on 2026-12-20: TRA-dev should use the
deployer's general way to supply protected values (the `vaulted_*` loop in
`tasks/usecase-project.yml`), so the TRA-dev blocks can go. Not implemented:

- The TRA-dev CaC reads `tra_profile.agentic_target`, `agentic_vm.ip`,
  `agentic_ssh_private_key` and seven `command_center_*` values from the
  whole-file encrypted `credentials/tra-dev.yml`. Its keys are not
  `vaulted_*`. The general mechanism publishes only `vaulted_*` keys of
  `credentials/all_creds.yml`. The switch needs the decrypted profile
  values; the Vault password was not available to the agent.
- Pending: the user (or an agent with the Vault credential) decides where
  these values live, for example plain non-secret values in the private
  TRA-dev CaC plus the existing `vaulted_tra_machine_ssh_keypairs`, and
  whether `vaulted_tra_dev_codex_auth_json` moves into `all_creds.yml`
  (then every job that loads that file holds the Codex login).
- Superseded on 2026-12-21 by the entry "Move the TRA-dev CaC values into
  the shared secrets".

## Show all task output by default during development — 2026-12-20 CET

User decision (2026-12-20, in chat): during development, every job template
and playbook must show its full output, so that logs and data are available.

- Runtime 1.40.0 replaces all 158 fixed `no_log: true` lines in 71 playbook,
  role and test files, and the three `aap_configuration_secure_logging: true`
  settings (stages 60 and 70 and the use-case deployer), with
  `"{{ autodeploy_no_log | default(false) }}"`.
- Chosen by the user: one switch instead of deleting the lines. The switch
  keeps the record of which tasks handle secrets. For production, set
  `autodeploy_no_log: true` once as an extra variable or in the private
  inventory; extra variables have the highest precedence.
- Rejected by the user: a higher job template verbosity. Job templates have
  no `no_log` setting, and verbosity cannot override a fixed `no_log: true`.
- Accepted risk: AAP job output now contains secrets. `TODO.md` records the
  credential rotation and the production switch.
- The shared environment rule in Setup-Agentic-Dev-Environment `AGENTS.md`
  is updated in the same work, so that agents do not restore fixed `no_log`.
- Validation: YAML parse of all changed files passed. `ansible-playbook
  --syntax-check` gave the same results before and after the change; 24
  playbooks fail before and after only because collections are not
  installed on the review host. No AAP job ran.

Implementation commit: `59a5d838503d737c53a6950d5986e20e79c524f2`.

## Move the TRA-dev CaC values into the shared secrets — 2026-12-21 00:10 CET

User decision (2026-12-20 CET): remove the TRA-dev special case from the
generic use-case deployer (review finding 13) and move the values that the
TRA-dev use-case CaC reads into `credentials/all_creds.yml`, like other use
cases. The user accepted that every job loading `all_creds.yml` can then read
the TRA-dev Codex login; the later security review and credential rotation
cover this (runtime `TODO.md`). The user supplied the Vault password files
for this work on this host (outside Git).

- New shared entries: `vaulted_tra_dev_vm_ip`, `vaulted_tra_dev_public_dns_zone`,
  `vaulted_tra_dev_proxy_address` and `vaulted_tra_dev_codex_auth_json`
  (moved from `credentials/tra-dev-codex.yml`, now deleted).
- The TRA-dev profile refers to these entries, so each value exists once.
  A checksum comparison showed identical rendered values before and after.
- Not moved (Agent choice): the CCNG port stays the literal 4242 in the
  profile and the CaC, because a reference changes its type on older
  ansible-core. The SSH key already came from `vaulted_linux_login`; the
  service user and workspace path come from the access settings; the CCNG
  revision is the literal `main`; the host name is the literal `tra-dev`.
- Runtime 1.39.0: the deployer loads the access settings for every use case
  and no longer reads the TRA-dev profile or a separate Codex file; the
  Codex binding and profile value checks are removed.
- Risk: `filetree_read` can skip an object whose variable is undefined. The
  removed profile check had caught a missing value up front.
- Rollout note: the public commit reached main about two minutes before the
  private commit because of an agent error; a TRA-dev deployer run in that
  window would have failed on the undefined profile. No such run is known.
- Validation: YAML parse; rendered-value checksum comparison. No AAP job ran.

Runtime implementation commit: `be6418000843a2c64eecaf706de6e0e5e663eba4`.
Private implementation commit: `f24beb15b9ef69ac9feb33ad2630f6243fe22ffe`.

## Define new VM choice lists and guest IPs in the CMDB — 2026-12-20 21:29 CET

Requirements (2026-12-20, received through the coordinator as the user's
request): the **Define new VM** survey offers single choices for the
hypervisor (from the CMDB `hypervisors`), memory (2, 4, 8, 12, 16 or 20 GB;
stored as `memory_mib`), the optional RHEL disk size (20, 40 or 60 GB) and
the address range as `<name> - <start>-<end>` from
`net_internal.address_ranges`. The IPv4 address stays a text input. The
CMDB records the IP of each VM under `hypervisors.<hypervisor>.vms.<name>`.

- User decision (2026-12-20 CET, the user's chat answer to the refresh-timing
  question): refresh the hypervisor and range lists when Base runs (stage 70) and after
  each VM deployment (**Deploy defined VMs**, after its CMDB registration).
  This replaces the first draft, which refreshed only at Base.
- Implementation (runtime 1.38.0, private 1.40.0): the shared task
  `playbooks/tasks/vm-define-choices.yml` builds both lists. Stage 70 and a
  new last play of `vm-deploy.yml` use it; the latter applies the Base survey
  definition with `ansible.controller.job_template`, following
  `usecase-survey-update.yml`. **Deploy defined VMs** gets the existing
  **AutoDeploy - AAP API** credential for this.
- Agent choice: the memory variable is renamed from `define_vm_memory_mib`
  to `define_vm_memory_gib`, because an AAP choice shows its stored value.
  The playbook converts it with GiB × 1024. Labels use GiB, as the disk
  size did.
- Agent choice: deployment writes `ip` for generic guests in
  `vm-cmdb-plan.yml` (RHEL `vm.ip`, Windows first NIC). Stage 30 writes it
  for AAP reservations (`vm_address`), because that path owns AAP records.
  Retirement already removes the whole entry. The existing CMDB entries were
  backfilled from the VM definitions and the AAP address rule.
- Removed checks that the choice lists make unnecessary: hypervisor
  membership, memory and disk size format and limits, and the range name.
  Kept: the free-text name, CPU, IPv4 and MAC checks and the Windows
  "no disk size" rule.
- TRA-dev adapted in `tasks/tra-dev-profile.yml` (runtime commit
  `faa528c7aef9b412158835bfd7b7e1ba5b19d8c1`): it sends memory in GiB and the full range text,
  built from the profile's `agentic_vm` and the owner's address ranges. No
  Vault change is needed.
- Validation: syntax checks with test-only stub collections (the review host
  lacks ansible.controller, community.libvirt and community.general), YAML
  parse, local rendering of all choice lists and offline runs of
  `vm-definition.yml` and `vm-cmdb-plan.yml` with sample answers. No AAP job
  ran; the live survey and the refresh are unverified.

Runtime implementation commit: `7dce234dc4edc521a525cf580d0dc2625db49812`.
Private implementation commit: `23154a5fedc2dfa4d09b17537a0812b1e6b4d67a`.

## Read the TRA-dev connections from the inventory — 2026-12-20 21:35 CET

The user approved simplification 2b, review finding 6, on 2026-12-20:
"Read the hypervisor connection data from the inventory, not from a copy in
the TRA-dev profile. This removes the checks that compare the copy with the
original." Runtime 1.37.0 implements the connection part (private 1.39.0).

- Owner: the hypervisor (`vm_hypervisor`) of the deploying AAP's inventory
  host, named from the Gateway (`aapNN.vNN.<zone>` is `aapNN-vNN`). It
  replaces the search for the profile's copied address in the inventory.
- Hypervisor connection: that inventory host's address and port, and the
  protected automation account. Guest connection: `agentic_vm.ip`, the same
  account, port 22 and strict host key checks. `tasks/tra-dev-profile.yml`
  sets both as facts; the edge, publication checks, guest check and Setup
  (as an extra variable) use them.
- Removed: the profile connection key restriction, the address format and
  unique-match checks, and the asserts that compared the copied user, port,
  guest address and host key policy with the inventory and access settings.
- Kept: guest reuse only on the same owner, one TRA-dev identity, the
  published address equal to the owner address, and the Define new VM checks.
- Agent choice: the owner always comes from the deploying AAP, not first
  from an existing guest. The reuse check then still refuses a guest on
  another hypervisor. Alternative: take an existing guest's hypervisor; the
  AAP endpoint check would refuse the same case later.
- Agent choice: Setup reaches the guest directly on the internal network,
  like the CCNG job, instead of the profile's SSH ProxyCommand through the
  hypervisor. That ProxyCommand embedded copied hypervisor data (see the
  private 2026-12-18 guest connection finding). Strict host key checks stay.
  This needs a live TRA-dev test.
- The profile fields `agentic_hypervisor_connection` and
  `agentic_guest_connection` are now unused; the user can remove them with
  `ansible-vault edit`. Setup-Agentic-Dev-Environment is unchanged.
- Validation: YAML parse; `ansible-playbook --syntax-check` of the changed
  task files in a wrapper playbook; a local run of the owner and connection
  expressions with synthetic data. The full playbooks could not be
  syntax-checked, because `ansible.controller` is not installed locally. No
  live run.
## Launch the Base VM jobs by name from TRA-dev — 2026-12-20 22:40 CET

The user approved this part of simplification 2b (review finding 7).
Runtime 1.36.0 deletes `tasks/tra-dev-jobs.yml` and `tasks/tra-dev-job-check.yml`.
TRA-dev now launches **Define new VM**, **Deploy defined VMs** and
**Configure RHEL OS** by name; AAP rejects a missing template itself.

- Kept on purpose: one check that the **Deploy defined VMs** survey declares
  `deploy_vm_name`. AAP drops an undeclared launch variable, and the job would
  then create every missing VM instead of only the TRA-dev guest.
- Removed: the re-check of playbooks, inventories, launch flags, survey types
  and the image list of the three templates. Base CaC defines them.
- The user explicitly approved the push to main after the permission system
  blocked the first attempt.
- Validation: YAML parse passed. Syntax check and a live TRA-dev deployment
  were not run (`ansible.controller` is not installed on the review host).

Implementation commit: `e779dfd`.

Implementation commit: `f87eae35c5783684762c5e260c5d4e09c382f6a4` (private `752b28a4792c4f66526a8f22568770894ce23b15`).

## Remove the unused TRA-dev align and preflight jobs — 2026-12-20 22:10 CET

The user approved simplification 2a (review findings 1 and 2). Runtime 1.35.0
deletes `playbooks/tra-dev-cac-align.yml` with its three align task files, and
`playbooks/tra-dev-preflight.yml` with its compatibility and failure task files
(about 590 lines with their README sections).

- The align job was a one-off migration of the encrypted TRA-dev profile. It
  ran on the old source AAP, and its repeat reported no change.
- The preflight duplicated the profile check in `tasks/tra-dev-profile.yml`,
  which every TRA-dev deployment runs.
- Only the old manually installed source AAP had job templates for them; that
  AAP no longer exists. No current CaC references the files.
- Simplification 2b (changes to the TRA-dev deployment path) is not approved
  yet.
- Validation: no remaining file references the removed playbooks. Local
  syntax checks of the TRA-dev deploy and retire playbooks could not run,
  because `ansible.controller` is not installed on the review host.

Implementation commit: `13c8712d87751e3e4266ff06179d1857545a2bcf`.

## Remove the source AAP staging declarations — 2026-12-20 21:40 CET

The user confirmed that the manually installed source AAP no longer exists.
Its job templates and workflows therefore need no CaC. Private configuration
1.38.1 removes `source-staging/` (7 files) and the README sections that only
described those objects. This completes review finding 23. The public
playbooks that those jobs used remain until simplification 2 removes them.
No AAP object was changed. Validation: no remaining file references
`source-staging/`.

Private implementation commit: `cf9ff661e3f50062c8b9aba8e2fb53a12ebac01a`.

## Remove the offline guard tests — 2026-12-20 21:00 CET

The user approved simplification 1 from the 2026-12-20 review of both
repositories, based on findings 20, 22 and 23 in `Important_REVIEW.md`.
The offline tests only exercised the guard code with synthetic data, so
each guard change also needed a test change. They did not test the
deployed software.

- Runtime 1.34.0 removes 55 files under `tests/`, including the fixtures
  and the RHEL key script. The README test instructions are replaced by one
  "Functional tests" section.
- Kept: `tests/check-deployed-base.yml`, `tests/check-deployed-tra-dev.yml`,
  `tests/tasks/check-deployed-base.yml` and `tests/tasks/check-empty-launch.yml`.
  They read the deployed AAP, and stage 70 imports two of them.
- Private configuration 1.38.0 removes its `tests/` directory (finding 20).
- Finding 23 is held. The private `source-staging/` files declare job
  templates and workflows on the production source AAP, not only test data.
  Their removal needs its own user decision.
- Alternative considered: keep the tests and remove them later with their
  guards (simplification 2). Rejected by the user in favour of removal now.
- Tradeoff: the remaining guard code has no offline regression checks until
  simplification 2 removes most of it.
- Validation: syntax check of the two kept test playbooks passed. Stage 70
  syntax could not be checked locally because `ansible.controller` is not
  installed on the review host. No live job ran.

Implementation commit: `3342574886fe1677bfb60162f5a0f21f98e246d4`.
Private companion commit: `be5c71de48ad01d57d4504485aaa1e1bbc67a721`.

## Wait for Automation Hub before stage 60 — 2026-12-20 CET

The user requested a readiness check after a cold start. Administrator
login worked while Gateway returned HTTP 503 for Hub. Hub recovered
without a service or credential change. Version 1.33.0 checks the documented
Hub health route before platform changes. Agent choice — Reuse the
existing public retry count and ten-second delay. A fixed sleep would
delay healthy installations and could end before Hub is ready.
Keep the probe after the guest check in the normal configuration workflow.

Implementation `ce73692` passed two read-only runs against a running Hub
with zero changes. In isolation, a 503 followed by a 200 passed. Persistent
503 responses stopped the task at the configured retry limit. The local
Ansible installation lacked the Gateway collection for the full play.
The deployment that prompted this change ran the previous revision.

## Promote the active AutoDeploy repositories — 2026-12-20 18:46 CET

The user approved the switch described on 14 December. The active runtime
now uses `aap-autodeploy-configascode`. Its private companion now uses
`aap-autodeploy-configascode-secrets`. Both GitHub repository IDs and
visibility settings stayed the same. The predecessors remain private
archives with the `-legacy` suffix. Use the main names directly so clients
do not depend on redirects. The runtime change is documentation only.
This switch does not update existing AAP objects.

Runtime documentation commit `f99e964` records the repository names.
At 18:49 CET the user also required the main names for every AAP object.
Private configuration commit `df60098` updates the source declarations and tests.
The public runtime already uses the standard object names. The staging
copies stay outside the standard import because two VM job names differ.

## Scope the rebuild VM check to the selected hypervisor — 2026-12-20 12:25 CET

Workflow 100 selected the production hypervisor and passed the provider identity guard, but stopped
before provider access because the shared VM inventory contained peer-owned
VMs. Version 1.31.0 collects and validates only VMs owned by the selected
hypervisor. Peer VMs remain allowed. Existing VMs on the target still stop a
rebuild. Implementation commit: `4f6a2d2`.

## Verify the selected play host during peer rebuild — 2026-12-20 12:15 CET

Workflow 93 limited the provider reinstall to the production hypervisor, and its child job received
that limit. The job then failed before any Hetzner request because an old
assertion required the shared hypervisors group to contain only that host. Version
1.30.0 verifies the selected Ansible play host and its exact limit instead.
This keeps the peer inventory intact and preserves the provider identity gate.
Implementation commit: `fa29380`.

## Verify provider identity through the private CMDB — 2026-12-20 09:28 CET

The user required the production hypervisor reinstall to run from the other
hypervisor and to fail closed on the exact Hetzner identity. The user approved
the existing CaC repository credential for this pre-erase check.

Version 1.29.0 adds a read-only Robot server-list job and requires the
reinstall job to compare its selected inventory host, CMDB server number and
public IPv4 address, and Robot response. This prevents an inventory or survey
mistake from selecting the coordinator hypervisor. The list job reports only
server numbers and primary IPv4 addresses. No provider write, deployment, or
reinstall occurs through this source change.

Implementation commit: `8a6d510`. The paired private CaC implementation is
`16e9c4e`. Local inventory parsing and whitespace checks passed. The local
environment lacks both the required hrobot collection and the private
filetree-reader role, so the new playbook syntax check and existing
external-services test could not run here.


## Finish the header comment of the RHEL OS setup playbook — 2026-12-19 CET

- User decision (2026-12-19, in chat): commit the uncommitted local change to
  `playbooks/vm-setup-rhel.yml` found in a local checkout.
- Agent choice: that change was an unfinished rewording that left an old,
  broken comment line in the middle. The commit completes the rewording and
  removes that line; the meaning is unchanged.
- Agent choice: no version change. Only a comment changes, with no behaviour
  change, and the README pairs 1.28.0 with the private definitions.

## Retire one versioned development guest — 2026-12-18 11:54 CET

The operator approved adding verified publication and inventory cleanup
to TRA-dev retirement. The generic VM job leaves those resources behind.
The AAP retirement path can affect other DNS names. Keep the existing VM
job for guest removal and place all TRA-specific work in a separate manual
workflow. Preserve the reusable identity, other guests and shared credentials.

The controller modules manage the child job and inventory. The existing
DNS API can remove an exact record by ID. The GitHub Contents API can
condition deletion on the saved file SHA. The available collection modules
do not provide those operations. Use the existing guest and proxy tools
to check libvirt XML, nginx references and certificate ownership before
removal. Hold concurrent edits during retirement. A retry can finish after
the shared job removes the VM without contacting the former guest address.

AutoDeploy 1.28.0 adds manual TRA-dev retirement to the existing use case.

Implementation `652e91e4431475034161bc67c5ac412a0f9a1873` was verified on `main`.

## Integrate the fresh TRA-dev installation — recorded 2026-12-18 11:12 CET

The operator released the prior source-only restriction for new guests.
Keep the logical identity stable while versioning VM resources. Use the
existing Vault for account names in Git and render the approved inventory
fields in AAP. A separate account credential was rejected. Existing disk
and authentication data must survive repeats. Preserve the first suffix
on a retained hypervisor. Combine the work in `fbf0bf4`, `f5bdb5c`,
`7054d48` and `2156609` with `ef6d24e`. Do not replace the current
runtime with older branches. Existing VM checks use the domain name and
MAC addresses because a snapshot can change the active disk.

The access, profile, peer, edge, domain, VM selection and key checks
passed offline. Deployment and functional verification are separate.
The current runtime combines versioned domain selection with protected access and the unified CMDB.

Implementation `98d6c4905d150b8e049a7f6e70cec25c186bac1d` was verified on `main`.

## Require the unified VM map for TRA-dev — recorded 2026-12-18 10:45 CET

The user required `vms` as the permanent CMDB map for every owner.
This supersedes the dual-format reader in `cb4c9f0`. The exact decision
time is unknown. The 1.26.0 integration rejects a legacy map
even when another map is available. This keeps peer selection consistent
with deployment and retirement. Every VM needs a kind. Only `kind: aap`
selects an AAP. The separate `aap_vms` inventory group still verifies
the identity of each selected guest. No CMDB data changes here.
Implementation `ef6d24ea2a7557d801c3bc85d24f61f72721f028` was verified on `main`.

## Switch to one VM map before the operator repeat — recorded 2026-12-18 10:30 CET

The user approved switching both controllers first and waiting for checks
before redeployment. This supersedes the earlier instruction to wait for
the repeat. We compared both maps and retained the previous one in Git
history. Two writable lists could lose a concurrent assignment. Preserve
the current counter, catalog, owners, roles and use cases. Keep the
inventory group and use the new map for CMDB updates. Promote the paired
1.22.1 revisions together. Verify the three project revisions, inventory
and shared templates on both callers. Source publication alone does not
confirm these checks or authorize a new deployment.
The reviewed implementation is `95e7258`.

## Reconcile VM records with current Base — recorded 2026-12-18 10:04 CET

The user selected a single VM map and a configured full hostname in
inventory with the corresponding server identity in the CMDB. Integrate
current Base into the isolated branch so the older CMDB snapshot cannot
remove later template and login protections. This keeps standalone
installation changes separate. Version 1.22.1 preserves the assignment
and writer rules. Publication alone does not migrate running controllers.
Coordinate all writers before activating this schema.

Implementation `95e7258ec73aa87a37fc5e5b34ffd5ee7226c3d7` was verified on `unified-vm-cmdb-f0mc`.

## Select TRA-dev AAP connections from the CMDB — recorded 2026-12-18 10:29 CET

The user selected every deployed AAP in the CMDB. The exact decision time
is unknown. Version 1.26.0 keeps the deploying AAP as the default. It uses
the other AAPs' existing Stage 60 Vault tokens and skips reservations with
no credential file. This avoids VM polling and a second list of AAPs.
It does not establish current reachability. The job stops if it cannot
verify an owner's private route. It accepts both CMDB layouts without
changing the data.

The Setup caller receives a private file path to keep tokens out of
arguments. Client edits and incomplete previous peer sets stop the update.
Require Setup 0.11.0 on its main branch before promoting this change.
Synthetic selection, credential isolation, endpoint and syntax checks
and strict offline lint passed. Live client verification remains pending.
Implementation `cb4c9f0059a8a6922b5c3e5a05c0fe4d1afc1b00` was verified on `cmdb-mcp-bjj2`.

## Restrict the TRA-dev Codex login to CCNG — recorded 2026-12-18 09:13 CET

The user approved private Vault storage and a dedicated AAP credential for
the CCNG deployment. A shared guest profile would also load the login during
VM preparation. Version 1.20.0 loads the encrypted field only for the selected
TRA-dev import. The existing configuration roles create the type, credential
and template binding. AutoDeploy checks the secret injector and refuses a
second recipient. A repeat keeps the saved login, so credential rotation
requires a separate action. Synthetic loader, binding and strict lint checks
passed. Implementation `6ee6fdf3cf2fa00ef5c72371625b3898ecafdc3a` was
verified on main. The selected controller has the dedicated binding.
A fresh installation and model response remain unverified.

## Resolve the edge SSH connection on the controller — 2026-12-18 07:57 CET

Guest setup and protected login selection passed. The file check failed
because the delegated connection could not resolve the controller's
profile address. Version 1.19.2 binds the validated connection to a
job-local host before delegation. It retains strict key checks and does
not add inventory records or grant the proxy job Vault access.
Implementation 09d5e06427730cc238bf9e8342bdeca034c0006b is verified on main. Live verification is pending.

## Keep guest settings deferred during stage discovery — 2026-12-18 07:46 CET

The source controller failed during resource discovery with the protected
guest profile. An offline run reproduced the same failure. Use the existing
standalone reader change from fe1b04c. It selects declared resource names
before resolving their values. This avoids evaluating unrelated settings
and keeps the normal stage checks and protected logging in place.
Version 1.19.1. Implementation d457eb893585e23079337dbc31decd5cb443118a is verified on main. Live verification is pending.

## Share DNS and HTTPS in Base and keep TRA-dev connections explicit — recorded 2026-12-18 07:40 CET

The user requested shared Base jobs for DNS, nginx and Certbot. The
approved split keeps the generic jobs independent of TRA-dev credentials.
Use the inventory owner for both jobs. Reuse stage 11 for one A record
and wait for public DNS before certificate issuance. Reuse the existing
Certbot account and nginx configuration. Keep login selection in the
TRA-dev parent with its existing credentials. This avoids granting the
generic proxy job access to the central encrypted password list.

The deploying AAP supplies the required MCP endpoint and service version.
Make Linux and Zabbix separate choices so that neither connection is
required for the default deployment. Preserve recognized connections on
repeat runs. Other AAP endpoints remain separate work.

The exact decision time is unknown. Version 1.19.0 is a source change.
Implementation c3e68bfba03a6b903e5a3d44a65fa417bbb2ff16 is verified on main. Live verification is pending.

## Select the local AAP for TRA-dev MCP access — 2026-12-18 07:04 CET
Implementation 6b4d7c4dac6e07478ecd33393c5725e25f9addd3 verified on main. Live acceptance is separate.

The user requires MCP access from TRA-dev to the AAPs in use. Start with
the AAP running the VM job. The public route to its MCP port failed.
The private address worked with the AutoDeploy CA. Reuse the authenticated
Gateway identity, inventory rule and guest owner to select that address
before registration. This avoids a fixed installation name or a new
controller query. Stop on an inventory mismatch. Leave certificate checks
enabled. Only the nested Setup command receives the URL and multiline CA.
The protected profile reads the existing job token from its inherited
environment. This avoids copying the token into command arguments.

The 1.18.4 caller passed syntax checks. Two synthetic selections passed
and seven mismatches stopped at the expected checks. The tests verify
the endpoint path and CA line breaks. Live Setup and MCP acceptance remain
pending. Discovery of additional controllers is outside this change.

## Store the full VM hostname in CaC and the CMDB — recorded 2026-12-18 06:53 CET
Implementation 2bcb672016ee5530d557e6e67b3949c7ba595b2a on the unified-vm-cmdb-f0mc branch.

The user chose two uses for the same fully qualified domain name (FQDN).
The inventory configures the VM. The CMDB describes the server for other
jobs. A reservation can precede a successful deployment. It does not prove
that a guest is running or that DNS resolves.

Stage 30 selects the VM name and evaluates the existing inventory rule.
Save the result as vm_fqdn on the AAP host and fqdn in the CMDB.
RHEL guest definitions save vm.fqdn. Preserve existing implicit RHEL
defaults and avoid inventing a domain for Windows. The temporary AAP stays
outside both records. Its use case launcher and the managed deployment
checks read the selected AAP address from the CMDB. Reconstructing the
address from the current zone could redirect a job after a rule change.

Offline tests covered new and repeated reservations, conflicts, guest
definitions, the TRA-dev profile, primary selection, use case assignments
and retirement. The private comparison preserved previous settings. Rollout
and live tests remain pending. The protected profile did not change.

## Keep the TRA-dev loader in the unified CMDB branch — 2026-12-18 05:58 CET

The isolated 1.19.0 branch now includes the 1.18.3 profile fix from
`08caa01` via `feb0b4b`. This preserves guest reference resolution
when the unified VM changes in `d099699` reach the deployment branch.
The user's choice of one VM map supersedes the earlier pending question.
Use the latest live data for migration after the old consumers finish.

Local checks passed for the encrypted profile, TRA-dev job settings,
use-case assignment and VM registration and retirement. Syntax checks
passed for four entry points. Strict production lint passed on 15 files.
Live migration, template updates and functional tests remain pending.

## Resolve guest profile references during TRA-dev selection — 2026-12-17 23:59 CET

The launcher stopped at the protected input check before assignment.
A synthetic encrypted profile reproduced the missing guest variable during
address resolution. The previous fixture only covered a shared secret.
Use the same native include_vars and key guard in the launcher and VM setup.
Preserve the profile namespace and resolve its internal references lazily.
This avoids copying values or evaluating fields needed only by later jobs.
Retain the protected inputs and the existing controller login boundary.
Per user direction, inspect the original jobs through direct controller APIs.
The proposed diagnostic playbook extension was withdrawn and never published.

Implementation `08caa01` (1.18.3) was verified on main on 2026-12-18 CET.
The encrypted reference test passed with the expected rejection of a
controller override. All five synthetic preflight cases passed, including
deferred references. Three entry points passed syntax checks. Strict
production lint passed on the five selected files with local collections.
Live acceptance was still pending at publication.

## Exercise the primary controller through a native test entry — 2026-12-17 CET

Version1.18.0 adds the missing bounded acceptance entry for the already approved
primary-self and secondary deployment test. Existing empty-catalog checks cannot
exercise real selections, and a source deployer targeting the primary would not
prove primary execution. Use native Controller launch/wait with the already
selected AAP Vault/repository credentials, no token export or new service.
Validate ownership/counter/secondary absence before allocation, record native
IDs before waiting, preserve uncertain work and refuse a full rerun after an
allocation. Independent source review found no unconditional blocker, while
noting that fresh reads are not an atomic reservation. Preserve the existing
single-allocator boundary; no lock service is added. No hidden retry or
cancellation is added. Only owned scratch is
removed. Syntax, strict lint and eight native guard checks passed with three
expected refusal rescues. Actual deployment and TRA/CCNG functional outcomes
remain unverified. Implementation commit: `1bb0615ed7daa9fcd770e4070ba0071075c76c75`. No CMDB schema,
DNS, trust, authentication-source or live running workflow setting is changed.

## Record follow-on DNS/MCP requirements and pending CMDB shape — 2026-12-17 CET

The user requires a generic DNS creator job in Base (`aap_base`), versioned
CCNG endpoint publication, and TRA-dev MCP access to all running AAPs after the
current deployment milestone. Reuse existing publication capability; no new
credential source or ongoing discovery service is selected. Runtime work has
not started. Separately, actual CMDB updates from shared VM deployment and
retirement are required. The current schema covers AAP assignments only; an
additive generic VM map was proposed with the existing AAP map preserved.
A unified VM map needs migration. A native schema question is pending; neither
shape is approved or implemented yet. Inventory writes do not satisfy the
CMDB-update requirement. The parallel image-download change remains a proposal.

## Keep object-removal ownership records as future Git work — 2026-12-17 CET

After an explanation, the user directed that the use-case removal ledger
question also move to the Git TODO lists and close locally. No removal or
record-keeping method was selected. Preserve the existing decision to calculate
shared credential use at removal. Older ledger/shared_by proposals and size
estimates are historical context, not approved requirements. Removal remains
outside current scope.

## Keep shared-setting ownership as future Git work — 2026-12-17 CET

The user explicitly directed that Ownership of shared AAP settings be kept
in the Git TODO lists and its current question closed. This reaffirms the
existing deferral. No shared-setting ownership or conflict policy is selected.
Each use case still declares its own collection requirements. Current
deployment work continues; this documentation does not add a new mechanism.

## Keep removal and reversal as future Git work — 2026-12-17 22:13 CET

The user reaffirmed that AAP use-case removal is future work. Move the deferred
question about declared prior values versus captured deployment baselines into
TODO.md and close the current CCNG question. No rollback method was selected,
and no removal/reversal implementation or live operation is resumed. This
explicit user request permits the Git future-work entry; current delivery work
continues in Beads. Existing historical decisions are preserved.

## Verify real CaC alignment and no-change repeat — 2026-12-17 CET

The published 1.17 maintenance entry passed actual candidate-only validation,
then one encrypted-only Git publication with fresh branch/content readback.
Fresh SSH Git evidence confirmed the shared credential blob stayed identical.
All fixed identity, other-setting and key-reference preservation guards passed.
A repeat Check reported no change required; the separate real-input preflight
passed all compatibility checks. Actual run details and the encrypted commit
remain in the private configuration repository. This completes the narrow
CaC correction, not the guest/CCNG acceptance test or a formal whole-project
review. The real concurrent-conflict path remains untested. No new design,
credential source or trust exception was selected. Implementation: fe8e674.

## Align only the approved TRA-dev provisioning fields — 2026-12-17 CET

Version 1.17.0 supplies a native maintenance job using the existing repository
and Vault credentials. The user reaffirmed the standing RHEL 9.9 choice; the
existing Base automation identity and selected-owner test scope already apply.
No new OS, access, credential source or provisioner is selected. Only the
approved profile leaves change. Fixed VM identity/resources, persistent Git
keys, SSH trust/arguments, FQDN and all other settings remain protected by
preservation checks. Native filters/modules and the existing GraphQL CAS pattern
are sufficient; no custom helper or migration framework is introduced.

Actual diagnostics identified a Setup-owned deferred scratch reference, rather
than an unsupported SSH key. The wrapper's loop over entire connection mappings
rendered that value before Setup created the directory. Inspect mapping types
and key sets directly instead. All original schema restrictions remain; no
field is removed and no trust option changes. Synthetic regressions distinguish
valid deferred references from required undefined inputs and unsupported fields.

The alignment job validates the existing encryption source, pins the branch and
blob, preserves literal template references, stages encrypted candidate data and
unchanged shared bytes privately, runs actual profile/VM/Setup guards before a
write, and commits only ciphertext with an exact branch comparison. Normal
unchanged state skips writing; check mode never writes Git. Fresh remote branch
and ciphertext checks follow submission. Conflicts fail without retries.

A synthetic fixture caught early key materialization from a trusted Jinja
constant. A three-line public reference YAML file read through slurp/from_yaml
preserves that reference as untrusted data instead. Candidate checks explicitly
reject materialized key data. This fix preceded any real profile write.
Independent read-only agent review found no further concrete blocker in the
bounded candidate/write/readback path; it did not establish runtime acceptance.
The alignment fixture passed 14 OK, zero failures and one expected rescued CAS
refusal. It covered candidate-only execution without a Git credential, identity
and shared-byte preservation, literal references, marker/network refusals and
an already aligned profile reporting no required Git change. Existing profile
and preflight regressions passed, including genuine deferred Setup scratch and
required-undefined cases. Focused offline strict production lint passed 13
files. The existing external Cryptography DSA warning remains. No real profile
or GitHub operation was performed during source validation; live AAP/CAS and
full formal acceptance remain unverified. Implementation commit: `fe8e674b6b58b9ddc72656220f7d715000586488`.


## Classify lazy connection-reference failures safely — 2026-12-17 CET

Patch 1.16.2 keeps all profile, type and SSH guards intact. A connection mapping
can have valid field names while an undefined nested reference fails when the
validator's loop evaluates its values. Add protected native rescue classification
so this can be distinguished from an assertion failure. Expose only a fixed kind
and names matching an identifier pattern of at most 128 characters; never expose
the raw exception, source line or protected values. No parser, profile editing,
credential selection, trust change or guest operation is added.

A synthetic encrypted connection contains an undefined reference with surrounding
redaction sentinels. The fixture requires a failed preflight with the missing
name reported, an empty unsupported-key list and no sentinel values in output.
This tests the actual loader, validator/rescue path and scratch cleanup. A focused
redaction fixture also rejects malformed variable/attribute names and retains
only the two valid identifiers from a message containing surrounding sentinels.
The combined fixture run passed 15 OK and zero failures. Focused offline strict
production lint passed eight discovered YAML files; the existing external
Cryptography DSA warning remains. Source publication and actual protected-profile
diagnosis remain the parent's steps.


## Explain protected profile incompatibilities without changing them — 2026-12-17 CET

Patch 1.16.1 extends only the read-only TRA-dev diagnostic. The first actual
profile report could not distinguish a stale setting from a deliberately strict
connection-field validator. Report validated unsupported field names and fixed
transport classifications before that validator runs. Suppress malformed names
and all field values. Native Vault file lookup checks raw marker presence as
booleans without serializing the loaded profile or revealing its text.

The user reaffirmed the existing RHEL 9.9 baseline for RHEL guests except Sniper
test servers. Add a diagnostic baseline boolean and document that standing
choice; this patch changes no profile image, owner, account, key or SSH trust
setting. Existing fail-closed deployment checks remain unchanged. No helper,
credential source or parser component is added. The marker flags are deliberately
conservative: quoted markers also count, and actual editing capability remains
a separate check. Synthetic encrypted fixtures exercise the absent/default SSH
case, explicit SSH rejected by the current strict schema, other transport,
malformed key-name suppression, literal template-marker preservation and cleanup.
The three encrypted fixture cases passed 12 OK and zero failures. Focused offline
strict production lint passed both changed YAML files. The existing external
Cryptography DSA warning remains unresolved. Source publication and any actual
diagnostic run remain the parent's steps.


## Review retirement DNS before the authorized rebuild — 2026-12-17 17:36 CET

The approved complete deployment test needs the existing generic AAP retirement
path while preserving the separately restricted test alias. The parent agent
authorized a bounded read-only DNS plan after source inspection showed that
ordinary retirement has no list-only interface and check mode would simulate
unrelated cleanup without displaying its protected DNS selection.

Version 1.16.0 adds one native playbook and a small shared task file. The task
file lets the meaningful synthetic fixture execute the actual selection and
rejection logic. It reads only through the existing GoDaddy v3 GET capability,
checks explicit AAP/hypervisor ownership, rejects incomplete pagination and
records pointing outside that owner, and exposes only sanitized names/counts.
A helper, framework, new credential source or dependency is unnecessary. The
private companion supplies the separately staged diagnostic and generic cleanup
templates; the existing restricted retirement aliases are unchanged.

The DNS fixture passed nine OK, zero changed, zero unhandled failures and two
expected rescues. Strict production lint passed all three new files using the
existing core 2.20 tooling. The external Cryptography DSA warning remains. No
live diagnostic, retirement or AAP configuration change was performed by this
source delivery. Full review and end-to-end acceptance remain incomplete.
Implementation is contained in `6ed1a755c668067aced1ef8e3bc72939373724dc`,
verified through a fresh SSH main-branch read. That commit also contains the
preceding preflight publication note after concurrent staging shared one index.
The checked artifact and history are retained; subsequent staging and commits
are coordinated by the primary agent.

## Check protected TRA-dev inputs before deployment — 2026-12-17 CET

Version 1.15.0 adds a localhost-only preflight using the existing repository and
native Vault credentials. The ordinary deployment refuses check mode and later
launches VM jobs; existing tests use synthetic profiles. Neither safely checks
the actual saved profile in isolation. Extracting the identical protected input
loader and adding one diagnostic entry resolves that concrete gap without a
new credential source, helper, provisioner or transport. Native Ansible modules
and the existing inventory CLI provide the required behavior. The extracted
read-only inventory command now also runs during offline check-mode fixtures.

The preflight compares all compatibility categories before the real validator
can stop at its first mismatch. It emits only booleans, static category names
and numeric resources, fails closed, and removes only its job-created checkout.
Synthetic native Vault tests passed positive, multi-mismatch and cleanup cases;
existing profile/input tests passed. Strict offline production lint passed 14
files. Initial fixture indentation and a core2.20 dictionary-method name clash
were corrected before publication. The existing external Cryptography DSA
warning remains unresolved. No live profile was decrypted or diagnostic job
launched by this source delivery; formal full acceptance remains incomplete.
Implementation `29ce5a014e1a1af2c3d61001df50668d94d5403a` was published and
verified through a fresh SSH main-branch read.


## Record the next complete deployment test scope — 2026-12-17 CET

The user approved a bare-metal rebuild test after the current Base installation
finishes, following explanation that the selected host, guests and snapshots
will be erased. The planned sequence creates primary and secondary AAPs on the
same host, preserves each pre-Base snapshot, verifies primary self-deployment
of `aap_autodeploy`, then primary-to-secondary deployment of `aap_autodeploy`
and `tra-dev`. It must verify the actual TRA guest and CCNG functional outcomes.
This is an approved future test scope, not a launch or a successful result.
Exact targets and current execution state stay in the private companion.
The scope does not add a new provisioner, runtime graph or address allocator.

## Preserve existing use-case network identities — 2026-12-17 CET

The user confirmed that each use case has one target AAP for now. Preserve
its fixed MAC address, IP address and hostname. Central management of these
identities is deferred. A table in the CMDB was suggested as a future option;
no storage design or allocator is selected or implemented.

Version 1.14.0 adds optional `define_vm_mac` to the shared VM definition
contract. Supplied addresses use colon notation, are normalized to lowercase,
and must be nonzero unicast addresses. Omission or an empty form keeps the
existing deterministic default. The existing per-hypervisor gateway, guest
interface and reserved AAP collision checks still run before writing Git.
TRA-dev passes the saved MAC through that same validator and requires the
matching Base survey before launch. Other protected profile and reuse checks
are unchanged. This avoids replacing existing saved values or adding a separate
VM provisioner. Native Ansible assertions and existing filters are sufficient;
no helper or dependency was added.

Native local regression execution passed 93 synthetic cases/hosts, including
saved-MAC replay and invalid/collision rejection. Focused offline production
strict lint passed nine discovered YAML files with no lint findings. The first
lint invocation stopped during automatic dependency resolution because the
pinned Controller collection was unavailable from that resolver; no dependency
was installed. Offline lint reused the existing collection cache. Its existing
external Cryptography DSA deprecation warning remains unresolved, so this is
not a formal acceptance result. A live Base rollout, VM creation and formal full review/AAP acceptance remain unverified. These source
changes do not alter an already running installation. The existing unrelated
RHEL header edit stays excluded from publication. Implementation `aa2f390a619cbe878484bb48f053f6d09791f7f2` was published
and its exact main-branch reference was verified through a fresh SSH read.

## Publish the coordinated 1.13.0 runtime — 2026-12-17 CET

Implementation `0dbe7ab` contains the automatic TRA-dev prerequisite runtime,
preparation-only Setup call, protected profile ordering fix, single-guest
CCNG inventory boundary, and the shared AAP workflow entry-point runtime.
It was pushed and a fresh SSH remote main reference matched the full commit.
The original held RHEL header edit was excluded and remains local.

Focused strict production lint passed 20 public runtime files; the final
profile loader and regression passed 3 files. The workflow entry-point
checks passed separately under the same saved collection cache. Setup 0.6.0
implementation `fa66c95` supplies the tested preparation-only interface.
These results establish published source and focused checks. No live guest
or CCNG deployment was run by this source delivery; protected target/profile
reconciliation and live acceptance remain separate work.

## Three AAP deployment entry points — 2026-12-17 CET

The user requires a full hypervisor rebuild, a new-AAP-VM-through-Base entry
point on a prepared hypervisor, and configuration-only entry point. The middle
workflow reuses the shared Base VM jobs and preserves other AAP guests. The
full path nests the middle path; the middle path nests configuration.
Stage 30 publishes the exact allocated VM selector. The middle path requests
the existing cold checkpoint after first installation and administrator
verification, before Base, without enabling destructive rebuild semantics.

Version 1.13.0 reuses the existing checkpoint helper and collections. No new
native API or helper was introduced. Focused offline checks passed for the
artifact/checkpoint gates, normal middle entry with another assigned guest,
valid recovery and rejection of mismatched recovery or dedicated rebuild
against an occupied hypervisor. Strict production lint passed 11 files.
These source checks do not establish live acceptance of the new entry point.

## Start TRA-dev infrastructure during use-case deployment — 2026-12-17 CET

The user requires TRA-dev deployment to supply both VM and CCNG job/playbook
bindings and automatically start its infrastructure. Use the existing native
prerequisite workflow mode with two success-linked jobs. This supersedes the
content-only/manual TRA-dev launcher. The generic infrastructure-before-config
and-content order stays unchanged. Shared Base VM jobs remain the sole VM
provisioner; the second job uses CCNG's existing playbook on one guest.

Version 1.13.0 loads the encrypted profile for CaC rendering, prepares the Hub
pin at the infrastructure stage and retains the exact shared VM/profile checks.
Setup 0.6.0 receives `agentic_install_command_center: false` to retain guest
bootstrap, MCP verification and HTTPS while leaving CCNG to its separate job.
A complete inventory check rejects foreign hosts before CCNG's all-host play.
Existing native controller modules/lookup and built-in YAML tasks provide the
capability; no custom helper, transport or credential source was added.

The protected profile and its known owner mismatch were not changed. Source
checks are separate from live VM/CCNG acceptance. Validation and implementation
commit references follow when the coordinated source changes are published.

## Canonical identifier source validation — 2026-12-17 15:21 CET

Version 1.12.0 implementation `cdf8931` uses `aap_autodeploy` in the active
catalog, directory, consumers and examples. Existing offline checks passed:
survey rendering (28 OK), rebuild workflow (19 OK), retirement workflow
(17 OK), external services (21 OK) and installer bindings (12 OK). Strict
production lint passed 6 files with no findings, and diff checks passed.
The generic reader accepts underscores and derives the selected directory;
no executable special case or old-identifier compatibility path remains.
Established autodeploy-prefixed automation variables are unchanged APIs.
The 24 moved CaC files retained identical contents. Existing local dependency
deprecation warnings remain visible; this is not formal review acceptance.

Private publication encountered a concurrent desired-assignment write.
It was fetched and preserved by merge `0c7d695`, with the exact old catalog
identifier migrated in that assignment. A read-only mapping comparison proved
that no other desired state changed. No token, counter or runtime object was
changed by the rename. Publication was verified from fresh remote main refs.
A separate live catalog-survey update remains required; no optional use case
was launched as part of this source delivery.

## Canonical AAP AutoDeploy use-case identifier — 2026-12-17 15:11 CET

The user requires `aap_autodeploy` everywhere the optional AAP AutoDeploy
use case is identified. Its human name is **AAP AutoDeploy** and its label
remains `aap_autodeploy`. Version 1.12.0 replaces the active `autodeploy`
catalog key, private `usecases/autodeploy/` directory, reader/test references
and documentation examples with `aap_autodeploy`. Existing assignments using
the old exact identifier must migrate to the canonical key without changing
other assignments, counters or generated credentials.

The existing generic reader already accepts underscores and resolves the
selected directory, so no new schema, name field, alias, helper or dispatch
branch is needed. Established automation variables, repository URLs, credential
names and historical records retain their existing spelling. Base ownership
remains `aap_base`; TRA-dev ownership remains `tra-dev`. A separate authorized
catalog-survey update follows publication; this source change launches no
optional use case or workload. Implementation commit and focused validation
are recorded after publication.

## Verify idempotent CMDB assignments — 2026-12-17 15:03 CET

The user requires each selected use case mapped to its target AAP in the
existing CMDB, with idempotent repeats. The implementation already appends a
missing assignment, preserves other targets and the counter, and writes Git
only when the desired mapping differs. An existing assignment still executes
the selected stages. The list records desired intent before deployment;
success remains evidenced by actual job results.

The existing `tests/check-usecase-assign.yml` passed with ansible-core 2.20.12:
10 OK, zero changed and zero failed. The write condition and unconditional
stage execution were reviewed in `playbooks/usecase-deploy.yml`. No source
code, dependencies or live resources changed for this check. Functional code
remains version 1.11.0 implementation `5c48127`. This focused verification
does not establish full review or live use-case acceptance.

## Label source validation and publication — 2026-12-17 14:55 CET

Implementation `5c48127` delivers version 1.11.0. Focused offline checks
passed with existing ansible-core 2.20.12 and the saved project collections:
public project-label checks (9 OK), private TRA-dev bindings (25 OK), and
private Base catalog rendering (28 OK). Strict production lint passed the
changed public content (9 files) and private tests (3 files). Diff whitespace
checks passed. An initial YAML assertion quoting error was corrected and the
failed public lint check then passed. No live deployment was run by this work.

Existing local runtime/dependency warnings include Cryptography's DSA
warning and the CoP reader's deprecated to_native import. They remain visible;
these focused checks do not constitute a formal review or full acceptance.
Both implementation commits were pushed and fresh remote main references
matched. The unrelated held RHEL header edit was excluded. Current v44
rollback and deployment evidence remains a separate operation.

## Separate Base and TRA-dev ownership — 2026-12-17 14:39 CET

The user requires `aap_base` for all label-capable objects delivered through
Base and the exact hyphenated `tra-dev` for TRA-dev-owned objects. This
supersedes Base's inherited `aap_autodeploy` and TRA-dev's `tra_dev` label.
The optional AutoDeploy use case retains `aap_autodeploy`; shared Base jobs
retain `aap_base` when called by TRA-dev. The explicit TRA-dev spelling is
an approved exception to the general underscore convention.

Version 1.11.0 fixes Base ownership in stage 70, updates the TRA-dev catalog
and checks the exact labels. Existing native label modules and inventory
association tasks remain in use. No new helper, API capability, architecture,
production change or guest launch is introduced. Source validation and
publication are recorded after the implementation commit. Live acceptance
belongs to the separate authorized v44 rollback and Base redeployment.

The user additionally confirmed that a VM-requiring use case must trigger VM
provisioning. TRA-dev must deliver a VM deployment job and a separate CCNG
installation job for the prepared VM. Both reuse the shared Base VM capability.
Implementation and testing follow the current Base redeployment. The precise
placement relative to all CaC stages is not newly decided here; retain the
current infrastructure-before-content mechanism until that scope is resolved.
This label patch preserves the current content-only/manual TRA-dev behavior.

## Update Deployable AAP UseCase Catalog — 2026-12-17 14:09 CET

The user chose **Update Deployable AAP UseCase Catalog** to describe
the choices operators see. This replaces the interim title **Update Use
Case Survey**. Keep the existing job identity and behavior. It reads
the private catalog and updates the local deployment survey.
The job does not change the catalog in Git.

Version 1.10.4 updates the expected Base name in `da6b883`.
The catalog rendering checks and strict lint passed. The playbook
and its fixed inputs are unchanged.

## Use Update Use Case Survey in Base — 2026-12-17 14:08 CET

The user requested removal of the last AutoDeploy prefix from the seven
Base job templates. Use **Update Use Case Survey** and retain the ownership
label. Rename the existing template in place to keep its ID, history and
fixed inputs. Keep the launcher and its catalog choices unchanged.
Check all seven Base names when testing the configuration.

Version 1.10.3 updates the deployed Base check in `65c1a96`.
The catalog rendering test now rejects a prefixed Base job name. The
survey updater playbook and its target selection are unchanged.

## Remove the prefix from Configure RHEL OS — 2026-12-17 14:05 CET

The user corrected the earlier RHEL job name. Use **Configure RHEL OS**
for both the template and its survey, consistent with the other four VM
jobs. The ownership label already identifies the project. Keep the
existing playbook, required VM names, credentials and execution order.
Use the same name for workflow references, TRA-dev lookups and tests.
This supersedes only the prefixed Base name. Separate source controller
copies retain their existing names.

Version 1.10.2 implements the caller and verification updates in `1472420`.
The offline TRA-dev lookup, Base VM binding and rebuild workflow checks
passed. This change only updates names. No guest operation is required.

## Rename five Base job templates — 2026-12-17 13:53–13:57 CET

The user chose **Define new VM**, **Deploy defined VMs**, **Retire VMs**
and **Shutdown VMs** without the AutoDeploy prefix. The user also chose
**Deploy defined UseCases to AAP**. The survey updater must find this
name. Keep the existing form file path for compatibility with callers.
Keep the existing ownership label. Match
the survey titles to the template names. Preserve inputs, VM selection,
the optional deployment name, credentials and all safeguards.

The TRA-dev caller introduced in public `144120e` resolves the first two
templates by name. The rebuild definition also references the deployment
job. Update these references together with the Base definitions. On the
selected installation rename the existing objects in place to retain the
IDs and history. Reapplying all of Base could create duplicate templates
and modify unrelated resources. Leave other installations unchanged.

Version 1.10.1 implements the caller and verification changes in `0f94736`.
The offline checks for VM selection, TRA-dev lookups, Base bindings,
workflow references and catalog forms passed. On the selected installation,
the five existing IDs were preserved. The launch form requires both a use
case and a target. Verification did not launch a use case or a VM job.

## Clarify the RHEL configuration job — 2026-12-17 13:48 CET

The user chose **AutoDeploy - Configure RHEL OS** to distinguish existing
guest configuration from creation. Keep the playbook, required VM names,
credentials and workflow order. Rename existing templates in place to
preserve job identity. A fresh template with a different ID would leave
the old workflow nodes behind. Existing installations must rename the old
template before applying the new definitions.

## Run the optional development job on explicit launch — 2026-12-17 11:49 CET

The user approved one four-step deployment job. The exact approval time is
unknown. This supersedes the earlier open question about its sequence.
Registering the guest during Base setup could cause a later rebuild to
create an unrelated VM. Instead the optional use case installs only the
template. On launch it registers or checks one definition, creates just
that VM, prepares RHEL and passes the guest to Setup 0.5.0 for bootstrap
and CCNG. Use the existing shared jobs and the separate Setup caller.
Do not infer a live deployment mandate from the source decision.

Review found three problems. An existing definition could have a stale
inventory, connection overrides could redirect execution, and a previous
template could retain limits or tags. The corrected source checks and
refreshes the saved inventory on reuse, checks profile keys and SSH
transport, and explicitly resets the launch fields. A second review
checked those corrections. The offline checks used synthetic data.
A compatible profile is required for guest deployment.

## Offer TRA-dev after Base and update the survey locally — 2026-12-17 13:47 CET

The user required the TRA-dev choice immediately after Base and selected
**AutoDeploy - Update Use Case Survey** for later catalog changes. Each
installation uses the same catalog and form. Reapplying all of Base would
change unrelated resources. The local update reads and verifies the existing
launcher, updates its survey and checks both required answers and all choices.
The user directed moving Podman out of Base. This supersedes the earlier
shared dependency plan. Base lists the use case without installing it.

Selection checks the target distribution, appends the single missing pin,
syncs without deletion and checks the published digest before applying the
label and template. The Hub remote module also supplies unrelated settings.
Its sync module lacks explicit mirror and optimization controls. Use the
certified Gateway lookup for remote and repository reads and the Hub API
for the scoped write, sync and exact version checks. Serialize remote edits
because a read before PATCH cannot rule out every concurrent writer.
The later guest job uses the private signed archive in job-local storage.
The Hub modules do not install collections in that temporary directory.

Synthetic checks covered initial and repeat selection, preservation of
previous pins, launch bindings and the Base form. No live use case or
guest execution was part of these checks.

## Verify the cold installation and configuration workflow — 2026-12-17 12:13 CET

The dedicated host passed the hypervisor stages. A collection checksum
failure occurred before guest creation. A fresh copy matched the Hub
digest. Resume with the existing allocation and keep checksum checks.
After recovery, the first installer attempt passed. The cold external
snapshot and both administrator checks passed. The standalone child
workflow verified six Base templates, two VM forms and the empty launcher.

The shared configuration path avoids a second copy of stages 60 and 70.
The source controller now has one 17-node parent with the two-node child
after stage 52. Retirement stays separate. Check the graph after a
migration. The controller 4.8.11 bulk module exits after its first
successful deletion. Remove obsolete direct nodes separately, then apply
the desired associations and read them back. The normal simplified CaC
role manages nodes individually. No full rebuild ran after this change.

Keep the installation for future configuration tests, as the user
requested. A restore and a full nested execution remain untested.
The user also approved one optional development job on explicit launch.
The isolated implementation passed offline tests. A missing collection
on the source Hub prevents activating the shared dependency. The
development profile must match a supported owner and guest definition
before deployment. The Base workflow does not provision this guest.

## Define one guest and resume a fresh installation — 2026-12-17 11:28 CET

The user approved **Define VM** as a Base job and an optional exact
guest name for **Deploy VMs**. The precise approval times are unknown.
Use the private inventory as the VM catalog. A separate name list would
duplicate data. Register one host only after checking the image, resource
values, owner and existing /24 address plan. Check the Git branch head
atomically so two jobs cannot commit the same address from the same
revision. Use the existing Git and controller credentials on the empty
Base inventory. Provisioning stays separate. Without a selector, the
shared creation job still creates all missing guests. A TRA-dev caller
must supply its exact name. The optional caller sequence remains open.

The test rebuild stopped on a collection checksum mismatch before guest
creation. A fresh Hub download matched the digest, and the same job
then created one VM without repeating the reinstall or allocation.
A direct stage 52 launch lacks the workflow flag that requests the cold
snapshot. For recovery, accept an optional original version and check
the assignment before installation. This keeps the ordinary standalone
path unchanged. Only use this field on a fresh dedicated rebuild.
Do not infer an uninterrupted workflow from this recovery.

Implementation `b9b05ef` passed synthetic selection, definition and recovery
tests, including duplicate addresses and mismatched versions. Offline
checks covered all four image profiles and the active inventory format.
The Git mutation, Base sync, survey and recovery snapshot still need
deployed verification.

## Protect development DNS publication — 2026-12-17 11:12 CET

The TRA-dev source review found that the shared writer could replace a
different A record if the address changed after the caller's preflight.
Change `4ba6b61` makes the writer validate its own response for the
development caller. Existing general DNS jobs retain their update behavior.
The provider has no applicable certified collection module. Both authenticated
requests now reject redirects and ignore ambient netrc credentials. The
read and write remain separate provider requests. They cannot exclude a
concurrent edit after the last read.

Strict lint and synthetic tests for absent, matching and changed addresses
passed. No live development DNS request or guest deployment was made.

## Reuse the installed AAP for configuration tests — 2026-12-17 10:56 CET

The user requires two deployment entry points. The full rebuild must
call the standalone configuration workflow. The user also requires
stage 52 to save a cold external snapshot named `before_aap_config`
after installation and administrator verification. A separate retirement
workflow remains available. Reinstall only when changes justify it.
This supersedes repeating full rebuilds for configuration-only issues.

The companion workflow change moves stages 60 and 70 into the child. Its
positive minimum survey length omits a blank nested answer. Stage 30
supplies the version in the parent. A standalone launch requires the
existing assignment. The parent removes exactly its two obsolete nodes.
A revert is a separate destructive operation. Reconcile only the restored
guest's generated credentials before applying Base again.

Core 2.20 offline checks passed for the two workflow paths, retirement
and installation bindings. A running workflow retains its previous
graph. Source publication does not verify nested execution.

Commit `27681f0` adds the cold checkpoint to stage 52 on full rebuilds.
The Gateway lookup cannot disable redirects for a password check.
`aap-admin-login.yml` uses the documented Gateway identity endpoint
with TLS validation, redirects disabled and protected logging.
`aap-cold-snapshot.yml` uses the existing libvirt collection for power and
identity. The RHEL system roles do not supply a KVM snapshot operation.
The pinned libvirt module reports shutdown in progress and power off
alike. The play uses read-only virsh queries to distinguish them and
inspect the disks. It creates one supported external snapshot with virsh.
The qemu-img check verifies the new overlay backing file while offline.
Retirement includes that exact overlay for selected AAP guests only.
A shutdown timeout requires inspection. No force-off fallback applies.

Core 2.20 syntax, strict scoped lint and synthetic tests passed. They
included a wrong version, an incorrect VM name and a running snapshot.
The deployment test must still verify the cold state and login after boot.

## Keep TRA-dev optional — 2026-12-17 10:53 CET

The user moved TRA-dev out of Base after discussion. This supersedes
the earlier requirement below. Base provides shared jobs and the launcher.
Installing the optional use case on a chosen AAP must leave guest creation
and CCNG installation for a later explicit job launch. The existing CCNG
installer passed syntax and 12 offline deployment tests. Its live firewall
and guest configuration were not tested. No TRA-dev deployment was approved.

## Include the development launcher in Base — 2026-12-17 10:46 CET

The user requires **AutoDeploy - Deploy TRA-dev** as a job template
after Base setup. Starting it must reuse the generic VM capability and
RHEL preparation before guest setup and CCNG installation. Base setup
itself must not start a development guest. This requirement extends
the five-template baseline. It does not authorize a live guest launch.

The original Setup caller uses the removed explicit parameter VM path.
The current CCNG 2.2.0 playbook `ansible/deploy_command_center.yml`
in `command-center-ng` at `0ee8fd7` installs on an existing guest.
Its play targets all hosts. Restrict its inventory to one guest. The
demo template has a different account and origin. Check proxy protection
and native login separately because that play treats both as warnings.

Proposed for discussion, pending approval at this checkpoint, is to
register the VM in the private inventory only on explicit launch,
then call the shared jobs before the guest-specific steps. Adding
the VM earlier would let ordinary VM creation provision it during a
rebuild. The earlier saved profile selects its own hypervisor.
Verify the target and protected inputs before reuse. No code change
or live acceptance for this additional template is implied.

## Verify the launcher corrections — 2026-12-17 10:11 CET

Commit `8662232` implements the stage and label corrections in 1.7.3.
The three-stage test rejected both invalid samples with zero unexpected
failures. The content-only example and label tests passed. The other
four aliases were rejected separately. The organization filters and
existing association passed a read-only controller check. Syntax checks
passed and strict production lint passed on 15 project files. External
role lint was outside that result. The library DSA deprecation warning
remains. Live association and selected use case behavior are still
unverified.

## Check the stage inputs and label scope — 2026-12-17 10:10 CET

The source review found two silent omissions in the selected use case
path. With the pinned reader, a valid label file masked a broken
schedule file. The dispatch role also accepted an empty alias instead
of the validated prerequisites list. Check each file with the native
variable loader and reject conflicting aliases before dispatch. This
adds a local read per file and keeps the existing CoP role.

The earlier removal of schedule labels in `5112c5d` applied when Base
was the only caller. The new caller dispatches schedules too. Preserve
explicit labels or the exported label names and add the project label
once. Match inventories and labels by organization and name with the
existing target token. The pinned inventory module cannot associate
labels, so retain the association endpoint. Check both inventories in
the deployed Base test.

Commit `a14fc5a` added the empty selection test. Offline execution proved
the stop and the result marker. The selected path still needs a reviewed
catalog entry, including checks of the project sync, target permissions,
external prerequisites, failure handling and repeat behavior. Verify
project synchronization explicitly after a failed first sync. A source
review and an empty catalog run cannot establish those results.

## Exercise the launcher in Base — 2026-12-17 10:03 CET

The user confirmed that Base must provide a working **Deploy AAP
UseCases** launcher before the next consecutive rebuild. Use **AAP
AutoDeploy** for the optional deployment use case. Keep existing technical
identifiers. The name change requires no migration of controller objects.

For an empty catalog stage 70 must verify the installed template and
empty default, run it once, wait for the job and verify its empty-selection
result. This tests the real launcher without assigning a use case or
changing the clean Base state. Preserve the separate read-only object
check. A selected deployment and repeatability remain unverified.

## Download and logging verification — 2026-12-17 10:00 CET

Commit `2976595` implements the protections described below. The sample
assignment passed in verbose check mode without emitting the sample
value. All four callers passed syntax checks. The deployer belongs in
Base. An empty catalog must leave it available without starting an
optional deployment. Its first real catalog deployment and repeatability
test remain unverified.

## Protect repository authentication — 2026-12-17 10:00 CET

The Base launcher review found that the shared archive download could
forward the authorization header to a redirect. GitHub provides a
temporary archive URL. Restrict authorization to the initial request
with the existing Ansible download module and ignore ambient netrc
credentials. Suppress the task result when binding the shared variables
to the selected project. No disclosure was observed. The installer and
both configuration stages use the same download. A local sample checked
selection without printing the supplied value. Syntax and scoped strict
lint passed. The first live installation will exercise the download.

## Workflow implementation — 2026-12-17 09:40 CET

Public commit `cf05d7f` adds the guarded rebuild and test retirement
checks. Private companion configuration version 1.7.0 defines the separate workflows and
retirement template. Both remote main branches matched the delivered
commits. Offline retirement and rebuild tests covered valid and invalid
targets. Credential and workflow definition checks passed with strict
production lint. This does not establish a successful live run.

## Simplify where the rewrite helps — 2026-12-17 09:40 CET

The user confirmed that an old feature need not be ported solely because
it exists. Reuse an existing implementation where useful. Rewrite it when
that simplifies the project. Keep the focused checks and README here.
Leave the old verification playbooks and guides in the previous repository
unless a specific coverage gap justifies bringing a check across. This
resolves the open documentation question below.

## Separate retirement from a complete rebuild — 2026-12-17 09:39 CET

The user directed that retirement must run separately. During testing,
finish the current deployment through Base, retire only the previous
test AAP, then rebuild with the next consecutive number. Stop cycling
after the first uninterrupted success. Investigate failures and resume
the affected stage before proceeding. This keeps removal out of the
operator's rebuild action and avoids recreating an old guest. It requires
an inventory refresh and verification between runs. The exact decision
time is unknown. The time above records this update.

The user previously chose one VM model, a single project label source,
and focused tests. The deployer and credentials were reviewed together.
Removal of individual use cases, reversal of their settings and conflict
handling for shared AAP settings remain deferred. Retaining separate legacy
verification playbooks and guides remains under discussion.

The provider and shared VM jobs now check the rebuild inventory.
The test retirement path checks the latest guest, its private inventory
and exact DNS destination before mutation. The generic jobs remain
available independently. Offline guard checks passed. Live verification
of both workflows remains pending.

## Verification implementation — 2026-12-17 09:16 CET

Commit `9395492` adds the stage 70 and standalone checks. Syntax and
scoped production lint passed. The task list includes the checks after
label association. The standalone guard rejected missing inputs before
contacting a controller. The live source controller confirmed the API
filters and the default execution environment under system settings.
The new target has yet to run the check.

## Check Base after applying it — 2026-12-17 09:15 CET

For the requested Base test, 1.6.1 adds a read-only controller check to
stage 70 and exposes the same tasks as a standalone playbook. This
tests the new Gateway token and the actual job bindings with the pinned
controller lookup. A successful configuration job alone does not check
those results. The test adds read requests and fails the stage on a
mismatch. It does not run optional or destructive jobs. Live acceptance
depends on the first new installation.

## Installation evidence — 2026-12-17 09:12 CET

Public `9cff1fa` documents the procedure and release version. The
private companion implements the templates and platform settings
in `b272a37`. The provider reinstall, SSH key comparison and public
hypervisor DNS check passed using the unchanged playbooks from
`c89bac3`. These results do not verify a new AAP or its Base content.

## Verify one clean installation through Base — 2026-12-17 09:10 CET

The user authorized one clean rebuild and the next consecutive AAP
deployment through Base. Check each job result before the next stage.
Use individual templates on the source controller to verify the path
before adding workflows. This requires manual sequencing. Keep the
existing allocator idle for this assignment. Keep optional use cases
and the repository rename separate.

The companion configuration for 1.6.0 adds the missing installation
templates, Hub, subscription and Base credential definitions. Use
a dedicated DNS credential when publishing the AAP address. Access to
all four shared inputs remains limited to the three approved jobs.
Offline checks and source template readback passed. Installation and
Base acceptance remain in progress.

## Acceptance scope — 2026-12-16 21:42 CET

The user approved the [test plan](README.md#acceptance-tests). Retain
focused checks for credential bindings, target selection and failure
handling. Verify a fresh AAP and Base, then deploy AutoDeploy to that AAP
twice. Check job results, the expected objects and the CMDB independently.
This tests the deployment path and repeatability. Verifying removal and
restoration of previous settings belongs to the deferred removal work.
This supersedes earlier proposals for a removal test in the rewrite.
The end-to-end test has not run. Test design approval does not start it.

## Group external services — 2026-12-16 21:39 CET

The user approved one credential and one custom type in place of three.
Only the provider reinstall, hypervisor DNS publication and image download
templates receive the shared credential. This simplifies maintenance.
Separate credentials would limit access to each service. The user accepted
all four protected fields in each job, including the Robot username.
At 21:40 CET the user approved the existing Vault source for encrypting
that username and checking the new value in memory.

Version 1.5.0 includes public commit `3d848e7` and private commit `f3bdfa8`.
The download task suppresses command output to protect service data.
Syntax checks and scoped lint passed. The CoP reader test with sample
inputs passed, including multiline Drive data. The injector check and
template comparison passed offline. Live injection remains unverified.

## Defer removal of deployed use cases — 2026-12-16 21:39 CET

The user limited this rewrite to deployment. Removal of use case
objects remains future work. Earlier proposals for removing objects
and cleaning up shared credentials do not block deployment. This
decision leaves VM and AAP instance retirement unchanged.

## Separate installer inputs from job credentials — 2026-12-16 21:31 CET

The user clarified that values supplied to the installer do not each
require an AAP credential. This supersedes the earlier one-per-value
plan. Stage 52 keeps the protected inputs in Vault. Stages 60 and 70
use the Gateway login for initial configuration. The existing OS login
pairs and the grouping of fields for one account remain unchanged.

The Dashboard use case owns Dashboard configuration. The AAP 2.7
[installer requires the Metrics service with Controller](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.7/install-ref_configuring_inventory_file).
Keep the required service inputs in the inventory. Stage 52 also
registers the Lightspeed model after installation for OpenAI and Azure.

The installer currently uses a shared CA. nginx uses its public certificate
to verify the upstream server. No switch to a generated CA was decided.
No installer, Gateway or certificate changes were made for this decision.

## Supply OS login pairs and VM jobs in Base — 2026-12-16 21:20 CET

The user confirmed that every AAP needs local Windows credentials in
Base. Waiting for the optional AutoDeploy use case would leave the shared
VM jobs without a login. Active Directory credentials stay with their use
case. The earlier pending job bindings are now defined in CaC. Reuse the
Git inventory for the four VM jobs and keep the launcher inventory separate.

Version 1.4.0 implements this in public commit `0fd553c` and private commit
`c0bbc55`. The playbooks restrict the Windows login to WinRM tasks and
check explicit VM selections. Syntax, scoped lint, survey and offline
binding checks passed. The user requested end-to-end deployment first
at 21:22 CET. Inventory sync, credential injection and existing Windows
credential migration remain unverified. At 21:26 CET the user confirmed
that no use case was ready for the catalog. AutoDeploy is still in review.

## Select one use case per launch — 2026-12-16 20:23 CET

The user chose a single selection and rejected temporary inventory hosts.
This supersedes the multiple-selection design. Base offers all reviewed
entries. The operator runs the same job again to deploy another use case.

- 10/10. Preserve prior CMDB assignments and avoid duplicates on retry.
- 0/10. A project loop and temporary inventory aliases are unnecessary.
- 10/10. Even one project can have multiple stages. The pinned CoP reader
  retains earlier definitions. Clear those definitions and working lists
  before the next stage on localhost. Recheck this on reader upgrades.
  Supply no CaC resource variables through the Base inventory.

Version 1.3.0 changes the public launcher (`22ccedb`) and private survey
(`33ee8fe`) together. The survey sends one string. The former list input
fails before repository access. Offline checks covered form rendering,
assignment and retry, three ordered stages and a content-only project in
a separate run. Focused lint passed. Live execution, including the survey
and target-side prerequisites, and formal review remain outstanding.

## Use standard project directories — 2026-12-16 20:07 CET

The user chose three optional directories in this order. The first is
`usecase-infra/` because it prepares resources outside AAP. The others
are `aap-config/` and `aap-content/`. This settles the earlier proposal
for a catalog path for each stage. Standard names keep the catalog smaller.
A project with no recognized stages fails validation to catch wrong roots.

Public commit `899414f` replaces the source workflow loop. Private commit
`87b7eac` defines the Base job template and catalog in development version
1.2.0. Stage 70 renders the form. It offers no choices while the catalog
is empty. Review status and stage layout need confirmation before adding
each project. The job still needs the Base Git and Vault credentials.

The CoP reader retains facts between reads. Separate local Ansible inventory
names keep each stage independent in one job. Each stage uses the selected
AAP's stage 60 write token. The generic playbook records desired assignments
before changing AAP. It waits for the target prerequisites job or workflow
before continuing. Projects control schedule and rulebook activation states.

Offline checks passed with ansible-core 2.20.12. The installed CoP reader
processed four ordered stages across two projects. Survey tests covered
zero and two choices. A simulation of Git and AAP operations stopped on a
CMDB conflict, failed job or cancelled workflow. A successful simulation
processed all four stages. Focused production lint passed. A third-party
SSH library still warns about DSA. No live AAP, Git write by the playbook,
external project download or full bootstrap was tested.

## Start the generic deployment tasks — 2026-12-16 19:43 CET

Commit `8c3ec07` starts the implementation of the user's generic job
decision. The development version advances to 1.1.0 for the new tasks.
One task plans assignments in memory so that retries keep existing entries.
The other selects one declared job or workflow, checks its instance input
and waits for success on the target. Ansible controller modules handle
both launch types. The project keeps its choice of playbooks.

Offline assignment and template checks passed. A separate simulation
checked launch arguments, success, failure and cancellation. Focused
production lint passed. Repository lint passed with a temporary VM input
for existing plays. The initial scan also reported collection issues.
The installed SSH dependency still emits a deprecation warning.

The launcher still calls source workflows. The proposed optional catalog
entry `prerequisites_dir` awaits a decision. It would separate the CaC
needed before the job from content that depends on the job. The generic
launcher, CMDB write, target login and live verification remain pending.

## Use one generic Deploy AAP UseCases job template — 2026-12-16 19:34 CET

The user chose one Base job template to coordinate all selected use
cases. The nine source workflows reviewed in the old implementation
repeated the same stages. A shared procedure avoids maintaining a
separate deployment workflow on the source for each project.

Process the selection in order for one target. For each catalog entry,
run only its declared stages. Stop on failure. The target can still
run a project-specific job or workflow for external prerequisites.
This decision supersedes the earlier open choice of source workflows.
The existing launcher still uses those workflows. Implementation and
live verification of the generic job are pending.

## Respect schedule and rulebook activation states — 2026-12-16 19:31 CET

The user confirmed that the project's CaC determines whether each
schedule and rulebook activation is enabled or disabled. Apply the
declared state immediately on deployment and redeployment. Forcing
all triggers off until manual activation would override the project's
configuration. Enabled triggers can start jobs automatically.

This design decision does not add a direct application launch to the
deployer. Implementation and live verification are pending.

## Fix only the external prerequisites template name — 2026-12-16 17:18 CET

The user withdrew the 17:17 CET playbook filename requirement because
a project can use a workflow with several jobs. The required name stays
`Deploy External Prerequirements: $project_label` for either a job template
or a workflow job template. Each project chooses its playbooks and their
filenames. The target still runs the optional infrastructure stage first.
This decision changes the design only.

## Name the external prerequisites job and playbook — 2026-12-16 17:17 CET

The user specified a common name for the optional infrastructure stage.
Each project that supplies this stage defines the job template
`Deploy External Prerequirements: $project_label` in its CaC. Replace
`$project_label` with the project's label. The job runs
`deploy_external_prerequirements.yml` on the target AAP.

This replaces the proposed filename `create-infrastructure.yml`.
The naming rule is documented. Implementation and live tests are pending.

## Run the infrastructure job on the target AAP — 2026-12-16 17:13 CET

The user chose target execution. This supersedes the 17:04 CET decision
and the reference to source execution at 17:11 CET. The source AAP
coordinates deployment without needing each project's jobs installed
locally. The target AAP configures its own environment.

Infrastructure remains the first optional stage. Prepare its job template
and prerequisites on the target from the selected project's CaC. The source
triggers the job on the target for that instance and waits for success
before deploying dependent templates. This is a design decision. The
current launcher still expects workflows on the source AAP.

## Run infrastructure first when required — 2026-12-16 17:11 CET

The user clarified that other job templates can depend on the resources
the infrastructure job creates. For each selected use case, run that job
first if the stage exists. Wait for success before deploying dependent
content. This supersedes the proposal to run infrastructure last.

A project-specific job template for `create-infrastructure.yml` would
need its own project and other prerequisites before launch. How to
provide them remains under discussion. The earlier source AAP decision
still stands. Target execution was proposed only. No automation changed.

## Run the infrastructure stage on the source AAP — 2026-12-16 17:04 CET

The user chose the AAP that launches **Deploy AAP UseCases** to run
the optional infrastructure stage for the selected target. This keeps
the stage on the source even when the target has no use case jobs yet.
The same rule applies when the source and target are the same AAP.

The old implementation ran the project playbook inside a shared job.
The decision specifies which AAP runs the stage. How the rewrite starts
the playbook and supplies credentials remains open. No live test ran.

## Provision required infrastructure during deployment — 2026-12-16 17:01 CET

The user resolved the timing question from the preceding decision.
**Deploy AAP UseCases** provisions infrastructure immediately when the
selected use case defines that stage. Waiting for the application job
would leave its prerequisites missing. Running the application job
remains separate. The implementation and live tests are pending.

## Keep three optional stages for each use case — 2026-12-16 17:00 CET

The user confirmed the project structure for AAP use cases. Infrastructure,
AAP configuration and AAP content are each optional. For example, a project
can need additional VMs or nginx virtual hosts. Another can supply only
job templates. Neither needs to define stages it does not use.

This clarifies the earlier review. The infrastructure stage remains part
of the design. When it runs and how the workflow invokes it remain open.
The decision concerns project structure only.

## Defer handling of AAP configuration overwrites — 2026-12-16 16:57 CET

The user deferred this part of review point 4 to keep the rewrite
focused on deploying selected use cases. If two use cases set different
values for the same AAP setting, a later deployment can overwrite the
earlier value. The user left both central ownership and automatic
conflict detection for future discussion.

Each use case still declares its own collection requirements.
This scope decision changes no automation.

## Collection requirements belong to each use case — 2026-12-16 16:30 CET

The user decided that each AAP use case declares its own Ansible
collection requirements in its repository. This keeps the requirements
with the project that uses them. A central list in Base would require
a separate update when a project changes its dependencies.

Handling incompatible versions and ownership of other shared AAP
settings remain open. This decision covers the design only.

## Deploy AAP UseCases on any managed AAP — 2026-12-16 16:25 CET

The user settled review point 3. Every managed AAP must be able to deploy
selected AAP use cases to itself or any other managed AAP. Each run has
one selected target. The design requires no list of permitted pairs of
source and target AAPs.

Use **Deploy AAP UseCases** for the Base job template. Deployment applies
the selected projects' configuration to the target AAP. Running the
resulting application jobs is a separate action. This terminology
supersedes earlier wording in this history.

This decision defines target selection. It does not choose how to supply
credentials or change user permissions. Implementation and live tests
remain pending.

## Show every implemented and reviewed use case — 2026-12-16 16:23 CET

The user settled review point 2. Show every catalog entry in the Base
selection form. Only implemented and reviewed use cases belong in the
catalog. This replaces the proposal for a separate visibility flag.
Showing all entries still requires the operator to choose what to import.

The user proposed a single catalog in the CMDB with the repositories and
project labels. This would avoid maintaining a separate list of choices.
Keep each AAP's assigned use cases separate from the catalog. Read public
repositories without a token. If access requires a token, reference its
Ansible Vault encrypted value. Never put the token itself in the CMDB.
Repository access does not grant permission to configure a target AAP.

The catalog and survey integration remain unimplemented. This decision
does not establish which entries in the old catalog have passed review.

## Base and the optional AAP AutoDeploy use case — 2026-12-16 13:43 CET

The user clarified review point 1. Every new AAP must receive the shared
VM deployment job templates and a job template to import selected use cases
into itself. These belong to Base. This lets each AAP add capabilities as
needed without depending on the AAP that installed it.

AAP AutoDeploy is a separate, selectable use case. It adds the jobs to
prepare a hypervisor, install AAP and configure it. It uses the shared
Base job template to create the AAP VM. This supersedes the earlier
description that Base alone could install another AAP. The proposal to
import AAP AutoDeploy automatically is withdrawn.

This decision defines which jobs belong to Base. The internal import
workflow design remains open. This documentation change adds no templates
and makes no change to a running AAP.

## Review the whole use case import before changing its design — 2026-12-16 12:54 CET

The user requested a review of the complete deployment path before any
more implementation. The workflow design remains open. The launcher fix
in `7ea3ff9` preserved the old interface. It does not settle that decision.

Source comparison of AutoDeploy 0.35.7 (`4a433d7`) and 1.0.0 (`a49bb57`).
Paths below start in `playbooks/`. Scores rate necessity for selective
import, from 0 (outside this scope) to 10 (essential). These findings are
for discussion. No new design has been approved.

| Need | Evidence and consequence | Proposed action or check |
| --- | --- | --- |
| 10 | New `70-aap-base-content-config.yml:155–185` needs a deployer directory and applies five object types. A new AAP cannot offer the requested workflow from the current inputs. | Check which jobs and credentials must exist immediately after base setup. Keep the first standalone installation possible without a source AAP. |
| 10 | Old `tasks/usecase-repository-download.yml:26–55` checks a global token map. New `60-aap-platform-config.yml:60–66,89–96` uses credentials per host. | Check the selected project, target and matching login before applying changes. Distinguish access to the launching AAP, target AAP and project repository. |
| 10 | Old `usecase-deploy.yml:21–27` continued after failure. New `usecase-deploy.yml:10–21` stops, but derives the child name from the selected text and passes only the target. | Test explicit selection through the real survey. A shared import job would also need a project identifier. A separate workflow can supply it. |
| 10 | New `30-deployment-version-assign.yml:86–111` initializes assignments. The launcher neither updates nor reads them. `instance-retire.yml:68–82` deletes the AAP entry. | Preserve the agreed CMDB-first rule. Check that retries retain earlier assignments and that a rebuild preserves the list. Full retirement would lose it. Job results establish success. |
| 10 | Old `usecase-aap-config.yml:56–79` and `usecase-aap-content.yml:67–97` read optional settings and content. Each downloads both repositories. Separate downloads can read different revisions. | Keep one consistent revision per import. Preserve declared paths, explicit omissions and the validation in `tasks/usecase-tree-validate.yml:4–52`. Keep project variables separate from target settings. |
| 10 | Old `usecase-aap-infra.yml:181–183,297–310,350–382` prepares Hub content and runs a project playbook. Default dispatch also supports job launches. | Preserve Hub dependencies before project sync. Apply only approved configuration. Check schedules and event rules for automatic starts. Run application jobs separately. |
| 10 | Old `filter_plugins/usecase_lifecycle.py:346–357,676–706,993–1004` protects base credentials, combines shared requirements and detects version conflicts. | Check shared objects across projects before simplifying. Test two imports in either order. One must not replace the other’s required access or collections. |
| 9 | Old `usecase-aap-content.yml:91–97` applies labels and team permissions after creating objects. New `tasks/project-label-inventories.yml:6–35` selects by name and uses password authentication. | Check organization and login scope before reusing this task. Verify labels and permissions against the intended objects. |
| 2 | Old `../README.md:814–831` describes repeated workflows with the same steps. | Compare one shared import job with separate workflows after checking which projects need different access or steps. |
| 0 | Old `filter_plugins/shared_vm_lifecycle.py`, object receipts, Vault commands in `tasks/usecase-state-*.yml` and nested infrastructure execution address other tasks. | Keep these outside the selected import. Do not lose the shared-resource checks above when removing dependencies on stored records. |

Of ten areas, seven are essential, one rates 9, one rates 2 and one is
outside scope. The existing `filetree_read` and `dispatch` roles cover
the core import. The old standalone `aap-cac-apply.yml:64–89` does not
by itself enforce the selected target or restrict which roles can run.
The base stage's five roles alone cannot apply all project settings.

**Evidence limits.** This is a source review using the
[review policy](https://github.com/kvegh/Agent_generated_code_review/blob/ee8db41797988d4e9b9fbfdf7c7b66f4dc410a36/README.md)
and [CoP guide revision](https://github.com/redhat-cop/automation-good-practices/tree/fb5fcd6f03c544909dbad352a352b421c41d7203).
The launcher simulation below covers loop behavior only. Formal
per-directive review, full lint and APME checks, project compatibility
and live AAP 2.7 acceptance remain open. Check local and remote targets,
unselected projects, failure and retry, repeat imports, and absence of
application runs. Reuse relevant checks from old `check-aap-base.yml:146–185`.

## Select use cases for one target AAP — 2026-12-16 12:49 CET

The user clarified that installing the deployer makes use cases available
for selection. A deployment applies only the chosen use cases to that AAP.
There is no automatic selection of the full catalog. A test can explicitly
select all entries. Running installed jobs is a separate choice.

The launcher in `7ea3ff9` already loops over only the submitted list.
An offline check confirmed one selection, two in the supplied order and
zero launches for an empty list. The AAP survey remains unverified.

## Use case launcher and version 1.0.0 — 2026-12-16 12:49 CET

The user chose 1.0.0 for both rewrite repositories now. This supersedes
the proposal to use 0.36.0 until the repository switch. The version
identifies work in development. It does not establish live acceptance.

Commit `837c2db` imported the unchanged launcher from `4a433d7` of
the original repository. Commit `7ea3ff9` sets the version and fixes
the loop. Agent choice: keep the existing inputs and use Ansible's
`break_when` on a failed result. Waiting alone let the old loop continue.
No helper, state file or application launch task was added.

Local syntax and production lint checks passed with ansible-core 2.20.12
and ansible.controller 4.8.11. An offline simulation replaced the launch
module with debug output and injected failures. After the first failure
the original loop still attempted all three items. The new loop stopped
at each tested failure position and ran all three in order on success.
The rendered target and wait option matched on every call.

The simulation did not test a controller or the child workflows. The
import must apply only project settings and content. Do not bind the
old infrastructure and application steps. Target selection, credentials,
workflow definitions and live testing are pending.

## Record only use case assignments for each AAP — 2026-12-16 12:43 CET

The user set the current focus on use case deployment. Keep only the list
of assigned use cases on each AAP in `cmdb_state.yml`. The list tells
AutoDeploy which project configurations to apply again after a rebuild.
Job results remain separate. The old per-object records and deployment
receipts are outside this scope. This decision describes the import
workflow requirements. Implementation and live verification are pending.

## Scope the Windows login to WinRM tasks — 2026-12-16 11:59 CET

Agent choice implementing the confirmed OS pairs. Only the login check
and guest shutdown use the secondary Windows credentials. Assigning them
in inventory would override the selected Machine login for Windows-only
jobs. The SSH connection to the hypervisor keeps its own Machine login.
No additional job or helper is required. Job bindings and live verification
remain pending.

## AAP installation and independent operation — 2026-12-16 11:55 CET

The user clarified that installation covers all required work outside AAP.
DNS, certificates, proxy and firewall configuration are examples. Infrastructure
and OS preparation can run independently of AAP.

The user identified **Deploy AAP UseCases** as a use case in AutoDeploy's
own CaC. Base configuration installs that workflow on the target. This lets
the new AAP apply use cases locally or to other AAPs, run them and deploy
additional AAPs without relying on the original installer AAP.

The old infrastructure phase could install application software during
import. In the [agreed design](README.md#what-autodeploy-provides), each
project provides its own AAP settings and content. Running its jobs to
install software is a separate action. The workflow remains unimplemented
in this rewrite. No live verification has taken place.

## OS login pairs — 2026-12-16 10:58 CET

The user confirmed separate Machine and `Custom_OS_Cred` credentials for
each Linux and local Windows login. An AAP use case supplies a third pair
for Active Directory (AD). Both Windows identities use the same password.
The domain prefix distinguishes the AD account from the local account.

Each credential includes a username and one secret. A job that needs a
second login uses the custom credential for that identity. This keeps the
mixed VM jobs together and supersedes the password-only design recorded at
09:58 CET. The [login table](README.md#os-login-credentials) describes the
decision. Implementation and live verification are pending.

## Rewrite plan documented in the README — 2026-12-16 10:11 CET

Agent choice: the history refers to plan steps (for example "step 4", "step
7"), but the plan list existed only in chat. To meet the repository
information rule (necessity above 5 must be in the repository), the README
now has a section "Rewrite plan and status" with the done stages, the open
steps 3-9, the use case deployer, what is decided and what is open, and the
proposed order (`8993fc3`).

## Linux and Windows logins: names and custom credential type — 2026-12-16 09:58 CET

User decisions (2026-12-16, in chat):
- The Windows credential is a custom type, not Machine: to the agent's
  knowledge an AAP job template takes one credential per type (Vault
  excepted; stated from knowledge, not verified in the AAP documentation in
  this chat), and `vm-deploy.yml` and `vm-shutdown.yml` also need the
  hypervisor machine credential. No further job split. Type name
  `Custom_OS_Cred` (user's proposal), with the Windows password only; RHEL
  uses key login, so no RHEL password field.
- Names: `linux_login` and `windows_login`; all vault values keep the
  `vaulted_` prefix (it marks secrets and one search finds them). So
  `vaulted_linux_login` (SSH private key, replaces
  `vaulted_controller_credentials_hypervisor_ssh_key_data`) and
  `vaulted_windows_login` (replaces `vaulted_windows_base_image_admin_password`
  and the unsupplied `windows_admin_password`).
Agent choices: `vaulted_windows_login` is also the job variable the type
injects (one name everywhere; it does not inject `ansible_password`, which
would reach the SSH hosts of the same job); the credential is named
"AutoDeploy - Windows login"; type and credential live in the AutoDeploy
use case tree, because use cases bring their Windows credentials.
Implemented in `ae16087` (headers of vm-deploy/vm-shutdown, README) and
private `74dfe6c`. The job template binding comes with step 4. Checks:
YAML parses, both renamed values decrypt, EE syntax check of vm-deploy and
vm-shutdown, ansible-lint passes. Not live-tested.

## Windows password: one variable, two AAP credentials from the use cases — 2026-12-16 09:43 CET

User decision (2026-12-16, in chat): there is a single Windows password
variable. AAP gets two Windows credentials, and the use cases bring them:
`Administrator` with that password (local login) and
`<domain>\Administrator` with the same password (Active Directory).
User decision (2026-12-16, in chat): AutoDeploy's own generic VM jobs
(Windows login wait in vm-deploy, Windows shutdown) use the same local
`Administrator` credential. Open: the variable's final name.

## Credentials: values that belong together stay together — 2026-12-16 09:25 CET

User decision (2026-12-16, in chat): "one custom credential per secret value"
(2026-12-15) applies to the installer secrets only. Values that belong
together stay in one credential: Hetzner Robot user and password, Red Hat
Subscription organization ID and activation key, GitHub account and token.
The existing two-value credential types stay.

## Purpose of the standalone AAP configuration — 2026-12-16 09:15 CET

User statement (2026-12-16, in chat), answering the first review of the old
`configure-aap-from-scratch.yml`: it serves the bootstrap case. A bare AAP is
installed and no source AAP exists. That AAP must still reach the base level:
AutoDeploy imported, so it can install use cases on itself or deploy other
AAPs. The port and its design are still open; the review found that the old
wrapper does not fit the rewritten stages 60 and 70 (they select the AAP
through the CaC inventory and the deployment version).
Follow-up user statement (2026-12-16, in chat): the bare AAP is not on one of
our hypervisors and not in the CaC inventory. It is a naked, manually set up
AAP whose admin password is known; the standalone playbook runs against it
and configures it.
User decision (2026-12-16 09:19 CET, in chat): nothing about the bare AAP is
stored anywhere (no inventory entry, no creds file). It is used only to
bootstrap; it then deploys the next real productive AAP, which is already
in the CaC inventory.
Flow clarified by the user (2026-12-16, in chat): a person starts the
standalone playbook from the command line against the manually set up AAP.
It configures that AAP as far as needed so that it can deploy AAPs up to the
base level and deploy AAP use cases. The second AAP, installed by the first,
becomes the main AAP; from then on no more bootstrapping is necessary.
Clarified by the user (2026-12-16, in chat): only the first, bare AAP has
no source AAP. Every AAP that the bootstrapped AAP installs has a source
AAP, so the decision of 2026-12-15 09:51 ("the source AAP provides the
Vault credential") still applies to them. Only the bootstrap itself needs
another way to get the vault password.
User decision (2026-12-16, in chat): the current production AAP is the
source AAP now. It was bare once and was then configured by hand. The
standalone playbook ("from scratch") is only another entry point into the
same path, not the way the next AAP is built.

## ansible-lint findings fixed — 2026-12-16 09:03 CET

User approval (2026-12-16, in chat): install collections and ansible-lint
locally for the checks. Installed only under /tmp (collections in
/tmp/next-coll, ansible-lint 26.11.1 with ansible-core 2.20.12 in
/tmp/lint-venv). No lint configuration added to the repository; `vm_names`
was given as an extra var in a temporary config only.
Fixed (`5112c5d`):
- `libvirt_vm` shutdown: `failed_when: false` instead of `ignore_errors`
  on the two guest shutdown steps (agent choice; same behaviour, the
  escalation continues with the ACPI step).
- `tasks/project-label-add.yml`: long expressions wrapped; the
  `controller_schedules` line removed as dead code (agent choice: stage 70,
  the only caller, does not dispatch schedules).
- Stage 52: `become: true` next to `become_user: root` on the unpack task
  (behaviour unchanged, the play already uses become).
- Role `rhel_vm` setup input renamed `rhel_vm` -> `rhel_vm_entry` (agent
  choice: lint role-prefix rule; only the role setup, its README and
  `vm-setup-rhel.yml` use it in this repository; the old use cases use the
  old repository's role and move later).
- Stage 10: one blank line; stage 70 header no longer names schedules.
Results: ansible-lint passes (0 failures, profile production, 51 files);
all 27 playbooks pass `--syntax-check` in the EE (ansible-core 2.20.10).
No live run.

## Collections of stages 60 and 70 added — 2026-12-16 08:58 CET

Follows the user decision of 2026-12-14 15:33 CET ("further collections are
added with the stages that use them"). A full local syntax check (user
request 2026-12-16: install collections locally if needed) showed that
stages 60 and 70 use collections missing from `collections/requirements.yml`.
Added with the versions proven in the old repository: ansible.controller
4.8.11, infra.aap_configuration 4.11.1, infra.aap_configuration_extended
4.13.1 (`ded853e`; ansible.platform and ansible.hub come in as their dependencies).
Verification: all 27 playbooks pass `--syntax-check` in the EE (ansible-core
2.20.10) with the collections installed in a separate local directory
(certified ones from the AAP 2.7 bundle, slightly older: controller 4.8.8;
redhat.rhel_system_roles from the existing local copy).

## Post-rewrite review of the hypervisor and AAP stages — 2026-12-15 22:04 CET

Continues the user's review request (2026-12-15, in chat). Two independent
read-only review agents checked stages 10-22 with `hypervisor/*`, and
stages 51/52/60/70 with the shared tasks and templates. Fixed (`4305852`,
private `3760c0a`):
- Defect: stage 52 loaded `usecases/<cac_usecase>/env_variables.yml`, which
  does not exist (`cac_usecase` is undefined); it now loads
  `credentials/all_creds.yml`, like stages 60 and 70.
- `no_log` removed where no secret passes: three image-free `assert` tasks
  (60, 70; their `fail_msg` was hidden), the chatbot restart handler and the
  block around the Lightspeed tasks (52; those tasks keep their own
  `no_log`). The installer task keeps `no_log` with a comment: its output
  can echo inventory secrets; the log is `<aap_installer_dir>/aap_install.log`
  (verified in the bundle's `ansible.cfg`, `log_path = ./aap_install.log`).
- Certified content first: the virt_image_t label rules of the image
  directories moved from `community.general.sefcontext` (stage 04) to the
  certified `redhat.rhel_system_roles.selinux` role (`selinux_fcontexts`,
  stage 03).
- Configuration out of public code: the EPEL key and release URLs (01) and
  the convert2rhel repository and key URLs (13) moved to the private CaC.
  Agent choice: fixed vendor API endpoints (GitHub, GoDaddy, Robot, the
  dns.google check) stay in the code as part of the API calls; the rclone
  configuration path stays, it is the play's own working file.
- Stale comments: stage 31 references, the installer template's history
  pointer (now the old repository at 4a433d7), the callers of the download
  task, stage 51's certbot reason, missing header inputs (51, 60), the stage
  70 image-free text, the label dependency in `project-label-add.yml`, the
  unrecorded 06/08 numbering gap (also in the old repository).
- Readability: `host_sshd_bootstrap_settings` renamed `host_sshd_settings`
  (also used for the final sshd config).
- Private: the installer directory is derived from the bundle name; AllowUsers
  from the automation account and `host_users`; the hypervisor address from
  `robot_expected_server_ip`; the label object uses `{{ project_label }}`
  (decision "project label defined once"); stale comments corrected.
Not changed (agent choice to keep, optional): the triple label expression in
`project-label-add.yml`, the repeated image-free condition in 70, one
creds-path variable across 60/70/retire, importing stage 14 into 13, the
one-use fingerprint fact in 10.
Verification: local syntax checks (ansible-core 2.16) pass for 01, 03, 04,
12, 13, 20, 51, 52 and the instance retire; the new Jinja expressions were
tested locally. Not checked: 60 and 70 (collections not installed locally),
ansible-lint (broken locally), no live run.

## Post-rewrite review of the VM rewrite: findings fixed — 2026-12-15 21:58 CET

User rules (2026-12-15, in chat): after every rewrite, check it against the
development guidelines (Agent_generated_code_review README, shared
AGENTS.md) and KISS, simplicity, readability, necessity, lean design, no
overengineering; review all rewritten playbooks autonomously, fix
deviations, ask before architectural changes. An independent read-only
review agent checked today's VM rewrite. Fixed (`50ff56b`, private `76cb394`):
- Defect: `instance-retire.yml` used `throttle: 1` on the `cmdb_state.yml`
  read-modify-write; with the linear strategy all hosts read before any
  write, so a second name failed with HTTP 409. Now `serial: 1` on that play.
- Defect/dead code: the group `rhel_vm_created` had no reader after stage 31
  was removed; the `add_host` task is gone and the setup docs describe the
  separate job. The aiops and sniper patching use cases still use this
  group with the old repository's role; they move to the inventory model
  when aligned (step 7).
- Stale caller docs in `libvirt_vm` and `windows_vm`; collection comments.
- All GitHub reads and writes of stage 30 and the instance retire use
  `cac_repository_ref`, like the creds file and the download; stage 30
  states the GitHub login and headers once (`module_defaults`).
- Private: `vm_dir`, `vm_network`, `vm_image`, `vm_vcpus`, `vm_memory_mib`,
  `vm_disk_size` removed; the AAP VM sizes are written directly in
  `group_vars/aap_vms/vm.yml`, image/directory/network are role defaults;
  the inventory comment about the launch limit is corrected.
- Small: an impossible `default([])` in `vm-deploy.yml`; stage 52's handler
  flush and public ping moved out of the hypervisor block.
Not changed (optional, agent choice to keep): `libvirt_vm` stays list-based
although callers pass one VM; it works, and the rewrite is moderate work.
`aap_hypervisor_ssh_public_keys` stays (probably for a stage not ported yet;
unverified). Verified: syntax checks; local inventory test of the AAP VM
entry. Not live-tested.

## Instance retire simplified — 2026-12-15 21:51 CET

User question "would you say after the rewrite that it is now KISS?"; the
agent named three points that were not, the user answered "yes" to fixing
them (`9886544`, 230 -> 197 lines): `module_defaults` states the GitHub login,
headers and timeout once per block (not on the GoDaddy calls, so the GitHub
token never goes to the DNS API); one variable `cac_repository` for the
private repository instead of also `cmdb_repository` (stage 30 changed
too); each AAP VM is removed from its own hypervisor's `aap_vms` in
`cmdb_state.yml` (one commit per VM, `throttle: 1`) instead of a Jinja loop
over all hypervisors. Verified: syntax checks; local test of the CMDB
expression (removed from its hypervisor only; no write when already gone).
Not live-tested.

## Instance retire rewritten — 2026-12-15 21:47 CET

Implements the instance retire flow (user decision 2026-12-15 16:38 CET)
with the decisions made since: the shared VM retire (vm-retire.yml, also
unregisters the RHEL guest from Red Hat) and the AAP VM as inventory host.
Old file imported unchanged (`778895c`), rewritten (`a0c3a92`, 341 -> about
230 lines): remove the AAP VMs from `cmdb_state.yml` (one read and one
write for all named VMs; skipped when they are already gone), then
`import_playbook: vm-retire.yml`, then on the VM's hypervisor the vhost and
the certificate, then the DNS A records with the version as a whole label,
the creds file and, last, the inventory file `inventory/vms/<name>.yml`
(so a rerun still finds the hypervisor). Gone: snapshot deletion, vault
text editing, the live list, the "all" mode (superseded by "CMDB first").

Agent choices: the input is `vm_names` (for example `aap27-v43`) instead of
versions, the same input as the other VM jobs (the version is part of the
name); `throttle: 1` on the GitHub and DNS tasks, so parallel commits on one
branch do not conflict; the fixed `cmdb_state.yml` comment block moved to
the CaC inventory (`cmdb_file_comment`, private `49a5e19`) and is shared with
stage 30. Verified: syntax check; local test of the CMDB removal
expression. Not live-tested.

## AAP VM as inventory host, one inventory file per VM — 2026-12-15 21:44 CET

User decisions (2026-12-15, in chat): "it should be the same job that deploys
any rhel VM on any hypervisor. Whether it will be tra or aap or testserver";
one inventory file per VM, written by jobs, after discussion ("okay, I'm
convinced"): static `inventory/inventory.yml` and `group_vars/` stay
human-written with their comments; jobs only create or delete their own VM
file `inventory/vms/<name>.yml`, with a fixed comment, so no shared file is
rewritten and parallel jobs do not overwrite each other. Evidence that an
SCM inventory source path may be a directory: upstream AWX
`docs/inventory/scm_inventory.md` (docs.redhat.com returned HTTP 403, so
the official AAP documentation was not checked; to verify at the first sync).

Implementation: private `1ab8246` (group_vars/aap_vms derives all AAP VM
values from the host name; `aap_vm_version` keeps an AAP VM's values
independent of the workflow's `autodeploy_deployment_version`; all VMs are
reached through their hypervisor; the inventory source reads `inventory/`;
`vm_connection` removed). Public `3a226fd`: stage 30 creates the VM file and
publishes `vm_names`; stage 31 removed; stages 40 and 52 target the
inventory host (no `add_host`, fixes `bead-wd-0jax` for them), the stage 52
vhost tasks run on `vm_hypervisor`. Agent choices: `aap_vm_version` with a
group override instead of storing values; the MAC seed keeps the old value
(hypervisor + VM name); the jump through the hypervisor for all SSH guests.
Verified: syntax checks; local tests of the VM file as inventory and of
the AAP VM values under an extra `autodeploy_deployment_version`. Pending:
workflow nodes (inventory sync after stage 30, vm-deploy, vm-setup-rhel),
instance retire. Not live-tested.

## One standard for all VMs, including AAP VMs — 2026-12-15 21:29 CET

Finding (agent, tested): a play on hosts added at runtime (`add_host`) does
not run when the job has a launch limit ("no hosts matched"; ansible-core
2.20.10 in the EE `localhost/ee-proj-aap-cac:2.0.0`, also 2.16). Stage 31
runs with the hypervisor as launch limit, so its OS setup play for the new
AAP VM (`hosts: rhel_vm_created`) never runs; the instance retire would hit
the same problem when it unregisters the AAP VM. Beads `bead-wd-0jax`.

User decision (2026-12-15, in chat: "yes, one standard"): the AAP VM follows
the same rule as the other VMs: it is a host in the CaC inventory (written
by stage 30), one job creates it, a separate job configures its operating
system, and these VM jobs use no launch limit. This replaces the
2026-12-14 limit decision for the AAP VM stages. Agent reading: the
hypervisor stages (10-22) keep the launch limit, because they act on one
hypervisor (stage 10 reinstalls it). Not implemented yet.

## VM playbooks read the VMs from the CaC inventory — 2026-12-15 19:56 CET

Implements the user decisions of 2026-12-15 (VMs defined in the CaC
inventory; "the hypervisor deploys", then "a different job to configure the
operating system" on the new VM as an existing inventory host; a job writes
the CaC for a new VM first). The old playbooks were imported unchanged
(`895e0fa`), then rewritten (`ec52d96`):

- `vm-deploy.yml` replaces `vm-deploy-rhel.yml` and `vm-deploy-windows.yml`:
  it runs on all hypervisors without a limit or input; each creates the
  inventory VMs (host variable `vm_hypervisor`) that it does not have yet.
- `vm-setup-rhel.yml` (new): the RHEL OS setup (registration, root growth,
  update) as its own job on the named VM hosts, after an inventory sync.
- `vm-shutdown.yml`, `vm-retire.yml`: act on the named VMs (`vm_names`),
  delegated to each VM's hypervisor; the retire unregisters reachable RHEL
  guests first.
- Removed: the loader `tasks/usecase-vms-load.yml` (use case catalog,
  runtime download of the use case repository, receipts, temporary SSH key
  file), the explicit `rhel_vm_parameters` path, `vm-verify-references.yml`,
  and the deletion of AAP inventory hosts (the inventory comes from the CaC
  source; removing the definition and syncing removes the host).

The selection rule was discussed: the agent first proposed a launch limit
for the hypervisor and VM names as a survey; the user questioned the need,
and the VM jobs run without a limit. Agent choices: one deploy playbook for
RHEL and Windows; `hosts: "{{ vm_names }}"` (required survey, so an empty
input never selects all VMs) with `include_role` `apply: delegate_to` the
hypervisor; the VM entry is `vm` without name (the host name is the name)
and the OS comes from the group (`vm_os`); the check that `vm-setup-rhel.yml`
runs only on RHEL VMs. Pending: removal of the definition from the CaC (test
VM order workflow), the Windows password credential, the job templates.

Verification: syntax checks of the four playbooks passed; a local test with
a sample inventory confirmed the per-hypervisor selection, the per-VM
entries and that a role's own task delegation wins over `apply`. Not
live-tested.

## VMs are defined in the CaC inventory — 2026-12-15 19:02 CET

User decision (2026-12-15, in chat: "where else would we define VMs? The inventory
is CaC. Where else?"): all VMs that the generic VM playbooks deploy, shut
down and retire are hosts in the AutoDeploy CaC inventory of the private
repository, with their values in host_vars. This replaces the old loader
`tasks/usecase-vms-load.yml` (use case catalog `vm_variables`, download of
the use case repository at job runtime, creation receipts, temporary SSH key
file from the vault). Connections use AAP credentials (earlier decision).
Agent reading: the VMs of the use cases move into this inventory when the
use cases are aligned (step 7); until then the old repositories keep them.
Not implemented yet.

## VM retire: by name, files by name, no UUID and no shared check — 2026-12-15 18:54 CET

User decisions (2026-12-15, in chat):
- "We dont do UUID. Hostname und gut ist.": the retire finds VMs by name
  only. No UUID check.
- Files: the agent suggested the old name rule on request; the user agreed.
  The retire deletes `<name>.qcow2` and, for Windows VMs, the stage
  snapshot files `<name>-stage-[1-8]-<description>.qcow2/.nvram` of the
  Windows patching demo (whole file names in `libvirt_vm_dir`). Disks
  taken only from the VM definition would leave the older stage overlays
  and NVRAM copies of that demo.
- "agree to drop": no check for disks shared with other VMs. `rhel_vm` and
  `windows_vm` copy the full image, so no VM shares a disk file. Add the
  check only if a project later builds VMs on shared base files.

These supersede the 2026-12-13 decision "retire checks limited to VM UUID,
exact disks and shared backing images" (Beads `bead-wd-2x38`): no UUID,
files by name, no shared check.

Discussed: `virsh undefine --remove-all-storage` (in `community.libvirt.virt`
the flag `delete_volumes`) deletes only the disks in the current VM
definition, through the storage pool. It leaves the Windows stage files,
has no shared check, fails for files that the pool does not list, and would
also delete an attached ISO file. Not used, because the name rule is needed
for Windows anyway.

Implementation `a53669f`: `retire.yml` 10 tasks, the files
`retire-preflight.yml`, `retire-provider.yml`, `retire-reference.yml` and
`retire-storage.yml` are removed (1170 lines removed in total, with the
README sections about deployment receipts). Agent choices: the DHCP entry
test is a plain text match on `mac='<mac>'` in the network XML instead of a
regular expression; the NIC list is one Jinja loop instead of two tasks;
`no_log` is removed from these tasks (they carry no secrets).
`ce6a193` adds `ansible.windows` 3.8.0 (version from the old repository) to
`collections/requirements.yml` for the Windows guest shutdown.

Verification: syntax check of the retire entry point passed; a local test
with sample files confirmed the file patterns, the NIC list and the DHCP
match. Not live-tested. The test VMs that the planned order job template
creates use the same role formats, so the retire covers them (by design;
the order playbook does not exist yet).

## libvirt_vm shutdown: one raw task for RHEL and Linux guests — 2026-12-15 18:26 CET

User decision (2026-12-15, in chat; necessity 3/10): the role `libvirt_vm`
was imported unchanged from `4a433d7` (commit `908b65b`). In `shutdown.yml`,
one `raw` task with `shutdown -h now` now shuts down RHEL and Linux guests
(commit `06bc027`). It replaces the background `command` task for RHEL
(`shutdown -h +0`) and the separate `raw` task for Linux guests.

Why: one task instead of two. `raw` is kept because the Zabbix appliance of
the AIOps use case (kind `linux`) has Python 3.6.8, below the minimum of
Ansible core 2.20; the user first said there are no Python-less Linux guests,
and confirmed the change after this was shown. Agent choice: the user wrote
"command shutdown -h now"; the agent read this as the shell command through
`raw`, because the `command` module needs Python on the guest. The
disconnect that the shutdown can cause is ignored like every failure of this
step; the ACPI and power-off steps follow. The retire rewrite (UUID, disks,
shared backing images; decided earlier) is not done yet. Not live-tested.

## VM roles rhel_vm and windows_vm ported with cleanup — 2026-12-15 18:21 CET

User decision (2026-12-15, in chat, answer "Approved"; necessity 4/10): the
shared roles `rhel_vm` and `windows_vm` were imported unchanged from the old
repository at `4a433d7` (commit `575a3bd`), then cleaned up (commit `013542b`):

- `rhel_vm`: the fact `rhel_vm_created` is removed; no caller reads it.
  The in-memory group `rhel_vm_created` stays (stage 31 uses it).
- `windows_vm`: the explicit `nvram_path` entry option, its three checks and
  the `boot_opts` option are removed (libvirt keeps its own NVRAM default);
  the toggle `windows_vm_wait_for_login` is removed, so the role always waits
  for the WinRM login. `uefi` and the fact `windows_vm_created` stay, because
  the disconnected Windows patching and AAP Active Directory projects read it.
- The old README example for the isolated network showed `10.42.0.21`; it is
  corrected to `10.0.42.21` (the real `windows-isolated` network).

Why: the removed parts served no current caller (callers checked in all
projects by the source chat). Alternative: port unchanged (rejected; dead
options). Follow-up: the disconnected Windows patching project's tests and
any caller that sets these options must be aligned when that project is
aligned. Not live-tested.

## Test VM address: next available, wrap from .89 to .80 — 2026-12-15 18:14 CET

User decision (2026-12-15 18:14 CET, in chat): the order playbook chooses the address of a new
test VM itself: the next available address after the highest one in use on
that hypervisor, wrapping from `.89` back to `.80`, skipping addresses in
use. If all ten are in use, the order fails. The used addresses come from the
test VMs already defined for that hypervisor; no extra state is stored.
Not implemented yet.

## Ordered test VMs get fixed addresses in .80-.89 — 2026-12-15 18:12 CET

User decision (2026-12-15 18:12 CET, in chat): ordered test VMs get fixed addresses in the
range `.80`-`.89` of the internal network (ten per hypervisor) instead of a
DHCP pool address. This supersedes "address from the DHCP pool by default"
of the test VM order decision and removes the need to read DHCP leases. The
free block becomes `.90`-`.99`. Open: who chooses the address (the order
playbook or the person). Not implemented yet.

## AAP address rule .100 + version stays — 2026-12-15 18:11 CET

User decision (2026-12-15 18:11 CET, in chat): the AAP slot rule `.80`-`.89` does not apply,
and the implemented rule stays: AAP VM address = `.100` + version on the
current internal network `<internal network>/24` (range `.100`-`.199`,
`vm_address` in the CaC). The limitation "one installation of a project with
fixed VMs per hypervisor" stays accepted. No code change needed.

## Network redesign deferred to TODO — 2026-12-15 18:10 CET

User decision (2026-12-15 18:10 CET, in chat): the role and version addressing on larger
networks (`10.42.0.0/19` internal, `10.51.<role>.<version>` isolated Windows)
is documented as an idea in TODO.md; networking is not changed now. The
entries of today about the /19 network, its blocks and the correction stay
as history of the idea, not as implementation decisions. Open: which AAP
address rule applies now (the slot decision `.80`-`.89` of today was
superseded by the idea).

## Correction: 10.51 is for the isolated Windows network — 2026-12-15 18:08 CET

Correction of the previous entry "Internal network block 10.51.0.0/19",
which recorded an agent misunderstanding. User clarification (2026-12-15 18:08 CET, in chat):
the internal network stays `10.42.0.0/19` (`10.42.<role>.<version>`, entry
"Internal network block 10.42.0.0/19"). The isolated Windows network of the
disconnected Windows patching project (`windows-isolated`, today
`10.0.42.0/24` in that project's private CaC) moves to
`10.51.<role>.<version>`. That change belongs to the disconnected Windows
patching project and is done when that project is aligned (not started).
Avoided second octets stay as recorded: 88, 14, 18, 28.

## Internal network block 10.51.0.0/19 — 2026-12-15 18:06 CET

User decision (2026-12-15 18:06 CET, in chat): the internal network is `10.51.0.0/19`
(netmask `255.255.224.0`), addresses `10.51.<role>.<version>`. This replaces
the block `10.42.0.0/19` recorded earlier today. Second octets to avoid: 88
(Podman `10.88.0.0/16`; extremist code) and 14, 18, 28 (extremist codes).
No overlap with the disconnected Windows patching isolated network
`10.0.42.0/24` or the AAP container network `10.0.2.0/24`.

## Internal network block 10.42.0.0/19 — 2026-12-15 18:00 CET

User decision (2026-12-15 18:00 CET, in chat): the internal network is `10.42.0.0/19`
(netmask `255.255.224.0`, third octet 0-31), addresses `10.42.<role>.<xy>`.
Rejected: `192.168.122.0/19` (not on a /19 boundary; overlaps libvirt's
default network `192.168.122.0/24`). No conflict with Podman `10.88.0.0/16`
or the AAP container network `10.0.2.0/24`.

## Internal network /19: role in the third octet, version in the last — 2026-12-15 17:58 CET

User idea and decisions (2026-12-15 17:58 CET, in chat), in discussion:
- The internal network becomes a `/19` (32 third-octet values; example
  block `10.42.0.0/19`, avoiding Podman `10.88.0.0/16` and the AAP container
  network `10.0.2.0/24`; block not chosen yet).
- Address = third octet for the VM role (role table in the CaC) and last
  octet for the deployment version (wraps at 99 back to 2; version numbers
  themselves stay unique). Example: role AAP = 1 -> v43 at `x.x.1.43`.
- VM host names carry the version, like the AAP VMs (for example
  `zabbix-v43`), so several installations of a project can run on one
  hypervisor. This lifts the limitation accepted earlier today.
- This supersedes the AAP slot decision (`.80`-`.89`) of today.
Open: the last octet for VMs that belong to no AAP version (shared VMs,
ordered test VMs), the block, the role table, the hypervisor and DHCP pool
octets. Not implemented yet.

## AAP VMs on fixed slot addresses .80-.89 — 2026-12-15 17:52 CET

User decisions (2026-12-15 17:52 CET, in chat):
- AAP VMs move to fixed slot addresses in `.80`-`.89` of the internal network
  (ten slots per hypervisor). This supersedes the rule `.100 + XY` and the
  range `.100`-`.199` (decided 2026-12-14/15). Reason: all other VMs have
  recorded fixed addresses in their CaC anyway, so one method for all VMs is
  simpler, and the range stays small.
- Stage 30 gives a new AAP a free slot, records it in `cmdb_state.yml` and
  adds the AAP as a host of group `aap_vms` with its slot address as
  `ansible_host` (as the test VM order does), so stages 40 and 52 no longer
  need `add_host`.
- Accepted limitation: one installation of a project with fixed VMs per
  hypervisor (fixed VM names and addresses would collide).
Not implemented yet: stages 30, 31, 40, 52 and the CaC change again.

## Test VM order as one workflow — 2026-12-15 17:26 CET

User agreement (2026-12-15 17:26 CET, in chat) to the agent's proposal: the test VM order is
one AAP workflow with two nodes, "define the VM" (adds the host to
`inventory/inventory.yml`, writes `inventory/host_vars/<hostname>/` and adds
the VM to `cmdb_state.yml`) and "deploy the VM" (its inventory sync loads the
new host, then the VM is built). The earlier concern about automation writing
files that people maintain is dropped by the user. Not implemented yet.

## New playbook: order a test VM (define in CaC, then build) — 2026-12-15 16:52 CET

User decisions (2026-12-15 16:52 CET, in chat):
- A new playbook creates a VM definition in the CaC so that test VMs can be
  ordered. It asks for: OS (RHEL or Windows), hypervisor, CPU (default 2),
  RAM (default 4G), disk (default 20G), hostname and the owning project
  (default `autodeploy`; only `autodeploy` is supported until the other
  projects are aligned).
- Windows VMs use Windows Server 2025. RHEL VMs use the current RHEL image.
- Address: from the DHCP pool by default (no reservation); a fixed address
  can be set later.
- Define and build: after writing the definition, the VM deploy runs.
- Removal: the VM retire removes the VM and then its definition from the CaC
  and from `cmdb_state.yml`.
- `cmdb_state.yml` gets a second list per hypervisor for additional VMs,
  with the owning project of each VM.
Not implemented yet.

## Instance retire flow — 2026-12-15 16:38 CET

User decision (2026-12-15 16:38 CET, in chat): the retire job takes the versions to retire
as input, removes these AAPs from `cmdb_state.yml` first, then removes each
AAP's parts: the VM, its DHCP entry, the vhost and the certificate, the DNS
names and `credentials/<vm_name>-creds.yml`. After a failure the job is
started again with the same versions; it accepts versions that are no longer
in `cmdb_state.yml` and removes the remaining parts. Follows from earlier
decisions: no snapshot deletion (snapshots removed), no token text edit (the
creds file is deleted), no live list (replaced by `cmdb_state.yml`). Still to
decide with the VM area: reuse the shared VM retire role instead of the own
VM teardown, which also unregisters the RHEL guest from Red Hat. Not
implemented yet.

## Stage 70 implemented with credentials/ and the project label — 2026-12-15 16:25 CET

Imported unchanged as `1b984a2` (playbook and both old label task files);
changed in `a7da15a` (358 lines removed, 76 added): the play targets
`hypervisors` with a local connection; it loads `credentials/all_creds.yml`
and `credentials/<vm_name>-creds.yml`; the tokens come from the run fact
(standalone) or the creds file. `tasks/project-label-add.yml` adds
`project_label` to the deployer's job templates, workflows and schedules
before dispatch; `tasks/project-label-inventories.yml` reads the label and
the declared inventories with the certified `ansible.controller.controller_api`
lookup and associates the label through the API where it is missing.
Removed: `tasks/aap-content-labels.yml` and `tasks/aap-project-label-object.yml`
(exact reconciliation, organization and response checks, run-time schedule
label derivation). Kept: direct EE and collection syncs (CoP sync role waits
only about 50 s), the default EE setting, the image-free checks (reviewed with
the standalone playbook). Verified: YAML parse; the label-add expression in
the EE and locally. Not verified: the inventory label task and the stage
against a live AAP (`ansible.controller` is not installed locally, so no
syntax check).

## One project label per project, added to every labelable object — 2026-12-15 16:24 CET

User decisions (2026-12-15 16:24 CET, in chat): each project defines its label once in its own
private CaC (`project_label`); every object that comes from that project and
supports labels gets it; objects may carry further labels. Labelable types
(checked in the AWX source, `awx/main/models`): job templates, workflow job
templates, schedules (modules and CoP roles support labels) and inventories
(no module option: direct API calls). Workflow nodes only carry launch-time
labels and jobs inherit labels read-only; projects, inventory sources and
system job templates expose no labels in the API. The CaC apply adds
`project_label` to the job templates, workflows and schedules after
`filetree_read` (existing labels kept; tested in the EE and locally with
community.general 13.5.0) and associates it with the inventories through the
API. Superseded: the run-time derivation of schedule labels and the per-object
`labels:` lists.

## Stage 60 implemented with the creds file per AAP — 2026-12-15 16:12 CET

Implements the approved decisions (imported unchanged as `c4e7fe1`; changed
in `f47d03b`; 160 lines removed, 68 added): tokens created only when
`credentials/<vm_name>-creds.yml` does not exist in the download; the file is
created with one GitHub PUT without `sha` (status 201 required, shown without
exposing the request) and copied into the local path in local mode; existing
tokens are loaded from the file (`vaulted_<vm name>_hub_token`,
`_mcp_token`). Shared secrets come from `credentials/all_creds.yml`. Removed:
the temporary copy, lineinfile/blockinfile edit, read-back, local-copy
comparisons and the cleanup. The play targets `hypervisors` with a local
connection (launch-limit finding). Kept: subscription, platform tree apply,
`aap_token: ""`, the async_dir workaround, the image-free check (reviewed with
the standalone playbook). Verified: YAML parse; the creds file round trip in
the EE (ansible-core 2.20.10, test password): written file contains no plain
text and loads back to the same token values. Not verified live.

## CaC apply jobs read credentials/ — 2026-12-15 16:11 CET

User confirmation (2026-12-15 16:11 CET, in chat): CaC apply jobs (for example stages 60 and
70, the CaC apply, the use-case deployment) read `credentials/` with the
Vault credential, because they create the AAP credentials and fill the
configuration trees from these values. All other jobs get secrets only
through AAP credentials.

## Stages follow the new data layout — 2026-12-15 10:57 CET

Implements the restructure in the public code (`d7bd1ad`): every stage targets
the inventory group `hypervisors` (was `autodeploy_target`). Stage 30 reads
and writes `cmdb_state.yml` (variables `cmdb_repository`, `cmdb_state_path`):
it adds `aap<version>-vXY` with `roles: [guest]` and `usecases: []` to the
selected hypervisor's `aap_vms` and advances the shared counter; a rerun
version must exist there. Agent choice: new AAP VMs start with the role
`guest`. Verified: syntax check; the write expression rendered in the EE
(ansible-core 2.20.10) for an existing and a new hypervisor. README stage 30
section updated. Pending: job template 30 with `cmdb_repository` and the
CaC repository credential.

## Data layout names adjusted — 2026-12-15 10:52 CET

User decisions (2026-12-15 10:52 CET, in chat): the AAP VM inventory group is `aap_vms`
(not `aaps`); in `cmdb_state.yml` each AAP has a `roles` list (so further
roles can be added) and a `usecases` list, written in block style with
indented entries. Supersedes the agent choices `aaps` and a single `role`.

## Names of the data layout (agent choices) — 2026-12-15 10:14 CET

The user left the names to the agent (2026-12-15 10:14 CET, in chat: "find sane names").
Agent choices, documented in README "Data layout of the private repository":
inventory groups `hypervisors` and `aaps` (replacing `autodeploy_target`);
variable files named after the reading stage or role; credential variables
in the CoP filetree export form `vaulted_controller_credentials_<credential>_<input>`,
host files prefixed with the host name so several can be loaded together;
`cmdb_state.yml` with `autodeploy_deployment_counter_next` and
`hypervisors.<hypervisor>.aaps.<vm name>.{role, usecases}` (the version is
derived from the name; this replaces the stage 30 key
`autodeploy_deployment_instances_live`); `needed_shared_creds.yml` with the
list `needed_shared_creds` in each use-case repository (file name from the
user). Not implemented yet.

## Shared credentials: calculated at removal, base credentials on every AAP — 2026-12-15 10:10 CET

User decisions (2026-12-15 10:10 CET, in chat):
- No stored `shared_by` list (the old ledger approach). The use-case removal
  calculates shared credentials from the sources of truth: it takes the
  credentials of the removed use case, keeps those that another use case on
  the same AAP (per `cmdb_state.yml`) still lists in its CaC, and removes the
  rest. Nothing is stored, so nothing can drift. No CoP rule on shared
  credentials was found (the CoP secrets sections cover storage only).
- Credentials that every AAP needs belong to the base configuration of every
  AAP, not to a use case, and a use-case removal never touches them: the
  hypervisor SSH credentials, the GitHub tokens and the Red Hat subscription.

## Use-case deployment updates the CMDB and brings its credentials — 2026-12-15 10:04 CET

User decision (2026-12-15 10:04 CET, in chat): deploying a use case to an AAP means (a)
`cmdb_state.yml` is updated (first, per the CMDB-first rule) and (b) the
credentials the use case's jobs need are deployed through that use-case
deployment. Open: credentials that several use cases on the same AAP need
(for example GitHub tokens, the subscription) and their removal.

## Credentials follow the use cases — 2026-12-15 10:02 CET

User decision (2026-12-15 10:02 CET, in chat): an AAP gets the credentials of the use cases
deployed on it. AutoDeploy is itself an AAP use case, so every AAP that has
the AutoDeploy use case gets its credentials (for example Hetzner and
GoDaddy). Every AAP gets the Red Hat subscription, the hypervisor SSH
credentials (one per hypervisor) and the GitHub tokens. Only an AAP itself
gets its own hub token. The MCP credential of any AAP can exist on any AAP
whose deployed use cases need it. This replaces the agent's earlier proposal
of a primary set and a minimal guest set.

## Lead sources and installer credential granularity — 2026-12-15 09:53 CET

User decisions (2026-12-15 09:53 CET, in chat):
- `cmdb_state.yml` leads on what should exist. The inventory and the host
  credential files lead on how an existing thing is configured. The VM to
  hypervisor mapping is in both.
- Installer secrets: one custom credential for each value (about 15), where
  no native credential type exists.

## Structure critique answered — 2026-12-15 09:51 CET

User decisions (2026-12-15 09:51 CET, in chat), on the agent's critique of the structure
(inventory, `credentials/`, `cmdb_state.yml`):
- Drift between the inventory and `cmdb_state.yml` (both list the AAPs per
  hypervisor) is accepted for now.
- An AAP that is built again with the same name must first be decommissioned,
  planned or unplanned, and its credentials removed (its
  `<hostname>-creds.yml` and its AAP credentials). The new build then creates
  new tokens and credentials.
- Bootstrap of a fresh AAP stays as today: the source AAP provides the Vault
  credential.
- Installer secrets become separate custom credentials wherever no native
  credential type exists.

## Stage 52 follows the credential rule — 2026-12-15 09:42 CET

User decision (2026-12-15 09:42 CET, in chat): stage 52 gets the installer secrets through an
AAP credential (custom type), not through the run-time download of the
private repository. This supersedes the 2026-12-14 decision to keep the
download in stage 52. Not implemented yet.

## Secrets: credentials/ directory in the CaC, delivered as AAP credentials — 2026-12-15 09:40 CET

User decisions (2026-12-15 09:40 CET, in chat), following CoP §14.5 (AAP credential objects:
encrypted at rest, RBAC, audited) and §10.5 (secrets in CaC only encrypted):
- The private CaC keeps all secret values in a `credentials/` directory:
  `all_creds.yml` for shared secrets and `<hostname>-creds.yml` for the
  secrets of one host. Values are inline-encrypted (vault ID `cac`); inline is
  preferred.
- The inventory holds no secrets. This supersedes the earlier point "secrets
  inline-encrypted in group_vars and host_vars": inventory variables reach
  every job and every user who can read the inventory, which works against
  the RBAC reason.
- The CaC apply creates and updates AAP credentials from these files; jobs
  get secrets only through AAP credentials (built-in types where they exist,
  custom types otherwise).
- Stage 60 writes `<hostname>-creds.yml` for a new AAP (its generated hub and
  MCP tokens) and creates the matching credentials (hub token on the target,
  MCP token on the source).
- The use-case projects must align their private repositories with this
  layout (cross-project follow-up, not started).
Consequence to review: the stage 52 decision to keep the run-time download
for the installer secrets (2026-12-14) conflicts with "jobs get secrets only
through AAP credentials". Not implemented yet.

## CaC as a CoP inventory; state in cmdb_state.yml — 2026-12-15 09:16 CET

User decisions (2026-12-15 09:16 CET, in chat):
- The CaC moves into an Ansible inventory (`inventory.yml`) laid out per the
  CoP good practices (rule 7.3): an inventory directory, a hosts file without
  variables, variables in `group_vars/<group>/` and `host_vars/<host>/`.
- Secrets stay inline-encrypted (vault ID `cac`) inside these files. Evidence:
  the AWX source refuses Vault credentials on scm inventory sources
  (`awx/main/models/inventory.py`: "Credentials of type insights and vault are
  disallowed for scm inventory sources"), so whole-file encrypted variable
  files would stop the sync; inline values pass through encrypted and the job
  decrypts them with the job template's Vault credential (tested locally in
  the EE with ansible-core 2.20.10; not yet tested on the live AAP).
- State goes into `cmdb_state.yml`: the AAPs per hypervisor (vXY mapping),
  the primary and guest AAP roles, the use cases deployed on each AAP and the
  vXY counter. The user wants the roles, the hypervisor mapping and the use
  cases there even where the inventory duplicates them.
This supersedes the file name `cmdb.yml` of the three-layer decision. Not
implemented yet. Agent error recorded for traceability: the agent first
claimed that inline-encrypted values do not work with the AAP inventory sync;
that was wrong.

## Standalone entry point stays — 2026-12-15 00:07 CET

User decision (2026-12-15 00:07 CET, in chat): keep `configure-aap-from-scratch.yml` and the
local-path mode (`cac_repository_path`): a fresh standalone AAP that was not
installed by the AAP deploy workflow must get its configuration too. Its
checks are reviewed when the playbook is ported.

## Stage 52 implemented — 2026-12-15 00:04 CET

Implements the approved stage 52 decisions (imported unchanged from 4a433d7
as `cd483c8`: playbook, Lightspeed registration task, private repository
download task, installer inventory and vhost templates; changed in `5c97dee`).
The download and the public Gateway check run on the hypervisor selected by
the launch limit (finding: Ansible skips every `hosts: localhost` play when
a launch limit selects a hypervisor; checked locally with an explicit and an
implicit localhost); the download path reaches the VM play as a host value
of the added VM. Removed: snapshot play, VM-local Gateway ping,
`tasks/aap-lightspeed-profile.yml`. The installer inventory reads the six
shared Lightspeed values directly. The registration fix is read, add if
missing, restart (tested locally twice: first run adds the entry and
notifies, second run changes nothing). Accepted narrowing: the fix matches
only the model id `<provider>/<model>`. The vhost proxies to `vm_address`.
Kept: the installer retry (user decision 2026-12-12), the download. Verified:
syntax check. Not verified live.

## Stage 52 keeps the private repository download — 2026-12-15 00:02 CET

User decision (2026-12-15 00:02 CET, in chat): keep the run-time download of the private
repository and the Vault decryption for the installer secrets. Rejected
alternative: a custom AAP credential with the installer secrets. The source
AAP already holds the Vault password and the GitHub token, so the credential
adds no security; it needs two more CaC objects and a CaC apply after each
password change; and the download code stays anyway for stages 60, 70, the
instance retire, the CaC apply and the use-case download. To be revisited
for all stages at the stage 60 review (token write-back).

## Stage 52: Gateway check on the VM removed — 2026-12-14 23:34 CET

User decision (2026-12-14 23:34 CET, in chat): remove the Gateway ping on the VM after the
installer (old 52-aap-install.yml:172-175). The public ping through the
hypervisor's nginx stays; it covers the installer, nginx, the certificate
and DNS. Not implemented yet.

## Stage 52: simpler Lightspeed registration fix — 2026-12-14 23:33 CET

User decision (2026-12-14 23:33 CET, in chat): reduce `tasks/aap-lightspeed-registration.yml`
(88 lines) to the fix itself, about 35 lines: read the chatbot
configuration, look for the inference model entry, add it if missing and
restart the chatbot. Dropped: the regular-file check (slurp fails on a
missing file), the registry/provider structure check and the conflict check.
Accepted risk: a future bundle with a changed file structure fails with a
module error instead of a check message. Not implemented yet.

## Stage 52: per-deployment Lightspeed override removed — 2026-12-14 23:29 CET

User decision (2026-12-14 23:29 CET, in chat): remove `tasks/aap-lightspeed-profile.yml` and
the map `aap_installer_lightspeed_by_deployment`. History (old private CaC):
the map bridged v37/v39 to the Red Hat MaaS model while the shared default was
a Gemini key (2026-12-10); on 2026-12-12 MaaS became the shared default and
the bridge entries and the empty map were removed by user decision. The
installer inventory now reads the six shared values directly. The
post-install registration repair (`tasks/aap-lightspeed-registration.yml`)
stays: bundle 2.7-12.5 still omits the inference model registration for
non-RHOAI providers (documented in the intelligent-assistant repository,
issues/installer-bug-chatbot-openai-model-not-registered.md), so the
configuration must be fixed after the installer. Note for that project: its
README still calls the map the active installation contract (out of date).
Not implemented yet.

## Local stages target the selected hypervisor; stage 51 without nginx start — 2026-12-14 22:56 CET

Implements approved decisions. Stage 51 imported unchanged from 4a433d7
(`184a213`); in `2b233c3` it no longer starts nginx (the web edge stage runs nginx,
decision of 2026-12-14). Stages 10, 11 and 30 now run on `autodeploy_target`
(one hypervisor selected by the launch limit, multi-hypervisor design) with
a play-level `connection: local`, so the provider, DNS and GitHub calls run
in the execution environment with the selected host's values. Agent choice:
play-level `connection: local` instead of `delegate_to: localhost` on each
task (same effect, fewer lines); stage 30 changed from per-task delegation
accordingly. Verified: syntax checks of 11, 30, 51; YAML parse of 10
(community.hrobot not installed locally). Not verified live: interpreter
discovery in the execution environment for the hypervisor host with a local
connection.

## Stage 40 implemented; sudo rule with ansible.builtin.copy — 2026-12-14 22:55 CET

User decision (2026-12-14 22:55 CET, in chat): the installer account's sudo rule uses
`ansible.builtin.copy` with the `visudo` check (certified ansible-core before
community.general; same method as stage 12). For a sudoers.d drop-in, copy
owns the whole one-line file; lineinfile fits shared files only.
Imported unchanged from 4a433d7 (`3679716`); changed (`12a1cc3`): the VM is added with
`add_host` at `vm_address`; the cold snapshot play is gone (decision above);
the sudo rule as decided. Agent choices: the address expression moves into
the CaC as `vm_address` (defined once next to `vm_name`, used by stages 31,
40 and 52) instead of a copy in each stage; the one-task file
`tasks/aap-vm-host-add.yml` is not ported: stages 40 and 52 carry the
add_host task inline. Verified: syntax checks of stages 31 and 40.

## Cold snapshots removed — 2026-12-14 22:51 CET

User decision (2026-12-14 22:51 CET, in chat): remove the two cold snapshots per deployment
(before the install in stage 40, after it in stage 52) and
`tasks/vm-cold-snapshot.yml`. No job read them; they cost two shutdowns and
starts per deployment and needed `virsh` plus a check on libvirt internals.
Recovery after a failed install: retire the VM and deploy the same version
again. The CaC values `vm_snapshot_names` and `vm_shutdown_timeout` go when
they have no other user. Not implemented yet.

## Stage 31 implemented: address rule, no resume, no proof play — 2026-12-14 22:44 CET

Implements the approved stage 31 decisions (imported unchanged from 4a433d7
as `e668eb8`; changed in `c5349e3`; 173 lines removed, 23 added). The address is
`net_internal.aap_address_range.start` plus the version number (checked
locally: v43 -> <internal network>.143, v07 -> .107). Removed: the reservation and
lease reads, the free-address search and assert, the resume path with its
validation and the proof play. The play targets the hypervisor selected by
the launch limit. Verified: YAML parse and syntax check. Pending: the shared
role `rhel_vm` is not ported yet (VM area review), and stages 40 and 52 must
calculate the address instead of importing `tasks/aap-vm-host-add.yml`.

## Stage 31: proof play dropped — 2026-12-14 22:43 CET

User decision (2026-12-14 22:43 CET, in chat): drop the final play that waited for SSH and
pinged the AAP VM (old 31-aap-vm-create.yml:222-231). The VM setup of a new
VM already logs in, and stage 40 logs in as its first step.

## Stage 31: resume path dropped — 2026-12-14 22:42 CET

User decision (2026-12-14 22:42 CET, in chat): drop `aap_vm_resume_setup` and its UUID, disk,
MAC and reservation validation (old 31-aap-vm-create.yml:96-100, 147-202,
about 45 lines). It was added by an agent on 2026-12-11 after one failed run;
no explicit user decision for the mechanism was found. Recovery after an
interrupted first run: retire the VM and deploy again with the same version
(same name and address). Not implemented yet.

## AAP VM address rule .100 + XY — 2026-12-14 22:41 CET

User decision (2026-12-14 22:41 CET, in chat): each AAP VM's address is `.100 + XY` of the
internal network, for example v43 -> `<internal network>.143`. Nothing searches for
or stores AAP addresses: stage 31 no longer reads DHCP reservations and
leases, and stages 40 and 52 calculate the address instead of reading the
reservation (`tasks/aap-vm-host-add.yml` goes). Rerun-safe: the same version
gives the same address. Not implemented yet.

## AAP address range .100-.199 — 2026-12-14 20:03 CET

User decision (2026-12-14 20:03 CET, in chat): the AAP VM address range of the internal
network becomes `.100`-`.199` (was `.125`-`.134`, user decision 2026-12-04);
the free block shrinks from `.80`-`.124` to `.80`-`.99`. The other ranges of
the address plan stay (project ranges `.20`-`.79` per the decisions of
2026-12-08 and 2026-12-11, DHCP pool `.200`-`.254`). Checked against the old
documentation and history before the decision. The address rule inside the
range is a separate question.

## CMDB first, then the jobs align — 2026-12-14 19:36 CET

User decision (2026-12-14 19:36 CET, in chat): every intended change starts in `cmdb.yml`;
the jobs then align the live systems. A failed retire leaves a correct CMDB,
and the check job shows the leftovers. Cases: decommission (remove the
hypervisor and its AAPs from the CMDB first, then retire); planned reinstall
with the AAPs coming back and crash (CMDB unchanged; reinstall, then deploy
the AAPs and use cases again from the CMDB); planned reinstall with the AAPs
going away (remove them from the CMDB first). This supersedes the 2026-12-09
rule "retire all instances before the reinstall": the retire removes only
AAPs that the CMDB no longer lists. Stage 30 must move from the counter file
to `cmdb.yml` (pending).

## Three layers: CaC configuration, cmdb.yml, live systems — 2026-12-14 19:34 CET

User decision (2026-12-14 19:34 CET, in chat; `cmdb.yml` is experimental): separate three
layers. CaC configuration (inventory, AAP objects) says how each thing is
configured. `cmdb.yml` in the private repository says what should exist and
where: hypervisors, their AAP instances (vXY) and each AAP's use cases, plus
the counter that automation writes when it assigns a number. It is the single
source of truth for what should exist. Live systems (libvirt, AAP, DNS) show
what exists; a check job compares them with `cmdb.yml`, and deploy and retire
jobs remove the differences. Values the code calculates (for example an
address rule, if approved) are not stored. A crashed hypervisor can be
rebuilt with its AAPs and use cases from `cmdb.yml`. This replaces the
separate counter file and its live list (stage 30 follows). Open: the order
of the CMDB change in a decommission, the address rule, and the effect on the
2026-12-09 rule "retire all before the reinstall".

## Stage 30: counter file as YAML with live versions per hypervisor — 2026-12-14 18:59 CET

User decisions (2026-12-14 18:59 CET, in chat): one live list per hypervisor
(`autodeploy_deployment_instances_live: {hypervisor-a: [41, 42], hypervisor-b: [43]}`), the
file written as YAML data with filters, and the comments kept. No module in
ansible.builtin or community.general edits YAML values (module list checked),
and the file lives in GitHub, so stage 30 uses `from_yaml`, `combine` and
`to_nice_yaml` behind a fixed comment block (`counter_file_comment`).
Imported unchanged from 4a433d7 (`ffa55ec`); changed (`a539ee5`): the play runs
on the hypervisor selected by the launch limit (API calls delegated to
localhost; the host name is the hypervisor key), the two regular expressions
and their format checks are gone, a rerun version must be live on that
hypervisor. Agent choice: the checks "counter >= 1" and "next number not in
the live list" were dropped with the format checks; they only guarded
against manual edits of the file.
Verified: syntax check; the write expression rendered locally against a
sample file for an existing and a new hypervisor. Pending: job template 30
with the launch limit and the CaC repository credential; migration of the
live counter file (old flat list) at the swap.

## Design for more than one hypervisor, each with more than one AAP — 2026-12-14 18:51 CET

User decision (2026-12-14 18:51 CET, in chat): approve the design.
- Inventory: each hypervisor is a host in group `autodeploy_target`; shared
  values on the group, per-hypervisor values (provider server, address, DNS
  label, internal network if different) on the host.
- Each workflow run targets one hypervisor through AAP's native launch limit
  (`ask_limit_on_launch`), passed to every node.
- Stages 10 and 11 run on the selected hypervisor host with each task
  delegated to localhost, so they read that host's values.
- The live list keeps the live list (old option A) and maps version to
  hypervisor, for example `{41: hypervisor-a, 42: hypervisor-a, 43: hypervisor-b}`; a hypervisor
  reinstall retires only its own versions. One counter for all hypervisors.
- The AAP deploy workflow uses the same limit; stage 30 writes the version
  with the hypervisor name. Several AAPs per hypervisor, each with its own VM,
  DNS name, address and vhost; the address rule is decided at stage 31.
Not implemented yet.

## The rewrite supports more than one hypervisor — 2026-12-14 18:45 CET

User decision (2026-12-14 18:45 CET, in chat): the rewrite supports more than one hypervisor.
Found during the stage 30 review: the old live list
(`autodeploy_deployment_instances_live`) does not record the hypervisor of a
version, and the hypervisor workflow starts with "retire all", so the
reinstall of one hypervisor would also retire AAP instances on another. The
counter stays one counter for all hypervisors, because all AAP DNS names are
in one zone. The concrete design (inventory layout, target selection, live
list format) is a separate pending decision.

## Public repository names at the swap confirmed — 2026-12-14 15:36 CET

User confirmation (2026-12-14 15:36 CET, in chat): the public repository moves the same way as
the private one: `aap-autodeploy-configascode` -> `aap-autodeploy-configascode-legacy`,
the replacement runtime takes the name `aap-autodeploy-configascode`. This turns
the agent reading in the previous entry into a user decision.

## Repository names at the swap — 2026-12-14 15:35 CET

The user decided that the old repositories would receive the `-legacy`
suffix and the replacements would take their original names. The old
private repository would become `aap-autodeploy-configascode-secrets-legacy`
and stay private when archived. The new private repository would take
the name `aap-autodeploy-configascode-secrets`. The agent initially inferred
the same rule for the public repository and requested confirmation.
The name, archive and visibility changes were reserved for the switch.

## Collection requirements of the ported stages — 2026-12-14 15:33 CET

User decision (2026-12-14 15:33 CET, in chat): approve `collections/requirements.yml` with the
versions proven in the old repository (necessity 10/10: AAP installs the
collections from it at project sync). Added (`403a266`): community.hrobot 2.8.0,
redhat.rhel_system_roles 1.120.5, ansible.posix 2.2.2, community.general
13.5.0, community.libvirt 2.4.0. Further collections are added with the
stages that use them. No `.gitignore` yet: nothing generates ignorable files.

## Comment headers shortened for the hypervisor rebuild stages — 2026-12-14 12:45 CET

Implements the approved style (point 5) on the other stages. Imported
unchanged from 4a433d7 (`c044993`): stages 14, 20, 21, `hypervisor/01-05, 07, 10`
and the internal network template. Shortened (`d6d9e2e`): headers and inline
comments of stages 10, 11, 13, 14, 21, 22, `hypervisor/01, 03, 04, 07, 09,
10` and `tasks/rocky-mirror-pin.yml`; 141 comment lines removed, 69 added, no
task changed. Stage 21 no longer claims that nginx does not run before the
AAP deployment (follows the nginx start decision).
Verified: YAML parse of all files; `--syntax-check` of all stages except
stage 10 (community.hrobot not installed locally).

## Shorter comment headers; stage 12 as the approved example — 2026-12-14 12:43 CET

User decision (2026-12-14 12:43 CET, in chat): approve review point 5 (necessity 5/10) and
the stage 12 example. Style: each header keeps the purpose, the inputs and
the non-obvious reasons; text that task names already say, history and dates
(kept in this file) and explanations of normal module behaviour go away.
Comments next to unusual tasks stay. Stage 12 imported unchanged from 4a433d7
(`26c6077`), header shortened from 79 to 51 lines (`6fffd67`); no task
changed. Verified: `ansible-playbook --syntax-check`.

## Stage 22: free-space check kept — 2026-12-14 12:39 CET

User decision (2026-12-14 12:39 CET, in chat): keep the free-space check if it runs in less
than 30 seconds. Evidence: Job 5964 — 22 AutoDeploy - Images download
(2026-12-12, all five images missing): the file presence check took 2.1 s;
`df` and the assert are single short tasks (not measured separately). The
check therefore stays; stage 22 imported unchanged from 4a433d7 (`bf8f631`).
Background (review point 4, proposed necessity 4/10): EPEL 9 ships rclone
1.75.2, which writes `<name>.XXXXXX.partial` and renames only on success
(rclone docs, default since 1.63), so a failed download never keeps the final
name; the check's value is an early failure before a long download.

## Web edge: nginx starts in the base setup — 2026-12-14 12:34 CET

User decision (2026-12-14 12:34 CET, in chat): approve review point 6 (necessity 3/10). This
supersedes the 2026-11-18 decision "nginx installed but not started".
Imported unchanged from 4a433d7 (`e16cbc7`): `hypervisor/09-web-edge.yml`, its
templates and the shared dhparams file.
Change (`20f0ff8`): nginx is started and enabled by the web edge stage through
the CaC list `host_web_edge_services`, which must now contain `nginx` (agent
choice: reuse the existing service list instead of a separate task; the
post-reboot check then covers nginx too). The reload handler reloads nginx
directly; the `service_facts` read and its condition are gone.
Why safe: the firewall already opens 80/443; the catch-all server answers
only ACME challenges on 80 and refuses TLS handshakes on 443
(`ssl_reject_handshake`), so it needs no certificate.
Pending when the related parts are ported: add `nginx` to
`host_web_edge_services` in the private CaC; drop the nginx start in stage 51;
update the stage 21 comment that says nginx does not run before the AAP
deployment.
Verified: `ansible-playbook --syntax-check`. Not verified live.

## Stage 11: kept unchanged — 2026-12-14 12:03 CET

User decision (2026-12-14 12:03 CET, in chat): keep stage 11 (host DNS publish) unchanged
(necessity of change 1/10). Imported unchanged from 4a433d7 (`4f2350f`).
Reasons: no maintained collection has a GoDaddy module, so
`ansible.builtin.uri` is correct; read-then-write-if-different reports
"changed" correctly; the public DNS wait is needed because later stages
connect by name; names are never deleted (user decision 2026-11-17).
User instruction: do not bring up stages without a proposed change.

## Stage 10: repeated host key and server checks dropped — 2026-12-14 12:02 CET

User decision (2026-12-14 12:02 CET, in chat): approve review point 3 (necessity 4/10), on the
condition that the host key is still checked, in one check. Stage 10 was
imported unchanged from aap-autodeploy-configascode 4a433d7 (`a152252`).
Change (`5147962`): removed the final assert that repeated the `until`
comparison of the presented and provider-reported host keys word for word,
and the two provider-check lines "exactly one server" and "same server
number". Kept: the single host key comparison (until, 20 x 15 s; an
exhausted until fails the task), the address, ready and not-cancelled checks,
the survey confirmations and the protected-address exclusion.
Verified: YAML parse. Not verified: `--syntax-check` (community.hrobot is not
installed locally) and a live reinstall.

## Stage 13: repeated entry check and mirror pin import dropped — 2026-12-14 11:08 CET

User decision (2026-12-14 11:08 CET, in chat): approve review point 2 (necessity 4/10).
Change (`fae5847`): removed the entry assert (Rocky/RHEL 9 on x86_64) and the
second import of `tasks/rocky-mirror-pin.yml`. Why: convert2rhel checks the
source system itself and stops on unsupported systems; stage 12 already
writes the pinned repository files, which stay on disk, and stage 13 always
runs after stage 12 (only stage 12 creates its login account). The end of the
play on a host that already runs RHEL stays (rerun safety).
Verified: `ansible-playbook --syntax-check`.

## Stage 13: convert2rhel kernel currency override dropped — 2026-12-14 11:05 CET

User decision (2026-12-14 11:05 CET, in chat): approve review point 1 of the hypervisor rebuild
chain (necessity 6/10). Stage 13 and the mirror pin task were imported
unchanged from aap-autodeploy-configascode 4a433d7 (`2495e8d`), then the change
was made separately (`22dee21`).

Change: `/etc/convert2rhel.ini` no longer sets
`[inhibitor_overrides] skip_kernel_currency_check = true`.
Why: the override (user decision 2026-12-03) worked around a stale Rocky
mirror that the mirrorlist put first. The pinned mirror (user decision
2026-12-08) removed that cause; the update and convert2rhel's latest-kernel
check now read the same repositories. It also re-enables Red Hat's check.
Verified: `ansible-playbook --syntax-check`. Not verified: a live conversion
without the override (next hypervisor rebuild). If convert2rhel stops at
IS_LOADED_KERNEL_LATEST again, revisit this decision.

## TRA-dev focused validation — 2026-12-17 CET

The existing shared-job checks and one-guest CCNG boundary check passed across
19 host recaps; the profile regression cases and additive Hub test passed.
The real project loader test passed 19 OK after correction of a shared Vault
variable export ordering issue. Its initial synthetic fixture omitted a
catalog label and was decrypted by copy's default; the fixture now supplies
the label and explicitly preserves ciphertext. No protected data was used.
The private actual CaC render and prerequisite/Hub contract check passed
50 OK. Existing strict production lint passed the changed public content
offline with saved collections; the normal dependency resolver could not
retrieve the pinned certified controller collection, so no installation was
performed. Local Cryptography dependency warnings remain visible.

This is focused source validation, not a formal review, live VM acceptance
or a successful CCNG deployment. The protected profile mismatch remains held.

## Read primary deployment progress and preserve the current CMDB — 2026-12-17 CET

The outer acceptance job waits for another controller. Version 1.18.1 uses
the existing Controller lookup with the same protected inputs for one bounded
metadata read. It avoids exporting a token or repeating any deployment. The
local syntax check, strict lint and guard tests passed with two expected
rejections. Live verification is pending.

The user chose one VM map per hypervisor instead of separate maps. This
requires migration and keeps AAP roles, use cases and the global counter.
Inventory remains separate. The active acceptance test reads the old schema,
so this decision does not change data or consumers in this patch.

## Skip nested node reads for leaves — 2026-12-17 CET

Implementation c64ff00 reported root and allocation metadata but stopped at
the nested include. A synthetic node reproduced an undefined nested page.
Ansible expands the loop before evaluating the block condition. Version
1.18.2 includes the nested task file only for a workflow. The
workflow path still requires a complete page. Root and nested loops use
distinct variables. A conditional loop alone failed locally because the
child variable was undefined. The separate include passed the regression.

Progress check implementation `a6790814861d373c5ceb0846ebae86524cb1a0c5`
passed nine local checks with two expected refusals. The first subsequent
source check still used the cached previous revision. After verifying the
project refresh, the deployed reader reported the running workflow, finished
jobs, current installation task timestamp and an unlaunched Base node.
Nested workflow traversal and full deployment remain unverified at this point.

## Integrate VM registration and retirement — 2026-12-17 CET

The user chose one VM map per hypervisor to track both AAP and generic
guests independently of inventory. Add a kind to distinguish AAP records
from generic guests. Preserve AAP reservation and retirement timing.
Register generic guests only after identity checks and remove them after
verified cleanup. Matching the complete MAC set avoids relying on the
current disk path, which can change with a snapshot. Reuse the repository
credential and existing GitHub Contents writes with the current blob SHA.
There is no new inventory or credential source. Live migration and validation
remain pending until the existing deployment and its old readers finish.

Local checks covered registration, repeat runs, retirement, mixed owners,
external disk overlays and invalid assignments. The generic CMDB fixture
passed 125 checks with eleven expected refusals. The allocator and assignment
fixtures verified kind and owner guards. Separate Linux appliances remain
outside VM creation and retain hypervisor-only retirement. Focused offline
lint passed. The isolated branch is for review before the data migration.

VM registration, retirement and AAP consumer changes are in commit
`d09969909de6ebb317f70a8dbad974515382719b`. Publication on the isolated branch
does not change main, controller templates or live data.

## Permit the selected AAP installer VM in a guarded rebuild limit — 2026-12-20 CET

The user approved the production hypervisor rebuild and its AAP v50 deployment. The AAP
installer must run on both the selected hypervisor and the new installer VM.
Version 1.32.0 permits that pair in the rebuild guard. It still requires one
selected hypervisor and rejects a different or additional hypervisor. This is
the smallest change that permits the AAP installer without weakening the peer
protection.

Implemented in commit `75c804dc0fc1ba1d4ccca3c23cdb7a83bbd87abf`.
Live verification began with Job 191 — 52 AutoDeploy - AAP install. The job
completed successfully; the separate Base configuration workflow remains in
progress.
