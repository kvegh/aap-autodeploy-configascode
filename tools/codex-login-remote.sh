#!/usr/bin/env bash
# codex-login-remote.sh: Codex sign-in on a target VM through its hypervisor
# (chained SSH tunnel laptop -> hypervisor -> VM for the browser callback).
# Usage: ./codex-login-remote.sh <target_vm> <hypervisor_linux> <target_vm_key> [account] [profile]
#   target_vm         the VM's address on the hypervisor's internal network
#   hypervisor_linux  hypervisor as SSH destination, e.g. host or user@host
#   target_vm_key     path ON THE HYPERVISOR to the key for user ansible on the VM
#   account           account on the VM (default: ccng, the TRA account that
#                     runs CCNG; its CODEX_HOME is ~/ccng-wd/codex)
#   profile           assistant-team model environment of that account, for
#                     example codex-work (account ac-agents). Its own Codex
#                     wrapper scopes CODEX_HOME to the profile.
# The browser flow is used because work accounts may not allow device auth.
set -euo pipefail

if [ $# -lt 3 ] || [ $# -gt 5 ]; then
  echo "Usage: $0 <target_vm> <hypervisor_linux> <target_vm_key> [account] [profile]" >&2
  exit 2
fi

target_vm="$1"
hypervisor_linux="$2"
target_vm_key="$3"
account="${4:-ccng}"
profile="${5:-}"
port=1455   # fixed callback port of codex login

if [ -n "${profile}" ]; then
  # The profile wrapper runs the profile's own Codex with HOME and CODEX_HOME
  # inside the profile directory; file storage matches what the profile reads
  # (Codex takes a -c value that is not valid TOML as a plain string).
  login_cmd="\\\$HOME/ac-agents/model-environments/${profile}/codex -c cli_auth_credentials_store=file login"
else
  login_cmd="CODEX_HOME=\\\$HOME/ccng-wd/codex codex login"
fi

echo "Open the URL that codex prints in your browser on this laptop."
ssh -t -o ExitOnForwardFailure=yes \
    -L "127.0.0.1:${port}:localhost:${port}" "${hypervisor_linux}" \
    "ssh -t -o ExitOnForwardFailure=yes \
         -L 127.0.0.1:${port}:localhost:${port} \
         -i ${target_vm_key} ansible@${target_vm} \
         \"sudo -iu ${account} bash -lc '${login_cmd}'\""
