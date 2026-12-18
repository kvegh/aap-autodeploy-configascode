#!/bin/bash
# Run as the personal user. Serialize both filenames on the hypervisor,
# including first use by independent controllers. See the role README.
set -euo pipefail
umask 077
[[ $EUID -ne 0 && -d $1 && ! -L $1 && -O $1 ]]
cd -- "$1"
[[ $(stat -c %a .) =~ ^7[0145][0145]$ ]]
exec 9<.
flock -w 30 9

[[ -d .ssh && ! -L .ssh && -O .ssh && $(stat -c %a .ssh) == 700 ]]
cd .ssh
key=ansible-id_ed25519
[[ ! -L $key && ! -L $key.pub ]]
status=reused
if [[ ! -e $key && ! -e $key.pub ]]; then
    ssh-keygen -q -t ed25519 -N '' -f "$key" </dev/null
    status=created
fi

[[ -f $key && -O $key && $(stat -c %a:%h "$key") == 600:1 ]]
[[ -f $key.pub && -O $key.pub && $(stat -c %a:%h "$key.pub") =~ ^6[04][04]:1$ ]]
derived=$(ssh-keygen -y -P '' -f "$key" </dev/null)
read -r algorithm data _ <<<"$derived"
mapfile -t lines < "$key.pub"
[[ $algorithm == ssh-ed25519 && ${#lines[@]} == 1 ]]
read -r public_algorithm public_data _ <<<"${lines[0]}"
[[ $algorithm == "$public_algorithm" && $data == "$public_data" ]]
printf '%s\n%s %s\n' "$status" "$algorithm" "$data"
