# Fleet Server REST API v2

Base URL: `https://fleet.<site>.halcyon.example/api/v2`

## Authentication

v2 uses OAuth 2.0 client credentials. Access tokens expire after 45 minutes. Send the token as a Bearer token in the `Authorization` header.

## Rate limits

v2 allows 600 requests per minute per client. Bursts up to 50 requests per second are tolerated. Exceeding limits returns HTTP 429 with a `Retry-After` header.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | /robots | List robots (paginated, 100 per page) |
| GET | /robots/{id} | Robot detail |
| POST | /robots/{id}/tasks | Assign a task |
| GET | /tasks/{id} | Task status |
| DELETE | /tasks/{id} | Cancel a task |

## Pagination

v2 uses cursor-based pagination. Responses include a `next_cursor` field; pass it back as `cursor`. The page size defaults to 100 and can be raised to a maximum of 250 with the `limit` parameter.

## Task payload

A task body contains `type`, `destination` and `priority`. Priority ranges from 1 to 10, where 10 is the highest, and the default is 5. An optional `deadline` field in ISO 8601 format marks the task as expired if not started by then; expired tasks move to the `expired` state.

## Error format

Errors return JSON: `{"code": "...", "message": "...", "request_id": "..."}`. The request_id should be quoted in support tickets. Rate-limit errors use the code `rate_limited`.

## Idempotency

POST requests accept an `Idempotency-Key` header. Keys are remembered for 24 hours; repeating a request with the same key returns the original response.

## Versioning

Breaking changes are announced at least 6 months in advance. Non-breaking additions may appear at any time, so clients must ignore unknown JSON fields.

---
Halcyon Robotics Internal. Confidential, do not distribute outside the company. Questions: docs@halcyon.example
