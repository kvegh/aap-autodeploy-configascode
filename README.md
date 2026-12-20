# AAP AutoDeploy, Configuration as Code

Use `aap-autodeploy-configascode` for the runtime and
`aap-autodeploy-configascode-secrets` for private configuration.
Check out both `main` branches in sibling directories with these names.
Keep any archived checkouts in separate directories.

Version **1.33.0** waits for Automation Hub before platform configuration.
It retains the single `vms` map per hypervisor from 1.22.1.
The [TRA-dev AAP connections](#tra-dev-aap-connections) use the same CMDB.
The previous `aap_vms` map remains in Git history. The inventory group
keeps its name.
Use the paired runtime and configuration revisions together. Keep deployment
and retirement paused until the projects, inventory and affected Base jobs
have been refreshed and checked on both controllers.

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

1. Use the private definitions for the 1.33.0 runtime. Check the
   **Retire TRA-dev VM** job and the shared **Retire VMs** job. Keep their
   fixed project, inventory, credentials and branch. Use the existing encrypted
   profile and trusted hypervisor connection.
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

Run the offline checks from the repository root with the project collections.
Run `ansible-playbook -i localhost, tests/check-tra-retirement.yml`. Repeat
with `tests/check-tra-retire-dns.yml` and `tests/check-tra-retire-web.yml`.
Each command must exit zero with no unhandled failures. These synthetic
tests check ownership, interrupted runs and changed or shared resources.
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

Run `bash tests/check-rhel-vm-key.sh` with a non-root test account.
Run `ansible-playbook -i localhost, tests/check-vm-deploy.yml` and repeat
with `-e deploy_vm_name=demo`. Run the same offline command with
`tests/check-hypervisor-hostname.yml`, `tests/check-tra-dev-domain.yml`,
`tests/check-tra-dev-profile.yml` and `tests/check-tra-dev-edge.yml`.
Expect zero unhandled failures. Verify actual key login, domain, DNS,
service owner and AAP connections on the authorized deployment.

The 1.22.1 offline checks passed on 2026-12-18 CET. Thirteen runtime
suites and eight private suites covered the shared jobs, recorded names,
assignments and TRA-dev credential binding. They used synthetic inputs.
Run the checks described below before any coordinated migration.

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

## TRA-dev profile alignment

`playbooks/tra-dev-cac-align.yml` maintains only encrypted
`credentials/tra-dev.yml` in the selected private repository. Use a fixed normal
AAP job with an empty inventory, the existing repository credential, native Vault
credential and the verified project EE. Fix `cac_repository`,
`cac_repository_ref` and `tra_align_owner` in private CaC. No controller API or
SSH credential is required. This maintenance job does not deploy a guest.

Check mode builds and validates a candidate without writing Git. A normal run
commits only when the profile needs the approved changes: RHEL 9.9 image,
selected owner's Base automation address/user/port, matching guest automation
user/keys, and a literal reference to the existing Linux automation private key.
For HTTPS, it also aligns the declared public IPv4 with that owner. It preserves
VM name, fixed MAC/IP, resources, public FQDN, SSH arguments, host checking,
persistent Git-key fields/references and every other setting. Shared credentials
remain byte-identical. An incompatible unchanged setting still stops the job.

The job pins the branch and profile blob, validates the existing shared Vault
password against the encrypted profile, and parses raw data without expanding
its references. `!unsafe`/`!vault` markers are refused before editing. A tiny
public reference YAML file is read as data because a trusted Jinja constant
could otherwise materialize the automation key. Only encrypted candidate and
unchanged credential bytes enter mode-0600 scratch files. The actual deployment
loader, shared VM/profile checks and existing Setup routing guards must pass.
Setup-owned scratch references remain deferred; mapping-type and allowed-field
checks inspect keys without rendering complete connection dictionaries.

The native collections do not expose the atomic GitHub cross-file branch-head
comparison needed here. The job reuses the existing GraphQL
[`expectedHeadOid` operation](https://docs.github.com/en/graphql/reference/commits#createcommitonbranchinput)
from Define new VM, adding only the ciphertext profile. A concurrent change
fails without retry. Fresh branch and ciphertext readback are required after
submission. A readback failure can follow a successful commit: inspect the
private branch before retrying. An already aligned profile causes no Git write.
All job-created scratch is removed on success or task failure; protected values
and raw errors remain hidden.

Run `ansible-playbook -i localhost, tests/check-tra-dev-align.yml` with the
existing project EE dependencies. It uses synthetic encrypted profiles only,
checks candidate-only behavior without a Git credential, identity/key/reference
preservation, unchanged source/shared bytes, unsupported-marker and incompatible
network refusals, semantic idempotence and the actual CAS-result rejection guard.
Expect 14 OK, zero failures and one expected rescued CAS refusal.
The profile/preflight regressions also cover deferred Setup scratch references
and rejection of unsupported SSH fields. The fixed AAP maintenance job also passed actual candidate validation and
encrypted publication; its repeat Check reported no change, and the separate
real-input preflight passed. A real concurrent GitHub CAS conflict remains
unverified. These checks do not establish full formal review or guest/CCNG
acceptance. Protected run details remain in the private configuration repository.

## Primary-secondary acceptance

`playbooks/test-primary-secondary.yml` is a bounded native test entry after the
primary AAP has passed Base. A fixed source-controller job supplies the existing
repository and Vault credentials plus `acceptance_owner`, `acceptance_primary`
and `acceptance_secondary`. Keep exact names, repository and branch in private
CaC. No Machine credential, exported target token or new service is required.

The primary controller executes all four stages: deploy `aap_autodeploy` to
itself; create the secondary through **AutoDeploy - Deploy AAP VM through Base**;
deploy `aap_autodeploy` to the secondary; then deploy `tra-dev` there. The source
job only coordinates through certified native Controller launch/wait modules.
It reads the primary's existing encrypted Gateway token with the attached Vault
identity. GitHub Contents reads reuse the existing CMDB interface to check fresh
allocation state; no custom helper or new credential source is introduced.

Mandatory guards require one exact owner, consecutive AAP names, the expected
next counter and no existing secondary inventory/assignment. Recheck immediately
before allocation. These reads are not a reservation: preserve the existing
single-allocator boundary until allocation finishes. Record each accepted native
job/workflow ID before waiting.
There is no automatic retry or cancellation. A timeout does not establish that
the remote job stopped. Inspect its known ID before recovery. After secondary
allocation this one-time entry refuses a full rerun; recover the known native
child through its normal controls. Job-created private scratch is always removed.

Run `ansible-playbook -i localhost, tests/check-primary-secondary-guard.yml`
with the existing project dependencies. It passes eight OK, zero changed/failed
and three expected rejection rescues: existing secondary, changed counter and
wrong owner. Syntax and focused strict production lint passed. Live execution
remains unverified until the fixed source job runs. Four successful automation
stages still require separate actual TRA guest and CCNG functional acceptance.

### Check a primary operation

Use `playbooks/check-primary-secondary-progress.yml` from the source with the
same fixed identities, private repository and credentials as the acceptance
entry. Supply the primary operation type (`workflow_jobs` or `jobs`) and
positive integer ID reported by the test. The playbook checks the root name
and use-case selection where applicable. It reads a maximum of 30 nodes per
workflow and one nested workflow level. It reports names, IDs, state and
timestamps only. A missing child has no observed start. A failed read does
not establish a deployment failure. Never repeat the launch to obtain status.
Run `ansible-playbook -i localhost, tests/check-primary-secondary-progress.yml`
to check selection, pagination and unlaunched nodes offline. Expect zero failures.

## Read-only TRA-dev input preflight

`playbooks/tra-dev-preflight.yml` checks the real whole-file Vault profile and
shared inventory on localhost before any guest deployment. Use a normal job
template with an empty inventory, fixed `cac_repository`, `cac_repository_ref`
and `tra_preflight_owner`, and the existing repository-read and Vault credentials.
Do not attach API or SSH credentials. Disable launch overrides and surveys.
The private companion versions the source diagnostic declaration.

The job shares the deployment input loader and runs the actual profile and VM
validators. The diagnostic also lists unsupported connection field names only
when they match `ansible_[a-z0-9_]+`. Other names are suppressed and set a false
name-validation flag. Transport values become only `default_ssh`, `ssh` or
`other`. It does not remove fields or weaken the deployment validator.

The native Vault file lookup reports conservative `!unsafe` and `!vault`
marker-presence booleans. A marker inside quoted text also counts; these flags
do not certify a future editing parser. The diagnostic never prints the source
text. A rescued failure adds only `none`, `undefined_reference`,
`validation_failure` or `other_failure`, plus identifier-validated missing
variable/attribute names. It never forwards the native exception message.
An undefined nested connection value can fail during loop evaluation even
when all connection field names are supported; this is reported separately
from an actual schema rejection. A separate boolean identifies the standard RHEL 9.9 image. The standing
baseline is RHEL 9.9 for all RHEL guests except the Sniper test-server exception.
No protected profile or guest changes are made by this diagnostic patch.

It also reports compatibility booleans for owner, image, accounts,
keys, network and ports, plus numeric resources and a fixed validation phase.
It evaluates these categories before the first profile rejection. No raw
profile values, addresses, account names or key details are printed. An
incompatible or unreadable profile fails the job. The job removes its downloaded
checkout on success and task failure. It does not write Git, configure AAP,
connect to a guest or launch another job.

Run `ansible-playbook -i localhost, tests/check-tra-dev-preflight.yml` with the
existing project EE dependencies for a local regression. It creates only
synthetic encrypted data and a temporary fixture password, then tests the real
preflight entry for acceptance, simultaneous incompatibilities, sanitized output
and cleanup. Expect 15 OK and zero failures. The existing profile and input-loader
regressions also passed. Focused offline strict production lint passed 14 files.
These source results do not establish compatibility of any real protected
profile, a deployed diagnostic job or complete AAP/TRA/CCNG acceptance.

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

The project collections do not cover the GoDaddy v3 zone record queries
and updates used here. `ansible.builtin.uri` checks the three record types
and uses the provider record ID for updates. A public resolver verifies
the result independently of the provider.

### Publish HTTPS reverse proxy

The TRA-dev parent resolves its protected SSH settings on the controller
before delegating the login file to the edge. Run
`ansible-playbook -i localhost, tests/check-tra-dev-edge.yml` to check the
connection settings without contacting a hypervisor.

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

Run the following offline tests with the project collections. For the last
test, supply a temporary file containing the synthetic string `fixture-only`
as the `cac` Vault password. Remove the file after the test.

```sh
ansible-playbook -i localhost, tests/check-dns-publication.yml
ansible-playbook -i localhost, -l localhost tests/check-https-proxy.yml
ansible-playbook -i localhost, --vault-id cac@/path/to/fixture tests/check-https-proxy-login.yml
```

Expect zero failed tasks. These tests cover DNS conflicts, guest ownership,
nginx rendering, login selection and duplicate entries. Live acceptance also
requires public DNS, trusted TLS, a BasicAuth challenge, authenticated access
to the intended service and a repeat run without unintended changes.

### Optional TRA-dev deployment

Selecting **tra-dev** in **Deploy defined UseCases to AAP** deploys its
`usecase-infra` CaC on the selected AAP, then automatically starts
**Deploy External Prerequirements: tra-dev** and waits for success. The
catalog entry uses the same private repository and branch as Base. Base
only supplies the catalog choice; it never creates the development guest.

The prerequisite workflow runs two job templates in order.

1. **Deploy TRA-dev VM** uses **Define new VM** when registration is needed.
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
   same protected guest profile. It also receives **TRA-dev Codex login**
   for that single guest. Only success of the first job enables
   this node. No temporary file or secret is passed as a workflow artifact.

Use the paired private AutoDeploy CaC 1.22.1 with the unified VM map. Selecting TRA-dev
loads `credentials/tra-dev-codex.yml` from that same revision. The file
must contain only `vaulted_tra_dev_codex_auth_json`, an inline Vault-encrypted
string containing a nonempty JSON object. Use the existing CaC Vault
credential. Keep this value separate from the VM profile, shared settings
and launch variables. Missing, plaintext or malformed input stops the import.

The existing configuration roles install the [AAP custom credential type](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.7/secure-assembly_controller_custom_credentials)
before its credential. Both use the name **TRA-dev Codex login**.
The required secret multiline field `auth_json` supplies the extra variable
`command_center_codex_auth_json` only to **Deploy Command Center NG for
TRA-dev**. AutoDeploy verifies the injector, the CCNG project, playbook,
inventory, single-host limit and credential attachments before dispatch.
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
credential. The VM job rechecks the owner, SSH transport, supported image,
addresses, resources, authorized keys and saved MAC against the current
Git inventory before registration. A matching existing definition is reused
and freshly synchronized. A conflicting definition or unmatched owner stops
before VM changes. Check the saved profile against the selected hypervisor
before launch. Source publication does not change the private profile.

Use case selection and VM preparation share the same development profile
loader. It checks allowed guest field names before resolving references to
other guest variables. This keeps the VM address, account and home directory
available to the CaC while rejecting controller overrides. The encrypted
fixture in `tests/check-tra-dev-inputs.yml` covers both cases.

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
profile. Selection checks the target community Hub for `containers.podman`
1.21.2. If absent, it preserves existing requirements, adds the pin when
needed and waits for an additive sync. It verifies the archive digest before
starting the prerequisite workflow. Do not edit the community remote concurrently.

At guest preparation, the same pin is downloaded from the local Hub through
a short-lived signed URL without forwarding the Gateway token. Ansible Galaxy
installs the verified local archive in the private job directory. This is
job-local collection preparation, not a permanent Base dependency. Native
controller modules manage child jobs and inventory updates. The existing
Ansible CLI caller preserves Setup's complete playbooks and independent
inventories; no module provides that whole-playbook execution boundary.
The caller removes its temporary checkouts, collection directory and Vault
password file on success or task failure.

Run `ansible-playbook -i localhost,` with the project collections on
`tests/check-tra-dev-jobs.yml`, `tests/check-tra-dev-profile.yml`,
`tests/check-tra-dev-mcp.yml` and `tests/check-tra-dev-hub.yml`. Expect
no unhandled failures. These synthetic checks cover shared-job drift,
foreign inventory hosts, owner mismatch, profile replay, MCP endpoint
selection, CA line breaks, preservation of existing collection pins and
refusal of the Codex credential on another job. The private
binding check also renders the actual CaC, validates the prerequisite
workflow and executes the public Hub contract in check mode without API writes.

The real profile-loader regression is `tests/check-tra-dev-inputs.yml`.
It uses only synthetic encrypted data. Supply a temporary Vault password
file containing `fixture-password` with `--vault-password-file`; remove that
file after the test. Expect no unhandled failures. The test verifies shared
references, exact multiline JSON preservation, rejection of a plaintext
login and rejection of an unrelated controller override.

Run `ansible-playbook -i localhost, --vault-password-file <fixture-file> tests/check-tra-dev-peers.yml`
with the same temporary fixture password. The test passed with nine expected
rejections and no unhandled failures. It checks legacy and mixed map rejection,
reservations, two independent peer tokens, file permissions and command
arguments. The nine
endpoint cases, parent syntax and strict offline production lint also passed.
These checks do not verify client configuration on a deployed guest.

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

Stage 70 reads the catalog, installs the survey and verifies it. After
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

### Offline verification

Use the collections in `collections/requirements.yml`. From this repository
run the following checks with the sample inputs. No credentials are needed.

```sh
ansible-playbook -i localhost, --check tests/check-project-labels.yml
ansible-playbook -i localhost, --check tests/check-usecase-assign.yml
ansible-playbook -i localhost, --check tests/check-usecase-prerequisites.yml
ansible-playbook -i localhost, --check tests/check-usecase-stages.yml
ansible-playbook -i localhost, --check tests/check-usecase-stages.yml -e usecase_name=second
```

All commands must exit with zero and report `failed=0`. The prerequisites
check expects five rejected inputs. The stage check uses the installed CoP
reader on one project per run. It checks stage order, isolation and omitted
stages. The first example also expects two rescued errors, one for an
invalid file and one for conflicting template lists. The second expects
none. The label check covers schedules, existing labels and repeated
runs. These checks skip controller changes, launches and Git writes. Live survey submission,
target permissions, project sync and end-to-end deployment remain unverified.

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
DNS publication and image download templates. Each job receives the Robot
username and password, GoDaddy token and Drive configuration. This reduces
the number of credential definitions but gives each job access to all four
protected inputs. Keep all four values encrypted in the private CaC.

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
  sync, the VM job requires exactly that guest on the same hypervisor.
  Stage 52 saves the cold installation described below and verifies
  administrator access again. The final node calls the VM-through-Base
  workflow below. Verify every node in all three workflows, including the
  stage 70 deployed check.
- **AutoDeploy - Deploy AAP VM through Base** starts with a prepared
  hypervisor, allocates a new AAP assignment and runs the shared VM creation
  and RHEL preparation jobs for only that new guest. It continues through
  AAP DNS, certificate and installation, saves the cold pre-configuration
  checkpoint, then calls the configuration workflow. It does not erase the
  hypervisor or retire existing guests; another assigned AAP can remain there.
  The full rebuild workflow also calls this middle workflow after preparing
  its dedicated hypervisor. Both paths save the same cold checkpoint after
  first installation and administrator verification. Ordinary standalone
  installer reruns do not request that checkpoint.
- **AutoDeploy - Configure AAP through Base** runs stages 60 and 70.
  For a standalone launch enter the version assigned to the installed
  VM, including the `v` prefix. A nested launch inherits it from stage 30.
  Both stages check the inventory and the VM owner before configuration.
  This workflow neither restores a snapshot nor provisions a new VM.
- **AutoDeploy - Retire AAP** is a separate, destructive workflow.
  Configure the test job with `autodeploy_test_retirement: true` and
  `retire_hypervisor` fixed to the test host. Enter one exact AAP VM name.
  The job checks the last allocation, guest ownership and DNS destination.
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
Continue at the failed step. For a direct stage 52 launch, enter the exact
VM name and the original stage 30 version in **Resume a fresh dedicated
rebuild**. This requests the same guarded shutdown and cold snapshot.
Leave that field blank on ordinary standalone runs. Never use it to
repeat a completed installation. After the snapshot and second login
succeed, start **AutoDeploy - Configure AAP through Base** with the same
version. Recovery does not prove an uninterrupted full workflow.

To test selection without running the installer, use only the preflight tag.

```sh
ansible-playbook -i tests/fixtures/aap-install.yml playbooks/52-aap-install.yml \
  --tags aap_install_preflight -e vm_names=aap27-v43 -e resume_rebuild_version=v43
```

The example must pass. Changing just the recovery version to `v42` must fail.

### Cold checkpoint before configuration

The rebuild path in `playbooks/52-aap-install.yml` requires a successful
first installer attempt, no generated platform credentials and an
authenticated Gateway administrator. Use a dedicated RHEL 9.4 or newer
hypervisor and one file-backed qcow2 disk with space for its overlay.
The play requests a graceful shutdown, waits for `shut off` and creates
the [external disk snapshot](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/9/html/configuring_and_managing_virtualization/creating-virtual-machine-snapshots_configuring-and-managing-virtualization)
`before_aap_config`. It checks the guest UUID, saved power state, absence
of RAM, external disk, backing file and next boot disk. It starts the
guest and checks the administrator again. A failure blocks stage 60.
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

With the project collections, run `ansible-playbook -i localhost,` with
`tests/check-aap-snapshot.yml`, `tests/check-rebuild-inventory.yml` and
`tests/check-retirement.yml` separately. The synthetic checks must pass.
The snapshot test must reject `-e saved_state=running` and an unassigned
version. The retirement test must reject `-e vm_names=all` before removal.
After a live rebuild check the named external snapshot and both login
results from stage 52, then the deployed Base test in stage 70.

## Generic VM jobs

### Define a new VM

The private Git inventory is the VM catalog. The use case catalog lists
software you can install on an AAP. A generic VM definition needs no
use case entry. Reserve AAP names and addresses for stage 30.

1. Choose a hypervisor from the private inventory. Check its available
   resources and installed images. In `inventory/group_vars/all/network.yml`,
   choose the project key in `net_internal.address_ranges`. Reserve an unused
   IPv4 address in that range. Check for unmanaged devices separately.
2. In Base, start **Define new VM**. Supply the inventory name of
   the hypervisor, a new lowercase DNS label, the address range key and
   the IPv4 address. Use up to 63 characters for RHEL. For Windows, use
   up to 15 and include a letter. Avoid group names and special names.
3. Choose `rhel-9.9`, `rhel-9.4`, `windows-2022` or `windows-2025`. Set virtual
   CPU count and RAM in MiB. For RHEL, leave the disk field empty to keep
   the image size, or specify a larger size in GiB. Windows uses the image
   disk size. The job builds one internal interface. The optional
   `define_vm_mac` field retains an existing unicast MAC address in colon
   notation. Letter case is normalized to lowercase. Omit it or leave it
   empty to keep the stable MAC derived from the hypervisor and VM name.
   Invalid, multicast, all-zero, gateway and known guest MACs are rejected
   before a Git write.
4. Check that the job succeeded. It creates `inventory/vms/<name>.yml`,
   syncs **AutoDeploy Inventory from Git** and checks the enabled host,
   owner, OS group and VM settings in **AutoDeploy**. It needs no SSH
   access and creates no disk, DNS record, DHCP reservation or running VM.
5. To provision, start **Deploy defined VMs** with exactly that name.
   **Leaving the name blank in the form creates all missing VMs.**
   An API caller must omit `deploy_vm_name` for that behavior. A supplied
   empty string, wildcard, list or unknown name fails. For RHEL, run
   **Configure RHEL OS** with the same name in `vm_names`.
   Confirm the guest and its network before you deploy software.

For now, deploy each use case to one target AAP. Preserve its saved MAC,
IP address and hostname. Central MAC/IP/hostname management is deferred;
a table in the CMDB is a possible future design, not an implemented allocator.
TRA-dev forwards its saved MAC to the same shared definition job. Its owner,
image, network, account and existing-guest checks remain mandatory.

Version 1.14.0 adds this optional input and the matching Base form contract.
The definition, TRA profile and Base job regression playbooks passed together
on 93 synthetic local cases/hosts with zero unhandled failures. These checks
include omitted and blank inputs, a supplied MAC, saved-guest reuse, malformed
and multicast values, and known interface collisions. Source checks do not
verify a live Base form rollout, guest creation or complete AAP acceptance.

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

Run these offline checks with the project collections available.

```sh
ansible-playbook -i localhost, tests/check-vm-definition.yml
ansible-playbook -i localhost, tests/check-vm-deploy.yml
ansible-playbook -i localhost, tests/check-vm-deploy.yml -e deploy_vm_name=demo
```

Expect zero failures. The tests use synthetic inventory and no VM roles.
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
| `vm-define.yml` | localhost | Define new VM form | registers one new guest and verifies the inventory |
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
resolve differences. Preserve previous credentials and assignments. Run
`ansible-playbook -i localhost, --check tests/check-cmdb-aap-hostname.yml tests/check-usecase-assign.yml`
for offline allocation and lookup checks. On an authorized disposable target,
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

Run `ansible-playbook -i localhost, tests/check-vm-cmdb.yml` for the offline
checks. Expect no unhandled failures. With a disposable guest authorized for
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
five VM job templates. Define new VM uses the repository and AAP API credentials.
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

The private repository includes an offline check in `tests/check-vm-bindings.yml`.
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

### Verify deployed Base

Stage 70 verifies the deployed objects using the assigned AAP's existing
Gateway token in memory. It verifies the update job and the installed
selection survey against the catalog. The form must require a single
choice and a target with no preselection. This check launches no use case.

To repeat only the read-only object checks, use the project's installed
collections and a protected variables
file outside Git. Set `aap_hostname` to the explicit HTTPS Gateway URL
and `aap_oauthtoken` to a Gateway token with read access to the controller
objects and system settings. For an image-free installation also supply
`aap_bootstrap_image_free: true` and `aap_bootstrap_job_environment`.

```sh
ansible-playbook -i localhost, tests/check-deployed-base.yml -e @/protected/base-check.yml
```

Expect exit code zero and no failed tasks. The check verifies project
sync results, the default execution environment for standard installs,
both inventories and their labels, the Git source settings, all nine Base
templates and the VM definition, VM deployment, DNS and HTTPS surveys. It checks each job
for the expected playbook, credentials and label. It does not launch a VM job,
refresh the inventory or deploy an optional use case.

## Retirement DNS review

Before authorized generic AAP retirement, review the records that its version
filter selects. `playbooks/aap-retirement-dns-plan.yml` is a read-only diagnostic.
Supply the existing inventory, its DNS credential, one exact AAP name in
`vm_names` and its inventory hypervisor in `retire_dns_expected_owner`.
The play checks that ownership before any API access. It reads one page of zone
A records, rejects pagination and applies the same complete-version-label filter
as normal retirement. A selected record pointing to another owner stops the
check. Visible output contains only selected names, count, version and an owner
agreement boolean. It contains no token or destination address.

The selected runtime has no suitable collection module for GoDaddy's v3 zone
listing. The existing native `ansible.builtin.uri` pattern supplies the required
GET operation with TLS checks and no redirects; no helper or new dependency is
needed. The diagnostic makes no DNS, Git or VM changes, including in check mode.
Its success does not authorize retirement or guarantee records cannot change
after the read. Review the current result immediately before authorized cleanup.

```sh
ansible-playbook -i /protected/inventory/ playbooks/aap-retirement-dns-plan.yml \
  -e @/protected/retirement-review.yml
ansible-playbook -i localhost, tests/check-retirement-dns-plan.yml
```

Keep the token in the existing AAP credential or protected external variables,
never a command argument or public inventory. The synthetic fixture executes the
actual plan tasks: full-label selection passes; foreign-owner records and
pagination are rejected with two handled rescues. Expect exit code zero, nine OK
and zero changed or unhandled failures. Strict production lint passed these three
new files with the existing tooling. The external Cryptography DSA warning
remains unresolved. Source checks do not prove a live DNS read or retirement;
formal end-to-end acceptance remains pending.

## Acceptance tests

Keep focused offline checks for credential bindings, target selection
and failure handling. The approved end-to-end test is pending. It needs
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
6. Bootstrap port (`configure-aap-from-scratch.yml`): purpose and flow decided
   2026-12-16; port open.
7. Use-case alignment: aiops and sniper move to the inventory model.
8. Implement the [end-to-end test](#acceptance-tests) and finish the operator instructions.
9. Swap of the repository names and end-to-end test.

The immediate milestone is one clean installation through Base.
Optional use cases and the repository rename remain separate.
