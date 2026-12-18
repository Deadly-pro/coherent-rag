# Fleet Server REST API v1 (Deprecated)

Base URL: `https://fleet.<site>.halcyon.example/api/v1`

## Authentication

v1 uses static API keys sent in the `X-Halcyon-Key` header. Keys never expire unless revoked.

## Rate limits

v1 allows 60 requests per minute per key. Exceeding this returns HTTP 429 with a `Retry-After` header.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | /robots | List robots |
| GET | /robots/{id} | Robot detail |
| POST | /robots/{id}/task | Assign a task |

v1 was deprecated on 1 April 2025 and will be switched off on 31 March 2026.

## Pagination

v1 returns up to 500 robots per page using an `offset` query parameter. Offsets above 10,000 are rejected with HTTP 400. v2 replaced this with cursor-based pagination.

## Task payload

A task is assigned with a JSON body containing `type`, `destination` and an optional `priority` from 1 to 5, where 5 is the highest. The v1 default priority is 3. Tasks assigned through v1 cannot be cancelled; the only option is to wait for completion or to disable the robot.

## Error format

v1 errors are plain-text bodies, for example `robot not found`. They carry no machine-readable code. v2 introduced structured JSON errors with a `code` and a `request_id`.

## Migration

Customers should migrate to v2 before 31 March 2026. After that date every v1 request returns HTTP 410 Gone. Customers needing an extension can request one from their account manager, and extensions are granted in blocks of 60 days.

---
Halcyon Robotics Internal. Confidential, do not distribute outside the company. Questions: docs@halcyon.example
