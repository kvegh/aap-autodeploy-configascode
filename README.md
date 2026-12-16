# AAP AutoDeploy, Configuration as Code (lean rewrite)

Version **1.1.0** is in development. We are porting AutoDeploy stage by
stage. Environment-specific configuration lives in the private companion
repository `aap-autodeploy-configascode-next-secrets`. Decisions and their
reasons: [design_decisions_history.md](design_decisions_history.md).

## What AutoDeploy provides

The agreed design has two parts.

1. **Install AAP.** If needed, prepare the hypervisor, VM and operating
   system independently of AAP. Run the AAP installer with its inventory,
   attach the subscription and complete all required setup outside AAP.
   Examples include DNS, certificates, a reverse proxy and firewall rules.
2. **Configure a running AAP.** With administrator access, apply the desired
   platform settings and content as configuration as code (CaC). This step
   also works for an existing installation.

### What each new AAP must receive

**Base** includes the shared VM deployment job templates and the
**Deploy AAP UseCases** job template. Each managed AAP must be able to
deploy selected AAP use cases to itself or any other managed AAP.

**AAP AutoDeploy** is an optional use case. Deploy it on an AAP that
needs to install another AAP. It adds the job templates for hypervisor
setup, AAP installation and AAP configuration. It uses the shared Base
job template to create the AAP VM.

### Use case project structure

Each use case defines only the stages it needs. All three are optional.

1. **Infrastructure** covers resources outside AAP, such as additional VMs
   and nginx virtual hosts.
2. **AAP configuration** covers platform settings the use case needs.
3. **AAP content** covers objects such as inventories and job templates.

Each project declares its own Ansible collection requirements in its
repository.

The **source AAP** is where the operator launches **Deploy AAP UseCases**.
The source and target can be the same AAP.

One generic **Deploy AAP UseCases** job template on the source processes
the selected catalog entries in order for one target. Each use case
supplies its own CaC. The source needs no deployment workflow per project.
Skip stages the project omits. Stop at the first failure.

For a use case with an infrastructure stage, follow these steps.

1. Apply the project's CaC on the **target AAP** to create the template
   and the resources it needs. Each project can use a job template or
   a workflow job template. In either case, the required name is
   `Deploy External Prerequirements: $project_label`. Replace
   `$project_label` with the project's label. Each project chooses its
   own playbook filenames.
2. The source launches the template on the target for the selected
   instance (`vXY`). The target runs the job or workflow.
3. Wait for the job or workflow to succeed before applying the remaining
   AAP configuration and content. Stop on failure.

On each deployment, **Deploy AAP UseCases** must immediately apply the
enabled or disabled state declared in the project's CaC for each schedule
and rulebook activation. An enabled schedule or rulebook activation can
start jobs automatically when its conditions are met.

For example, deploying the Assistant Team use case creates its AAP objects.
Run its installation jobs separately to install the application.

The current rewrite excludes automatic checks for conflicting AAP
settings across use cases. If two use cases set different values for
the same setting, a later deployment can overwrite the earlier value.

The **Deploy AAP UseCases** form must show every implemented and reviewed
use case in the catalog. Choose one target AAP and one or more use cases.
Only the selected use cases apply. An empty list launches nothing.

The proposed CMDB catalog lists each use case's repositories and labels.
Public repositories need no token. For a repository that requires a token,
the catalog would reference a secret in Ansible Vault. The catalog and
the selection form are pending implementation.

For each AAP, the `usecases` list in `cmdb_state.yml` records which use
cases belong on it. After a rebuild, apply the base configuration first,
then redeploy the assigned use cases. Check the job results to confirm
success. The rewrite keeps no other use case state.

### Use case launcher

[`playbooks/usecase-deploy.yml`](playbooks/usecase-deploy.yml) takes a list
(`usecase_names`), a target (`usecase_target_aap`) and a workflow prefix
(`usecase_workflow_prefix`). It calls each workflow named `<prefix> <use case>`
on the launching AAP and passes the same target to each one. It waits for
each result and stops on failure. This requires ansible-core 2.18 or later.

This launcher still expects a workflow per use case on the source AAP.
It does not yet prepare and launch the infrastructure template on the target.

Application installation remains a separate action. The launcher cannot
restrict what a child workflow does. The generic job template, target
authentication and live tests are pending. The launcher does not
write to the CMDB.

### Generic deployment tasks under development

The existing launcher does not call these tasks yet.

- [Plan assignments](playbooks/tasks/usecase-assign.yml) checks the selected
  catalog keys and finds one target in the CMDB. It builds the desired
  assignment list in memory. It preserves existing assignments on retries.
- [Run external prerequisites](playbooks/tasks/usecase-prerequisites.yml)
  requires exactly one matching job or workflow in the project's prerequisite
  CaC. The template must accept `deployment_version` through an enabled survey
  or allow extra variables at launch. The task passes the target version
  and waits for success. The caller must supply the target URL and token.

Run the offline checks from the repository root with ansible-core and
`ansible.controller` installed. The examples need no credentials.

```sh
ansible-playbook -i localhost, --check tests/check-usecase-assign.yml
ansible-playbook -i localhost, --check tests/check-usecase-prerequisites.yml
```

Both commands must exit with zero and report `failed=0`. The second check
expects five rejected inputs (`rescued=5`). Both checks passed with
ansible-core 2.20.12 and ansible.controller 4.8.11. Check mode skips launches.

The catalog path for prerequisite CaC is still open. The generic job must
load the selected project, save assignments, apply each declared CaC stage
and provide the target login. End-to-end deployment remains unverified.

## Deployment version counter (stage 30)

Each AAP instance has a deployment version `vXY`, for example `v43`, and the
VM name `aap<AAP version>-vXY`, for example `aap27-v43`. Its public DNS names
contain the version, for example `aap27.v43.<zone>`.

- **Purpose:** a version number is never used twice. The retire deletes a
  VM and its DNS names, so only the counter shows which numbers are used.
- **File:** `cmdb_state.yml` in the private repository (see Data layout).
  One counter (`autodeploy_deployment_counter_next`) serves all hypervisors,
  because all AAP DNS names are in one zone.
- **New deployment:** stage 30 runs on the hypervisor selected by the AAP
  launch limit. It takes the next number, adds the AAP VM to that
  hypervisor's `aap_vms` with the role `guest` and no use cases, increments
  the counter and writes the file back through the GitHub contents API. The
  file is changed as YAML data (`from_yaml`, `combine`, `to_nice_yaml`) and
  written with a fixed comment block.
- **New run of a failed deployment:** give the version at launch
  (`deployment_version`, for example `v43`). Its AAP VM must be in
  `cmdb_state.yml` on the selected hypervisor. The file does not change.
- **Limits:** two digits (`v01` to `v99`). Never reset or lower the counter:
  a lower number would reuse old DNS names.
- **Retire:** the instance retire removes the AAP VM from `cmdb_state.yml`
  (not ported yet).

## Data layout of the private repository

The private companion repository has three parts. Values that the code
calculates (for example `vm_address`) are not stored.

| Part | Leads on | Written by | Encryption |
| --- | --- | --- | --- |
| `inventory/` | how an existing thing is configured | people | none (no secrets) |
| `credentials/` | secret values, delivered as AAP credentials | people; stage 60 for new AAP tokens | inline Ansible Vault (vault ID `cac`) |
| `cmdb_state.yml` | what should exist | people; stage 30 for the counter and new AAPs | none (not a secret store) |

**Inventory** (CoP rule 7.3): `inventory/inventory.yml` lists hosts and groups
only. Group `hypervisors` holds the hypervisors, group `aap_vms` the AAP VMs,
group `vms` (children `rhel_vms`, `windows_vms`, `linux_vms`) the VMs of the
generic VM jobs (see below).
Variables are in `inventory/group_vars/<group>/` and
`inventory/host_vars/<host>/`, files named after the stage or role that reads
them.

**Credentials:** `credentials/all_creds.yml` holds shared secrets,
`credentials/<host>-creds.yml` the secrets of one host. Variable names follow
the CoP filetree export: `vaulted_controller_credentials_<credential>_<input>`,
for example `vaulted_controller_credentials_hetzner_robot_password`. A host
file prefixes its variables with the host name, so that several host files
can be loaded together, for example
`vaulted_aap27_v43_controller_credentials_aap_api_oauth_token`.

**CMDB state** (`cmdb_state.yml`):

```yaml
autodeploy_deployment_counter_next: 44
hypervisors:
  ahv:
    aap_vms:
      aap27-v41:
        roles:
          - primary
        usecases:
          - autodeploy
          - aiops
      aap27-v42:
        roles:
          - guest
        usecases:
          - windows_patching
```

The AAP key is its VM name, the same as its inventory host name. `roles` is a
list (today `primary` or `guest`), so further roles can be added. The version
comes from the name. The file is written in block style (`to_nice_yaml`).

**Use-case credentials:** each use-case repository lists the AAP credentials
its jobs need in `needed_shared_creds.yml`:

```yaml
needed_shared_creds:
  - AutoDeploy - Hypervisor SSH
```

A use-case removal removes a credential only if no other use case on the same
AAP (per `cmdb_state.yml`) lists it. Base credentials (hypervisor SSH, GitHub
tokens, Red Hat subscription) are never removed by a use-case removal.

## Generic VM jobs

All VMs are hosts in the private CaC inventory, in the group of their OS
(`rhel_vms`, `windows_vms`, `linux_vms`; the group sets `vm_os` and the
connection). Each VM's host_vars:

```yaml
vm_hypervisor: ahv            # inventory host of its hypervisor
vm:                           # role entry of rhel_vm or windows_vm, without name
  mac: '52:54:00:00:00:80'
  ip: 192.168.42.80
  vcpus: 2
  memory_mib: 4096
  disk_size: 20G
```

| Playbook | Runs on | Input | Does |
| --- | --- | --- | --- |
| `vm-deploy.yml` | all `hypervisors`, no limit | none | creates every VM of the inventory that its hypervisor does not have yet (roles `rhel_vm`, `windows_vm`) |
| `vm-setup-rhel.yml` | the named VMs | `vm_names` | registers, grows and updates new RHEL VMs (after an inventory sync) |
| `vm-shutdown.yml` | the named VMs, delegated to their hypervisor | `vm_names` | shuts down: guest, ACPI, power off (role `libvirt_vm`) |
| `vm-retire.yml` | the named VMs, delegated to their hypervisor | `vm_names` | unregisters RHEL guests, removes VM, files by name, DHCP entries (role `libvirt_vm`) |

The flow: a job writes the VM into the CaC inventory, the inventory source
syncs, `vm-deploy.yml` creates it, then the OS job configures it as an
existing inventory host. Removing the definition from the CaC belongs to the
test VM order workflow (not implemented yet).

## OS login credentials

Each row represents two separate AAP credentials. Use the Machine credential
for the primary login and the corresponding `Custom_OS_Cred` when a job
needs that identity as its second login. Both include the username.

| Login | Username | Secret source for both credentials |
| --- | --- | --- |
| Linux | Linux automation account | `vaulted_linux_login` (SSH private key) |
| Local Windows | `Administrator` | `vaulted_windows_login` (password) |
| Active Directory | `<domain>\Administrator` | `vaulted_windows_login` (same password) |

The generic VM jobs use the local Windows login. An AAP use case supplies
the Active Directory pair. The current Windows custom type supplies only
the password. The complete model is pending implementation and live testing.

## Rewrite plan and status

State 2026-12-16. Details and reasons: [design_decisions_history.md](design_decisions_history.md).
Nothing below is live-tested.

Done (ported, reviewed, syntax check and ansible-lint clean): hypervisor
stages 10-22, stages 30, 40, 51, 52, 60, 70, the generic VM jobs and the
instance retire.

Open steps (the step numbers are the ones the history uses):
3. AAP credentials. Decided: jobs get secrets only through AAP credentials;
   values that belong together stay in one credential; installer secrets get
   one credential per value (granularity still open: separate credentials or
   fields); every secret name starts with `vaulted_`. Pending work includes
   the [OS login pairs](#os-login-credentials) and the CaC repository,
   Vault, AAP API, registry, Galaxy and installer credentials.
4. Job templates and workflows in the private repository: inventory sync
   after stage 30, VM jobs with a required `vm_names` survey, instance retire
   with inventory update on launch.
5. Test VM order playbook and workflow.
- [Deploy AAP UseCases](#what-autodeploy-provides) belongs to the base
  configuration. Stage 70 expects its CaC tree. The launcher is in place.
  The use case deployment playbook and job template are pending.
6. Bootstrap port (`configure-aap-from-scratch.yml`): purpose and flow decided
   2026-12-16; port open.
7. Use-case alignment: aiops and sniper move to the inventory model.
8. Functional tests and docs (TLDR); which tests stay is open.
9. Swap of the repository names and end-to-end test.

The user set use case deployment as the current priority on 2026-12-16.
Other work remains separate.
