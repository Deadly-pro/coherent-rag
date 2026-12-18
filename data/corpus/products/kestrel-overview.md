# Kestrel Picking Arm: Overview

The Kestrel is Halcyon Robotics' bin-picking arm, first shipped in March 2024. It is a six-axis arm with a vacuum and two-finger hybrid gripper, designed for e-commerce fulfilment lines.

## Key specifications

| Property | Kestrel K2 |
|---|---|
| Maximum payload | 14.5 kg |
| Reach | 1,180 mm |
| Repeatability | ±0.05 mm |
| Typical pick rate | 640 picks per hour |
| Ingress protection | IP54 |
| Power draw (peak) | 1.9 kW |

The K2 replaced the K1, which had a payload of 9 kg and a pick rate of 410 picks per hour. K1 units reached end of sale on 30 June 2025 and end of support on 31 December 2027.

## Gripper

The hybrid gripper switches between suction and fingers in 0.4 seconds. The suction cup set is rated for 20,000 cycles before replacement. Finger pads are rated for 60,000 cycles.

## Maintenance schedule

Preventive maintenance is due every 2,000 operating hours. The harmonic-drive grease on joints 1 to 3 is replaced at 4,000 hours, and joints 4 to 6 at 6,000 hours. The cooling fan filter should be cleaned monthly in dusty environments and every quarter otherwise.

## Mounting and footprint

The K2 base plate is 320 mm by 320 mm and is secured with four M12 bolts torqued to 79 Nm. The arm weighs 68 kg without the gripper. The hybrid gripper adds 2.3 kg. Floor-mounted installations need a concrete slab at least 150 mm thick.

## Supported item range

Items between 15 mm and 400 mm in the longest dimension can be picked. Items must weigh at least 5 grams. Transparent polybags and highly reflective surfaces reduce pick success; the vision system reports a confidence score and flags items below 0.7 for a retry.

---
Halcyon Robotics Internal. Confidential, do not distribute outside the company. Questions: docs@halcyon.example
