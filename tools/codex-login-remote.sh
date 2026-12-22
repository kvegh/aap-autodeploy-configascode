#!/usr/bin/env bash
# codex-login-tra.sh: Codex sign-in on a target VM through its hypervisor.
# Usage: ./codex-login-tra.sh <target_vm> <hypervisor_linux> <target_vm_key>
#   target_vm         the VM's address on the hypervisor's internal network
#   hypervisor_linux  hypervisor as SSH destination, e.g. host or user@host
#   target_vm_key     path ON THE HYPERVISOR to the key for user ansible on the VM
set -euo pipefail

if [ $# -ne 3 ]; then
  echo "Usage: $0 <target_vm> <hypervisor_linux> <target_vm_key>" >&2
  exit 2
fi

target_vm="$1"
hypervisor_linux="$2"
target_vm_key="$3"
port=1455   # fixed callback port of codex login

echo "Open the URL that codex prints in your browser on this laptop."
ssh -t -o ExitOnForwardFailure=yes \
    -L "127.0.0.1:${port}:localhost:${port}" "${hypervisor_linux}" \
    "ssh -t -o ExitOnForwardFailure=yes \
         -L 127.0.0.1:${port}:localhost:${port} \
         -i ${target_vm_key} ansible@${target_vm} \
         \"sudo -iu aiops bash -lc 'CODEX_HOME=/home/aiops/ccng-wd/codex codex login'\""

