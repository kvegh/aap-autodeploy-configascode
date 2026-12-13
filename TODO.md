# TODO

## CaC Erkenntnisse (user, 2026-11-23)

- Bootstrap challenge von creds
- Tokens
- External änderungen
- Tool um objecte zu löschen hinzufügen.
- Project auf absent
- Git aufräumen
- Use Cases - AAP deployment + own project too

## Current qualifications (knowledge review, 2026-12-11 CET)

These are existing selected/deferred work, not permission to start a campaign.
Live ownership, blockers and exact native requests remain in Beads.

- **Deferred custom EE/artifact builds (`bead-wd-0gnz.43`):** Add a repeatable
  Ansible playbook to build and publish our custom EE images ahead of deployment.
  The existing separate development VM/build-host work remains deferred. No
  deployment-time build, new host or builder architecture is selected here.
- Deferred broad idempotency campaign across rewritten AutoDeploy and the owning
  AIOps, CCNG deployment, Windows and AD projects; assess exact next authorized
  targets/source before running. Existing narrow repeat results do not complete it.
- Deferred formal after-rewrite reviews remain distinct from development checks.
- The older exhaustive API/CoP coverage scan was stopped for lack of authorization.
  Bounded 2026-12-09 research does not prove complete pinned-version capture/recovery.
- Future removal procedure selected on 2026-12-04: mark the owning entry
  `state: absent`, apply it and verify actual deletion, then remove that entry
  from private Git and commit. Automated Git cleanup is not implemented by this
  note. Delete-by-omission was not selected; a timestamped archive is undecided.
  VM retirement retains its declarative recreation configuration.
- **Later use-case removal review (`bead-wd-0gnz.56`):** Verify the combined
  removal workflow selects only objects, configuration changes and infrastructure
  created or modified by the Deploy UseCase jobs. Resources later created by
  running the installed use case's workload jobs are outside the removal scope.
  Review direct and indirect deletion effects, shared/base dependencies and
  restoration of prior configuration. Include a regression scenario proving
  runtime-created external resources remain after use-case removal. CoP remains
  the implementation choice wherever supported. This reminder authorizes no
  implementation, cleanup run or resumption of deferred review work.

The original short deletion/Git-cleanup notes above are qualified by this sequence.
AutoDeploy's ordinary use-case catalog registration is now implemented and passed
on an existing test AAP (0.27.0); fresh provisioning/self-reapply remain separate.

## Additional continuation items

- **Shared-object usage versioning (`bead-wd-19un`, deferred):** Later review
  consumers requiring different shared-object versions, such as different EE
  image versions on the same AAP. Extend per-instance shared_by usage and
  compatibility rules then; do not implement a general resolver in this first
  lifecycle draft. Keep existing collection pins explicit and report conflicts.

- **New subscription manifest (`bead-wd-0gnz.52`, deferred):** Reconcile whether
  the requested manifest is still needed with the current service-account
  subscription path. Follow the [private companion prerequisites](https://github.com/kvegh/aap-autodeploy-configascode-secrets#readme)
  before any portal action.
- **Runtime Vaults to CaC (`bead-wd-0gnz.54`, deferred):** At each use case's
  review, assess moving playbook-loaded runtime configuration into plain YAML
  with inline Vault values where its owning rules permit. Secret values remain
  Vault-encrypted and protected-input ownership stays with the existing project.
- **Separate repository for generic CaC apply (`bead-wd-0gnz.39`, deferred):**
  Review the proposal to separate the use-case apply code from AutoDeploy.
  Repository location and bootstrap remain unselected; no repository creation
  or code/configuration move is approved by this entry.
