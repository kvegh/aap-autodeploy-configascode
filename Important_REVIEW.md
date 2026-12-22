# Important review: overengineering and unnecessary content

- Date: 2026-12-17, about 23:20 CET.
- Scope: this repository at commit `f245e11` and its private configuration
  repository at the same time. Later commits are not included.
- Method: four read-only review agents, one for each area. Main-chat spot checks
  are marked ✔. All other evidence comes from file reads by the agents.
- Filter: only major findings with a necessity-to-change rating above 4 on a
  1–10 scale. Small inaccuracies and fine-grained details are out of scope.
- Update 2026-12-20 CET: findings 20, 22 and 23 are implemented (runtime
  1.34.0, private 1.38.1, user approval 2026-12-20). The other findings
  remain open.
- Update 2026-12-20 CET: findings 1 and 2 are implemented (runtime 1.35.0,
  user approval of simplification 2a).
- Update 2026-12-20 CET: finding 7 is implemented (runtime 1.36.0).
- Update 2026-12-21 CET: findings 4, 5 and 9 are resolved by deletion (runtime
  1.44.0): no current job used that code after the old source AAP was removed.
- Update 2026-12-20 CET: finding 13 is implemented (runtime 1.39.0, private
  1.42.0): TRA-dev values moved to the shared secrets.
- Update 2026-12-20 CET: finding 6 is implemented for the connection data
  (runtime 1.37.0, private 1.39.0, user approval 2026-12-20). The Define new
  VM re-check in the profile task remains.
- Update 2026-12-20 CET: finding 8 is implemented (runtime 1.41.0,
  private 1.41.0, user approval 2026-12-20). `containers.podman` is one
  entry in `collections/requirements.yml`; the raw Hub API code and the
  job-local download are removed.
- Update 2026-12-20 CET: finding 13 is approved (2026-12-20) but blocked.
  The CaC reads `tra_profile.*` from the whole-file encrypted
  `credentials/tra-dev.yml`, whose keys are not `vaulted_*`. Moving them
  to the general mechanism needs the decrypted profile. The TRA-dev profile
  block in `usecase-project.yml` and the Codex binding check remain.
- Update 2026-12-21 CET: finding 3 is implemented (runtime 1.53.0): the
  cold snapshot is shutdown, atomic disk-only snapshot and start; a
  successful installer retry no longer blocks it.
- Update 2026-12-21 CET: finding 12 is implemented (runtime 1.54.0): the
  deployed Base check reads its expectations from the CaC facts; stage 70
  keeps running it.
- Update 2026-12-21 CET: finding 11 is implemented (runtime 1.55.0): Define
  new VM commits the definition only; Deploy defined VMs imports it.
- Update 2026-12-21 CET: finding 14 is implemented (runtime 1.56.0): the
  survey updater applies the survey with `job_template` only; the verify
  file is deleted.
- Update 2026-12-21 CET: finding 16 is implemented (runtime 1.57.0): the
  DNS publication check has two inline conditions.
- Update 2026-12-21 CET: finding 26 is implemented (runtime 1.57.1): the
  unused `windows_vm_created` fact and group are removed.
- Update 2026-12-21 CET: finding 17 is implemented (runtime 1.58.0,
  private 1.51.0): the VM image catalog is in the private group_vars.
- Update 2026-12-21 CET: finding 25 is implemented except
  `aap_hypervisor_ssh_public_keys` (private 1.52.0): its removal needs an
  approved re-encryption of the private access file.
- Update 2026-12-21 CET: finding 15 is implemented (runtime 1.59.0, user
  decision): stage 21 keeps only the port-22-closed and root-refused checks.
- Update 2026-12-21 CET: finding 10 is implemented (runtime 1.60.0,
  private 1.53.0, user decision "one snapshot switch is enough"):
  `aap_checkpoint_before_base` alone requests the snapshot, the resume mode
  is removed and the rebuild inventory check no longer runs in stage 52.
- Update 2026-12-21 CET: finding 21 is rejected by the user: each repository
  keeps full entries for its own impacts.
- Update 2026-12-21 CET: finding 25 is complete: `aap_hypervisor_ssh_public_keys`
  is removed (runtime 1.61.0, private 1.54.0).
- Status at review time: findings only. No change is approved or implemented. Findings 10, 15
  and 21 need a user decision before any change.

Total: about 6,000–7,000 removable lines of about 20,000 in both repositories.
The line counts overlap in places, because tests are counted with their guard
code and again in finding 22.

Most findings come from three causes:

- **Duplicate checks:** the code asserts the same condition in many places, and
  also re-checks what modules or AAP already guarantee.
- **Tests that mirror the guards:** offline tests check the guard code itself,
  so they grow with it.
- **Diary-style documentation:** both READMEs read like run logs.

## Code

Runtime 2.0.0 (2026-12-22) removed the whole TRA-dev path. Findings 1, 2,
6, 7, 8 and 13 are resolved by that removal.

| # | Rating | Finding | Evidence | Simplest change | Lines |
|---|---|---|---|---|---|
| 1 | 9 | The TRA-dev "CaC align" job is a one-off data migration kept as a permanent job. The decision history says it already ran and a repeat makes no change. | `tra-dev-cac-align.yml`, 3 `tra-dev-align-*` tasks, its test, the private staging copy | Delete. Make future edits with `ansible-vault edit` | ~540 |
| 2 | 8 | The TRA-dev preflight is a second copy of the profile validator. It was built to debug one profile that is now fixed. | `tra-dev-preflight.yml`, `tra-dev-compatibility.yml`, `tra-dev-failure.yml`, 229-line test | Delete. `tra-dev-profile.yml` already fails with clear messages | ~500 |
| 3 | 8 | The cold snapshot has about 20 asserts before and after it, and the admin login runs twice. ✔ The code allows one installer retry (`52-aap-install.yml:185`), then asserts `attempts == 1` (`:293`). A successful retry still blocks the snapshot. | `aap-cold-snapshot.yml` (128), `aap-snapshot-check.yml`, `aap-admin-login.yml`, its test | Shutdown → `snapshot-create-as --disk-only --atomic` → start in `always` | ~200 |
| 4 | 8 | ✔ The "test retirement" mode is never enabled by any template or variable. | `instance-retire.yml:78-95,155-158,234-238`, `retire-ownership/dns-check/dns-record.yml`, its test | Delete the flag, the 3 task files and the test | ~190 |
| 5 | 7 | A separate retirement DNS review job copies the delete filter instead of sharing it. Its survey choices name instances that no longer exist. | `aap-retirement-dns-plan.yml` with its task and test, the private staging template and test | Put an owner-IP condition into the delete loop at `instance-retire.yml:188-191` | ~280 |
| 6 | 7 | The TRA-dev profile copies the hypervisor user, port and keys from the inventory, asserts that they are equal, then runs the Define new VM checks again. This copied data is also the root cause of findings 1, 2 and 7. | `tra-dev-profile.yml:142-279` | Keep only guest values in the profile. Get the connection data from the inventory | ~200 |
| 7 | 7 | TRA-dev re-checks the full configuration of 3 Base job templates: flags, survey and image list. | `tra-dev-job-check.yml:42-138`, `tra-dev-jobs.yml`, its test | Launch by name. Keep only the assert `survey min==1` (`:114`) | ~230 |
| 8 | 7 | Podman collection delivery uses the raw Pulp API with compare-and-swap (CAS) and task polling, plus a second download. This mechanism was an earlier agent choice. | `tra-dev-hub*.yml`, `tra-dev-setup.yml:34-99`, its test | Declare the pin in the use-case CaC, or use one `ansible-galaxy collection install` in the guest job | ~250 |
| 9 | 7 | The primary/secondary acceptance is a playbook that launches 4 jobs and runs its guards twice. ✔ Its `set_stats` output has no consumer. | `test-primary-secondary.yml`, `primary-secondary-*.yml`, its test | One 4-node workflow template in the private CaC | ~300 |
| 10 | 7 | Three launch flags (rebuild, resume, checkpoint) switch overlapping asserts across 4 stages and VM deploy. | `rebuild-inventory.yml`, `aap-config-target.yml`, `52-aap-install.yml:44-114`, `30-deployment-version-assign.yml:94-102` | Assert once where the guest is created. Whether one checkpoint flag is enough needs a user decision | ~240 |
| 11 | 7 | Define new VM re-checks the AAP inventory source and project settings, then reads the imported host back after the sync. | `vm-define.yml:36-90`, `vm-inventory-source.yml`, `vm-inventory-sync.yml`, `vm-definition.yml:55-65,88-104`, its test | Use `hostvars` for conflict checks. Let sync-on-launch import the file | ~120 + test |
| 12 | 6 | Stage 70 runs the deployed-Base check as a permanent production gate. The check hard-codes CaC names in public code. | `70-aap-base-content-config.yml:205-212`, `tests/tasks/check-deployed-base.yml` | Keep it as a separate functional test (the rules require functional tests). Read the expected names from the CaC | ~200 |
| 13 | 6 | The generic use-case deployer contains special cases for TRA-dev. | `usecase-project.yml:87-131`, `usecase-apply.yml:201-203` | Keep the deployer data-driven. Most of this goes away with findings 1–8 | ~50 |
| 14 | 6 | The survey updater re-checks what `job_template` guarantees after it applies the change. | `usecase-survey-verify.yml`, `usecase-survey-update.yml:41-72` | Delete the verify file | ~50 |
| 15 | 5 | Stage 21 re-checks persistent settings after the reboot. Its header says this check once found a service start race. | `21-hypervisor-reboot-verify.yml:50-129` | User decision. Keep the port-22-closed and root-refused checks | ~60 |
| 16 | 5 | The DNS publication check uses 9 conditions, but the query already filters by type and name. | `dns-publication-target.yml`, its test | `not records or records[0].data == ip` | ~50 |
| 17 | 5 | The VM image catalog is configuration inside public code. | `vm-definition.yml:17-29` | Move it to the private `group_vars` | ~13 |

## Documentation, tests and configuration

| # | Rating | Finding | Evidence | Simplest change | Lines |
|---|---|---|---|---|---|
| 18 | 8 | The private README is a run diary with job IDs, timestamps and hashes. It contradicts itself about the current instance and repeats 78 lines of the public README. | private `README.md`, run sections | About 100 lines: directory purposes and source jobs | ~700 |
| 19 | 8 | The public README is a status log with test counts and plans. It gives the Base template count as five, six and seven. It also contains environment details. | `README.md:8-160,880-962` at `f245e11` | Keep purpose, design, data layout, entry points and how to run the tests | ~600 |
| 20 | 7 | The tests in the private repository only repeat the configuration as asserts. They are also code inside the configuration repository. | private `tests/` (12 files) | Delete | ~1,150 |
| 21 | 7 | ✔ 42 decision sections are identical in both decision histories. The rules say to record cross-repository decisions in every affected repository; a short entry with a pointer may satisfy that rule. | both `design_decisions_history.md` | User decision: full entry in the owning repository, pointer in the other | ~470 |
| 22 | 6 | The public tests are mostly offline tests of guard logic. Only the deployed-Base and empty-launch checks test deployed function. | `tests/` (18 of 19 files) | Delete together with the guards they test (findings 1–11) | ~1,200 |
| 23 | 6 | The private `source-staging/` directory held separate copies of the use-case definitions with a temporary suffix. Only the private tests read them at review time. | private `source-staging/` (5 files at review time) | Original proposal to delete at the swap. The switch retained the files with updated names. | ~420 |
| 24 | 6 | TODO is duplicated in both repositories and repeated in both READMEs. | both `TODO.md` | One TODO, or Beads only | ~35 |
| 25 | 5 | Unused secrets and variables: credential files of retired AAP instances, GitHub tokens for repositories not yet ported, `aap_hypervisor_ssh_public_keys`, repeated `ask_*: false` defaults. | private `credentials/`, `group_vars/all/aap_vm.yml:4-7` | Remove now. Add back when a use case is ported | ~85 |
| 26 | 5 | The `windows_vm_created` group and fact have no consumer. | `roles/windows_vm/tasks/main.yml:88-96` | Remove | ~8 |

## Areas found lean

Stages 10–14, 22, 40, 51 and 60; the hypervisor roles and templates; VM deploy,
shutdown and retire; the use-case deploy core; and the private inventory layout.
