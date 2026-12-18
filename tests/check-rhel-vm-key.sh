#!/bin/bash
# Use only temporary homes and throwaway keys. Exercise the same stdin path
# the role uses, including simultaneous requests from separate controllers.
set -euo pipefail
umask 077
helper="$(dirname "$0")/../playbooks/roles/rhel_vm/files/guest-key.sh"
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
mkdir -p "$work"/{first,other}/.ssh
key=$work/first/.ssh/ansible-id_ed25519

run_helper() {
    /bin/bash -s -- "$work/$1" < "$helper"
}

reject_unsafe_pair() {
    if run_helper first >/dev/null; then
        echo "Unexpected acceptance of $1" >&2
        exit 1
    fi
}

run_helper first > "$work/a" &
first_pid=$!
run_helper first > "$work/b" &
second_pid=$!
wait "$first_pid"
wait "$second_pid"
[[ $(head -n1 "$work/a") != "$(head -n1 "$work/b")" ]]
[[ $(tail -n1 "$work/a") == "$(tail -n1 "$work/b")" ]]
grep -qx created "$work/a" "$work/b"
grep -qx reused "$work/a" "$work/b"
[[ $(stat -c %a "$key") == 600 ]]
before=$(sha256sum "$key")
run_helper first > "$work/repeat"
grep -qx reused "$work/repeat"
[[ $(tail -n1 "$work/repeat") == "$(tail -n1 "$work/a")" ]]

mv "$key.pub" "$work/saved.pub"
reject_unsafe_pair "missing public key"
[[ ! -e $key.pub ]]
ln -s "$work/saved.pub" "$key.pub"
reject_unsafe_pair "symbolic link"
unlink "$key.pub"
run_helper other >/dev/null
cp "$work/other/.ssh/ansible-id_ed25519.pub" "$key.pub"
reject_unsafe_pair "different public key"
cmp -s "$work/other/.ssh/ansible-id_ed25519.pub" "$key.pub"
mv "$work/saved.pub" "$key.pub"
chmod 0644 "$key"
reject_unsafe_pair "unsafe private permissions"
[[ $(stat -c %a "$key") == 644 && $(sha256sum "$key") == "$before" ]]
mv "$key" "$work/saved"
reject_unsafe_pair "missing private key"
[[ ! -e $key ]]
echo "Passed concurrent creation, repeat use and unsafe pair checks."
