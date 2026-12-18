# Marten Charging Stations

Halcyon offers two charging station types. The CS-1 charges at 25 A and is used with the M1. The CS-2 charges at 50 A and is required for fast charging of the M1-HD.

| Property | CS-1 | CS-2 |
|---|---|---|
| Charge current | 25 A | 50 A |
| Input supply | 230 V single phase | 400 V three phase |
| Footprint | 600 mm by 600 mm | 800 mm by 700 mm |
| Price class | Standard | Premium |

## Placement

Stations must be mounted on a wall or pillar with a clear approach of 2.5 m in front. Stations should not be placed in main aisles. Each station serves one robot at a time.

## Opportunity charging

Robots top up opportunistically between tasks when their charge is below 60% and a station is free. Robots always return to charge at 20%. A robot at 15% or below stops accepting new tasks and the Fleet Server emits the robot.low_battery webhook event.

## Contacts

Charging contacts are gold-plated and rated for 100,000 mating cycles. Contact wear is monitored by the station; an alert is raised when contact resistance exceeds 15 milliohms.
---
Halcyon Robotics Internal. Confidential, do not distribute outside the company. Questions: docs@halcyon.example
