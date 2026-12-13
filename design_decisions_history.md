# Design decisions history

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
