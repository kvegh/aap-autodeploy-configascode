# AAP AutoDeploy, Configuration as Code

AutoDeploy installs Red Hat Ansible Automation Platform (AAP) on prepared
hypervisors and configures each AAP as configuration as code (CaC).

**Current version: 2.13.1** (file `VERSION`). Use it with private
AutoDeploy CaC 1.79.0 or later.

- Decisions, reasons and past verification results:
  [design_decisions_history.md](design_decisions_history.md).
- Future work: [TODO.md](TODO.md).
- Open overengineering review findings: [Important_REVIEW.md](Important_REVIEW.md).
- Earlier, longer versions of this README (per-version notes, run logs) are
  in the Git history of `README.md`.

## Purpose

- Rebuild a hypervisor, install a new AAP on it and configure that AAP
  without manual steps.
- Give every managed AAP the same **Base** content: shared VM jobs, DNS and
  HTTPS publication and retirement jobs, shared agent credentials and a
  generic use-case deployer.
- Let each managed AAP deploy selected use cases to itself or to another
  managed AAP.

## Quick start

1. Check out both `main` branches in sibling directories:
   `aap-autodeploy-configascode` (this runtime, public) and
   `aap-autodeploy-configascode-secrets` (private configuration).
   Keep archived checkouts in other directories.
2. If no AAP exists yet, create a bootstrap AAP from the command line. See
   [Set up the first AAP from scratch](#set-up-the-first-aap-from-scratch).
3. On a managed AAP, run **AutoDeploy - Rebuild through Base** (erases a
   hypervisor) or **AutoDeploy - Deploy AAP VM through Base** (uses a
   prepared hypervisor). See [Deploy, configure and retire an AAP](#deploy-configure-and-retire-an-aap).
4. Deploy use cases with **Deploy defined UseCases to AAP**; remove one
   from an AAP with **Retire AAP UseCases**.
5. Run the [functional tests](#functional-tests).

Use the paired runtime and private configuration versions together. After
an update, refresh the projects, the inventory and the affected Base jobs on
each controller before the next deployment or retirement.

## Design overview

### What AutoDeploy provides

The design has two parts.

1. **Install AAP.** Prepare the hypervisor, VM and operating system
   independently of AAP. Run the AAP installer, attach the subscription and
   complete the setup outside AAP: DNS, certificates, reverse proxy and
   firewall.
2. **Configure a running AAP.** With administrator access, apply platform
   settings and content as CaC. This also works for an existing installation.

Each new AAP receives **Base**:

- the seven shared VM job templates (**Define new VM**, **Deploy defined
  VMs**, **Configure RHEL OS**, **Configure Windows OS**, **Record Windows KB**, **Shutdown VMs**,
  **Resize VM (cold)**, **Retire VMs**);
- **Deploy defined UseCases to AAP**, its removal path **Retire AAP
  UseCases**, and **Update Deployable AAP UseCase Catalog**;
- **Publish DNS A record** and **Publish HTTPS reverse proxy**, and their
  removal paths **Retire DNS A record** and **Retire HTTPS reverse proxy**;
- the shared OS login credentials, the agent credentials **AutoDeploy -
  Codex login pool** and **AutoDeploy - Claude Vertex AI** (see
  [Shared agent credentials](#shared-agent-credentials)), and the
  **AutoDeploy** inventory with its Git source.

Base contains only generic infrastructure. It has no special case for a use
case or a VM name.

**AAP AutoDeploy** (`aap_autodeploy`) is an optional use case. Deploy it on
an AAP that must install other AAPs. It adds the hypervisor, installation
and configuration job templates and uses the shared Base VM job to create
the AAP VM.

**TRA** (`tra`) is a separate use case in
[kvegh/ai-dev-environment](https://github.com/kvegh/ai-dev-environment). It
creates agent VMs (TRAs, `tra-<flavour>-vXY`) with the Base VM jobs. The
former TRA-dev path of this repository was removed in 2.0.0. See
[Use-case deploy order](#use-case-deploy-order).

### Key design rules

- **CMDB.** `cmdb_state.yml` in the private repository records what must
  exist: one `vms` map per hypervisor, the deployment counter, the use-case
  catalog and the use cases assigned to each AAP. Jobs write it through the
  GitHub API with a revision check, so a concurrent edit stops the write.
  It is a record, not an allocator. Central MAC, IP and hostname management
  is deferred.
- **Inventory.** The private Git inventory says how existing things are
  configured. It is also the VM catalog.
- **Secrets.** Jobs receive secrets through AAP credentials. Secret
  variables start with `vaulted_` and are inline Vault encrypted in the
  private repository.
- **Use cases.** One generic deployer applies each use case's own CaC, and
  one generic retire job removes it again. Neither has a special case for a
  use case.
- **VM ownership.** Base owns generic VM provisioning. Use cases reuse the
  Base VM jobs; they do not provision VMs themselves.
- **Content order.** Certified or validated collections first, then
  community collections, then direct API calls. The direct API calls in this
  project fill documented gaps: GoDaddy v3 DNS records, GitHub commits with a
  branch revision check, label association on inventories
  (`ansible.controller` 4.8.11 has no label parameter) and the Skopeo image
  transfer.

### Ownership labels

- Base job templates, workflows, schedules and both inventories carry
  `aap_base`. The optional AutoDeploy entry keeps `aap_autodeploy`.
- Use-case objects carry their own labels (for example `tra`, `ccng`).
  Shared Base jobs keep `aap_base` when a use case calls them.
- SCM projects, credentials and execution environments have no editable
  labels in this Controller version. Historical job records are not
  relabeled. The deployed Base check verifies `aap_base`.

### Logging during development

Every task and play that handles secrets uses
`no_log: "{{ autodeploy_no_log | default(false) }}"`. The configuration
collection's `aap_configuration_secure_logging` uses the same switch.
During development the default is `false`, so AAP shows all output,
including secrets (user decision 2026-12-20). For production, set
`autodeploy_no_log: true` once as an extra variable on the job templates or
in the private inventory.

### Provider identity safety

- **10 AutoDeploy - Provider reinstall** stops unless the selected inventory
  host, its Hetzner server number and public IPv4 address in the private
  CMDB, and the Hetzner Robot response all match. It also requires three
  survey confirmations. The guard checks the one selected play host and its
  launch limit.
- **00 AutoDeploy - Provider server list** is read-only. It reports Hetzner
  server numbers and primary IPv4 addresses. Use it to find a missing CMDB
  record.

## Repository layout

### This repository (public runtime)

| Path | Content |
| --- | --- |
| `playbooks/00-*.yml` … `80-*.yml` | numbered stages: provider, hypervisor, version, AAP VM, certificate, install, platform, Base, use cases |
| `playbooks/vm-*.yml` | generic VM jobs |
| `playbooks/usecase-deploy.yml`, `usecase-retire.yml`, `usecase-survey-update.yml` | use-case deployer, its removal path and catalog survey update |
| `playbooks/publish-dns-a-record.yml`, `publish-https-proxy.yml` | shared publication jobs |
| `playbooks/retire-dns-a-record.yml`, `retire-https-proxy.yml` | shared removal of a publication |
| `playbooks/instance-retire.yml` | AAP instance retirement |
| `playbooks/configure-aap-from-scratch.yml` | command-line bootstrap of the first AAP |
| `playbooks/tasks/`, `roles/`, `templates/`, `hypervisor/` | shared tasks, roles (`rhel_vm`, `windows_vm`, `libvirt_vm` and others) and templates |
| `collections/requirements.yml` | pinned collections, installed by the **AAP Base** project sync from the private automation hub |
| `tests/` | functional tests of a deployed AAP |

### Private repository (data layout)

The private companion repository has three parts. Values that the code
calculates (for example `vm_address`) are not stored.

| Part | Leads on | Written by | Encryption |
| --- | --- | --- | --- |
| `inventory/` | how an existing thing is configured | people; Define new VM | none (no secrets) |
| `credentials/` | secret values, delivered as AAP credentials | people; stage 60 for new AAP tokens | inline Ansible Vault (vault ID `cac`) |
| `cmdb_state.yml` | what should exist | stage 30, use-case assignments, VM deployment and retirement, Configure Windows OS (KB of tracked VMs) | none (not a secret store) |

**Inventory.** `inventory/inventory.yml` lists hosts and groups only. Group
`hypervisors` holds the hypervisors, group `aap_vms` the AAP VMs and group
`vms` (children `rhel_vms`, `windows_vms`, `linux_vms`) the generic VMs.
Variables are in `inventory/group_vars/<group>/` and
`inventory/host_vars/<host>/`, in files named after the stage or role that
reads them. Each generic VM has `inventory/vms/<name>.yml`:

```yaml
vm_hypervisor: hv1            # inventory host of its hypervisor
vm:                           # role entry of rhel_vm or windows_vm, without name
  fqdn: demo-guest.internal.example
  mac: '52:54:00:00:00:80'
  ip: 192.0.2.80
  vcpus: 2
  memory_mib: 4096
  disk_size: 20G
```

**Credentials.** `credentials/all_creds.yml` holds shared secrets and
`credentials/<host>-creds.yml` the secrets of one host. Names follow the CoP
filetree export, `vaulted_controller_credentials_<credential>_<input>`. A
host file prefixes its variables with the host name, for example
`vaulted_aap27_v43_controller_credentials_aap_api_oauth_token`.

**CMDB** (`cmdb_state.yml`), example:

```yaml
autodeploy_deployment_counter_next: 44
hypervisors:
  hv1:
    vms:
      demo-guest:
        fqdn: demo-guest.internal.example
        kind: rhel
        ip: 192.0.2.80
        ccng_codex_login: codex_auth_1            # optional; pool slot of CCNG on a TRA
        assistant_team_codex_login: codex_auth_3  # optional; pool slot of the assistant team
      aap27-v43:
        fqdn: aap27.v43.example.invalid
        kind: aap
        roles:
          - primary
        usecases:
          - aap_autodeploy
      demo-windows:
        kind: windows
        ip: 192.0.2.81
        kb: KB5000002                # optional; see Windows KB record
        kb_release_date: '2026-01-13'
usecase_catalog:
  example:
    repository: owner/example-config
    ref: main
    project_label: example
    token_variable: vaulted_example_read_token
```

The AAP key is its VM name and its inventory host name. `roles` is a list
(today `primary` or `guest`). Every owner must use the `vms` map; a legacy
`aap_vms` map in the CMDB stops the generic VM jobs. The `aap_vms` inventory
group keeps its name.

`ccng_codex_login`, `assistant_team_codex_login`, `kb` and `kb_release_date`
are the only extra keys a generic VM entry may carry. The TRA use case writes
`ccng_codex_login` and the assistant_team use case writes
`assistant_team_codex_login` to assign a slot of **AutoDeploy - Codex login
pool** (renamed from `codex_login`, user decision 2026-12-23). **Configure Windows OS** writes
`kb` and `kb_release_date` (see [Windows KB record](#windows-kb-record)).
**Deploy defined VMs** keeps them; **Retire VMs** drops them with the entry,
which frees the slot.

#### Windows KB record

**Configure Windows OS** (`playbooks/vm-setup-windows.yml`) includes
`playbooks/tasks/windows-kb-record.yml` for VMs whose inventory entry has
`vm_track_kb: true`. It reads the newest installed cumulative update (the
description of the newest installed `Package_for_RollupFix` package, "Fix
for KB...") and looks up its release date in the top-level list
`windows_kb_levels` of `cmdb_state.yml` ("Supported KB levels and dates";
entries with `windows_server`, `level`, `build`, `kb`, `release_date`).
Then it writes `kb` and `kb_release_date` into the VM's existing CMDB record
through `tasks/vm-cmdb.yml` (GitHub Contents API, blob SHA check), one VM
after the other. A KB that cannot be read is recorded as `unknown`; a KB
that the table does not list gets the date `unknown`. Both cases show a
failed task, and the job continues and writes the record. The record must
exist already (**Deploy defined VMs** registers the guest). Retiring the VM
removes the record with these fields; the job creates no other object.

### Deployment version counter (stage 30)

- Each AAP has a version `vXY`, the VM name `aap<AAP version>-vXY` (for
  example `aap27-v43`) and DNS names with the version (`aap27.v43.<zone>`).
- A version is never used twice. Retirement deletes the VM and its DNS
  names, so only the counter shows which numbers were used. One counter
  (`autodeploy_deployment_counter_next`) serves all hypervisors, because all
  AAP DNS names are in one zone.
- A new deployment takes the next number, adds the VM with `kind: aap`, its
  FQDN, role `guest` and no use cases to the selected hypervisor's `vms`,
  and increments the counter.
- To rerun a failed deployment, give `deployment_version` (for example
  `v43`). Its VM must already be in the CMDB on that hypervisor.
- Range `v01` to `v99`. Never reset or lower the counter: a lower number
  would reuse old DNS names.

## Entry points

### AutoDeploy workflows (optional AutoDeploy use case)

| Workflow | Does |
| --- | --- |
| **AutoDeploy - Rebuild through Base** | Erases one hypervisor, prepares it (stages 10–22), then calls **Deploy AAP VM through Base**. Destructive. |
| **AutoDeploy - Deploy AAP VM through Base** | On a prepared hypervisor: stage 30, shared VM creation and RHEL setup, stage 40, DNS, certificate, stage 52 with the cold checkpoint, then **Configure AAP through Base**. Does not erase the hypervisor or retire guests. |
| **AutoDeploy - Configure AAP through Base** | Stages 60, 70 and 80 for an installed AAP. No snapshot restore, no new VM. |
| **AutoDeploy - Retire AAP** | Removes one AAP instance. Destructive. Never starts a rebuild. |

### AutoDeploy job templates (stages)

| Job template | Does |
| --- | --- |
| 00 Provider server list | Read-only list of Hetzner servers |
| 10 Provider reinstall | Reinstalls the server (erases guests and data) |
| 11 Hypervisor DNS publish | Publishes the hypervisor A record |
| 12 Hypervisor access bootstrap | Sets up hypervisor SSH access |
| 13 RHEL convert, 14 RHEL update | Converts and updates the hypervisor OS |
| 20 Hypervisor setup, 21 Hypervisor reboot verify | Configures the hypervisor; after the reboot checks that port 22 is closed and root login is refused |
| 22 Images download | Downloads VM images and AAP bundles (rclone from Google Drive) |
| 30 Deployment version | Assigns the next version in the CMDB |
| 40 AAP VM OS config | Prepares the AAP VM OS |
| 50 AAP DNS publish, 51 AAP certificate request | Publishes the AAP name and requests its certificate |
| 52 AAP install | Runs the installer (one retry) and the optional cold checkpoint |
| 60 AAP platform config | Waits for Hub health, creates tokens, applies platform settings and collection remotes |
| 70 AAP base content config | Applies Base, supplies the Base execution image and runs the deployed Base check |
| 80 AAP use cases deploy | The new AAP deploys the use cases of its CMDB `usecases` list on itself, in list order; see [Stage 80](#stage-80-the-new-aap-deploys-its-use-cases) |
| AutoDeploy - Retire AAP instance | Node of the retire workflow |

### Base job templates (every managed AAP)

| Job template | Does |
| --- | --- |
| Define new VM | Registers one new guest in the private Git inventory |
| Deploy defined VMs | Creates one named guest, or all missing guests if the name is left blank |
| Configure RHEL OS | Registers, grows and updates new RHEL VMs, stops and disables firewalld (no guest firewall) and installs `skopeo`, `unzip`, `wget`, `vim-enhanced`, `tmux` and `mlocate` and the pinned PyPI tools (`ansible-core` 2.20, `ansible-lint`, `yamllint` in `/opt/ansible-tools`) (`vm_names`) |
| Configure Windows OS | Waits for WinRM, checks the Windows Server version of the image, turns off the Windows Defender Firewall (all profiles), sets the host name, rearms the evaluation once (with one reboot) and records the installed cumulative update of tracked VMs in the CMDB (`vm_names`); see [Windows KB record](#windows-kb-record) |
| Record Windows KB | Records the installed cumulative update of tracked Windows VMs in their CMDB records, for use after patching (`vm_names`) |
| Shutdown VMs | Shuts down guests: guest OS, ACPI, power off (`vm_names`) |
| Resize VM (cold) | Grows vCPUs, memory and disk of one marked RHEL guest while it is off and records the new size in Git |
| Retire VMs | Unregisters RHEL guests, removes VM, files and DHCP entries (`vm_names`) |
| Deploy defined UseCases to AAP | Creates the AAP objects of one catalog use case on one target AAP and its component jobs; launches no job; see [Deploy use cases](#deploy-use-cases) |
| Retire AAP UseCases | Removes one use case's AAP objects from one target AAP and drops it from that AAP's CMDB list (removal path of Deploy defined UseCases to AAP); see [Retire use cases](#retire-use-cases) |
| Update Deployable AAP UseCase Catalog | Records the components of each catalog entry in the CMDB and updates the deploy and retire surveys |
| Publish DNS A record | Publishes one A record and an optional alias |
| Publish HTTPS reverse proxy | Publishes one guest port through nginx with TLS and BasicAuth |
| Retire DNS A record | Deletes one A record that points at the selected hypervisor (removal path of Publish DNS A record) |
| Retire HTTPS reverse proxy | Removes one published guest service, its certificate and, when unused, the guest login file (removal path of Publish HTTPS reverse proxy) |

## Procedures

### Set up the first AAP from scratch

`playbooks/configure-aap-from-scratch.yml` is a bootstrap tool. It creates
a minimal first AAP only when no AAP exists yet, to deploy the first managed
AAP with **AutoDeploy - Deploy AAP VM through Base**. Managed AAPs deploy all
further AAPs. Remove the bootstrap AAP after the first managed AAP works.

The playbook runs from the command line against a supplied RHEL 9 host.
With `aap_bootstrap_install=true` it registers the host with Red Hat when no
BaseOS repository is enabled, prepares it as stage 40 does and runs the
stage 52 installer without Lightspeed and MCP. It then applies stage 60,
stage 70 and the AutoDeploy use case from their shared task files. Nothing
about the bootstrap AAP goes into the CaC: no creds file, inventory, CMDB,
DNS or proxy entry. Stage 60 stores its Gateway tokens Vault-encrypted in
`aap_bootstrap_creds_file` on the runner, so a failed run can be repeated.

**Runner.** The runner needs `ansible-playbook` with the collections of
`collections/requirements.yml`, `rclone`, and access to GitHub, Google Drive
and the host. It reaches the host by its name over SSH as an account with
sudo (add `-K` if sudo asks for a password) and over HTTPS. The installer
signs the AAP certificates with the shared AutoDeploy CA; the runner must
trust that CA, because all API calls verify TLS.

**Base execution image as the runner (podman, offline collections).** The
image contains no collections, no `rclone` and not the CA.

1. Download the pinned collection archives and `SHA256SUMS` from the Google
   Drive folder named in the private README. Run `sha256sum -c SHA256SUMS`.
2. In the container, run
   `ansible-galaxy collection install --offline --no-deps -p <dir> *.tar.gz`
   and set `ANSIBLE_COLLECTIONS_PATH=<dir>`.
3. Mount the host's `rclone` read-only.
4. Point `SSL_CERT_FILE` and `REQUESTS_CA_BUNDLE` at the system bundle plus
   the AutoDeploy CA.
5. Supply the password prompt as a protected extra-vars file (`-e @file`).
6. If DNS does not resolve the host name, map it with `podman --add-host`.

Inputs:

- `vm_fqdn`: host name of the AAP.
- `vm_name`: AAP name, for example `aap27-bootstrap`. It prefixes the token
  variable names.
- `aap_bootstrap_creds_file`: path on the runner, outside Git, for the
  Vault-encrypted tokens. The first run creates it; a repeat reads it.
- `cac_repository`, `cac_repository_ref`: private repository and ref.
- `aap_bootstrap_git_file`: YAML file outside Git with
  `counter_git_username` and `counter_git_token` (read access), or
  `cac_repository_path` for an existing private checkout.
- `aap_bootstrap_install`: `true` to install first; the default configures
  an installed AAP.
- Prompt: the Gateway administrator password. Use letters, digits and `-_.`
  only, because the installer inventory is an INI file.
- The Vault password through Ansible's usual source.

```sh
ansible-playbook -i localhost, playbooks/configure-aap-from-scratch.yml \
  --vault-password-file /protected/vault-pass \
  -e vm_fqdn=aap.example.com -e vm_name=aap27-bootstrap \
  -e aap_bootstrap_creds_file=/protected/bootstrap-creds.yml \
  -e cac_repository=owner/private-repo \
  -e cac_repository_ref=main -e aap_bootstrap_git_file=/protected/git.yml \
  -e aap_bootstrap_install=true
```

The run ends with the stage 70 Base checks. A repeat reads the stored tokens
and creates no new ones. After a failure, remove the two reported temporary
directories by hand.

**Access the bootstrap AAP.** It has no public DNS name and no proxy entry.
Use an SSH tunnel over its hypervisor:

```sh
sudo ssh -L 443:<bootstrap internal IP>:443 -p <hypervisor SSH port> <user>@<hypervisor>
# local hosts entry: 127.0.0.1 <bootstrap FQDN>
```

Open `https://<bootstrap FQDN>` or point an MCP client at it. Trust the
AutoDeploy CA or accept the warning. Log in as `admin` with the playbook
password.

### Deploy, configure and retire an AAP

Use a hypervisor with a verified provider identity, its private inventory
and the credentials of the private CaC. Keep one allocator active. Confirm
authorization for the server erase and certificate registration first.

- **Rebuild through Base:** enter the provider server number, the primary
  IPv4 address and `ERASE <server number>`. The workflow sets
  `autodeploy_rebuild: true`. Stage 10 requires an empty inventory guest
  list; stage 30 requires an empty AAP assignment. After the inventory sync,
  the VM job requires exactly the new guest on that hypervisor.
- **Deploy AAP VM through Base:** allocates a new version and creates only
  that guest. Other assigned AAPs can stay on the hypervisor.
- **Configure AAP through Base:** for a standalone launch, enter the
  installed VM's version with the `v` prefix. A nested launch inherits it.
- **Retire AAP:** enter one exact AAP VM name. It removes the CMDB entry
  first, then the guest, files, web configuration, certificate, A record and
  guest credentials, and the inventory file last. The second node refreshes
  the inventory. Verify the removal and an unchanged counter. An absent CMDB
  entry alone does not prove that cleanup completed.

Verify every node of the nested workflows, including the stage 70 Base
check. On failure, check the last completed operation, repair the affected
stage and finish with the assigned version. Repeat a full rebuild only when
the change requires it. A direct stage 52 launch installs without the cold
snapshot. Stage 52 takes no launch limit: it finds the hypervisor from the
VM's inventory record, so a hypervisor-only workflow limit is enough.

**Manual stage order** (same result as the workflows): stages 11, 12, 13, 14,
20, 21, 22; stage 30 once; refresh the Git inventory; **Deploy defined VMs**;
**Configure RHEL OS** and stage 40 with the new VM name; stages 50 and 51
with the version (check subscriber agreement acceptance before 51); stage 52
with the VM name; stages 60 and 70 with the version. Stage 10 erases guests
and local data: run it once and only with explicit approval.

**Cold checkpoint.** When `aap_checkpoint_before_base` is true (only the
VM-through-Base workflow sets it), stage 52 takes the checkpoint after a
successful installation. It shuts the guest down gracefully, waits for
`shut off`, creates the atomic external disk snapshot `before_aap_config`
without RAM and always starts the guest again. It needs RHEL 9.4 or newer on
the hypervisor and one file-backed qcow2 disk. virsh refuses an existing
snapshot name or overlay file. Never overwrite a checkpoint or force off the
guest.

To retest configuration from the checkpoint: confirm that later guest
changes may be discarded, stop other deployments, verify the guest UUID and
snapshot, shut the guest down cleanly, run
`virsh snapshot-revert <guest> before_aap_config`, check the disk chain and
start the guest. A revert leaves external state intact. Reconcile only that
guest's generated token file after you confirm its tokens no longer exist.
Keep the inventory, counter and assignments. Launch the configuration
workflow with the existing version. No automatic revert occurs.

**Automation Hub startup.** After a reboot, Gateway login can work before
Hub is ready. Stage 60 checks the AAP 2.7 Hub health endpoint (HTTP 200 over
trusted HTTPS, no credentials) before it creates tokens. It retries every ten
seconds up to `aap_public_ping_retries` (default 60).

### Base execution image

Stage 60 configures collection remotes. Stage 70 uses the selected
hypervisor to supply the execution environment (EE) to the target Hub. It
needs no image from another AAP.

- Stage 22 must already have configured rclone. Stage 70 installs `skopeo`
  on the AAP host and uses the remote `/usr/bin/python3` for the transfer.
- An identical tag and digest skip the transfer. A different digest or an
  access error stops the play. A missing tag starts a Drive download. The
  play checks the archive SHA-256 and the manifest digest, then copies with
  `skopeo copy --preserve-digests` (Podman can change layer digests).
- Stage 52 sets the nginx request body limit to 512 MiB for `/v2/` only, so
  registry uploads work. A template change does not update a running proxy;
  on an existing proxy, check the limit and run `nginx -t` before the first
  upload.
- Before upgrading an existing deployment controller, refresh its AutoDeploy
  use case. Check that **70 AutoDeploy - AAP base content config** has
  **AutoDeploy - Hypervisor SSH** next to the repository and Vault
  credentials. Sync **AutoDeploy Inventory from Git** to load
  `aap_base_ee`. Stage 70 keeps existing Git inventory values; it does not
  import missing ones.
- Instance retirement removes the guest's Hub and proxy. It keeps the shared
  hypervisor tools and the Drive archive.

### Define a new VM

The private Git inventory is the VM catalog. A generic VM needs no use-case
entry. Reserve AAP names and addresses for stage 30.

1. Check the hypervisor's resources and images. Reserve an unused IPv4
   address in your project's range. The CMDB lists registered guest IPs;
   check for unmanaged devices separately.
2. In Base, start **Define new VM**. Select the hypervisor and address
   range. Enter a new lowercase DNS label (RHEL up to 63 characters; Windows
   up to 15 with a letter) and the IPv4 address.
3. Choose the OS (from the private `vm_os_images` map; the image must be on
   the hypervisor's `images_download` list), the vCPU count and 2, 4, 8, 12,
   16 or 20 GiB memory. For RHEL, leave the disk empty to keep the image size
   or select 20, 40 or 60 GiB. Optional `define_vm_mac` keeps an existing
   unicast MAC; otherwise a stable MAC is derived from hypervisor and VM name.
4. The job commits `inventory/vms/<name>.yml` with a branch revision check.
   It creates no disk, DNS record, DHCP reservation or VM. It never edits or
   removes an existing definition. For a RHEL name of the form
   `tra-<flavour>-vNN` (a new TRA guest, for example from the TRA-dev
   deployment) it also writes `vm_assistant_team_allowed: true` beside
   `vm_hypervisor`. This marker permits assistant-team and **Resize VM
   (cold)**. Older entries do not get it.
5. Start **Deploy defined VMs** with exactly that name. **A blank name
   creates all missing VMs.** An API caller must omit `deploy_vm_name` for
   that; an empty string, wildcard, list or unknown name fails. For RHEL, run
   **Configure RHEL OS** with the name in `vm_names`; for Windows, run
   **Configure Windows OS**.

For `vm_names`, enter exact inventory names separated by commas, not groups
or wildcards. If no host matches, Ansible can skip the play; check which
hosts ran.

**Deploy defined VMs** verifies the guest and MAC set and records the
guest's `ip` in the CMDB. **Retire VMs** removes the CMDB record after
cleanup and keeps the inventory file. The choice lists of Define new VM come
from the CMDB hypervisors and `net_internal.address_ranges`; stage 70 and
**Deploy defined VMs** refresh them. After another change to either source,
run Base again. The job excludes gateway, network, broadcast, dynamic pool,
AAP range and known conflicts on /24 networks; it cannot detect live leases
or unmanaged guests.

If a job fails, check Git first. If the file exists, review it and sync the
inventory source. If it is absent, check for conflicts before you repeat the
form.

### Resize a VM (cold)

**Resize VM (cold)** (`playbooks/vm-resize.yml`) grows one RHEL guest.
Inputs: `resize_vm_name`, `resize_vcpus`, `resize_memory_mib` and
`resize_disk_size` (for example `60G`). The job:

1. reads `inventory/vms/<name>.yml` from Git and refuses a guest without
   `vm_assistant_team_allowed: true`;
2. reads the live vCPUs, memory and disk image size. It refuses smaller
   targets. If all values already match, it skips steps 3 to 5;
3. requires that the hypervisor's `MemAvailable` covers the memory
   increase; otherwise it fails and changes nothing;
4. shuts the guest down like **Shutdown VMs** (guest OS, ACPI, power off)
   and requires it to be off;
5. sets the maximum and current vCPUs and memory in the persistent libvirt
   definition (`virsh setvcpus`, `setmaxmem`, `setmem`, all `--config`) and
   grows the disk image with `qemu-img resize` only when it is larger;
6. starts the guest (also one that was off) and waits for SSH;
7. grows the root partition and file system (`rhel_vm` role, `tasks_from:
   grow`, also used by **Configure RHEL OS**);
8. writes the new `vcpus`, `memory_mib` and `disk_size` to the VM entry
   through the GitHub Contents API with the read blob SHA.

A second run with the same targets changes nothing. If step 8 fails after a
resize (for example a concurrent Git change), run the job again: it only
records the values. The job creates no resources, so it has no retire path.
After a resize of a TRA-dev guest, the TRA-dev profile still names the old
size; the TRA-dev deployment refuses to reuse the guest until the profile
matches the entry.

<a id="hypervisor-access-to-new-rhel-guests"></a>
**Hypervisor access to new RHEL guests.** The shared VM job verifies the
hypervisor user's dedicated Ed25519 key pair. It creates a pair only if both
files are missing and injects the public key when it prepares a new RHEL
disk. A rerun leaves existing guests unchanged.

### OS login credentials

Each row is two AAP credentials: a Machine credential for the primary login
and a `Custom_OS_Cred` for jobs that need that identity as a second login.

| Login | Username | Secret source for both credentials |
| --- | --- | --- |
| Linux | Linux automation account | `vaulted_linux_login` (SSH private key) |
| Local Windows | `Administrator` | `vaulted_windows_login` (password) |
| Active Directory | `<domain>\Administrator` | `vaulted_windows_login` (same password) |

Base supplies the Linux and local Windows pairs (`aap-content/base/`). The
Active Directory pair belongs to its use case. `aap-content/usecase-deployer/`
defines the Git inventory source and the seven VM job templates. Define new
VM uses the repository credential; Configure Windows OS uses the Windows
secondary login and the repository credential; the other five use
**AutoDeploy - Hypervisor SSH**.

| VM job | Additional credential | Selection |
| --- | --- | --- |
| Deploy defined VMs | Windows secondary login and CaC repository | One named guest or all missing guests |
| Configure RHEL OS | Red Hat Subscription | `vm_names` |
| Configure Windows OS | Windows secondary login and CaC repository (no Hypervisor SSH) | `vm_names` |
| Record Windows KB | Windows secondary login and CaC repository (no Hypervisor SSH) | `vm_names` |
| Shutdown VMs | Windows secondary login | `vm_names` |
| Resize VM (cold) | CaC repository | `resize_vm_name` and the three targets |
| Retire VMs | CaC repository | `vm_names` |

**External service credential.** The AutoDeploy use case supplies
`AutoDeploy - External Services` to the provider reinstall, hypervisor DNS
publication, image download, hypervisor setup and "website restore MA" jobs.
Each of these jobs receives the Robot username and password, the GoDaddy token
and the Drive configuration, plus two optional fields: the shared SSH private
key of the hypervisor automation accounts (`hypervisor_ssh_private_key`) and
the Git credential-store line of the custom website
(`custom_website_git_credentials`). Fewer credentials, but each job can read
all protected inputs. Changing the input fields of a custom credential type
that a credential already uses fails in AAP with HTTP 403: delete the
credential and its type in the target AAP and apply the use case again.

**Repository downloads.** The repository credential is used only for the
first GitHub API request. The archive download follows a redirect without
the authorization header.

### Hypervisor peer access

Stage `hypervisor/01-base.yml` installs the same key pair in
`~<automation account>/.ssh/id_ed25519` on every hypervisor (the public key
is derived from the private key). Its public key is already in each
automation account's `authorized_keys`, so the automation accounts log in to
each other on the managed SSH port, which the firewall stage opens to all
sources. Stage `hypervisor/09-web-edge.yml` reads `cmdb_state.yml` through
the GitHub API and puts the public IPv4 of every hypervisor into fail2ban's
`ignoreip`. Job template "20 AutoDeploy - Hypervisor setup" therefore also
carries `AutoDeploy - External Services` and `AutoDeploy - CaC repository`.
One key for all hypervisors is a known shortcut (user decision 2026-12-22);
credentials are to be separated later. The same stage scans the current
host key of every other hypervisor in the CMDB (`ssh-keyscan`) and replaces
the automation account's `known_hosts` entry, so after a reinstall the next
hypervisor setup run on the other host fixes trust without a manual step.
This trusts the host that answers at the CMDB address during the run; no
host keys are stored (user decision 2026-12-22).
Verified 2026-12-22 with a simulated reinstall (wrong host key replaced by
the next setup run). The AutoDeploy project updates on launch only after its
one-hour cache expires: sync the project in AAP before testing a fresh push.
Verified 2026-12-22 through AAP on both hypervisors: same key fingerprint on
both, automation account login in both directions, both addresses in
fail2ban's `ignoreip`, managed port open.

### Custom website (website restore MA)

`playbooks/restore_custom_website.yml` sets up one static website on a
hypervisor: a system deploy account with the stored Git credential, a clone
of the site repository, a Let's Encrypt certificate (issued by certbot only
when none exists), the nginx vhost (aliases redirect to the main domain) and
a systemd timer that runs `git pull --ff-only` every minute. The settings are
`custom_website_*` in the hypervisor's private `host_vars`; the job template
"website restore MA" asks for a limit; hypervisors without these settings
end at once. The rebuild workflow runs it as its last node, so a rebuilt
hypervisor gets its website back. Rerunnable: the
checkout is never updated by the playbook, so a second run changes nothing.
There is no removal playbook for the website (user decision 2026-12-22); the
job template is removed with the AutoDeploy use case.

Verified 2026-12-22 from a local run against the production hypervisor with
the private inventory: the first run changed only comments in the vhost and
units (the site had been restored by hand from backup the same day), the
second run reported zero changes, and the site answered HTTPS 200 with a
valid certificate. The AAP job template run of the same day reported zero
changes.


### Publish DNS A record

In the **AutoDeploy** inventory, set the launch limit to one hypervisor.
Supply a lowercase relative `dns_record_name`, for example `service.v01`.
The inventory supplies zone, public IPv4 and TTL. The job uses only the DNS
credential. It refuses aliases, IPv6 records, conflicting addresses and
incomplete provider responses. It creates a missing record or corrects the
TTL of a matching one, then waits for the public A answer. Avoid concurrent
edits to the same name.

Optional `dns_alias_name` (relative, for example `redhat`) points the CNAME
`<alias>.<zone>` at `<dns_record_name>.<zone>`. The alias always follows the
latest deployment. An A or AAAA record on the alias name stops the job. The
job waits for the public CNAME answer, which a certificate for the alias
needs.

### Publish HTTPS reverse proxy

After DNS succeeds, use the same limit and relative name. Supply
`proxy_guest` (exact VM inventory name) and `proxy_port` (its HTTP port).
The job checks ownership, a public IPv4 answer, no IPv6 answer and the
existing nginx service on ports 80 and 443.

- Prerequisites: the challenge webroot, one existing production Certbot
  account with renewals, and a nonempty regular file
  `/etc/nginx/<guest>.htpasswd` (owner `root`, group `nginx`, mode `0640`).
  The job does not register a Certbot account and has no Vault access.
- It uses only the hypervisor SSH credential and installs no software.
- `openssl verify` checks the certificate. `nginx -T` checks name conflicts
  and `nginx -t` validates the change before reload. On failure, only the
  changed virtual host is restored or removed.
- nginx removes the proxy authorization header; the application controls
  its own sign-in.

Live acceptance needs public DNS, trusted TLS, a BasicAuth challenge,
authenticated access and a repeat run without changes.

### Hypervisor login file (BasicAuth logins)

User decisions 2026-12-22:

- The AAP vhost (`aap27.vXY`) has no BasicAuth, only the login rate limit.
- Stage 52 installs the AutoDeploy htpasswd line on the AAP's hypervisor in
  `/etc/nginx/autodeploy-logins.htpasswd` (owner `root`, group `nginx`,
  mode `0640`). AutoDeploy owns this line; its source is the Vault value
  `vaulted_autodeploy_hypervisor_htpasswd` in private
  `credentials/all_creds.yml`. The task replaces only that user's line and
  keeps other lines. No vhost reads this file directly.
- Other owners copy the entry into their own login files. Example: the CCNG
  publication job copies it into `/etc/nginx/<guest>.htpasswd` before
  **Publish HTTPS reverse proxy**. AIOps adds its own users after that.
- Removal: **Retire AAP** keeps the file, because every AAP and the CCNG
  logins of the hypervisor share it. A hypervisor rebuild (stage 10) erases
  it. To remove it earlier, delete the file by hand after the last consumer
  is retired. No automated removal exists (open gap).

### Retire DNS A record

Removal path of **Publish DNS A record**. Use the same launch limit (one
hypervisor) and the same relative `dns_record_name`.

- It deletes the A record only while it points at this hypervisor's public
  IPv4 (`dns_host_ipv4`). A record with another address stops the job
  unchanged. An absent record changes nothing, so a rerun is safe.
- It does not remove the optional alias of the publisher. Remove an alias
  by hand if needed.
- It uses only the DNS credential and calls the GoDaddy v3 API directly
  (no collection has a GoDaddy DNS module). It does not wait for public DNS.

### Retire HTTPS reverse proxy

Removal path of **Publish HTTPS reverse proxy**. Use the same limit, the
same `dns_record_name` and the `proxy_guest` used at publication. The guest
need not exist any more.

1. It removes `/etc/nginx/conf.d/<name>.<zone>.conf` only when its first
   line is the publisher's marker for this name and guest. Another file
   stops the job unchanged.
2. It validates and reloads nginx, then deletes the Certbot lineage of the
   name with `certbot delete` (no revocation).
3. It removes `/etc/nginx/<guest>.htpasswd` unless another enabled site
   still refers to it (`nginx -T`).

Absent parts are skipped, so a rerun is safe. It uses only the hypervisor
SSH credential.

### Shared agent credentials

Base creates two credentials for use cases that set up AI agents. Their
values are inline Vault values in the private `credentials/all_creds.yml`.

| Credential (and type) | Fields | Injected extra variables |
| --- | --- | --- |
| AutoDeploy - Codex login pool | `codex_auth_1`, `codex_auth_2`, `codex_auth_3` (each a whole `~/.codex/auth.json`; only `codex_auth_1` required) | `codex_login_pool_codex_auth_1` … `_3` (empty string for an empty slot) |
| AutoDeploy - Claude Vertex AI | `project_id`, `region`, `adc` (application default credentials JSON) | `claude_vertex_project_id`, `claude_vertex_region`, `claude_vertex_adc` |

- The private inventory variable `codex_login_slots` lists the slots that
  may be assigned (all three). A slot is in use when a CMDB VM entry carries
  it as `ccng_codex_login` or `assistant_team_codex_login`. The use cases
  assign the slots; Base only stores them.
- Removal: both credentials and types are part of Base. Remove them with
  the Base content, or delete them in AAP after no job template uses them.

### Stage 80: the new AAP deploys its use cases

User decision 2026-12-22. **80 AutoDeploy - AAP use cases deploy**
(`playbooks/80-aap-usecases-deploy.yml`) is the last node of **AutoDeploy -
Configure AAP through Base**, after stage 70. It reads the AAP's CMDB
`usecases` list and, for each entry in list order, launches the **new
AAP's own** **Deploy defined UseCases to AAP** with `usecase_name` set to
the entry and `usecase_target_aap` set to the AAP itself, and waits.

- The first failed use case stops the stage; later entries do not start.
- An empty list does nothing. Choose the list when you launch **AutoDeploy -
  Deploy AAP VM through Base**: survey field `aap_usecases`, a
  comma-separated string of catalog keys in deploy order, for example
  `tra,command_center_ng,aiops_selfhealing` (default empty). Stage 30 checks
  each key against `usecase_catalog` and writes the list into the new
  reservation. A rerun with `deployment_version` keeps the existing entry
  and its list; edit the CMDB to change it. The rebuild workflow does not
  ask for the list (empty).
- It uses the AAP's MCP token from its private creds file, like the stage
  70 launcher check. A rerun launches the use cases again; the deployer
  converges and writes no duplicate assignment.
- It creates AAP objects only (user decision 2026-12-23). For a full
  setup, then launch on the new AAP, per use case in the same order, the
  component jobs that exist: **Deploy <use case> Infrastructure** first,
  then **Deploy <use case> AAP config**. Stage 80 does not start them.
- Removal: the job template and workflow node belong to the `aap_autodeploy`
  use case. The use cases it deployed keep their own removal paths.

### Use-case deploy order

There is no dependency mechanism between use cases. Deploy them in this
order with **Deploy defined UseCases to AAP**:

1. Base (stage 70, on every managed AAP),
2. `tra` (agent VMs; [kvegh/ai-dev-environment](https://github.com/kvegh/ai-dev-environment)),
3. `command_center_ng` (installs and publishes CCNG on a TRA),
4. `aiops_selfhealing` (uses the TRA and CCNG jobs).

A later use case launches the jobs of an earlier one by name. If one is
missing, its launch fails with a clear "not found" error.

### Deploy use cases

The **source AAP** runs **Deploy defined UseCases to AAP**; the target can
be the same AAP. Each run deploys one catalog key (`usecase_name`) to one
CMDB AAP (`usecase_target_aap`). Launch without a host limit. An empty
selection ends the job before repository access.

Each use case has up to three component directories in CoP filetree
layout (user decision 2026-12-23). Keep at least one, so a wrong checkout
cannot pass. Other top-level directories are not components.

| Component directory | Default deploy run | Job it creates (not launched) |
| --- | --- | --- |
| `aap-content/` | Applies its AAP objects, such as inventories and job templates | none |
| `aap-config/` | Not applied | **Deploy <use case> AAP config**: runs this deployer with `usecase_only_stage: aap-config` for the same use case and target |
| `usecase-infra/` | Applies its AAP objects first | **Deploy <use case> Infrastructure**: the job or workflow defined in `usecase-infra/`; it must have exactly this name |

`<use case>` is the catalog key, for example `Deploy aiops_selfhealing
Infrastructure`. Deploying a use case creates AAP objects only and starts
no job. An operator or agent starts the component jobs explicitly:
Infrastructure first, then AAP config. A use case without a component gets
no job for it. The deployer does not delete the former **Deploy External
Prerequirements: <label>** objects on existing AAPs: delete them by hand
in AAP. **Retire AAP UseCases** deletes both component jobs.

Rules:

- Separate projects keep their stages at the repository root. AutoDeploy
  uses the Base repository and ref, with stages under `usecases/aap_autodeploy/`.
- Omit `token_variable` for public repositories; otherwise reference a Vault
  variable in `credentials/all_creds.yml`. External projects can supply
  `vaulted_` variables in `env_variables.yml`. Each use case lists its
  shared AAP credentials in `needed_shared_creds.yml`.
- The deployer appends the assignment to the CMDB. A repeat writes nothing
  but still applies the stages, so it can repair a partial deployment. A
  failed deployment can leave a desired assignment in the CMDB.
- The deployer applies the enabled or disabled state of each schedule and
  rulebook activation at once. An enabled one can start jobs.
- The deployer adds the project label to templates, workflows, schedules and
  inventories. Define the label in each receiving organization.
- Keep the AAP Base inventory free of CaC resource variables. Recheck the
  list names in [the stage tasks](playbooks/tasks/usecase-read.yml) when
  upgrading `infra.aap_configuration_extended` from 4.13.1.
- There is no conflict check for AAP settings: a later use case can
  overwrite a setting of an earlier one.
- After a rebuild, apply Base first, then redeploy the use cases listed in
  the AAP's CMDB `usecases`.

After a reviewed catalog change, run **Update Deployable AAP UseCase
Catalog** on each AAP. It takes no input. It lists the root directory of
each catalog entry through the GitHub API (with the entry's
`token_variable`, or the CaC repository token for AutoDeploy's own
`usecases/<key>/`), writes `components` (the present component
directories, in the order `aap-content`, `aap-config`, `usecase-infra`)
into each `usecase_catalog` entry and commits the CMDB only when they
changed. Then it updates the surveys of **Deploy defined UseCases to AAP**
and **Retire AAP UseCases**. To test it, compare the components, fields
and choices with the repositories and the catalog, run it again and expect
no commit and no change.

### Retire use cases

**Retire AAP UseCases** (`playbooks/usecase-retire.yml`, user decision
2026-12-23) is the removal path of **Deploy defined UseCases to AAP**. Same
survey (`usecase_name`, `usecase_target_aap`), credentials and source AAP
rules; launch without a host limit.

1. **First retire the external resources** (VMs with **Retire VMs**,
   publications with **Retire DNS A record** and **Retire HTTPS reverse
   proxy**, or the use case's own retire jobs). The retire job removes only
   AAP objects, including the use case's own retire jobs.
2. The job reads the same catalog entry, project revision and stages as the
   deployer. It drops the key from the target's CMDB `usecases` list (blob
   SHA checked, as the deployer writes it) before any AAP change, so a
   rebuild no longer deploys it. The key may already be missing; a rerun
   finishes a partial removal.
3. It deletes **Deploy <use case> AAP config** if `aap-config/` exists,
   then removes all present stages in reverse order (`aap-content`,
   `aap-config`, `usecase-infra`). In each stage it deletes, with the CoP roles and
   `state: absent`, the objects the stage itself declares, in this order:
   schedules, workflows, job templates, groups, hosts, inventory sources,
   inventories, projects, credentials, credential types.

Owned and preserved resources:

- **Owned:** only objects declared in the use case's own CaC. The job passes
  only their identity (name, organization and parent), so references to
  Base objects (inventory "AutoDeploy", Base credentials, execution
  environments, organizations) are never deleted.
- **Kept on purpose:** labels (neither the API nor the label module can
  delete one; AAP removes a label itself when it is detached from its last
  object and no job carries it, so labels on job history stay), settings
  (reversal is open work in [TODO.md](TODO.md)) and role assignments (AAP
  deletes them with their objects). A credential type stays while any
  credential outside the removal uses it, because another use case may
  share it.
- **Cascade:** AAP deletes groups, hosts and sources with their inventory
  and schedules with their template, workflow or project. Children of a
  parent outside the use case (for example a schedule on a Base job) are
  deleted one by one.
- Any other declared type (for example execution environments or EDA
  objects) stops the stage before it changes anything; remove those objects
  by hand.
- The catalog entry stays; remove it from `usecase_catalog` in a reviewed
  change once no AAP lists the use case.

Check mode with a local checkout (`cac_repository_path`) shows the planned
deletions of each stage and changes nothing. To verify a live run: the job
succeeds, the use case's templates, workflows, projects, credentials and
inventories are gone on the target, Base objects and other use cases are
unchanged, and the target's CMDB `usecases` list no longer has the key. Run
it again and expect success with nothing deleted and no CMDB commit.

## Testing

### Functional tests

These tests read a deployed AAP through its API. They launch no jobs and
change nothing. Supply `aap_hostname` (explicit HTTPS Gateway URL) and
`aap_oauthtoken` from a protected variables file outside Git. Each command
must exit with zero and report no failed tasks.

**Deployed Base** (needs the project's collections and a private checkout
with its Vault ID):

```sh
ansible-playbook -i <private-checkout>/inventory tests/check-deployed-base.yml \
  --vault-id cac@<vault-password-file> \
  -e cac_repository_path=<private-checkout> -e @/protected/base-check.yml
```

It compares the deployed objects with the private CaC: each project,
inventory, inventory source and job template, the project sync result,
inventory variables and labels, the target Hub image and default EE, and
each job's project, inventory, playbook, credentials, label, prompts and
survey. Stage 70 runs the same check (`tests/tasks/check-deployed-base.yml`)
and `tests/tasks/check-empty-launch.yml` after it applies Base. To check a
repeat run, sync **AutoDeploy Inventory from Git** first, then run Base
again.

### Acceptance tests

The approved end-to-end test: rebuild the selected hypervisor, create a
primary AAP and then a secondary AAP on it, each with the snapshot before
Base. The primary deploys `aap_autodeploy` to itself, then `aap_autodeploy` to
the secondary. Verify job results and that unrelated objects stay
unchanged. TRA, CCNG and AIOps acceptance belongs to their own repositories.

Use-case steps:

1. Install AAP and apply Base. Verify the five VM templates and both use-case
   templates.
2. On the new AAP, select only AAP AutoDeploy and target the same AAP.
3. Check that the job succeeds, the expected templates exist and the CMDB
   lists AAP AutoDeploy for that AAP.
4. Repeat. Expect success without duplicate objects or assignments.

A CMDB entry alone does not prove success. Do not launch the provider
reinstall job to check that its template exists.

## Current state and open work

Details and evidence: [design_decisions_history.md](design_decisions_history.md).

**Verified live** (see the decision history for dates and runs):

- A test installation passed the Base check and the separate retirement
  workflow.
- VM creation, RHEL setup, installation, cold checkpoint creation and the
  standalone configuration workflow passed in a later rebuild.
- The command-line bootstrap of the first AAP passed in the Base execution
  image, including the stage 70 Base checks.

**Not verified yet:**

- a full uninterrupted run through the nested rebuild workflow without
  intervention, and the current code since the latest simplifications
  (the decision history records only YAML or syntax checks for 1.52.0–1.61.0);
- the first managed-AAP deployment from the bootstrap AAP: it found a bug in
  **Deploy defined VMs** (fixed in 1.52.1); the rerun result is not yet
  recorded;
- snapshot restore from `before_aap_config`;
- the live use-case deployment test ([acceptance tests](#acceptance-tests));
- the use-case component scheme (2.11.0): catalog component detection, the
  infrastructure name check and the creation and deletion of **Deploy <use
  case> AAP config** (only YAML and syntax checks so far);
- live runs of **Retire DNS A record** and **Retire HTTPS reverse proxy**
  (2.0.0; only syntax checks so far);
- a live run of **Retire AAP UseCases** (2.10.0; syntax checks and an
  offline check of the removal lists so far);
- the HTTPS proxy live acceptance, live credential injection, VM hostname
  records on a disposable target, and conversion of an existing custom
  Windows login to a Machine credential.

**Open work:**

- Pass one clean installation through Base (immediate milestone), then the
  end-to-end acceptance test and the operator instructions.
- Test VM order playbook and workflow (also removes VM definitions from the
  CaC); not implemented.
- Move the aiops and sniper use cases to the inventory model.
- Proposal, not implemented: verify the RHEL image and AAP bundle, then run
  AAP deployment and the remaining image downloads as parallel branches.
- Reversal of AAP settings and ownership of shared settings are future
  work in [TODO.md](TODO.md); use-case objects have a removal path since
  2.10.0 ([Retire use cases](#retire-use-cases)). They do not block
  deployment.
- Open review findings: [Important_REVIEW.md](Important_REVIEW.md).

**Next safe steps:** finish and check the current live deployment, record its
result in the decision history, then run the acceptance tests on an
authorized test target.
