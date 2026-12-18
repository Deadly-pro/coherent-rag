# Fleet Server Webhooks

Webhooks are available on API v2 only. Register an endpoint with `POST /api/v2/webhooks`.

## Delivery

Events are delivered as HTTPS POST with a JSON body. A delivery is retried up to 6 times with exponential backoff starting at 10 seconds. After 6 failures the webhook is disabled and an email is sent to the account owner.

## Signature

Each request carries an `X-Halcyon-Signature` header: an HMAC-SHA256 of the raw body using the webhook secret. Receivers should reject requests whose timestamp is more than 5 minutes old.

## Event types

`task.completed`, `task.failed`, `robot.offline`, `robot.low_battery`. The low-battery event fires when charge drops below 15%.

## Payload example

A `robot.low_battery` payload contains `robot_id`, `site_id`, `charge_percent` and `timestamp`. The `task.failed` payload adds a `reason` field holding an error code such as NAV-212.

## Ordering and duplicates

Webhooks are delivered at least once and ordering is not guaranteed. Receivers should de-duplicate using the `event_id` field and compare `timestamp` values to order events for the same robot.

## Limits

Each account may register up to 10 webhook endpoints. The request timeout is 8 seconds; slower responses count as failures. Payloads are limited to 64 KB.

## Testing

Use `POST /api/v2/webhooks/{id}/test` to send a sample `task.completed` event. Test deliveries are not retried and do not count towards the six-failure disable threshold.

## Secret rotation

A webhook secret can be rotated through the API. After rotation, the old secret stays valid for 24 hours so receivers can update without downtime.

---
Halcyon Robotics Internal. Confidential, do not distribute outside the company. Questions: docs@halcyon.example
