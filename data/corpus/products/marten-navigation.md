# Marten Navigation and Obstacle Handling

Marten robots localise against a map built during commissioning. Localisation error is normally below 20 mm. If localisation confidence falls under 0.65 the robot stops and requests help from the Fleet Server.

## Obstacle behaviour

When an obstacle is detected within 2.0 m the robot slows to 0.5 m/s. At 0.8 m it stops and waits. After 30 seconds without the obstacle clearing, it attempts one re-route. If no route exists it raises error code NAV-212 to the Fleet Server.

## Ceiling markers

The fallback marker system uses QR-style markers spaced no more than 6 m apart. Markers must be mounted between 3.0 m and 8.0 m above the floor.

## Traffic management

Traffic rules are enforced by the Fleet Server. Aisles are one-way by default. A robot reserves a path segment before entering it; if two robots request the same segment, the one with the older task wins. Deadlocks are detected after 20 seconds and resolved by sending the lower-priority robot to the nearest bay.

## Speed zones

Speed limits are configured per zone: 1.4 m/s in main aisles, 0.8 m/s near charging stations, and 0.4 m/s within 3 m of a pedestrian crossing. Crossings are marked on the map and robots always yield to people.

## Map updates

Maps can be updated live without stopping the fleet. A change of more than 15% of the cells in a zone triggers a mandatory re-validation run with one robot before the map is released to the fleet. Map versions are kept for 20 revisions.

## Elevators

Marten robots can use elevators that expose the Halcyon Lift Bridge interface. A lift ride adds about 45 seconds to a task. Robots never share a lift with people.

---
Halcyon Robotics Internal. Confidential, do not distribute outside the company. Questions: docs@halcyon.example
