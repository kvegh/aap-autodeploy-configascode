# AAP AutoDeploy, Configuration as Code (lean rewrite)

Status: work in progress, stage by stage. Ported so far: stage 13 (RHEL
convert, `playbooks/13-rhel-convert.yml`). The lean second rewrite of
[aap-autodeploy-configascode](https://github.com/kvegh/aap-autodeploy-configascode)
starts here. Goal: lean, simple, only necessary code, readable, certified
collections wherever possible.

This repository takes over the name `aap-autodeploy-configascode` after the new
code is tested. Environment-specific configuration lives in the private companion
repository `aap-autodeploy-configascode-next-secrets`.

Decisions: [design_decisions_history.md](design_decisions_history.md).
