#!/usr/bin/env bash
# codex-login-remote.sh: Codex sign-in on a target VM through its hypervisor.
# Usage: ./codex-login-remote.sh <target_vm> <hypervisor_linux> <target_vm_key> [tra_user]
#   target_vm         the VM's address on the hypervisor's internal network
#   hypervisor_linux  hypervisor as SSH destination, e.g. host or user@host
#   target_vm_key     path ON THE HYPERVISOR to the key for user ansible on the VM
#   tra_user          account that runs Codex and CCNG on the VM (default: ccng,
#                     the fixed account of every TRA since 2026-12-22)
# The login is written to <home of tra_user>/ccng-wd/codex, the CODEX_HOME of
# the TRA. A deployment restores a saved login only when none exists there.
set -euo pipefail

if [ $# -lt 3 ] || [ $# -gt 4 ]; then
  echo "Usage: $0 <target_vm> <hypervisor_linux> <target_vm_key> [tra_user]" >&2
  exit 2
fi

target_vm="$1"
hypervisor_linux="$2"
target_vm_key="$3"
tra_user="${4:-ccng}"
port=1455   # fixed callback port of codex login

echo "Open the URL that codex prints in your browser on this laptop."
ssh -t -o ExitOnForwardFailure=yes \
    -L "127.0.0.1:${port}:localhost:${port}" "${hypervisor_linux}" \
    "ssh -t -o ExitOnForwardFailure=yes \
         -L 127.0.0.1:${port}:localhost:${port} \
         -i ${target_vm_key} ansible@${target_vm} \
         \"sudo -iu ${tra_user} bash -lc 'CODEX_HOME=\\\$HOME/ccng-wd/codex codex login'\""
