# Kestrel Vision System

The Kestrel K2 uses a wrist-mounted stereo camera with a resolution of 2.3 megapixels and a frame rate of 30 frames per second. A ring light with 4,000 lux output is fitted around the lens.

## Calibration

Hand-eye calibration is required after any camera replacement or after a collision. On firmware 2.x the routine takes about 25 minutes; on firmware 3.2.0 and later it takes about 9 minutes. Calibration uses a printed 9 by 7 checkerboard with 25 mm squares.

## Item recognition

Items are recognised from a catalogue of up to 50,000 SKUs stored on the controller. New SKUs are learned from 6 reference images, taken automatically during the first pick. Recognition confidence below 0.7 triggers a retry, and below 0.4 on three consecutive picks raises ARM-118.

## Lighting conditions

The vision system operates between 100 and 1,500 lux ambient light. Direct sunlight on the pick area must be avoided. In low light, firmware 3.2.1 and later increases exposure rather than raising gain, which lowers noise.

## Lens maintenance

The lens should be wiped weekly with a microfibre cloth. The ring light LEDs are rated for 30,000 hours.
---
Halcyon Robotics Internal. Confidential, do not distribute outside the company. Questions: docs@halcyon.example
