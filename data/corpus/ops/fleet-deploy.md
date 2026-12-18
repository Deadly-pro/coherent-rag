# Fleet Server Deployment

Fleet Server release 4.2 is the current stable release. Upgrades are rolled out in waves: 5% of sites first, then 25%, then the rest, with at least 48 hours between waves.

## Rollback

A rollback is triggered if the error rate exceeds 2% over 10 minutes after a wave starts. Database migrations must be backward compatible for one release so rollback never needs a down-migration.

Maintenance windows are Tuesdays and Thursdays 01:00 to 03:00 local site time. Deployments outside the window need the SRE lead's sign-off.

## Pre-deployment checks

Before a wave begins, the pipeline verifies that the target sites report no SEV1 or SEV2 incidents and that at least 90% of robots are online. Releases are signed, and the signature is verified by every site gateway before installation.

## Canary sites

The 5% first wave consists of the Eindhoven test warehouse plus three friendly customer sites that agreed in writing to early updates. The canary period lasts at least 48 hours.

## Configuration changes

Configuration changes follow the same wave process as releases unless flagged as an emergency. An emergency change needs approval from two of: the SRE lead, the CTO and the on-call engineering manager.

## Metrics watched

During a wave, the dashboard tracks task success rate, robot offline count, API p95 latency and error rate. A task success rate drop of more than 3 percentage points pauses the rollout automatically.

## Capacity

Each Fleet Server node handles about 30 robots. A site of 120 robots therefore needs at least 4 nodes plus 1 spare.

---
Halcyon Robotics Internal. Confidential, do not distribute outside the company. Questions: docs@halcyon.example
