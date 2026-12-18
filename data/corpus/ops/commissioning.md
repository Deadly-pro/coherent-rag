# Site Commissioning Checklist

Commissioning a new warehouse site normally takes 10 working days for a Marten fleet of up to 40 robots.

1. Survey the floor and confirm Wi-Fi coverage of at least -67 dBm everywhere robots travel.
2. Mount ceiling markers, if the marker fallback is in use.
3. Drive a mapping robot through every aisle at 0.5 m/s.
4. Validate charging stations: each station supports one robot, and one station is required per 6 robots.
5. Run the 4-hour soak test with at least 90% task success.

Sign-off is by the commissioning lead and the customer's site manager.

## Network requirements

Robots need a dedicated SSID on the 5 GHz band with roaming latency below 50 ms. The Fleet Server needs outbound access on port 443 only. Customers must provide a static IP range for the robots, with at least 20% spare addresses for growth.

## Training the customer

The customer's operators receive a 1-day training on fleet monitoring and a 2-hour session on safe interaction with robots. Training attendance is recorded, and sign-off is not possible until at least 5 operators are trained per site.

## Acceptance criteria

The site passes acceptance when it achieves at least 95% task success over a 72-hour production trial, with mean charge-station wait under 4 minutes. Defects found are classed as A (blocking), B (must fix within 30 days) or C (cosmetic).

## Handover to support

After sign-off the site moves to the support plan chosen in the contract. A hypercare period of 14 days follows go-live, during which a named commissioning engineer remains reachable.

---
Halcyon Robotics Internal. Confidential, do not distribute outside the company. Questions: docs@halcyon.example
