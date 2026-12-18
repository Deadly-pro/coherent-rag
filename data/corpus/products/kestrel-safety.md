# Kestrel Safety Manual (Extract)

## Safety-rated functions

The Kestrel K2 is certified to Performance Level d (PL d) under ISO 13849-1. The protective stop reaction time is 85 ms. Speed and separation monitoring uses the Halcyon LiDAR Curtain, which has a detection range of 4.2 m.

## Collaborative mode

In collaborative mode, tool speed is limited to 250 mm/s when a person is detected within 1.5 m. Below 0.6 m the arm performs a protective stop. Collaborative mode must be re-validated after any change to the end-effector, and the validation report is stored for 7 years.

## Emergency stop

Two emergency stop buttons are fitted: one on the base and one on the teach pendant. Releasing an emergency stop does not restart the arm. An operator must press the physical Reset button and then confirm in the pendant UI.

## Light curtain and zoning

The Halcyon LiDAR Curtain creates three zones: a warning zone from 4.2 m to 1.5 m, a reduced-speed zone from 1.5 m to 0.6 m, and a stop zone below 0.6 m. Zone boundaries are configured at commissioning and locked behind a safety password held by the Functional Safety group.

## Brake testing

Joint brakes are tested automatically at every power-up. A brake test takes 12 seconds. If any joint fails the test, the arm refuses to enable motion and raises ARM-402.

## Stopping distance

At full speed with a 14.5 kg payload, the worst-case stopping distance is 310 mm. At half speed it is 120 mm. These values are measured at the tool flange and must be included in the site risk assessment.

## Operator training

Operators must complete a 4-hour safety course before using the teach pendant. Training records are renewed every 24 months.

---
Halcyon Robotics Internal. Confidential, do not distribute outside the company. Questions: docs@halcyon.example
