# Error Code Reference

| Code | Meaning | Recommended action |
|---|---|---|
| NAV-212 | No route available after re-route attempt | Clear the obstacle or add a waypoint |
| NAV-305 | Localisation lost | Drive to a marker and run relocalise |
| ARM-114 | Vacuum pressure below threshold | Inspect suction cup, replace if worn |
| ARM-221 | Joint 4 over-temperature (above 78 C) | Pause for cooling, check duty cycle |
| ARM-340 | Collaborative zone violation | Clear the zone and press Reset |
| SRV-500 | Fleet Server database unavailable | Escalate to platform on-call |

Error codes beginning ARM are raised by Kestrel arms, NAV by Marten robots, and SRV by the Fleet Server.

## Additional Kestrel codes

| Code | Meaning | Recommended action |
|---|---|---|
| ARM-402 | Joint brake test failed at power-up | Do not override; contact support |
| ARM-118 | Vision confidence below 0.4 on three consecutive picks | Clean lens and check lighting |
| ARM-505 | Pendant connection lost for more than 5 seconds | Reseat the pendant cable |

## Additional Marten codes

| Code | Meaning | Recommended action |
|---|---|---|
| NAV-118 | Bumper contact | Inspect for obstruction, then clear remotely |
| NAV-401 | Battery critically low (below 5%) | Robot parks; dispatch a technician |
| NAV-230 | Elevator handshake failed | Check the Lift Bridge connection |

## Fleet Server codes

SRV-503 means the task queue is saturated; it is raised when more than 5,000 tasks are pending for one site. SRV-610 indicates a webhook was disabled after repeated failures.

## Severity mapping

Codes ending in 5xx on SRV, and any ARM-4xx code, are treated as SEV2 for paging purposes. NAV-4xx codes are SEV3 unless more than 10% of a fleet is affected.

---
Halcyon Robotics Internal. Confidential, do not distribute outside the company. Questions: docs@halcyon.example
