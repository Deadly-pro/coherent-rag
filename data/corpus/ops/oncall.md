# On-Call Runbook

On-call rotations run weekly, changing hands on Monday at 10:00 CET. The primary on-call must acknowledge a page within 10 minutes; if not, the page escalates to the secondary and then to the engineering manager.

## Severity levels

| Level | Definition | Response target |
|---|---|---|
| SEV1 | Customer site fully stopped | 15 minutes |
| SEV2 | Degraded fleet, workaround exists | 1 hour |
| SEV3 | Single robot or cosmetic issue | Next business day |

On-call engineers receive 1 day of time off in lieu for each weekend week served.

## Handover

At the Monday handover the outgoing engineer writes a summary of open incidents, flaky alerts and pending maintenance. The handover note is posted in #oncall and stored in the wiki. The incoming engineer must confirm they have read it.

## Escalation contacts

If neither on-call engineer responds, the page goes to the engineering manager and after 20 more minutes to the CTO. Customer-facing communication during a SEV1 is owned by the incident commander, not the on-call engineer.

## Postmortems

A blameless postmortem is required for every SEV1 and for any SEV2 lasting more than 4 hours. The draft is due within 5 working days and is reviewed in the weekly operations meeting. Action items need an owner and a due date.

## Compensation

In addition to time off in lieu, on-call engineers receive an allowance of 350 EUR per week served. The allowance is paid in the next payroll cycle. Engineers cannot be on call for more than 2 consecutive weeks.

---
Halcyon Robotics Internal. Confidential, do not distribute outside the company. Questions: docs@halcyon.example
