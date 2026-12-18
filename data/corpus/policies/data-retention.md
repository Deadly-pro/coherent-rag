# Data Retention Policy

| Data type | Retention |
|---|---|
| Robot telemetry (raw) | 90 days |
| Robot telemetry (hourly aggregates) | 3 years |
| Customer site maps | Life of contract plus 12 months |
| Safety validation reports | 7 years |
| Support tickets | 5 years |
| Application logs | 30 days |

Deletion jobs run nightly at 02:00 UTC. Legal hold overrides all schedules and is applied by the Legal team only.

## Personal data

Employee records are kept for 7 years after employment ends, except recruitment data for unsuccessful candidates, which is deleted after 6 months. Marketing contact data is deleted 24 months after the last interaction.

## Backups

Production databases are backed up every 6 hours. Backups are kept for 35 days and encrypted with a separate key from the live data. Restore tests are carried out quarterly and the results are logged.

## Customer offboarding

When a customer contract ends, site maps are retained for 12 months to allow renewal, then securely deleted. The customer may request earlier deletion in writing; Halcyon confirms completion within 30 days.

## Exceptions

Retention periods may be extended only by the Data Protection Officer. Engineers cannot extend retention by changing job configuration; changes to deletion jobs need a ticket approved by the DPO.

---
Halcyon Robotics Internal. Confidential, do not distribute outside the company. Questions: docs@halcyon.example
