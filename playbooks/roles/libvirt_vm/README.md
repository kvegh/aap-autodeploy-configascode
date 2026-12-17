# Role libvirt_vm

Shuts down and retires VMs on the libvirt hypervisor, for every OS. Used by
the generic job templates "AutoDeploy - Shutdown VMs"
(`playbooks/vm-shutdown.yml`) and "AutoDeploy - Retire VMs"
(`playbooks/vm-retire.yml`). User decisions of 2026-12-09 (design history:
"Generic VM job templates"). Creation stays in `rhel_vm` and `windows_vm`.

Location and lookup as for `rhel_vm` (`playbooks/roles/libvirt_vm/`).
Collections: `community.libvirt`; `ansible.windows` for the WinRM shutdown.

## Entry points

Both run on the hypervisor with `become: true`: the callers run a play on
the VM's inventory host and include the role with `apply: delegate_to` its
hypervisor (`vm_hypervisor`).

1. `tasks/shutdown.yml` (`tasks_from: shutdown`): for the running VMs of
   the list, escalating, each wait ending as soon as all are off:
   1. from inside the guest, delegated to the VM's inventory host: RHEL
      and other Linux guests `shutdown -h now` through `raw` (SSH, sudo, no
      guest Python needed); Windows
      `shutdown.exe /s /t 5` (`ansible.windows.win_command`, WinRM); a failed
      login or command is shown and ignored;
   2. wait up to `libvirt_vm_shutdown_wait` seconds;
   3. ACPI power button (`community.libvirt.virt` `state: shutdown`);
   4. wait up to `libvirt_vm_shutdown_wait` seconds;
   5. power off (`state: destroyed`).
2. `tasks/retire.yml` (`tasks_from: retire`): finds the VMs by name only
   (user decision 2026-12-15: no UUID check), powers them off at once,
   undefines them with managed-save, snapshot and checkpoint metadata and
   NVRAM (`flags`), deletes the VM's files by name and then the DHCP host
   entry of every NIC by MAC (`virsh net-update`, because
   `community.libvirt.virt_net` can only add or change entries). The VM's
   internal DNS name comes from that DHCP entry and goes with it.
   Unregistering from Red Hat is not part of the role: it runs in the guest
   before.

   Files deleted, whole file names in `libvirt_vm_dir` only:
   `<name>.qcow2`, the exact `<name>.before_aap_config.qcow2` overlay
   for selected members of `aap_vms`, and for Windows VMs the stage files of the
   Windows patching demo, `<name>-stage-[1-8]-<description>.qcow2` and
   `.nvram` (description: letters, digits, hyphens). `<name>-other.qcow2`
   of another VM stays. Base images live in `/opt/images` and never match.
   No check for disks shared with other VMs (user decision 2026-12-15):
   `rhel_vm` and `windows_vm` copy the full image, so no VM shares a disk
   file. A VM name must not equal another VM's stage-file stem.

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

For `tasks_from: shutdown` every VM is an inventory host (same `name`) with
its connection variables from its group: SSH with sudo for `rhel`/`linux`,
WinRM for `windows`.

## Idempotency and limits

A second run changes nothing: shutdown acts on running VMs only, retire
skips undefined VMs, missing files, missing networks and missing DHCP
entries. Retire powers off without a guest shutdown (user decision). A
paused or crashed VM is not "running" and is left alone by shutdown.
Windows may ignore the ACPI button while its display sleeps; the power off
after the second wait covers that.
