# TLDR

Rebuild a physical host and an AAP instance from configuration as code. This
repository is a refactor of the previous implementation, keeping what it proved
and dropping the rest. See [README.md](README.md) for the full picture.

Rule: configuration is separated from execution code. This repository holds
execution code only; all configuration lives in the private companion
repository's CaC (inventory variables of AutoDeploy), with no defaults in
the playbooks: accounts, sudo rules, host naming, ports, retry counts, the
counter path and the CaC apply job's use case and ref included. Only
third-party facts (software source URLs) stay in code. There only real
secrets are vault encrypted.

## Remove UseCase from AAP (0.35.0)

Five stages reverse recorded deployment effects: Plan → Infrastructure → AAP
content → AAP configuration reversal → Verification. CoP remains the AAP apply
engine. Private whole-file Vault records track AAP objects per instance and VM
consumers across instances. Only the last consumer may retire a proven
Deploy UseCase-created VM, including its volatile workload data and snapshots.
Pre-existing resources, other consumers and separate runtime-created VMs stay
protected. Missing provenance, later edits or unproven external sharing stop
cleanup. Live removal acceptance remains unverified; use the
[procedure and test contract](usecase_lifecycle.md).

## Base versus AutoDeploy (0.34.0)

Base uses Project/Inventory **AAP Base** for all shared use-case deployment and
VM management jobs. Selecting **AutoDeploy** separately installs its own Project,
runtime Inventory and full environment-deployment templates. Existing targets
need an explicit migration; source changes do not remove legacy objects. One
explicit base-only migration has passed configuration checks and a repeat;
other installations have not been migrated.
See the [boundary and verification limits](README.md#separate-base-resources-from-the-optional-autodeploy-use-case-0340).

## What exists today

Seven parts in two workflows; playbooks `PS-<subject>-<action>.yml`, job
templates `PS AutoDeploy - <what>` (P part, S order), other job templates and
workflows `AutoDeploy - <what>`, all with the label `autodeploy_aap`.

Workflow "AutoDeploy - Hypervisor deploy", once per hypervisor:

0. Instance retire with `retire_versions: all`: DNS records, vault tokens and
   live list entries of every live instance (the reinstall erases their VMs).
1. Hypervisor install: `10-provider-reinstall` (erases and reinstalls Rocky
   Linux 9 after the survey confirmation), `11-dns-record-publish` (host name
   at GoDaddy), `12-hypervisor-access-bootstrap` (accounts, root and password
   login off, SSH on the managed port), `13-rhel-convert`, `14-rhel-update`.
2. Hypervisor OS config: `20-hypervisor-setup` (eight stages in
   `playbooks/hypervisor/`: base, virtualization, SELinux, storage, networks,
   firewall, web edge, tuning), `21-hypervisor-reboot-verify`,
   `22-images-download` (pinned images and the AAP setup bundle).

Workflow "AutoDeploy - AAP deploy", once per AAP instance (survey
`deployment_version`, empty draws the next number):

3. AAP VM deploy: `30-deployment-version-assign`, `31-aap-vm-create` (role
   `rhel_vm`: RHEL 9.9 image, virt-customize with the setup bundle copied in,
   fixed MAC and address; registration, root growth, update only at
   creation; login via jump; the VM is added in memory, not as an inventory
   host).
4. AAP VM OS config: `40-aap-vm-os-config` (snapshot before the install,
   shared CA, installer account, packages).
5. AAP software deployment: `11-dns-record-publish` with the AAP name (job
   template 50), `51-aap-certificate-request` (Let's Encrypt),
   `52-aap-install` (bundle unpack, containerized installer with vault secrets,
   retried once automatically for a known installer race on reruns, snapshot
   after the install, vhost, public URL proof).
6. AAP platform config: `60-aap-platform-config` (hub and MCP tokens into the
   vault, subscription, credential type and credentials).
7. AAP base content config: `70-aap-base-content-config` (hub remotes and
   repositories, default EE, Galaxy and registry credentials, syncs), ending
   with the use case deployer: job template "Deploy UseCases to AAP"
   (`usecase-deploy.yml`) and per use case a workflow of the three generic
   nodes infra → config → content (`usecase-aap-infra/-config/-content.yml`):
   infra runs the use case's own playbook for what lies outside AAP, if it
   declares one; config applies what changes AAP itself (`aap-config/`);
   content applies what AAP uses (`aap-content/`, incl. EDA, activations
   enabled). Content import launches no AD runtime workaround or test. The AD
   use case owns its explicitly launched preparation job and smoke test. See the
   README for the source/live verification boundary. Also the generic VM job
   templates "AutoDeploy - Deploy RHEL VMs", "- Deploy Windows VMs",
   "- Shutdown VMs" and "- Retire VMs" (survey: use case, VM names or all).

Parts 3–4 use generic `vm_` variables; the AAP values sit in the CaC.

Started by hand: `instance-retire.yml` (removes the named versions' VM,
snapshots, vhost, certificate, DNS records, vault tokens and
live list entry; also the first node of the hypervisor deploy workflow) and `aap-cac-apply.yml` (applies one use case's CaC tree to
the deploying AAP).

## Before you run it

- **It erases the target server.** There is no undo.
- It refuses to start unless the survey confirms the server number, its primary
  IP and the phrase `ERASE <server number>`, and unless the target is absent
  from the protected production address list.
- Reaching SSH afterwards does not prove the installation is fresh, because the
  provider's rescue system also answers on SSH. The stage itself proves the
  installation finished: it waits until the server presents exactly the host
  keys the provider reports for the last installation. There is no separate
  identity stage.
- Variables and confirmations are listed in the playbook header. Secrets belong
  in the private companion repository, encrypted.

## State of verification

Strict lint and syntax check pass, also inside the AAP execution environment on
ansible-core 2.20.10. Both workflows have run end to end from bare metal on the
test hypervisor (v30, 22 November 2026).

## Manually installed AAP

Run `playbooks/configure-aap-from-scratch.yml` with native `ansible-playbook`,
the one-target private inventory and existing Vault data/password source. It
imports the same stages 60 and 70 as normal deployment. Private
`deployment-from-scratch/collections/` contains the pinned packages for local
installation; no other AAP, control-machine EE or custom-image import is required.
Select an existing registered vendor job EE explicitly for later job bindings;
its workload compatibility remains to be verified. See the
[full procedure and current verification limits](README.md#standalone-aap-base-configuration).

Runtime inventory values now live in the private standard YAML inventory and
refresh from Git before jobs start. AAP object definitions remain explicit manual
CaC applies. Shared readers require the coordinated private/public update and
target core 2.20; local fixtures do not establish live source synchronization.
