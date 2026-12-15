# AAP AutoDeploy, Configuration as Code (lean rewrite)

Work in progress: the second, lean rewrite of AutoDeploy, ported stage by
stage. Environment-specific configuration lives in the private companion
repository `aap-autodeploy-configascode-next-secrets`. Decisions and their
reasons: [design_decisions_history.md](design_decisions_history.md).

## Deployment version counter (stage 30)

Each AAP instance has a deployment version `vXY`, for example `v43`. Its
public DNS names contain the version, for example `aap27.v43.<zone>`.

- **Purpose:** a version number is never used twice. The retire deletes a
  VM and its DNS names, so only the counter shows which numbers are used.
- **File:** a counter file in the private repository, written only by
  automation:

  ```yaml
  autodeploy_deployment_counter_next: 44
  autodeploy_deployment_instances_live:
    ahv: [41, 42]
    ahv2: [43]
  ```

  One counter serves all hypervisors, because all AAP DNS names are in one
  zone. The live list holds the live versions of each hypervisor.
- **New deployment:** stage 30 runs on the hypervisor selected by the AAP
  launch limit. It takes the next number, adds it to that hypervisor's live
  list, increments the counter and writes the file back through the GitHub
  contents API. The file is changed as YAML data (`from_yaml`, `combine`,
  `to_nice_yaml`) and written with a fixed comment block.
- **New run of a failed deployment:** give the version at launch
  (`deployment_version`, for example `v43`). It must be live on the selected
  hypervisor. The file does not change.
- **Limits:** two digits (`v01` to `v99`). Never reset or lower the counter:
  a lower number would reuse old DNS names.
- **Retire:** the instance retire removes the version from its hypervisor's
  live list (not ported yet).

## Data layout of the private repository

The private companion repository has three parts. Values that the code
calculates (for example `vm_address`) are not stored.

| Part | Leads on | Written by | Encryption |
| --- | --- | --- | --- |
| `inventory/` | how an existing thing is configured | people | none (no secrets) |
| `credentials/` | secret values, delivered as AAP credentials | people; stage 60 for new AAP tokens | inline Ansible Vault (vault ID `cac`) |
| `cmdb_state.yml` | what should exist | people; stage 30 for the counter and new AAPs | none (not a secret store) |

**Inventory** (CoP rule 7.3): `inventory/inventory.yml` lists hosts and groups
only. Group `hypervisors` holds the hypervisors, group `aap_vms` the AAP VMs.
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
