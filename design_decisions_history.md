# Design decisions history

## Stage 13: convert2rhel kernel currency override dropped — 2026-12-14 11:05 CET

User decision (2026-12-14 11:05 CET, in chat): approve review point 1 of the hypervisor rebuild
chain (necessity 6/10). Stage 13 and the mirror pin task were imported
unchanged from aap-autodeploy-configascode 4a433d7 (`2495e8d`), then the change
was made separately (`22dee21`).

Change: `/etc/convert2rhel.ini` no longer sets
`[inhibitor_overrides] skip_kernel_currency_check = true`.
Why: the override (user decision 2026-12-03) worked around a stale Rocky
mirror that the mirrorlist put first. The pinned mirror (user decision
2026-12-08) removed that cause; the update and convert2rhel's latest-kernel
check now read the same repositories. It also re-enables Red Hat's check.
Verified: `ansible-playbook --syntax-check`. Not verified: a live conversion
without the override (next hypervisor rebuild). If convert2rhel stops at
IS_LOADED_KERNEL_LATEST again, revisit this decision.
