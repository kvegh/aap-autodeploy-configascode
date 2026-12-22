# AAP AutoDeploy, Configuration as Code

Use `aap-autodeploy-configascode` for the runtime and
`aap-autodeploy-configascode-secrets` for private configuration.
Check out both `main` branches in sibling directories with these names.
Keep any archived checkouts in separate directories.

Version **1.63.0** installs `unzip`, `wget`, `vim-enhanced` and `tmux` on every new RHEL
guest (Configure RHEL OS).
Version 1.62.0 gives the automation accounts of all hypervisors one shared
SSH key pair, reads the fail2ban `ignoreip` addresses of all hypervisors from
the CMDB, and adds the custom website playbook `restore_custom_website.yml`
(job template "website restore MA"); use private AutoDeploy CaC 1.56.0.
Version 1.61.0 drops the unused `aap_hypervisor_ssh_public_keys` from the
access field set; use private AutoDeploy CaC 1.54.0.
Version 1.60.0 keeps one snapshot switch, `aap_checkpoint_before_base`,
removes the stage 52 resume mode (`resume_rebuild_version`) and runs the
"no other guests" rebuild check only where the guest is created.
Version 1.59.0 reduces stage 21 to the port-22-closed and root-refused
checks after the reboot.
Version 1.58.0 reads the Define new VM image catalog from the private
inventory (`vm_os_images`, private CaC 1.51.0).
Version 1.57.1 removes the unused `windows_vm_created` fact and group
from the `windows_vm` role.
Version 1.57.0 reduces the development DNS publication check to two
conditions.
Version 1.56.0 removes the re-checks around the survey update in
**Update Deployable AAP UseCase Catalog**.
Version 1.55.0 removes the AAP source re-check and the post-sync
readback from **Define new VM**; **Deploy defined VMs** imports the definition.
Version 1.54.0 makes the deployed Base check compare the deployed
objects with the private CaC instead of names in public code.
Version 1.53.0 simplifies the cold snapshot in stage 52 and
fixes the bug that blocked it after a successful installer retry.
Version 1.52.1 makes the Define new VM refresh in **Deploy defined VMs**
use the execution environment's Python.
Version 1.52.0 installs `skopeo` on every new RHEL guest (Configure RHEL
OS); private CaC 1.50.0 adds it to the hypervisor base packages.
Version 1.51.2 lets `configure-aap-from-scratch.yml` read the use case
reader's resource types before it applies AutoDeploy.
Version 1.51.1 makes `configure-aap-from-scratch.yml` use the
remote RHEL system Python for the installation on the host, and documents
the offline collections for an execution image as the runner.
Version 1.51.0 removes the `python3.12` install from Configure RHEL OS
again: the execution environment brings its own Python.
Version 1.50.0 keeps the bootstrap AAP out of the CaC: its tokens go to
`aap_bootstrap_creds_file` on the runner.
Version 1.49.0 installs `python3.12` on every new RHEL guest (Configure
RHEL OS); private CaC 1.48.0 adds it to the hypervisor base packages.
Version 1.48.0 adds an optional stable alias to
[Publish DNS A record](#publish-dns-a-record): `dns_alias_name` becomes a
CNAME to the published record and moves to each new deployment.
Use private AutoDeploy CaC 1.47.0.
Version 1.47.0 stores the Gateway tokens of the first AAP, so repeat
runs of `configure-aap-from-scratch.yml` work.
Version 1.46.1 uses the remote RHEL system Python during the
[Base image transfer](#base-execution-image). Use private AutoDeploy CaC 1.45.0.
Version 1.46.0 adds the [first-AAP setup](#set-up-the-first-aap-from-scratch)
from the command line and shares the stage 40, 52, 60 and 70 tasks with it.
Use private AutoDeploy CaC 1.45.0.
Version 1.45.0 keeps synchronized [inventory variables](#verify-deployed-base)
when stage 70 reapplies Base. Use private AutoDeploy CaC 1.44.0.
Version 1.44.0 removes the unused primary-secondary test, the retirement
DNS review and the test retirement mode.
Version 1.43.0 uses the [stored Base image](#base-execution-image)
from Google Drive. Use private AutoDeploy CaC 1.44.0 with this runtime.
Version 1.42.0 allows registry uploads of up to 512 MiB per request
on the [AAP proxy](#automation-hub-registry-uploads).
Version 1.41.0 installs the TRA-dev Podman collection through the Base
project's `collections/requirements.yml`. Version 1.40.0 shows all task output
by default; see [Logging during development](#logging-during-development).
Version 1.39.0 removes the TRA-dev special case from the use-case deployer.
Version 1.38.0 offers choice lists in **Define new VM** and records
guest IP addresses in the CMDB. Version 1.37.0 reads the TRA-dev hypervisor
and guest connections from the inventory. Version 1.36.0 launches the Base
VM jobs by name from TRA-dev. Version 1.35.0 removes the unused TRA-dev CaC
align and preflight jobs. Version 1.34.0 removes the offline guard tests.
The runtime retains the single `vms` map per hypervisor from 1.22.1.
The [TRA-dev AAP connections](#tra-dev-aap-connections) use the same CMDB.
The previous `aap_vms` map remains in Git history. The inventory group
keeps its name.
Use the paired runtime and configuration revisions together. Keep deployment
and retirement paused until the projects, inventory and affected Base jobs
have been refreshed and checked on both controllers.

## Logging during development

Every task and play that handles secrets uses
`no_log: "{{ autodeploy_no_log | default(false) }}"`. The configuration
collection's `aap_configuration_secure_logging` uses the same switch.
During development the default is `false`, so AAP shows all task output,
including secrets (user decision 2026-12-20). For production, set
`autodeploy_no_log: true` once as an extra variable on the job templates or
in the private inventory. Extra variables have the highest precedence, so
this restores the protection in every playbook. Job template verbosity is
unchanged.

## Provider identity safety

Before a provider reinstall, **10 AutoDeploy - Provider reinstall** reads the
private CMDB with the existing CaC repository credential. It stops unless the
selected inventory host, its configured Hetzner server number and public IPv4
address, and the Hetzner Robot response all match. It still requires the
existing three survey confirmations.

The rebuild guard verifies the one selected Ansible play host and its launch
limit. It does not require the shared `hypervisors` inventory group to contain
only that host.

**00 AutoDeploy - Provider server list** is a read-only discovery job. It
reports only Hetzner server numbers and primary IPv4 addresses. Use it to
identify a missing CMDB record. It makes no provider change.

## Retire TRA-dev

Use **Retire TRA-dev** on the AAP that deployed the guest. The deployment
workflow never launches it. This operation destroys the selected VM and
its data. Obtain approval for the specific guest first. Stop new jobs and
hold inventory, DNS and proxy edits until verification finishes. The shared
VM job refreshes Git at launch. The revision checks cannot lock other writers.

1. Use the private definitions for the 1.63.0 runtime. Check the
   **Retire TRA-dev VM** job and the shared **Retire VMs** job. Keep their
   fixed project, inventory, credentials and branch. Use the existing encrypted
   profile. The job derives the hypervisor connection from the inventory.
2. Enter only the deploying AAP version, for example `v03`. The job checks
   the profile, CMDB, domain, MAC, Git definition, inventory and publication.
   An unversioned guest or a conflict stops retirement.
3. The job removes the matching nginx route, dedicated Certbot certificate,
   single-login file and exact DNS A record. It starts **Retire VMs** for the
   verified guest. That job attempts unregistration if the guest answers.
   Check registration separately if the guest was unreachable.
4. Verify the successful child result and the parent checks for disk, DHCP
   and CMDB removal. The parent deletes the unchanged Git file by its blob
   SHA and removes the matching logical host. It refreshes the Git inventory.
   Verify that both AAPs, other names, the reusable profile, credentials,
   job templates and shared inputs remain intact.

If interrupted, check the last completed step before retrying. Reconcile
conflicting ownership first. If the domain and CMDB record are both absent,
the workflow skips the child job to avoid connecting to a reused address.
After Git deletion a repeat requires proof that publication and storage
are absent. The workflow retains the use case for future deployment.

After installing the use case, run the read-only workflow test.

```sh
ansible-playbook -i localhost, tests/check-deployed-tra-dev.yml -e @/private/controller.yml
```

Supply `aap_hostname` and `aap_oauthtoken` through the same protected
input mechanism as the deployed Base test. The account must see the
workflows, nodes, survey, jobs and credential names. Expect exit code zero.
The test checks that deployment can reach only VM preparation and CCNG.
It also checks the separate retirement node, survey and fixed credentials.
It launches no jobs. A live destructive test requires an approved disposable
guest. The new workflow has no live retirement result.

## New TRA-dev installations

Use the paired 1.29.0 configuration and Setup 0.12.0. Keep VM creation,
retirement and use-case launches idle during the switch. Update the source
inventory with the approved account variables from encrypted configuration
before synchronizing Git. Apply Base content on the managed controllers.
Verify the inventory after two synchronizations. The Git inventory no
longer defines the protected account fields. AAP inventory readers can
see the rendered names. Secrets and the personal administrator profile
stay outside the inventory.

The shared VM job verifies the existing hypervisor user's dedicated
Ed25519 pair. It creates a pair only if both files are missing. It injects
the public key when preparing a new RHEL disk. A rerun leaves existing
guests alone. The hypervisor keeps the suffix of its first AAP until its
operating system is rebuilt.

The deploying AAP supplies the version for the shared inventory, CMDB,
libvirt domain, DHCP reservation, disk and proxy login file. For example,
the VM for version v03 is `tra-dev-v03`. Its logical name in Setup and the
CCNG inventory remains `tra-dev`. Its guest hostname uses that logical
name and the configured internal domain. Preserve the existing IP, MAC,
Git identity and login inputs. Check the SSH host key after each rebuild.

Only one development guest may own that address. The role rejects
conflicting domains. It can reuse a matching original guest. After confirmed
retirement, remove the obsolete inventory definition before requesting a
new version. The deployment does not rename running VMs.

Verify actual key login, domain, DNS, service owner and AAP connections
on the authorized deployment.

Environment-specific configuration lives in the private companion
repository `aap-autodeploy-configascode-secrets`. Decisions and their
reasons: [design_decisions_history.md](design_decisions_history.md).
Open overengineering review findings: [Important_REVIEW.md](Important_REVIEW.md).

## Base and TRA-dev ownership labels

Base defines nine shared job templates and both inventories with `aap_base`. Stage 70 fixes this owner independently of the optional `aap_autodeploy` catalog entry, which retains `aap_autodeploy`. The same Base label applies to any declared Base workflows and schedules. The optional TRA-dev catalog entry and its own templates use the exact label `tra-dev`, as selected by the user. Shared Base jobs retain their `aap_base` owner when TRA-dev calls them. SCM projects, credentials and execution environments do not expose editable label associations in this Controller interface. Historical job records are not relabeled.

The deployed Base check verifies `aap_base` on each shared template and inventory. Label changes do not launch an optional use case or a guest. Existing installations require their own authorized label migration; the v44 cold restore and Base redeployment are tracked separately.

The user also requires VM provisioning to start when deploying a VM-requiring
use case. TRA-dev must provide a VM deployment job and a separate CCNG
installation job targeting that prepared VM, while reusing the generic Base
VM jobs. Version 1.13.0 supplies the automatic prerequisite workflow and
separate jobs. Source validation does not establish a successful live guest
or CCNG deployment.

## Planned end-to-end verification

The user-approved test starts with a bare-metal rebuild of the selected hypervisor. It creates a
primary AAP and then an additional secondary AAP on that same hypervisor.
Both installations must retain a snapshot immediately before Base.
The primary AAP deploys `aap_autodeploy` to itself, then deploys
`aap_autodeploy` and `tra-dev` to the secondary AAP. Verify the actual TRA guest
and CCNG functional workflows, job outcomes and preservation boundaries.
This is the acceptance scope. The authorized rebuild has started; the complete
sequence has not passed. Exact
targets, destructive authorization and execution state belong in protected
project records. This plan adds no runtime workflow or address-management table.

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
**Deploy defined UseCases to AAP** job template. Each managed AAP must be able to
deploy selected AAP use cases to itself or any other managed AAP.

Base also provides **Update Deployable AAP UseCase Catalog**. The first
**Deploy defined UseCases to AAP** form must offer `aap_autodeploy` and `tra-dev` with
no preselection. Enter one target AAP inventory name. Selecting
[TRA-dev](#optional-tra-dev-deployment) deploys and starts its infrastructure workflow.

Base includes [Publish DNS A record](#publish-dns-a-record) and
[Publish HTTPS reverse proxy](#publish-https-reverse-proxy). Apply matching
Base configuration before selecting a use case that needs these jobs.
The new templates and their live behavior still require verification.

**AAP AutoDeploy** is an optional use case. Deploy it on an AAP that
needs to install another AAP. It adds the job templates for hypervisor
setup, AAP installation and AAP configuration. It uses the shared Base
job template to create the AAP VM.

### Publish DNS A record

In **AutoDeploy** inventory, set the launch limit to one exact hypervisor
name. Supply a lowercase relative `dns_record_name` such as `service.v01`.
The inventory supplies the zone, public IPv4 and TTL. The job uses only
the DNS credential. It refuses aliases, IPv6 records, conflicting addresses
and incomplete provider responses. It reuses stage 11 to create a missing
record or reconcile the TTL of a matching address. It waits for the public
A answer before returning success. Avoid concurrent edits to the same name.
The provider read and write are separate operations.

Optional `dns_alias_name` (relative, for example `redhat`) adds a stable
alias. After the A record, the job points the CNAME `<alias>.<zone>` at
`<dns_record_name>.<zone>`. It creates a missing alias, replaces an alias
with another target and keeps a matching one. The alias therefore always
follows the latest deployment; the previous target loses it. An A or AAAA
record on the alias name stops the job without a change. The job waits for
the public CNAME answer. A certificate for the alias needs that answer,
because the alias then resolves to this hypervisor. Omit the input to
publish only the A record.

The project collections do not cover the GoDaddy v3 zone record queries
and updates used here. `ansible.builtin.uri` checks the three record types
and uses the provider record ID for updates, also for the alias CNAME. A public resolver verifies
the result independently of the provider.

### Publish HTTPS reverse proxy

After DNS succeeds, use the same limit and relative name. Supply
`proxy_guest` as the exact VM inventory name and `proxy_port` as its
integer HTTP port. The job takes the internal address from that guest.
It checks ownership, a direct public IPv4 answer, no IPv6 answer and the
existing nginx service on ports 80 and 443. Use a prepared hypervisor with
the challenge webroot and an existing production Certbot registration.

The shared job uses only the hypervisor SSH credential. Before launch,
supply a nonempty regular file at `/etc/nginx/<guest>.htpasswd` with
owner `root`, group `nginx` and mode `0640`. The job rejects linked files.
It has no Vault or password-list access. nginx removes the proxy authorization
header before forwarding requests. The application controls its own sign-in.

The playbook uses native Ansible modules for files and service reloads.
These local checks preserve the hypervisor's existing configuration.

- `systemctl is-active` and client version checks confirm the existing
  service and tools without starting services or installing software.
- `runuser` tests actual file access as the nginx worker. A root file
  check alone cannot establish that access.
- Certbot retains its existing account, challenge webroot and renewal
  configuration. The certificate system role uses a different manager.
  For a missing certificate, require one existing account with renewals.
  Refuse incomplete certificate files. Do not register a new account.
- `openssl verify` checks hostname, validity and trust with the edge's
  certificate store before publishing the site.
- `nginx -T` checks the complete active configuration for name conflicts.
  `nginx -t` validates the changed configuration before reload. On failure,
  the recovery block restores or removes only the changed virtual host.
  Inspect DNS, the authentication file and the certificate separately.

Live acceptance requires public DNS, trusted TLS, a BasicAuth challenge,
authenticated access to the intended service and a repeat run without
unintended changes.

### Optional TRA-dev deployment

Selecting **tra-dev** in **Deploy defined UseCases to AAP** deploys its
`usecase-infra` CaC on the selected AAP, then automatically starts
**Deploy External Prerequirements: tra-dev** and waits for success. The
catalog entry uses the same private repository and branch as Base. Base
only supplies the catalog choice; it never creates the development guest.

The prerequisite workflow runs two job templates in order.

1. **Deploy TRA-dev VM** uses **Define new VM** when registration is needed.
   It launches the three Base VM jobs by name. It checks only that the
   **Deploy defined VMs** form still has its VM name field.
   It verifies the inventory, runs **Deploy defined VMs** for that VM and
   runs **Configure RHEL OS**. Setup 0.11.0 prepares the guest and checks
   the [AAP MCP connections](#tra-dev-aap-connections). The caller sets `agentic_external_https: true`
   and `agentic_install_command_center: false`. It checks the dedicated CCNG
   inventory and runs any selected optional MCP jobs. For HTTPS publication,
   it prepares the guest's proxy login and waits for **Publish DNS A record**
   and **Publish HTTPS reverse proxy** in that order. Each required child
   must succeed before the next step.

2. **Deploy Command Center NG for TRA-dev** uses CCNG's existing public
   `ansible/deploy_command_center.yml` on its `main` branch. It receives the
   dedicated **TRA-dev** inventory and Machine credential backed by the
   shared protected values. It also receives **TRA-dev Codex login**
   for that single guest. Only success of the first job enables
   this node. No temporary file or secret is passed as a workflow artifact.

Use the paired private AutoDeploy CaC 1.44.0. The TRA-dev use-case CaC reads
its values like every other use case: the `vaulted_tra_dev_*` entries and
`vaulted_linux_login` from `credentials/all_creds.yml`, and the protected
account settings, which the deployer loads for every use case. The Codex login
is `vaulted_tra_dev_codex_auth_json` in the same file. Every job that loads
`all_creds.yml` can read it; the user accepted this until the security review
in [TODO.md](TODO.md). The deployer has no TRA-dev special case (1.39.0).

The existing configuration roles install the [AAP custom credential type](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.7/secure-assembly_controller_custom_credentials)
before its credential. Both use the name **TRA-dev Codex login**.
The required secret multiline field `auth_json` supplies the extra variable
`command_center_codex_auth_json` only to **Deploy Command Center NG for
TRA-dev**.
On repeat deployment, `update_secrets: false` keeps the stored AAP login.
Changing the Vault input alone does not rotate an existing credential.

All TRA-dev-owned label-capable objects carry `tra-dev`; shared Base jobs
retain `aap_base`. The CCNG job also retains `ccng`. CCNG uses `hosts: all`,
so its dedicated inventory must contain only the validated development
host. The preparation job checks its complete host list and destination
before it can succeed; an unrelated host stops the workflow without deletion.
Keep the profile, inventory and workflow definitions stable during deployment.

`credentials/tra-dev.yml` remains whole-file Vault encrypted. Selection
loads it in a protected namespace to render the guest inventory and Machine
credential. The owner is the deploying AAP's hypervisor in the Git inventory.
The VM job builds the hypervisor connection from that host and the access
settings, and the direct guest connection (also for Setup) from `agentic_vm.ip`,
port 22 and the automation account, with strict host key checks. It rechecks
image, addresses, resources, authorized keys and saved MAC against the Git
inventory. A matching definition is reused and synchronized; a conflict or a
guest on another owner stops before VM changes. Source publication does not
change the private profile.

Use case selection and VM preparation share the same development profile
loader. It checks allowed guest field names before resolving references to
other guest variables. This keeps the VM address, account and home directory
available to the CaC while rejecting controller overrides.

#### TRA-dev AAP connections

Before promoting AutoDeploy 1.26.0, verify that Setup 0.11.0 is available
on the Setup repository's `main` branch. The caller downloads that branch
at job time. If peers are present, an older caller without the peer file
input stops the job before provisioning.

The AAP that runs **Deploy TRA-dev VM** supplies the default MCP endpoint. The
authenticated Gateway must match the configured AAP name and DNS zone.
The AAP and development guest must use the same hypervisor. Before VM
changes, the job resolves the inventory address rule and checks the
private AAP range. Only the nested Setup run receives `TRA_AAP_MCP_URL`
(`https://<private-address>:8448/mcp`) and `TRA_AAP_MCP_CA` (the complete
AutoDeploy CA in PEM format). The protected profile reads the inherited
`AAP_TOKEN` or `CONTROLLER_OAUTH_TOKEN` directly. Keep the token out of
command arguments, artifacts and generated environment overrides.

The deploying AAP's installation suffix determines `ccng.vNN.<zone>`.
The protected profile, CCNG origin, DNS name and port must agree. A primary
AAP can deploy the use case to a secondary AAP. In that case the guest uses
the secondary AAP as its default.

For guest preparation and the optional MCP jobs, AutoDeploy reads the
CMDB path from `inventory/group_vars/all/cmdb.yml` in the same private
checkout. Every owner must have a `vms` map. Any legacy `aap_vms` map
stops the job, even if the owner also has a `vms` map. Keep the
`aap_vms` inventory group for the separate guest identity check.
Only entries with `kind: aap` qualify. The deploying AAP must
belong to the guest owner. For each additional AAP, the Stage 60 file
`credentials/<vm_name>-creds.yml` identifies a deployed peer. A missing
file counts as a reservation. The job reports the count and skips those
reservations. This selection runs at job time and does not check VM power.

The job rejects duplicate ownership, an invalid token or an inventory
mismatch. It stops on a deployed peer on another hypervisor because the
current inventory rules verify a private route only on the guest owner.
Each peer needs a unique private endpoint and alias `aap-mcp-vNN`.
AutoDeploy reads the peer's existing Vault-encrypted MCP token. It writes
the peer map under `agentic_tra_aap_peers` in a temporary JSON file with
mode `0600`. Setup receives only the path in `agentic_tra_aap_peers_file`.
The job removes the file with its private scratch directory.

Setup stops if a client has local edits or an incomplete set of previously
managed peers. Inspect both clients before retrying. Preserve local changes
and resolve the discrepancy with the operator. Do not copy tokens into
launch variables, client logs or workflow artifacts.

#### HTTPS and optional MCP services

For HTTPS, **Deploy TRA-dev VM** reads one central Vault-encrypted password
list using its existing private repository access. The protected guest
profile names the requested login. Only a single matching entry can be
installed on the validated hypervisor. Missing or duplicate entries stop
publication. The parent refuses an existing guest file with other logins.
The controller reads the central file through the GitHub Contents API
to avoid cloning a second repository. No password list, hash or login
is a survey input or artifact.

**TRA-dev - Configure Linux MCP** and **TRA-dev - Configure Zabbix MCP**
are independent jobs for an existing guest. Both default to off during
deployment. Enable either in protected CaC or launch its fixed template
later. Supply only authorized settings in whole-file Vault encrypted
`credentials/tra-dev-optional-mcp.yml` under `agentic_optional_connections`.
An optional job tests the selected service and AAP. It skips provisioning,
publication and CCNG installation. A normal repeat preserves recognized
connections without enabling additional services. Run changes to the same
guest sequentially.

The VM job needs the Base repository writer, Vault and local AAP API
credentials, the existing shared Setup reader and the protected development
profile. The Setup playbooks need `containers.podman` 1.21.2. It is one
entry in `collections/requirements.yml`, so the **AAP Base** project sync
installs it from the private automation hub. The private `aap-config`
community remote lists the same pin; stage 70 syncs it into the hub.
The nested Setup CLI inherits the job's `ANSIBLE_COLLECTIONS_PATH`,
which includes the project-installed collections. Native
controller modules manage child jobs and inventory updates. The existing
Ansible CLI caller preserves Setup's complete playbooks and independent
inventories; no module provides that whole-playbook execution boundary.
The caller removes its temporary checkouts and Vault password file on
success or task failure.

For an authorized live test, deploy the use case and verify the prerequisite
workflow starts automatically. Verify the selected VM, both workflow jobs
and every required child. From each client, perform a read-only MCP tool
call on the default and each deployed peer. Verify that each result comes
from the expected AAP. Check HTTPS and CCNG's functional tests. Confirm that only the CCNG job has
the Codex credential. Check Codex login status as the service account
without printing the credential. Repeat the deployment and verify login
still works. Check other native logins separately.
A repeat must preserve the guest identity and CMDB mapping. Verify any
selected optional tool on its approved target. Live acceptance is pending.

### Use case project structure

The deployer checks three standard directories in the selected use case.
Omit any stage the project does not need. Keep at least one stage in each
catalog project so a wrong checkout cannot pass as a successful deployment.

1. `usecase-infra/` supplies the job or workflow and the AAP objects it
   needs to prepare **external** resources such as VMs or nginx virtual hosts.
2. `aap-config/` supplies AAP settings.
3. `aap-content/` supplies AAP objects such as inventories and job templates.

Use the CoP filetree layout in each directory. The directory names are
fixed. The CMDB has no per-stage path settings.

Each project declares its own Ansible collection requirements in its
repository.

The **source AAP** is where the operator launches **Deploy defined UseCases to AAP**.
The source and target can be the same AAP.

One generic **Deploy defined UseCases to AAP** job template on the source deploys
one catalog entry to one target per run. Each use case supplies its own
CaC. Launch the same template again for another use case.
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

On each deployment, **Deploy defined UseCases to AAP** must immediately apply the
enabled or disabled state declared in the project's CaC for each schedule
and rulebook activation. An enabled schedule or rulebook activation can
start jobs automatically when its conditions are met.

For example, deploying the Assistant Team use case creates its AAP objects.
Run its installation jobs separately to install the application.

The current rewrite excludes automatic checks for conflicting AAP
settings across use cases. If two use cases set different values for
the same setting, a later deployment can overwrite the earlier value.

The **Deploy defined UseCases to AAP** form must show every implemented and reviewed
use case in the catalog. Choose one target AAP and one use case.
An empty selection ends the job before repository access.

The `usecase_catalog` mapping in `cmdb_state.yml` holds reviewed projects.
For example, the following entry would offer one project named `example`.

```yaml
usecase_catalog:
  example:
    repository: owner/example-config
    ref: main
    project_label: example
    token_variable: vaulted_example_read_token
```

Omit `token_variable` for public repositories. For protected repositories,
reference a Vault variable in `credentials/all_creds.yml`. Keep its value out
of the catalog. A separate project has its stages at the repository root.
AutoDeploy uses the same repository and ref as Base. It reads its own
stages under `usecases/aap_autodeploy/` so Base stays separate.

Stage 70 reads the catalog and installs the survey. After
publishing reviewed catalog changes, run **Update Deployable AAP UseCase Catalog** on each AAP that offers the choices. It takes no input and reads
the private repository and the local AAP API using the Base credentials.
It updates only the existing **Deploy defined UseCases to AAP** survey. It stops
on missing or invalid entries. No assignment, Hub sync or guest creation
occurs during a survey update. To test it, compare the two required fields
and all choices with the catalog. Run it again and verify no changes.

For each AAP, the `usecases` list in `cmdb_state.yml` records which use
cases belong on it. After a rebuild, apply the base configuration first,
then redeploy the assigned use cases. Check the job results to confirm
success. The rewrite keeps no other use case state.

### Use case launcher

[Deploy defined UseCases to AAP](playbooks/usecase-deploy.yml) takes a single catalog
key (`usecase_name`) and a CMDB VM name (`usecase_target_aap`). Lists and
the old `usecase_names` input are rejected. Launch the Base job without
a host limit. Base supplies the private repository,
branch, CMDB settings, Git write credential and Vault credential.
Stage 60 supplies the selected AAP's Gateway write token in its credentials
file. Only approved projects should have access to this deployment process.

The launcher reads one checkout per selection. Stage discovery reads only
declared resource lists. Guest settings can reference values supplied later
by the guest setup job. External projects can supply
`vaulted_` variables in `env_variables.yml`. AutoDeploy uses its shared
credentials file. The launcher checks the selection, appends new assignments
and keeps prior ones. As in stage 30, the GitHub contents API checks the
current file revision during the write. A concurrent edit stops that write.
A failed deployment can leave a desired assignment in the CMDB.

Repeating an existing assignment makes no CMDB write or Git commit. It still
applies the selected stages, so a saved assignment does not skip repair of
a partially completed deployment. Other assignments and the counter remain
unchanged.

All stages run in order on localhost. Keep the AAP Base inventory free of
CaC resource variables. They could add objects to the first stage. Before
each further read, the launcher clears prior objects and the reader's
working lists. It dispatches only populated resource types. Recheck the
list names in [the stage tasks](playbooks/tasks/usecase-apply.yml) when
upgrading `infra.aap_configuration_extended` from 4.13.1.

Each stage file must contain a variable mapping. The launcher checks
each file before dispatch. Use the CoP filetree names for templates,
workflows, inventories, projects and schedules. A second list under a
short alias can override the validated objects, so the launcher rejects
that combination.

Define the project label in each organization that receives inventories.
The launcher adds it to templates, workflows, schedules and inventories.
Explicit labels take precedence over exported `related.labels`. Keep
schedule label prompts compatible with the target template. Inventory
lookups match both name and organization. The inventory module in
`ansible.controller` 4.8.11 has no label parameter. The playbook uses
the existing Gateway token to associate missing labels through the API.

The prerequisites template must
accept `deployment_version` through an enabled survey or extra variables.
The deployer waits for success before it processes dependent content.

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
  hypervisor's `vms` with kind `aap`, its FQDN, role `guest` and no use cases, increments
  the counter and writes the file back through the GitHub contents API. The
  file is changed as YAML data (`from_yaml`, `combine`, `to_nice_yaml`) and
  written with a fixed comment block.
- **New run of a failed deployment:** give the version at launch
  (`deployment_version`, for example `v43`). Its AAP VM must be in
  `cmdb_state.yml` on the selected hypervisor. The file does not change.
- **Limits:** two digits (`v01` to `v99`). Never reset or lower the counter:
  a lower number would reuse old DNS names.
- **Retire:** the instance retire removes the AAP VM from `cmdb_state.yml`
  before physical cleanup, then removes its generated credentials and inventory
  file. An absent CMDB entry alone does not prove cleanup completed.

## Data layout of the private repository

The private companion repository has three parts. Values that the code
calculates (for example `vm_address`) are not stored.

| Part | Leads on | Written by | Encryption |
| --- | --- | --- | --- |
| `inventory/` | how an existing thing is configured | people | none (no secrets) |
| `credentials/` | secret values, delivered as AAP credentials | people; stage 60 for new AAP tokens | inline Ansible Vault (vault ID `cac`) |
| `cmdb_state.yml` | what should exist | stage 30, use-case assignments and VM deployment and retirement jobs | none (not a secret store) |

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
  ahvb:
    vms:
      demo-guest:
        fqdn: demo-guest.internal.example
        kind: rhel
      aap27-v41:
        fqdn: aap27.v41.example.invalid
        kind: aap
        roles:
          - primary
        usecases:
          - aap_autodeploy
          - aiops
      aap27-v42:
        fqdn: aap27.v42.example.invalid
        kind: aap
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

Removing use case objects and restoring previous AAP settings are
deferred. Deployment still applies the selected use case's external
prerequisites, settings and content. VM and AAP instance retirement
remain separate operations.

## Repository downloads

Use the repository credential for the initial GitHub API request only.
The archive download follows a temporary redirect without forwarding
the authorization header. Keep the shared input assignment hidden in
job output. Verify the download during installation and check the
selected-project path with sample data before live use.

## External service credential

The optional AAP AutoDeploy use case supplies one custom credential,
`AutoDeploy - External Services`, to the provider reinstall, hypervisor
DNS publication, image download, hypervisor setup and "website restore MA"
templates. Each job receives the Robot username and password, GoDaddy token
and Drive configuration, plus two optional fields: the shared SSH private key
of the hypervisor automation accounts (`hypervisor_ssh_private_key`) and the
Git credential-store line of the custom website
(`custom_website_git_credentials`). This reduces the number of credential
definitions but gives each job access to all protected inputs. Keep all
values encrypted in the private CaC.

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
credentials are to be separated later. After a hypervisor rebuild, the other
hypervisor's `known_hosts` still holds the old host key; remove it with
`ssh-keygen -R "[<address>]:<managed port>"` as the automation account.
Verified 2026-12-22 through AAP on both hypervisors: same key fingerprint on
both, automation account login in both directions, both addresses in
fail2ban's `ignoreip`, managed port open.

## Custom website (website restore MA)

`playbooks/restore_custom_website.yml` sets up one static website on a
hypervisor: a system deploy account with the stored Git credential, a clone
of the site repository, a Let's Encrypt certificate (issued by certbot only
when none exists), the nginx vhost (aliases redirect to the main domain) and
a systemd timer that runs `git pull --ff-only` every minute. The settings are
`custom_website_*` in the hypervisor's private `host_vars`; the job template
"website restore MA" limits the run to that hypervisor. Rerunnable: the
checkout is never updated by the playbook, so a second run changes nothing.
There is no removal playbook for the website (user decision 2026-12-22); the
job template is removed with the AutoDeploy use case.

Verified 2026-12-22 from a local run against the production hypervisor with
the private inventory: the first run changed only comments in the vhost and
units (the site had been restored by hand from backup the same day), the
second run reported zero changes, and the site answered HTTPS 200 with a
valid certificate. The AAP job template run of the same day reported zero
changes.

Changing the input fields of a custom credential type that a credential
already uses fails in AAP with HTTP 403. To add fields, delete the credential
and its type in the target AAP and apply the use case again (done for
`AutoDeploy - External Services` on 2026-12-22).

## Automation Hub registry uploads

Stage 52 sets the NGINX request body limit to 512 MiB for `/v2/` only.
Registry uploads use the same verified HTTPS upstream as other AAP
requests. The login rate limit and other paths keep their existing settings.
Publishing the template does not update a running proxy.

For an existing proxy, verify the registry limit and run `nginx -t`
before the first upload. Stage 70 does not change the proxy.

## Base execution image

Stage 60 configures collection remotes. Stage 70 uses the selected
hypervisor to supply the execution environment (EE) to the target Hub.
It needs no image from another AAP. The collection syncs are unchanged.

Before upgrading an existing deployment controller, refresh its AutoDeploy
use case with the matching private configuration. Confirm that
**70 AutoDeploy - AAP base content config** has **AutoDeploy - Hypervisor SSH** alongside
the repository and Vault credentials. Sync **AutoDeploy Inventory from Git**
to load `aap_base_ee`. A project sync alone does not attach credentials.
Sync the inventory once before ad hoc work on a new target or one that
lost its Git settings with older code. Stage 70 preserves existing Git
values. It does not import missing ones. Keep inventory updates separate
from the Base run so the two operations cannot overwrite each other.

On a standard installation, stage 22 must already have configured rclone.
Stage 70 installs `skopeo` from RHEL 9 x86_64 BaseOS and AppStream only.
The SSH tasks use the remote host's `/usr/bin/python3` with `python3-dnf`.
Previous local tasks can discover a Python path that exists only on the
runner. The interpreter setting applies only to the transfer block.
It signs in to the target Hub using the existing Base account. An identical
tag and digest skip the download and upload. A different digest or an
access error stops the play. A missing tag starts a Drive download. The
play checks the archive SHA-256 before extraction and the manifest digest
before upload. It checks the destination again before configuring the EE.

The [transfer tasks](playbooks/tasks/aap-base-ee.yml) use `rclone copyto`
with the stage 22 configuration. The pinned collections have no equivalent
Drive transfer. CoP manages Hub objects. Its [EE Builder](https://github.com/redhat-cop/ee_utilities/blob/devel/roles/ee_builder/tasks/00_build_ee.yml)
builds an image before pushing. [Podman can change layer digests](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.7/administer-proc_obtain_images).
[Skopeo](https://github.com/podman-container-tools/skopeo/blob/v1.22.2/docs/skopeo-copy.1.md)
can copy the extracted directory with `--preserve-digests`. Its login
reads the password from standard input. The play removes the private
transfer directory and login file on completion or task failure.

For an authorized test, run **AutoDeploy - Configure AAP through Base**
for an assigned test guest with an empty Hub. Expect one upload, a
matching digest and successful [Base checks](#verify-deployed-base).
Repeat stage 70 for the same guest. Expect no download or upload.
Check an authorized job that runs with the selected EE separately.
For the [temporary first AAP](#set-up-the-first-aap-from-scratch) the
runner downloads the archive and the play copies it to the AAP.

The existing instance retirement removes that guest's Hub and proxy.
It retains the shared hypervisor tools and Drive archive. Existing synced
repositories are left in place. If one lacks the required image, stop
and check repository ownership before attempting a migration.

## Automation Hub startup

After a reboot, Gateway login can work before Automation Hub is ready.
Stage 60 checks the [AAP 2.7 Hub health endpoint](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.7/whats_new-aap_27_2026_06_17)
before creating tokens or applying configuration. The Hub collection
manages registry objects but has no health probe. The built-in URI task
requires HTTP 200 over trusted HTTPS without credentials or redirects.
It proceeds immediately on success. It waits ten seconds between attempts
and uses `aap_public_ping_retries` (default 60). Each request has a
ten-second timeout. If the check fails, inspect Hub and resume configuration
for the same guest after recovery. Keep the existing installation.

In **AutoDeploy - Configure AAP through Base**, check the stage 60 job
events for the assigned guest. The Hub check must pass without changes
before the platform tasks run. Stage 70 tests the deployed objects and
launcher separately.

## Rebuild through Base and retire a test AAP

Use a dedicated test hypervisor with a verified provider identity, its
private inventory and the credentials described in the companion CaC.
Make sure there are no unrelated guests or active deployments. Keep one
allocator active. Confirm authorization for the server erase and certificate
registration before starting.

- **AutoDeploy - Rebuild through Base** erases the selected server. Enter
  its provider number, primary IPv4 address and `ERASE` followed by a space
  and the server number. The workflow sets `autodeploy_rebuild: true`.
  It requires one hypervisor and no inventory guests before reinstall.
  Stage 30 requires an empty AAP assignment and allocates the next number.
  Its results supply the VM name and deployment version. After inventory
  sync, the VM job requires exactly that guest on the same hypervisor;
  this is the only check that the hypervisor owns no other guests.
  The final node calls the VM-through-Base workflow below, which requests
  the cold checkpoint. Verify every node in all three workflows, including the
  stage 70 deployed check.
- **AutoDeploy - Deploy AAP VM through Base** starts with a prepared
  hypervisor, allocates a new AAP assignment and runs the shared VM creation
  and RHEL preparation jobs for only that new guest. It continues through
  AAP DNS, certificate and installation, saves the cold pre-configuration
  checkpoint, then calls the configuration workflow. It does not erase the
  hypervisor or retire existing guests; another assigned AAP can remain there.
  The full rebuild workflow also calls this middle workflow after preparing
  its dedicated hypervisor. Its fixed `aap_checkpoint_before_base: true` is
  the only snapshot switch, so both paths save the same cold checkpoint.
  Standalone stage 52 runs do not request it.
- **AutoDeploy - Configure AAP through Base** runs stages 60 and 70.
  For a standalone launch enter the version assigned to the installed
  VM, including the `v` prefix. A nested launch inherits it from stage 30.
  Both stages check the inventory and the VM owner before configuration.
  This workflow neither restores a snapshot nor provisions a new VM.
- **AutoDeploy - Retire AAP** is a separate, destructive workflow.
  Enter one exact AAP VM name.
  It removes the CMDB entry, guest, associated files, web configuration,
  certificate, A record and guest credentials. It removes the inventory
  file last. The second node refreshes the inventory. Verify removal and
  an unchanged counter before the next test. Retirement never starts a
  rebuild.

On failure, check the last completed operation before retrying. Repair the
affected stage and finish the current deployment with the assigned version.
Repeat the full rebuild only when the changes require it. Keep the
successful test installation for configuration and use case tests.

If a rebuild stops **before the first installation**, verify the assigned
VM, successful prerequisite jobs and absence of an earlier install.
Continue at the failed step. A direct stage 52 launch installs without the
cold snapshot. Then start **AutoDeploy - Configure AAP through Base** with
the same version. Recovery does not prove an uninterrupted full workflow.

### Cold checkpoint before configuration

When `aap_checkpoint_before_base` is true, `playbooks/52-aap-install.yml`
takes this checkpoint after a successful installation (the installer may
retry once) and requires no generated platform credentials. Use a dedicated RHEL 9.4 or newer
hypervisor and one file-backed qcow2 disk. The play requests a graceful
shutdown, waits for `shut off` and creates the atomic
[external disk snapshot](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/configuring_and_managing_virtualization/creating-virtual-machine-snapshots_configuring-and-managing-virtualization)
`before_aap_config` without RAM. It always starts the guest again. virsh
refuses an existing snapshot name or overlay file. A failure blocks
stage 60, which waits for the Gateway and Hub after the restart.
If the shutdown state is uncertain, inspect it before starting the VM.
Never overwrite an existing checkpoint or force off the guest.

For a clean configuration retest, first confirm that discarding later
guest changes is intended. Stop other deployments, verify the guest UUID
and snapshot, cleanly shut down that guest and confirm power off. On its
hypervisor use `virsh snapshot-revert <guest> before_aap_config`, check
the selected disk chain and start the same guest. Verify administrator
access. A revert leaves external state intact. Reconcile only the generated
token file for that guest after confirming that its tokens no longer exist.
Preserve the inventory, counter and desired assignments. Launch the
configuration workflow with the existing version. Reapply selected use
cases after Base passes. No automatic revert occurs.

After a live rebuild check the named external snapshot from stage 52,
then the deployed Base test in stage 70.

## Generic VM jobs

### Define a new VM

The private Git inventory is the VM catalog. The use case catalog lists
software you can install on an AAP. A generic VM definition needs no
use case entry. Reserve AAP names and addresses for stage 30.

1. Check the available resources and installed images of the hypervisor.
   Reserve an unused IPv4 address in the address range of your project.
   The CMDB lists the IP addresses of the registered guests. Check for
   unmanaged devices separately.
2. In Base, start **Define new VM**. Select the hypervisor and the address
   range. Enter a new lowercase DNS label and the IPv4 address. Use up to
   63 characters for RHEL. For Windows, use up to 15 and include a letter.
   Avoid group names and special names.
3. Choose an operating system. The private `vm_os_images` map in
   `inventory/group_vars/all/images.yml` maps each survey choice to its
   image; the image must be on the hypervisor's `images_download` list. Set the
   virtual CPU count. Select 2, 4, 8, 12, 16 or 20 GiB of memory. The
   definition stores it as `memory_mib`. For RHEL, leave the disk field
   empty to keep the image size, or select 20, 40 or 60 GiB. Windows uses
   the image disk size. The job builds one internal interface. The optional
   `define_vm_mac` field retains an existing unicast MAC address in colon
   notation. Letter case is normalized to lowercase. Omit it or leave it
   empty to keep the stable MAC derived from the hypervisor and VM name.
   Invalid, multicast, all-zero, gateway and known guest MACs are rejected
   before a Git write.
4. Check that the job succeeded. It commits `inventory/vms/<name>.yml`.
   **Deploy defined VMs** imports it, because its **AutoDeploy** inventory
   syncs from Git on launch. The job needs no SSH access and creates no
   disk, DNS record, DHCP reservation or running VM.
5. To provision, start **Deploy defined VMs** with exactly that name.
   **Leaving the name blank in the form creates all missing VMs.**
   An API caller must omit `deploy_vm_name` for that behavior. A supplied
   empty string, wildcard, list or unknown name fails. For RHEL, run
   **Configure RHEL OS** with the same name in `vm_names`.
   Confirm the guest and its network before you deploy software.

`playbooks/tasks/vm-define-choices.yml` builds the hypervisor choices from
`hypervisors` in the CMDB and the range choices from
`net_internal.address_ranges`. A range choice reads `<name> - <start>-<end>`;
the job uses the name. Stage 70 applies the lists. **Deploy defined VMs**
refreshes them after its CMDB registration with the **AutoDeploy - AAP API**
credential. After any other change to either source, run Base again.

For now, deploy each use case to one target AAP. Preserve its saved MAC,
IP address and hostname. **Deploy defined VMs** records each verified guest's
`ip` in `hypervisors.<hypervisor>.vms.<name>` of the CMDB, and stage 30
records it for AAP reservations. Retirement removes the entry. This is a
record, not an allocator; central MAC/IP/hostname management is deferred.
TRA-dev forwards its saved MAC to the same shared definition job. Its owner,
image, network, account and existing-guest checks remain mandatory.

The job checks a single revision with `ansible-inventory --list` because
a separate directory inventory needs Ansible's own group and host resolution.
The current address plan uses /24 networks. The job excludes the gateway,
network, broadcast, dynamic pool, AAP range and known interface conflicts
on that hypervisor. It cannot detect live leases or unmanaged guests.
Limit execution rights to operators who may change private inventory.

GitHub's [commit operation](https://docs.github.com/en/graphql/reference/commits)
checks the branch revision in the same request as the write. A file-only
check would miss a concurrent reservation in another file. No certified
module in the pinned stack performs this operation. Ansible Controller
handles the [inventory sync](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.7/administer-proc_controller_add_source)
and result queries. If a job fails, check Git first. If the file exists,
review it and sync the source again. If absent, check for conflicts before
repeating the form. The job does not edit or remove an existing definition.
A later unfiltered deployment can create any registered VM.

For a deployed test, use an authorized disposable guest and an unused
address. Complete steps 1–4, compare the Git file and controller inventory,
then repeat the same form. Expect rejection with no second write. Verify
the hypervisor still has no new guest. Remove only the test definition
through the approved Git procedure and sync the source before other jobs run.
Stage 70 checks the forms and bindings without creating a VM definition.

### Inventory format

All VMs are hosts in the private CaC inventory, in the group of their OS
(`rhel_vms`, `windows_vms`, `linux_vms`; the group sets `vm_os` and the
connection). Each VM's host_vars:

```yaml
vm_hypervisor: ahvb            # inventory host of its hypervisor
vm:                           # role entry of rhel_vm or windows_vm, without name
  fqdn: demo-guest.internal.example
  mac: '52:54:00:00:00:80'
  ip: 192.168.42.80
  vcpus: 2
  memory_mib: 4096
  disk_size: 20G
```

| Playbook | Runs on | Input | Does |
| --- | --- | --- | --- |
| `vm-define.yml` | localhost | Define new VM form | registers one new guest in private Git |
| `vm-deploy.yml` | `hypervisors` | optional `deploy_vm_name` | creates one named guest or all missing guests |
| `vm-setup-rhel.yml` | the named VMs | `vm_names` | registers, grows and updates new RHEL VMs (after an inventory sync) |
| `vm-shutdown.yml` | the named VMs, delegated to their hypervisor | `vm_names` | shuts down: guest, ACPI, power off (role `libvirt_vm`) |
| `vm-retire.yml` | the named VMs, delegated to their hypervisor | `vm_names` | unregisters RHEL guests, removes VM, files by name, DHCP entries (role `libvirt_vm`) |

The flow: a job writes the VM into the CaC inventory, the inventory source
syncs, `vm-deploy.yml` creates it, then the OS job configures it as an
existing inventory host. Removing the definition from the CaC belongs to the
test VM order workflow (not implemented yet).

### VM registration and retirement

#### VM hostnames

CaC configures the host. The CMDB records its assigned hostname for lookup.
Stage 30 selects the deployment version, evaluates the inventory naming
rule and saves the same full name in the AAP inventory host (`vm_fqdn`)
and its CMDB record (`fqdn`). New RHEL definitions store `vm.fqdn`. Older
RHEL guests can use the existing internal domain default. Windows records
keep a configured name when present. No domain is inferred for Windows.
The temporary first AAP has no record in either location.

Use case deployment and primary checks read the selected AAP hostname
from the CMDB after checking ownership. A missing, malformed or mismatched
name stops the job before token use. The primary address must remain stable
through secondary allocation. Keep the DNS zone for creation and cleanup.
A recorded hostname alone cannot confirm DNS or server availability.

Before rollout, compare both records with the verified configuration and
resolve differences. Preserve previous credentials and assignments.
On an authorized disposable target,
verify matching records, repeat without a second write and check that
retirement removes the CMDB record. Live verification remains pending.

#### Migration and retirement

The CMDB uses `hypervisors.<owner>.vms` in the private `cmdb_state.yml`.
Keep the inventory groups unchanged. Start with the latest CMDB after
all jobs that use the old schema finish. A saved branch copy can omit
new reservations and assignments. To migrate, rename each CMDB
`aap_vms` map to `vms` and add `kind: aap` to each existing reservation.
Compare every role, assignment, owner, catalog entry and counter with the
latest original. Do not mix schemas or run old jobs against migrated data.
Refresh the projects, inventory and Base template bindings together before
the next operation. Use the existing repository credential and fixed branch.

**Deploy defined VMs** verifies generic RHEL and Windows guests by name and
the full set of MAC addresses before registering them. It can reconcile
an existing guest. The inventory definition alone cannot create a record.
A deployment of all guests skips separate Linux appliances. Their retirement
remains available through the hypervisor without a guest login.
**Retire VMs** removes the matching generic record after cleanup and a check
that the domain is absent. It keeps the inventory file. AAP instances use
their own allocation and retirement process. A change to a different guest
must preserve the counter and all AAP roles and use cases.

Writes use the current Git blob SHA. After a conflict or partial failure,
inspect Git and the selected domains. Reconcile only the affected guests.
Do not infer physical state from a reservation or from a missing record.

With a disposable guest authorized for
both operations, deploy it by name twice. Check for one matching record and
no second CMDB write. Retire only that guest and verify domain and CMDB
absence, retained inventory and unchanged unrelated records.

## OS login credentials

Each row represents two separate AAP credentials. Use the Machine credential
for the primary login and the corresponding `Custom_OS_Cred` when a job
needs that identity as its second login. Both include the username.

| Login | Username | Secret source for both credentials |
| --- | --- | --- |
| Linux | Linux automation account | `vaulted_linux_login` (SSH private key) |
| Local Windows | `Administrator` | `vaulted_windows_login` (password) |
| Active Directory | `<domain>\Administrator` | `vaulted_windows_login` (same password) |

For VM creation and shutdown, attach the Linux Machine credential and
the local Windows secondary login. Only the WinRM tasks use the injected
`secondary_os_user` and `vaulted_windows_login`. Windows-only jobs can use
a Machine credential without an inventory override. The Linux secondary
credential supplies `secondary_os_user` and `secondary_os_key_file` for jobs
that need SSH as their second login.

Base supplies the Linux and local Windows pairs before optional AutoDeploy
is installed. The Active Directory pair belongs to its use case. Stage 70
applies the shared credentials from `aap-content/base/`. The second tree,
`aap-content/usecase-deployer/`, defines the Git inventory source and the
five VM job templates. Define new VM uses the repository credential; its
AAP API credential is no longer used by the playbook.
The other four use AutoDeploy - Hypervisor SSH.

| VM job | Additional credential | Selection |
| --- | --- | --- |
| Deploy defined VMs | Windows secondary login and CaC repository | One named guest or all missing guests |
| Configure RHEL OS | Red Hat Subscription | `vm_names` |
| Shutdown VMs | Windows secondary login | `vm_names` |
| Retire VMs | CaC repository | `vm_names` |

For `vm_names`, enter exact VM inventory names separated by commas. Do not enter groups
or wildcards. If no host matches, Ansible can skip the play. Check which
hosts ran before you rely on the result.

Live credential injection and inventory updates still need verification
during the first end-to-end deployment. Conversion of an existing custom
Windows login to a Machine credential has not been tested.

## First installation through Base

Use the matching private configuration and its documented credential
bindings. The installation templates run on the source AAP. Verify
the target and explicit reinstall approval before stage 10. A reinstall
erases guests and local data. Run it once. Wait for the provider key
check. Stop at a failed stage and inspect the result before continuing.

1. Run hypervisor stages 11, 12, 13, 14, 20, 21 and 22 in order.
2. Run stage 30 once for a new assignment. Check the returned version,
   CMDB and VM file. To resume, enter the assigned version. Refresh
   the Git inventory and verify the host list before Deploy defined VMs, which
   creates all missing guests. Run Configure RHEL OS and stage 40 with
   the exact new VM name.
3. Use the assigned version for 50 and 51. Stage 50 shares the DNS
   playbook with stage 11 and receives only the DNS token. Check
   subscriber agreement acceptance before stage 51.
4. Run 52 with the VM name. Run 60 and 70 with the version. Verify the
   authenticated API, subscription, synchronized Hub content, default
   execution environment and the Base job templates below. This is
   the stopping point for a Base-only deployment.

The companion tests `check-install-bindings.yml`, `check-base-platform.yml`,
`check-external-services.yml` and `check-vm-bindings.yml` use local sample
data. They check configuration independently of the live installation.

### Set up the first AAP from scratch

`playbooks/configure-aap-from-scratch.yml` is a bootstrap tool, not a user
procedure. It sets up a minimal first AAP when no AAP exists yet, only to
deploy the first managed AAP with **AutoDeploy - Deploy AAP VM through Base**.
Managed AAPs then deploy all further AAPs. Remove the bootstrap AAP after the
first managed AAP works. The playbook runs from the command line against a
supplied RHEL 9 host. With `aap_bootstrap_install=true` it registers the host with
Red Hat when no BaseOS repository is enabled, prepares it as stage 40 does
and runs the stage 52 installer without Lightspeed and MCP. It then applies
stage 60, stage 70 and the AutoDeploy use case from their shared task
files. Stage 60 stores its Gateway tokens Vault-encrypted in
`aap_bootstrap_creds_file` on the runner, so a failed first attempt can be
repeated. Nothing about the bootstrap AAP goes into the CaC: no creds file,
inventory, CMDB, DNS or proxy entry.

The runner needs `ansible-playbook` with the collections of
`collections/requirements.yml`, `rclone`, and access to GitHub, Google
Drive and the host. The runner reaches the host by its name over SSH, as
an account with sudo (add `-K` if sudo asks for a password), and over
HTTPS. The installer signs the AAP certificates with the shared AutoDeploy
CA. The runner must trust that CA, because all API calls verify TLS.

The Base execution image works as the runner, but it contains no
collections, `rclone` or the CA. Without any AAP, install the pinned
collection archives offline. The private CaC README names their Google Drive
folder with `SHA256SUMS`. Run `sha256sum -c SHA256SUMS`, then inside the
container
`ansible-galaxy collection install --offline --no-deps -p <dir> *.tar.gz`
and set `ANSIBLE_COLLECTIONS_PATH=<dir>`. Mount the host's `rclone`
read-only. Point `SSL_CERT_FILE` and `REQUESTS_CA_BUNDLE` at the system
bundle plus the AutoDeploy CA. Supply the password prompt as a protected
extra-vars file (`-e @file`). Map the host name with `podman --add-host`
when DNS does not resolve it.

Inputs:

- `vm_fqdn`: host name of the AAP.
- `vm_name`: name of the AAP, for example `aap27-bootstrap`. It prefixes the
  token variable names.
- `aap_bootstrap_creds_file`: path on the runner, outside Git, for the
  Vault-encrypted tokens. The first run creates it; a repeat reads it.
- `cac_repository`, `cac_repository_ref`: private repository and ref, as
  in the use case catalog.
- `aap_bootstrap_git_file`: YAML file outside Git with
  `counter_git_username` and `counter_git_token` (read access). Or
  `cac_repository_path`, an existing private checkout.
- `aap_bootstrap_install`: `true` to install first; the default
  configures an AAP that is already installed.
- Prompt: the Gateway administrator password. The installer sets it.
  Use letters, digits and `-_.` only, because the installer inventory
  is an INI file.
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

The run ends with the Base checks of stage 70. A repeat run reads the stored
tokens from `aap_bootstrap_creds_file` and creates no new ones. The last play removes the runner's temporary downloads.
After a failure, remove the two reported temporary directories by hand.

#### Access the bootstrap AAP

The bootstrap AAP has no public DNS name and no proxy entry. Reach its web UI
or API through an SSH tunnel over its hypervisor:

```sh
sudo ssh -L 443:<bootstrap internal IP>:443 -p <hypervisor SSH port> <user>@<hypervisor>
# local hosts entry: 127.0.0.1 <bootstrap FQDN>
```

Then open `https://<bootstrap FQDN>` in the browser, or point an MCP client at
that URL. The certificate is signed by the AutoDeploy CA; trust that CA or
accept the warning. Log in as `admin` with the password given to the playbook.

### Verify deployed Base

Stage 70 verifies the deployed objects using the assigned AAP's existing
Gateway token in memory. This check launches no use case.

Stage 70 reads **AutoDeploy** in the target's **Default** organization.
It keeps existing variables and replaces each protected field from the
private definition in full. A new inventory starts with only the protected
fields. The Git source supplies the other variables on its first sync.
The test compares the deployed objects with the private CaC that
filetree_read loaded, so the public code names no CaC object. Every CaC
inventory variable must be saved with its CaC value. To check a repeat run,
sync **AutoDeploy Inventory from Git** first, then run Base again on the
same authorized test target.

To repeat only the read-only checks, use the project's installed
collections, a local checkout of the private repository with its Vault ID
and a protected variables file outside Git. Set `aap_hostname` to the
explicit HTTPS Gateway URL, `aap_oauthtoken` to a Gateway token with read
access to the controller objects and system settings, and
`cac_repository_path` to the private checkout.

```sh
ansible-playbook -i <private-checkout>/inventory tests/check-deployed-base.yml \
  --vault-id cac@<vault-password-file> \
  -e cac_repository_path=<private-checkout> -e @/protected/base-check.yml
```

Expect exit code zero and no failed tasks. For each CaC project, inventory,
inventory source and job template, the check verifies that it exists, the
project sync result, the source settings, the inventory variables and
labels, the target Hub image and default EE, and each job's project,
inventory, playbook, credentials, label, launch prompts and survey inputs.
It does not launch a VM job, refresh the inventory or deploy an optional
use case.

## Functional tests

These tests read the deployed AAP through its API. They launch no jobs and
change nothing. Supply `aap_hostname` and `aap_oauthtoken` from a protected
variables file outside Git. Each command must exit with zero. The Base
check also needs the private checkout; see
[Verify deployed Base](#verify-deployed-base).

```sh
ansible-playbook -i localhost, tests/check-deployed-tra-dev.yml -e @/private/controller.yml
```

Stage 70 also runs `tests/tasks/check-deployed-base.yml` and
`tests/tasks/check-empty-launch.yml` after it applies Base. See
[Verify deployed Base](#verify-deployed-base) for the checked objects.
The offline guard tests were removed in 1.34.0.

## Acceptance tests

The approved end-to-end test is pending. It needs
an authorized test deployment and a reviewed AutoDeploy catalog entry.

1. Install AAP and apply Base. Verify the five shared VM templates and
   both the selection and survey update templates.
2. On the new AAP, select only AAP AutoDeploy and target the same AAP.
3. Check that the job succeeds, that the expected templates exist and
   that the CMDB lists AAP AutoDeploy for the selected AAP.
4. Repeat the deployment. Check that it succeeds without duplicate
   objects or assignments. Leave unrelated AAPs unchanged.

The CMDB entry alone cannot prove success. Do not launch the provider
reinstall job to verify that its template exists. Removal is out of scope.

Deferred removal, configuration reversal and shared-setting ownership topics
are recorded in the [Git future-work list](TODO.md).
They do not block deployment and require no current method choice.

## Approved follow-on requirements and unified CMDB design

The [TRA-dev AAP selection](#tra-dev-aap-connections) uses the CMDB and
existing credentials. It does not require continuous discovery.

The user selected a single [VM map](#vm-registration-and-retirement).
The new code requires migrated data and the matching Base job bindings.
Live activation must wait for all consumers of the previous schema to finish.

The proposed download optimization is to verify the RHEL image and AAP bundle,
then run AAP deployment and remaining image downloads as parallel workflow
branches. It is not implemented. Both branches must succeed for a complete
rebuild; the current deployment is not changed for this proposal.

## Rewrite plan and status

State 2026-12-17. Details and reasons: [design_decisions_history.md](design_decisions_history.md).
The first test installation passed the five-template Base check and the
separate retirement workflow. The next rebuild stopped before VM creation
when a collection download failed checksum verification. A fresh copy
matched the Hub digest. The same allocation then passed VM creation and
RHEL setup. The first installer attempt passed. Administrator authentication
worked before shutdown and after restarting from the cold snapshot's
overlay. The snapshot metadata and disk chain passed verification.
The standalone configuration workflow passed both stages, the six-template
check including **Define VM**, both VM forms and the empty launcher test.
No optional guest was deployed. Snapshot restore and a full uninterrupted
run through the nested workflow remain unverified.

Done (ported, reviewed, syntax check and ansible-lint clean): hypervisor
stages 10-22, stages 30, 40, 51, 52, 60, 70, the generic VM jobs and the
instance retire.

Open steps (the step numbers are the ones the history uses):
3. AAP credentials. The [OS login pairs](#os-login-credentials) are defined.
   Jobs should receive secrets through AAP credentials. Keep related fields
   together and prefix each secret variable with `vaulted_`.
   CaC repository write, Vault, AAP API, registry and Galaxy credentials
   are defined in the companion CaC. Stage 52 reads protected installer inputs from Vault.
   These inputs and the CA key need no individual AAP credentials. Use the
   Gateway login for initial configuration. The AAP 2.7 installer requires
   the Metrics service with Controller. Dashboard configuration belongs
   to the Dashboard use case.
4. The separate rebuild and retirement workflows are defined. A fresh
   end-to-end run through Base must still pass without intervention.
5. Test VM order playbook and workflow.
- [Deploy defined UseCases to AAP](#use-case-launcher) has a generic playbook and Base
  template. Base offers the two reviewed choices. The
  live use case test is pending.
6. Bootstrap port (`configure-aap-from-scratch.yml`): ported to main
   2026-12-21 (user decision); live test on a supplied host pending.
7. Use-case alignment: aiops and sniper move to the inventory model.
8. Implement the [end-to-end test](#acceptance-tests) and finish the operator instructions.
9. Swap of the repository names and end-to-end test.

The immediate milestone is one clean installation through Base.
Optional use cases and the repository rename remain separate.
