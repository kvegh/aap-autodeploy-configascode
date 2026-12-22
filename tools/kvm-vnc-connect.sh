#!/usr/bin/env bash
# Inspect running system-libvirt guests and open one console through SSH.
set -euo pipefail
umask 077

usage() {
    cat <<'HELP'
Usage: kvm-vnc-connect.sh [--sudo] [--list] [--port PORT] SSH_TARGET

  SSH_TARGET    Your existing hypervisor SSH alias or user@host.
  --sudo        Run the remote read-only virsh commands with sudo -n.
  --list        Show running VMs and VNC ports without opening a viewer.
  --port PORT   Use a specific laptop loopback port; otherwise choose a free one.

Requires Bash, OpenSSH and (except with --list) an installed vncviewer.
Existing SSH authentication, host verification and jump-host settings apply.
HELP
}

fail() { printf 'Error: %s\n' "$*" >&2; exit 1; }
ssh_target=''
use_sudo=0
list_only=0
requested_port=''
while (($#)); do
    case "$1" in
        --sudo) use_sudo=1 ;;
        --list) list_only=1 ;;
        --port)
            (($# >= 2)) || fail '--port requires a TCP port.'
            requested_port=$2
            shift
            ;;
        -h|--help) usage; exit 0 ;;
        -*) fail "Unknown option: $1" ;;
        *) [[ -z "$ssh_target" ]] || fail 'Supply one SSH target.'; ssh_target=$1 ;;
    esac
    shift
done
[[ -n "$ssh_target" ]] || { usage >&2; exit 2; }
if [[ -n "$requested_port" ]]; then
    [[ "$requested_port" =~ ^[0-9]{1,5}$ ]] || fail 'Invalid local TCP port.'
    requested_port=$((10#$requested_port))
    ((requested_port >= 1 && requested_port <= 65535)) || fail 'Invalid local TCP port.'
fi
command -v ssh >/dev/null || fail 'OpenSSH is required.'
if (( ! list_only )); then
    command -v vncviewer >/dev/null || fail 'Install/use your existing vncviewer on this computer first.'
fi

private_dir=$(mktemp -d "${TMPDIR:-/tmp}/kvm-vnc.XXXXXXXX")
control_socket=$private_dir/ssh
master_ready=0
cleanup() {
    if ((master_ready)); then
        ssh -S "$control_socket" -O exit "$ssh_target" >/dev/null 2>&1 || true
    fi
    rm -f -- "$control_socket" "$private_dir/forward-error"
    rmdir -- "$private_dir" 2>/dev/null || true
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

printf 'Connecting to %s...\n' "$ssh_target"
ssh -M -S "$control_socket" -o ControlPersist=no -o ExitOnForwardFailure=yes \
    -o ConnectTimeout=15 -o ServerAliveInterval=30 -o ServerAliveCountMax=3 \
    -fN "$ssh_target" || fail 'SSH connection failed.'
master_ready=1

if ! rows=$(ssh -S "$control_socket" -T "$ssh_target" bash -s -- "$use_sudo" <<'REMOTE'
set -euo pipefail
use_sudo=$1
vsh() {
    if [[ "$use_sudo" == 1 ]]; then
        sudo -n virsh --readonly --connect qemu:///system "$@"
    else
        virsh --readonly --connect qemu:///system "$@"
    fi
}
running=$(vsh list --state-running --uuid)
while IFS= read -r uuid; do
    [[ -n "$uuid" ]] || continue
    name=$(vsh domname "$uuid")
    name=${name//$'\t'/ }
    name=${name//$'\r'/ }
    name=${name//$'\n'/ }
    display=$(vsh vncdisplay "$uuid" 2>/dev/null) || display='-'
    printf '%s\t%s\t%s\n' "$uuid" "$name" "$display"
done <<< "$running"
REMOTE
); then
    fail 'Cannot read system libvirt. If your authorized access requires sudo, use --sudo.'
fi

vm_ids=()
vm_names=()
vm_displays=()
vm_ports=()
parse_display() {
    remote_port=''
    remote_host=''
    if [[ "$1" =~ ^(.*):([0-9]{1,5})$ ]]; then
        remote_host=${BASH_REMATCH[1]}
        local display_number=$((10#${BASH_REMATCH[2]}))
        ((display_number <= 59635)) || return 1
        remote_port=$((5900 + display_number))
        case "$remote_host" in
            ''|0.0.0.0|localhost) remote_host=127.0.0.1 ;;
            '::'|'[::]') remote_host='[::1]' ;;
            *:*) [[ "$remote_host" == \[*\] ]] || remote_host="[$remote_host]" ;;
        esac
        return 0
    fi
    return 1
}
if [[ -n "$rows" ]]; then
    while IFS=$'\t' read -r uuid name display; do
        [[ "$uuid" =~ ^[0-9a-fA-F-]{36}$ ]] || fail 'Unexpected VM discovery response.'
        vm_ids+=("$uuid")
        vm_names+=("$name")
        vm_displays+=("$display")
        if parse_display "$display"; then vm_ports+=("$remote_port"); else vm_ports+=('-'); fi
    done <<< "$rows"
fi

printf '\n%-5s %-38s %-24s %s\n' 'No.' 'Running VM' 'VNC display/address' 'TCP port'
for ((i=0; i<${#vm_ids[@]}; i++)); do
    printf '%-5s %-38s %-24s %s\n' "$((i+1))" "${vm_names[i]}" "${vm_displays[i]}" "${vm_ports[i]}"
done
if ((${#vm_ids[@]} == 0)); then printf 'No running VMs found.\n'; exit 0; fi
(( ! list_only )) || exit 0

while true; do
    IFS= read -r -p $'\nConnect to VM number (q to quit): ' choice || exit 0
    [[ "$choice" != q && "$choice" != Q ]] || exit 0
    if [[ ! "$choice" =~ ^[0-9]{1,6}$ ]]; then printf 'Enter a number from the list.\n'; continue; fi
    index=$((10#$choice - 1))
    if ((index < 0 || index >= ${#vm_ids[@]})); then printf 'Choose a number from the list.\n'; continue; fi
    if [[ "${vm_ports[index]}" == '-' ]]; then printf 'That VM has no TCP VNC console.\n'; continue; fi
    break
done

# Resolve again: libvirt may have reassigned the port since the menu was shown.
sudo_prefix=''
(( ! use_sudo )) || sudo_prefix='sudo -n '
display=$(ssh -S "$control_socket" -T "$ssh_target" \
    "${sudo_prefix}virsh --readonly --connect qemu:///system vncdisplay ${vm_ids[index]}") \
    || fail 'The selected VNC console is no longer available.'
parse_display "$display" || fail 'The selected VM has no supported TCP VNC display.'

first_port=${requested_port:-15900}
last_port=$first_port
[[ -n "$requested_port" ]] || last_port=15999
local_port=''
for ((candidate=first_port; candidate<=last_port; candidate++)); do
    if ssh -S "$control_socket" -O forward \
        -L "127.0.0.1:${candidate}:${remote_host}:${remote_port}" \
        "$ssh_target" 2>"$private_dir/forward-error"; then
        local_port=$candidate
        break
    fi
done
if [[ -z "$local_port" ]]; then
    cat "$private_dir/forward-error" >&2
    fail 'Could not open the SSH forward. Try a different --port or check SSH forwarding access.'
fi

printf '\nOpening %s: remote VNC TCP %s, laptop loopback TCP %s.\n' \
    "${vm_names[index]}" "$remote_port" "$local_port"
printf 'Close the viewer to close this SSH tunnel.\n'
vncviewer "127.0.0.1::${local_port}"
