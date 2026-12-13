# Role windows_vm

Creates Windows VMs on the libvirt hypervisor from a list and waits until
each new VM accepts the WinRM login. Existing VMs are never touched. User
decisions of 2026-12-08 (design history: "Shared Windows VM role for all
Windows VMs", "Shared VM roles: detailed decisions", "Shared RHEL and
Windows VM roles implemented"). Activation stays in the projects (the
evaluation rearm runs on the created VMs only).

Location and lookup as for `rhel_vm` (`playbooks/roles/windows_vm/`,
`ANSIBLE_ROLES_PATH` in the deployer's infra node). Collections:
`community.libvirt`; for the wait, the connection collection the caller's
WinRM variables need (`ansible.windows` and pywinrm, as today).

## Entry point

`tasks/main.yml`, in a play on the hypervisor with `become: true`. For every
VM of `windows_vm_list` that is not defined yet:

1. DHCP host entry for every NIC with an `ip` on that NIC's network
   (`community.libvirt.virt_net` `command: modify`, matched by MAC; the
   network must have DHCP).
2. Full sparse copy of `image` with `qemu-img convert -f qcow2 -O qcow2 -S 4k`
   to `<windows_vm_dir>/<name>.qcow2` (no overlay).
3. `community.libvirt.virt_install`: import, machine q35, `osinfo`, SATA
   disk, one e1000e NIC per `nics` entry in list order with its MAC, VNC on
   127.0.0.1, UEFI firmware when `uefi: true` (BIOS otherwise), not
   autostarted.
4. Wait for a successful WinRM login on each new VM
   (`ansible.builtin.wait_for_connection` delegated to the VM's host).

Precondition: the caller has added every VM of the list as inventory host
(`add_host`, same `name`) with its WinRM connection variables
(`ansible_host`, `ansible_connection: winrm`, port, transport, user,
password) before the role runs. Both projects do this today.

## Parameters

| Name | Type | Default | Meaning |
|---|---|---|---|
| `windows_vm_list` | list of dict | required | VMs, entries below |
| `windows_vm_dir` | path | `/opt/vms` | directory of the VM disks (vms pool) |
| `windows_vm_wait_for_login` | bool | `true` | wait inside the role; receipt-aware callers may set false, persist proven creation identity immediately, and perform their own existing login checks before completion |
| `windows_vm_wait_timeout` | int | `1800` | seconds until the WinRM login must succeed |

`windows_vm_list` entry:

| Key | Type | Default | Meaning |
|---|---|---|---|
| `name` | str | required | libvirt name, DHCP entry name, disk `<name>.qcow2`, inventory host name |
| `image` | path | required | base image, for example `/opt/images/windows-server-2025.qcow2` |
| `osinfo` | str | required | libosinfo name, for example `win2k25`, `win2k22` |
| `uefi` | bool | `false` | UEFI firmware (Windows Server 2025 image); `false` = BIOS (2022 image) |
| `vcpus` | int | required | virtual CPUs |
| `memory_mib` | int | required | memory in MiB |
| `nics` | list of dict | required, 1..n | `{network: <libvirt network>, mac: <MAC>, ip: <address, optional>}`; without `ip` no DHCP entry is written |

## What the role exposes

- Fact `windows_vm_created` on the hypervisor host: names of the VMs this
  call created. Each call overwrites it.
- In-memory group `windows_vm_created`: every VM created in this run.
  The evaluation rearm and other first-boot steps target this group (or
  test the fact); steps for all VMs keep targeting the project's own group.

## Example

    - name: Create the Windows VMs
      hosts: hypervisor
      become: true
      gather_facts: false
      tasks:
        - name: Create the VMs
          ansible.builtin.include_role:
            name: windows_vm
          vars:
            windows_vm_list: "{{ myproject_windows_vms }}"

VM list entries (private configuration of the project):

    myproject_windows_vms:
      - name: win-ad
        image: /opt/images/windows-server-2025.qcow2
        osinfo: win2k25
        uefi: true
        vcpus: 2
        memory_mib: 4096
        nics:
          - network: internal
            mac: '02:42:00:00:00:13'
            ip: 192.168.42.30
      - name: repo-int
        image: /opt/images/windows-server-2022.qcow2
        osinfo: win2k22
        vcpus: 2
        memory_mib: 8192
        nics:
          - network: internal
            mac: '02:42:00:00:00:12'
            ip: 192.168.42.21
          - network: windows-isolated
            mac: '02:42:00:00:01:12'
            ip: 10.42.0.21

## Idempotency and limits

A second run with the VMs defined changes nothing (every step is restricted
to undefined VMs). A run that failed before `virt_install` converts the
image again over the leftover disk. Values changed later are not applied to
existing VMs. Snapshots and activation stay in the projects; removal
(including the UEFI NVRAM file, the stage snapshot files and the DHCP
entries) is the generic job template "AutoDeploy - Retire VMs" (role
`libvirt_vm`). The former NIC check of
existing VMs (Active Directory) is dropped (user decision 2026-12-08).


Receipt-aware callers can set `windows_vm_wait_for_login: false` to capture
successful creation facts immediately before their own existing login checks.
`windows_vm_created` and the group are published before this optional wait.
The ordinary default remains true; this does not remove any caller's required
functional/login acceptance or change NVRAM binding, VM selection or credentials.
The tracked Windows owner keeps its next WinRM/OS-check play and saves incomplete
identity evidence in an always path if a later role step fails. This compatible
input avoids a callback/helper framework. Focused native fixtures verify default
waiting and explicit skip; publication/live acceptance remain separate.


The native default/explicit-skip and failure-after-creation fixtures live with
[the Windows owning lifecycle tests](https://github.com/kvegh/disconnected-windows-patching/blob/main/tests/test_windows_lifecycle.py).
Run them in the existing Ansible runtime with
`AUTODEPLOY_SOURCE_DIR=/path/to/aap-autodeploy-configascode` and the owning
project's documented unittest command. They use local/private fixtures and no
live guest, while the required deployed workflow acceptance remains separate.
