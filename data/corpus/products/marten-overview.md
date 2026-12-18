# Marten Autonomous Mobile Robot: Overview

The Marten is Halcyon's autonomous mobile robot (AMR) for moving totes and pallets within warehouses. It launched in September 2024 with navigation based on 2D LiDAR and a ceiling-marker fallback.

| Property | Marten M1 | Marten M1-HD |
|---|---|---|
| Rated load | 300 kg | 750 kg |
| Max speed (loaded) | 1.4 m/s | 1.0 m/s |
| Battery | 48 V, 40 Ah | 48 V, 80 Ah |
| Runtime | 9 hours | 11 hours |
| Charge time (0 to 80%) | 70 minutes | 95 minutes |

Fleets are managed by the Halcyon Fleet Server, which supports up to 120 robots per site in release 4.2.

## Payload attachments

The M1 supports a tote-lift top module that handles tote stacks up to 4 totes high, and a roller-top module for conveyor hand-off. The M1-HD only supports the pallet fork module, which lifts standard 1,200 mm by 800 mm pallets to a height of 150 mm.

## Dimensions

The M1 measures 780 mm long by 560 mm wide by 290 mm tall and weighs 92 kg. The M1-HD measures 1,350 mm by 850 mm by 340 mm and weighs 210 kg. Minimum aisle width for the M1 is 1.1 m; for the M1-HD it is 1.8 m.

## Sensors

Both variants carry two 2D LiDAR units (front and rear) with a 270 degree field of view and 25 m range, four time-of-flight bumper sensors, and an IMU. A bumper contact triggers an immediate stop and error NAV-118.

## Warranty

The standard hardware warranty for Marten robots is 24 months from delivery. Batteries are covered for 12 months or 800 charge cycles, whichever comes first.

---
Halcyon Robotics Internal. Confidential, do not distribute outside the company. Questions: docs@halcyon.example
