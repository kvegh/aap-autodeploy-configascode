# Design decisions history

## Stage 13: convert2rhel kernel currency override dropped — 2026-12-14 10:50 CET

User decision (2026-12-14, in chat): approve review point 1 for the hypervisor
rebuild chain. Stage 13 was first imported unchanged from the old repository
(`3d92a3f`, source 3e900fc) so each lean change stays a separate diff.

Change (`f72edb4`): `/etc/convert2rhel.ini` no longer sets
`[inhibitor_overrides] skip_kernel_currency_check = true`.
Why: the override (user decision 2026-12-03, old repository) worked around a
stale Rocky mirror that the mirrorlist put first. The pinned mirror (user
decision 2026-12-08, `tasks/rocky-mirror-pin.yml`) removed that cause: the
Rocky update and convert2rhel's latest-kernel check read the same pinned
repositories. Rule applied: fix the cause, do not keep a workaround for a
removed cause.
Verified: `ansible-playbook --syntax-check`. Not verified: a live conversion
without the override; due at the next hypervisor rebuild. If convert2rhel
stops at IS_LOADED_KERNEL_LATEST again, the mirror pin does not cover the
kernel and this decision must be revisited.

## Separate repositories for the lean rewrite — 2026-12-13 CET

User decision (2026-12-13, about 19:25 CET): the second rewrite is built in a
new public repository `aap-autodeploy-configascode-next` with the private
companion `aap-autodeploy-configascode-next-secrets` (created 19:30 CET).
After the new code is tested, the names are swapped: the old repository is
renamed, made private and archived (read-only); `-next` is renamed to
`aap-autodeploy-configascode`.

Why: a clean repository without old code, while live AAP instances keep
syncing the old code until the swap. Alternative not chosen: an empty new
repository under the old name at once (would break project syncs on live AAPs)
or an `archive/` directory in the same repository.

Pending: the name of the archived old repository; handling of the old
`aap-autodeploy-configascode-secrets`; the version number of the new code;
handoff of the active v42 work before the swap; updating the
`AAP-advanced-features` submodule and all references at the swap. Earlier
decision entries are copied into the new repository when the rewrite starts.
The private companion repository was created private following the standing
rule that `-secrets` repositories stay private.
