# Role rhel_vm

Creates RHEL VMs on the libvirt hypervisor from a list and sets up only the
VMs it created in the same run. Existing VMs are never touched. User
decisions of 2026-12-08 (design history: "Shared VM roles: detailed
decisions", "Shared RHEL and Windows VM roles implemented").

Location: `playbooks/roles/rhel_vm/` of the public AutoDeploy repository.
Playbooks under `playbooks/` find it next to them; the use case deployer's
infra node passes `ANSIBLE_ROLES_PATH` with this directory to the nested
use case playbook, so a use case playbook calls it by name `rhel_vm`. A use
case playbook run by hand needs `ANSIBLE_ROLES_PATH` pointing at a checkout
of `playbooks/roles`.

Collections: `community.libvirt` (DHCP entries, VM list, virt-install),
`redhat.rhel_system_roles` (rhc), `community.general` (filesystem). The
hypervisor needs `qemu-img`, `virt-customize` (guestfs-tools) and
`virt-install`, which the hypervisor setup installs.

## Two entry points, two plays

1. `tasks/main.yml` (default), in a play on the hypervisor with
   `become: true`. For every VM of `rhel_vm_list` that is not defined yet:
   DHCP host entry on `rhel_vm_network` (`community.libvirt.virt_net`
   `command: modify`, matched by MAC: MAC, address, name), copy of the image
   to `<rhel_vm_dir>/<name>.qcow2`, `qemu-img resize` to `disk_size`,
   `virt-customize` (host name, `rhel_vm_user` with exactly
   `rhel_vm_user_keys` and passwordless sudo, empty machine-id,
   `subscription-manager clean`, cloud-init removed, `copy_in` files, SELinux
   relabel), `community.libvirt.virt_install` (import, OS type `rhel9.0`,
   virtio, one NIC on `rhel_vm_network` with the MAC, started, autostart).
2. `tasks/setup.yml` (`tasks_from: setup`), in a play on the group
   `rhel_vm_created` with `become: true`, `gather_facts: false`: wait for
   the SSH login, register with Red Hat (`redhat.rhel_system_roles.rhc`),
   grow the root partition and filesystem when `disk_size` is set, update all
   packages, reboot only if `dnf needs-restarting -r` asks for it. With
   `register: false` only the wait and the growth run.

## Parameters

`tasks/main.yml`:

| Name | Type | Default | Meaning |
|---|---|---|---|
| `rhel_vm_list` | list of dict | required | VMs, entries below |
| `rhel_vm_user` | str | required | account created in the image, login of the later plays |
| `rhel_vm_user_keys` | list of str | required | its authorized SSH public keys, exactly these |
| `rhel_vm_domain` | str | required unless every entry has `fqdn` | host name default `<name>.<rhel_vm_domain>` |
| `rhel_vm_image` | path | `/opt/images/rhel-9.9-x86_64-kvm.qcow2` | base image of entries without `image` |
| `rhel_vm_dir` | path | `/opt/vms` | directory of the VM disks (vms pool) |
| `rhel_vm_network` | str | `internal` | libvirt network of the NIC and the DHCP entries |

`tasks/setup.yml`:

| Name | Type | Default | Meaning |
|---|---|---|---|
| `rhel_vm_rhsm_org` | str | required if an entry registers | Red Hat organization ID |
| `rhel_vm_rhsm_activation_key` | str | required if an entry registers | activation key (secret) |
| `rhel_vm_wait_timeout` | int | `900` | seconds for the first SSH login and for the reboot |

`rhel_vm_list` entry:

| Key | Type | Default | Meaning |
|---|---|---|---|
| `name` | str | required | libvirt name, DHCP entry name (dnsmasq answers `<name>.<network domain>`), disk `<name>.qcow2`, in-memory host name |
| `mac` | str | required | MAC of the NIC and of the DHCP entry |
| `ip` | str | required | address of the DHCP entry, `ansible_host` of the in-memory host |
| `vcpus` | int | required | virtual CPUs |
| `memory_mib` | int | required | memory in MiB |
| `disk_size` | str | none: image size, no growth | `qemu-img resize` size, for example `60G` |
| `image` | path | `rhel_vm_image` | own base image, for example the RHEL 9.4 image |
| `fqdn` | str | `<name>.<rhel_vm_domain>` | host name set in the image |
| `register` | bool | `true` | `false`: no registration and no update (stays at the image's patch level) |
| `repositories` | list of dict | `[]` | passed to rhc as `rhc_repositories`, for example `[{name: <repo id>, state: enabled}]` |
| `copy_in` | list of dict | `[]` | files copied from the hypervisor into the image before the first boot: `{src: <hypervisor path>, dest: <directory in the VM>}` (directory created) |

## What the role exposes

- Fact `rhel_vm_created` on the hypervisor host: names of the VMs this call
  created (empty when all existed). Each call overwrites it.
- In-memory group `rhel_vm_created`: every VM created in this run (all
  calls), each with `ansible_host` = `ip` and the host variable `rhel_vm` =
  its list entry. The caller adds the connection variables to the same host
  names (`add_host` before or after the role, or group variables):
  `ansible_user`, key, `ansible_ssh_common_args`. Project steps that must run
  only on new VMs target this group or test the fact.

## Example

    - name: Create the VMs
      hosts: hypervisor
      become: true
      gather_facts: false
      tasks:
        - name: Create the RHEL VMs
          ansible.builtin.include_role:
            name: rhel_vm
          vars:
            rhel_vm_list: "{{ myproject_vms }}"
            rhel_vm_user: ansible
            rhel_vm_user_keys: "{{ myproject_user_keys }}"
            rhel_vm_domain: demo.internal

    - name: Set up the new VMs
      hosts: rhel_vm_created
      become: true
      gather_facts: false
      tasks:
        - name: Register, grow and update
          ansible.builtin.include_role:
            name: rhel_vm
            tasks_from: setup
          vars:
            rhel_vm_rhsm_org: "{{ my_org_id }}"
            rhel_vm_rhsm_activation_key: "{{ my_activation_key }}"

VM list entries (private configuration of the project):

    myproject_vms:
      - name: testserver1
        mac: '52:54:00:00:60:01'
        ip: 192.168.42.60
        vcpus: 2
        memory_mib: 2048
        disk_size: 20G
      - name: sniper-client1
        mac: '52:54:00:00:50:02'
        ip: 192.168.42.52
        vcpus: 2
        memory_mib: 2048
        image: /opt/images/rhel-9.4-x86_64-kvm.qcow2
        register: false

## Idempotency and limits

A second run with the VMs defined changes nothing: every step after the VM
list is restricted to undefined VMs, and the setup play has no hosts. A run
that failed before `virt_install` copies a fresh disk and prepares it again.
Values changed later in the list (size, memory, address) are not applied to
existing VMs: rebuild the VM. Removal (registration, destroy, DHCP entry)
is the generic job template "AutoDeploy - Retire VMs" (role `libvirt_vm`). The setup entry point is not idempotent by design
(update and possible reboot): run it only on `rhel_vm_created`.

The root filesystem device comes from the mount facts (no LVM support; the
RHEL KVM guest images use a plain partition). `copy_in` files must fit into
the image's root filesystem before growth (the RHEL 9.9 KVM image has about
8 GiB free; not verified for every image).
