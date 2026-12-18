# Firmware 2.x Release Notes (Kestrel)

## 2.8.1 (released 12 February 2025)

- Raised the default pick-retry limit from 2 to 3.
- Fixed a rare vacuum-sensor timeout that caused a false "dropped item" fault.
- The pendant session timeout is 15 minutes of inactivity.

## 2.9.0 (released 8 May 2025)

- Added support for the K2 hybrid gripper.
- Logs are rotated at 200 MB and 5 files are kept.
- The default network port for the local diagnostics UI is 8080.

Firmware 2.x is supported on both K1 and K2 hardware. Upgrading from 2.x to 3.x requires an intermediate step through 2.9.0.

## 2.7.4 (released 19 November 2024)

- Introduced the hybrid gripper beta behind a feature flag.
- The pick-retry limit was 2 in this release.
- The pendant language list gained Dutch and Estonian.
- Fixed a bug where the arm homed with the wrong joint 6 offset after a power cut.

## 2.9.3 (released 14 July 2025)

- Security patch: disabled the legacy telnet service that had been left enabled on port 2323.
- Calibration data is now backed up nightly to the controller's secondary flash.
- The grip force for fragile items was lowered from 12 N to 9 N.

## Known issues

On K1 hardware, upgrading directly from 2.6.x to 2.9.x can leave the vision calibration blank. The workaround is to re-run the hand-eye calibration, which takes about 25 minutes.

## Upgrade procedure

Upload the package through the diagnostics UI, wait for checksum verification, and confirm on the pendant. The arm reboots twice. Allow 8 minutes per upgrade.

---
Halcyon Robotics Internal. Confidential, do not distribute outside the company. Questions: docs@halcyon.example
