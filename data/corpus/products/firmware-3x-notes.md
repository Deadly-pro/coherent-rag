# Firmware 3.x Release Notes (Kestrel)

## 3.0.0 (released 3 September 2025)

- Drops support for K1 hardware. K1 stays on firmware 2.9.x.
- The pendant session timeout is now 30 minutes of inactivity (it was 15 minutes in 2.x).
- The default pick-retry limit is 4.
- The local diagnostics UI moved from port 8080 to port 8443 and now requires TLS.

## 3.1.2 (released 21 November 2025)

- Logs are rotated at 500 MB and 8 files are kept.
- Added the grip-quality score, a value from 0 to 100 reported per pick.
- Picks with a grip-quality score below 55 are automatically retried.

## 3.2.0 (released 27 January 2026)

- Added predictive wear alerts for suction cups. An alert is raised at 85% of rated cycles.
- The hand-eye calibration routine now takes about 9 minutes.
- Added a read-only REST endpoint on the arm, `/status`, which returns temperature per joint.
- Dropped the legacy pendant protocol; pendants older than hardware revision C must be replaced.

## 3.2.1 (released 10 March 2026)

- Fixed an issue where ARM-221 could be raised at 74 C instead of the documented threshold.
- The over-temperature threshold for joint 4 remains 78 C.
- Improved vision confidence in low light.

## Upgrade path

Customers on 2.9.x can move to 3.x only after K1 arms have been excluded. Arms must be on 2.9.0 or later, the diagnostics port must be reachable on 8443 after upgrade, and the firewall rules need updating from port 8080 to 8443. The upgrade takes about 14 minutes and the arm reboots three times.

## Support lifecycle

Firmware 3.0.x reaches end of support on 30 September 2026. Firmware 3.1.x and later are supported until at least 31 December 2027.

---
Halcyon Robotics Internal. Confidential, do not distribute outside the company. Questions: docs@halcyon.example
