# Role libvirt_vm

Shuts down and retires VMs on the libvirt hypervisor, for every OS. Used by
the generic job templates "AutoDeploy - Shutdown VMs"
(`playbooks/vm-shutdown.yml`) and "AutoDeploy - Retire VMs"
(`playbooks/vm-retire.yml`). User decisions of 2026-12-09 (design history:
"Generic VM job templates"). Creation stays in `rhel_vm` and `windows_vm`.

Location and lookup as for `rhel_vm` (`playbooks/roles/libvirt_vm/`).
Collections: `community.libvirt`; `ansible.windows` for the WinRM shutdown.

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

## Idempotency and limits

A second run changes nothing: shutdown acts on running VMs only, retire
skips undefined VMs, missing files, missing networks and missing DHCP
entries. Retire powers off without a guest shutdown (user decision). A
paused or crashed VM is not "running" and is left alone by shutdown.
Windows may ignore the ACPI button while its display sleeps; the power off
after the second wait covers that.

Windows snapshot cleanup follows the existing demo's stage-1 through stage-8
filenames, with descriptions made of letters, digits and hyphens. It matches
the whole filename and treats VM names literally, preserving unrelated files
such as `<name>-other.qcow2`. This uses the demo's shared filename namespace:
a VM name must not equal another VM's stage-file stem (for example,
`demo-stage-1-OS-install` alongside `demo`). Arbitrary snapshot names are not
covered by this cleanup contract.
