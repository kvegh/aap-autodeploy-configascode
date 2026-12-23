# TODO

## Findings from the assistant-team deployment (2026-12-20/22 CET, not fixed)

Reported from the assistant-team work; no AutoDeploy code was changed.

- **Deploy defined VMs: survey refresh error.** After it created a VM
  successfully, the job failed in "Update only the Define new VM survey"
  (`playbooks/vm-deploy.yml`) on the other hypervisor with
  `'NoneType' object has no attribute 'replace'`. The VM itself was fine.
- **Define new VM: hypervisor is a free text field.** The survey asks for "the
  exact inventory name of the hypervisor" without listing the valid names, so
  an operator entered a guessed name and the job failed. Proposal (not decided):
  a choice list of the inventory hypervisors, with a short note which AAPs run
  on each; the address range field could get a choice list too.
- **`autodeploy_no_log` default (existing item above):** the assistant-team
  security workers rated the exposure of tokens and keys in job logs as high
  severity and recommend `no_log: true` by default plus rotation of exposed
  credentials. This adds to, and does not change, the decision recorded above.

## Idea: role and version addressing on larger networks (not now)

User direction (2026-12-15): document as an idea, do not change networking now.

- Internal network `10.42.0.0/19` (netmask `255.255.224.0`, third octet 0-31)
  instead of `192.168.42.0/24`. Address `10.42.<role>.<version>`: the third
  octet is the VM role (role table in the CaC), the last octet the deployment
  version (wraps at 99 back to 2; version numbers stay unique).
- VM host names carry the version, like the AAP VMs (for example
  `zabbix-v43`), so several installations of a project can run on one
  hypervisor.
- Isolated Windows network of the disconnected Windows patching project:
  `10.51.<role>.<version>` instead of `10.0.42.0/24` (that project's CaC).
- Open points of the idea: last octet for VMs without an AAP version (shared
  VMs, ordered test VMs); role table; hypervisor and DHCP pool octets; size
  of the isolated network.
- Avoid second octets 88 (Podman `10.88.0.0/16`; extremist code) and 14, 18,
  28 (extremist codes). No conflict with the AAP container network
  `10.0.2.0/24`.

## Future work: AAP use-case removal and setting reversal

User direction, 2026-12-17 22:13 CET: AAP use-case removal and reversal remain
outside the current deployment scope. Keep this topic in Git and close the
current CCNG question; do not request a rollback-method decision now.

When the user resumes removal work, decide how to restore settings changed by
a use case. Alternatives are prior values explicitly declared in CaC, or the
actual baseline captured before deployment. Declared values are simpler but
must match each target; captured baselines support different starting states
but require protected state and additional ownership/drift checks. Neither
approach is selected. This note authorizes no removal, reversal implementation
or resumed live operation.

## Future work: ownership of shared AAP settings

User direction, 2026-12-17 CET: close the current shared-settings ownership
question and retain it here as a future feature. When that work is resumed,
decide how multiple use cases can change the same AAP setting without
overwriting another use case's requirements. No ownership, conflict or rollback
policy is selected. Each use case continues to declare its own collection
requirements. This topic does not block the current deployment or authorize
new tracking machinery.

## Future work: use-case object removal and ownership records

Superseded in part, 2026-12-23 CET (user decision: build a generic removal
path): runtime 2.10.0 removes a use case's objects from its existing CaC
definitions with the collection's deletion mode in reverse dependency
order ("Retire AAP UseCases"), without per-object ownership records.
Credential types still used elsewhere are kept; labels and settings stay.
The text below is the earlier deferral.

User direction, 2026-12-17 CET: close the current removal-ledger question and
keep it in Git as future work. Decide later whether removal needs detailed
per-object ownership records or can use the existing CaC definitions and the
configuration collection's deletion mode in reverse dependency order. Keep
objects another use case still needs. A smaller implementation may require
manual repair after a failed removal. No method is selected. Shared credential
use is calculated when removal runs; an additional stored shared_by table is
not an approved requirement. Historical code-size estimates are unverified.
No removal implementation or live operation is resumed.

## Future to do: SSH host certificates for host-key verification

User decision, 2026-12-21 09:09 CET: future work, not now. Several SSH connections still
disable host-key verification (`StrictHostKeyChecking=no`,
`UserKnownHostsFile=/dev/null`): the shared VM connection settings in the
private CaC (`inventory/group_vars/vms/connection.yml`), the hypervisor
reboot check (`playbooks/21-hypervisor-reboot-verify.yml`) and AIOps's
hypervisor connections. Planned method: an SSH certificate authority. One
signing key signs every host key; the jobs trust that signing key.

- Keep the signing key in the vault; sign hypervisor keys at stage 12 and
  guest keys during the shared VM setup.
- Then enable strict checks everywhere and remove the disabled settings.

## To do: clean up SSH key access

User direction, 2026-12-19 CET: review and clean up which SSH keys may log in
where. Findings from the review (key names are in the private CaC only):

- The private CaC still grants a retired personal laptop key on every
  hypervisor. Remove it; the next hypervisor access bootstrap (stage 12)
  then removes it from the host, because stage 12 allows exactly the
  declared keys.
- Review every key list in the private CaC: personal accounts, the
  automation account, the `aap_hypervisor` account and the provider rescue
  keys. Keep only keys that are still in use.
- No SSH key connects the two hypervisors. Add one only if a real need
  appears.
- Keys created on a hypervisor itself are not in the CaC and are lost on a
  rebuild. Check whether any of them is still needed.

## To do: security review and credential rotation for shared agent secrets

User direction, 2026-12-20 CET, updated 2026-12-22: the agent secrets are
`vaulted_*` entries in the shared private `credentials/all_creds.yml`. The
user accepts the security risk for now:

- The Codex login pool (`vaulted_controller_credentials_codex_login_pool_*`)
  and the Vertex AI login (`vaulted_controller_credentials_claude_vertex_ai_adc`)
  sit in `all_creds.yml`. Every job that loads that file can read them, not
  only the jobs that get the AAP credentials.
- Cover this in the later security review. Decide there which jobs may read
  which secrets, and rotate the affected credentials (at least the Codex
  logins and the TRA SSH keys).
- The former TRA-dev path was removed in runtime 2.0.0. The security review
  and rotation remain open.

## To do: credentials visible in development job logs

User decision, 2026-12-20 CET: from runtime 1.40.0, `autodeploy_no_log`
defaults to `false`, so AAP job output shows secrets during development
(GitHub tokens, the Vault password, AAP tokens, SSH private keys, DNS and
provider credentials, the Codex login). Before production:

- Set `autodeploy_no_log: true` on the job templates or in the private
  inventory.
- Treat every credential used by these jobs during development as exposed
  to anyone who could read the jobs. Rotate them in the security review.
- Consider deleting old job output that contains secrets.
