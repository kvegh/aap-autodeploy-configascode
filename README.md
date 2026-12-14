# AAP AutoDeploy, Configuration as Code (lean rewrite)

Work in progress: the second, lean rewrite of AutoDeploy, ported stage by
stage. Environment-specific configuration lives in the private companion
repository `aap-autodeploy-configascode-next-secrets`. Decisions and their
reasons: [design_decisions_history.md](design_decisions_history.md).

## Deployment version counter (stage 30)

Each AAP instance has a deployment version `vXY`, for example `v43`. Its
public DNS names contain the version, for example `aap27.v43.<zone>`.

- **Purpose:** a version number is never used twice. The retire deletes a
  VM and its DNS names, so only the counter shows which numbers are used.
- **File:** a counter file in the private repository, written only by
  automation:

  ```yaml
  autodeploy_deployment_counter_next: 44
  autodeploy_deployment_instances_live:
    ahv: [41, 42]
    ahv2: [43]
  ```

  One counter serves all hypervisors, because all AAP DNS names are in one
  zone. The live list holds the live versions of each hypervisor.
- **New deployment:** stage 30 runs on the hypervisor selected by the AAP
  launch limit. It takes the next number, adds it to that hypervisor's live
  list, increments the counter and writes the file back through the GitHub
  contents API. The file is changed as YAML data (`from_yaml`, `combine`,
  `to_nice_yaml`) and written with a fixed comment block.
- **New run of a failed deployment:** give the version at launch
  (`deployment_version`, for example `v43`). It must be live on the selected
  hypervisor. The file does not change.
- **Limits:** two digits (`v01` to `v99`). Never reset or lower the counter:
  a lower number would reuse old DNS names.
- **Retire:** the instance retire removes the version from its hypervisor's
  live list (not ported yet).
