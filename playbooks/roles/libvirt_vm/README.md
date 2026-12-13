# Role libvirt_vm

Shuts down and retires VMs on the libvirt hypervisor, for every OS. Used by
the generic job templates "AutoDeploy - Shutdown VMs"
(`playbooks/vm-shutdown.yml`) and "AutoDeploy - Retire VMs"
(`playbooks/vm-retire.yml`). User decisions of 2026-12-09 (design history:
"Generic VM job templates"). Creation stays in `rhel_vm` and `windows_vm`.

Location and lookup as for `rhel_vm` (`playbooks/roles/libvirt_vm/`).
Collections: `community.libvirt`; `ansible.windows` for the WinRM shutdown;
`community.general.xml` and existing controller-side lxml for snapshot/provider
XML parsing. No XML dependency is installed on the hypervisor by this role.

## Entry points

Both run in a play on the hypervisor with `become: true`.

1. `tasks/shutdown.yml` (`tasks_from: shutdown`): for the running VMs of
   the list, escalating, each wait ending as soon as all are off:
   1. from inside the guest, delegated to the VM's inventory host: RHEL
      `shutdown -h +0` (SSH, sudo, in the background); other Linux appliances
      use the same command through `raw`, without guest Python or async; Windows
      `shutdown.exe /s /t 5` (`ansible.windows.win_command`, WinRM); a failed
      login or command is shown and ignored;
   2. wait up to `libvirt_vm_shutdown_wait` seconds;
   3. ACPI power button (`community.libvirt.virt` `state: shutdown`);
   4. wait up to `libvirt_vm_shutdown_wait` seconds;
   5. power off (`state: destroyed`).
2. `tasks/retire.yml` (`tasks_from: retire`): power off at once, undefine
   with managed-save, snapshot and checkpoint metadata and NVRAM
   (`flags`), delete `<libvirt_vm_dir>/<name>.qcow2` and, for Windows VMs
   only, the stage snapshot files
   `<name>-stage-[1-8]-<description>.qcow2` and `.nvram`, then delete the
   DHCP host entry of every NIC by MAC (`virsh net-update`, because
   `community.libvirt.virt_net` can only add or change
   entries). The VM's internal DNS name comes from that DHCP entry and goes
   with it. Base images are never touched. Unregistering from Red Hat is not
   part of the role: it runs in the guest before (see `vm-retire.yml`).

## Parameters

| Name | Type | Default | Meaning |
|---|---|---|---|
| `libvirt_vm_list` | list of dict | required | VMs, entries below |
| `libvirt_vm_dir` | path | `/opt/vms` | directory of the VM disks |
| `libvirt_vm_network` | str | `internal` | network of entries without `nics` |
| `libvirt_vm_shutdown_wait` | int | `60` | seconds per shutdown wait |

`libvirt_vm_list` entry: a `rhel_vm` or `windows_vm` list entry (other keys
are ignored) plus `os`:

| Key | Type | Meaning |
|---|---|---|
| `name` | str | libvirt name, inventory host name of the guest step |
| `os` | str | `rhel`, `linux` or `windows`: guest shutdown command |
| `mac` | str | without `nics`: MAC of the one NIC on `libvirt_vm_network` |
| `nics` | list of dict | `windows_vm` format: `{network, mac, ip}` per NIC |

For `tasks_from: shutdown` the caller adds every VM as inventory host (same
`name`) with its connection variables: SSH with sudo for `rhel`/`linux`,
WinRM for `windows`.

## Deployment-only retirement

The use-case removal workflow calls `vm-retire.yml` with
`usecase_retire_deployment_only: true` and an explicit `usecase_retire_receipt`
list. Each record requires `created_by_deploy_usecase: true`, `name`, `os`,
primary `ip`, physical libvirt `provider_uuid`, domain `uuid`, original creation
`disks` paths and `nics` entries with
`network`, `mac` and `ip`. Optional `inventory_hosts` entries contain exact
`inventory_id`, `host_id` and `name`. These must come from verified deployment
creation evidence, not from all VMs currently declared by a use case.

The loader selects only receipt names and rejects edited OS/address bindings.
The read-only `retire-preflight` entry point checks the physical provider before
accepting either a current domain or its absence, then checks domain UUIDs,
storage, NICs and DHCP addresses before guest unregistration. The caller also
checks exact AAP inventory-host IDs. Read-only retained references must not enter
the destructive role entry point; creation receipts alone do not establish that
another AAP no longer needs a shared guest.

The user approved retiring a deployment-created VM as a whole unit, including
its volatile later workload data and snapshots. Preexisting VMs and separate
workload-created VMs remain excluded. Cold internal Sniper snapshots stay inside
the original disk; native undefine removes their metadata. Windows external
stage snapshots need additional proof: native snapshot metadata must name the
same domain UUID, each overlay must follow the actual stage-1 through stage-8
filename contract, and read-only QEMU ancestry must connect every existing
overlay to the original creation disk. Files below that disk in the backing
chain are shared prerequisites and are never selected for deletion.

Windows `.nvram` stage copies require the corresponding exact snapshot metadata
and its originally recorded firmware source. The original recorded NVRAM is
removed only by native undefine. Metadata-less files, arbitrary disk attachments,
external memory-save files and unprovable snapshot formats stop cleanup. A
filename match alone never grants deletion authority. Other domains' live XML,
persistent XML and snapshot metadata are checked for references to every selected
file, including backing-file references. Actual QEMU ancestry and remote
inode/device checks cover backing trees omitted from inactive XML and aliases of
the same file. If another defined VM's current storage or ancestry is unsupported
or unreadable, cleanup stops instead of assuming exclusive ownership.

Retirement repeats the proof immediately before power-off and again after the
VM stops, before undefine. Filesystem identity is checked again before unlinking;
symlinks, hardlinks and replaced files are refused. Only the resulting exact file
selection and recorded inventory-host IDs are deleted. Source uses native
`virsh` snapshot/capabilities/inactive-XML reads where `community.libvirt` has no
equivalent, and `qemu-img info --backing-chain --force-share` for read-only qcow2
ancestry. Neither command modifies images during preflight.
The interfaces follow the official [libvirt snapshot XML](https://libvirt.org/formatsnapshot.html)
and [QEMU image-tool](https://www.qemu.org/docs/master/tools/qemu-img.html)
contracts. A running image can change during a read; the post-poweroff proof is
therefore required before undefine rather than treating an earlier read as final.

`vm-retire.yml --tags usecase_retire_preflight` performs the read-only checks.
Add `usecase_retire_verify_absent: true` to require recorded domains, files,
DHCP reservations and AAP host IDs absent after cleanup. The lifecycle workflow
must check absence before declaring infrastructure retirement complete.

A fully removed receipt is safe to verify again. A missing domain with a
remaining disk or DHCP reservation is uncertain partial state and fails until
explicit reconciliation; no orphan cleanup is inferred. A record is not proof
that an arbitrary pre-existing/shared disk belongs to deployment: only verified
deployment-created original disk files may be recorded. Later stage files are
selected only by the independent native proof above. The bounded storage contract
uses absolute paths containing letters, digits, underscores, dots, slashes and
hyphens, at most 128 defined domains on a provider, and at most 64
snapshots/chain entries per observed domain. Unknown or
larger shapes require reconciliation. New checks use protected logging by
default. Existing survey-based manual retirement is unchanged.

Focused local regression command (existing Ansible 2.20, PyYAML, lxml and the
declared `community.general` collection required):

```sh
python3 -m unittest discover -s tests -p test_usecase_vm_snapshots.py -v
```

The fixtures execute the actual role, native XML parsing, stat/find and file
deletion in owned temporary directories. Libvirt/QEMU interfaces use local
fixture data; no live hypervisor or AAP is contacted and nothing is installed.
Fixture results and live acceptance remain separate.

Source verification: nine focused native methods passed in 380.536 seconds on
core 2.20.10/Python 3.12.15 with the real XML module/lxml parser. Two final targeted
checks passed in 41.524 seconds against frozen code, covering the matching-zero
domain-identity refusal and the full Windows cleanup path with protected
defaults. Together they cover all ten current focused methods. The existing
retirement regression suite is verified separately by the integration owner;
these fixtures do not establish live libvirt/QEMU or AAP acceptance.

## Idempotency and limits

A second run changes nothing: shutdown acts on running VMs only, retire
skips undefined VMs, missing files, missing networks and missing DHCP
entries. Retire powers off without a guest shutdown (user decision). A
paused or crashed VM is not "running" and is left alone by shutdown.
Windows may ignore the ACPI button while its display sleeps; the power off
after the second wait covers that.

Existing survey-based manual Windows cleanup follows the demo's stage-1 through stage-8
filenames, with descriptions made of letters, digits and hyphens. It matches
the whole filename and treats VM names literally, preserving unrelated files
such as `<name>-other.qcow2`. This uses the demo's shared filename namespace:
a VM name must not equal another VM's stage-file stem (for example,
`demo-stage-1-OS-install` alongside `demo`). Arbitrary snapshot names are not
covered by this cleanup contract.
