# Ingestion API

The ingestion API accepts events over HTTPS. The base URL is `https://api.beacon.lumen.dev/v3`. All requests need a key with the `events:write` scope.

## Send one event

`POST /v3/events` accepts a single JSON event:

```json
{
  "event": "checkout_completed",
  "distinct_id": "user-42",
  "timestamp": "2026-09-01T12:00:00Z",
  "properties": {"plan": "team", "amount": 129.0}
}
```

## Send a batch

`POST /v3/events/batch` accepts a JSON array of events. A batch can contain at most **500 events or 1 MB of JSON, whichever limit is reached first**. A larger batch is rejected entirely with error code `BCN-1004`.

Batching is the most efficient way to send events: a batch counts as one request against your rate limit.

## Event fields

| Field | Required | Notes |
|---|---|---|
| `event` | yes | Event name, up to 128 characters |
| `distinct_id` | yes | The user or device the event belongs to |
| `timestamp` | yes | ISO 8601 with a timezone |
| `properties` | no | An object with at most 255 keys |

The `timestamp` must be no more than **72 hours in the past** and no more than **5 minutes in the future**. Events outside that window are rejected with `BCN-1003`. To load older historical data, use a backfill import, which support can enable for Team and Enterprise workspaces.

## Idempotency

Send an `Idempotency-Key` header to make retries safe. Beacon remembers each key for 24 hours; a request that repeats a key within that time returns the original response and does not store the events again.

## Responses

A successful call returns `202 Accepted` with a JSON body such as `{"accepted": 498, "rejected": 2, "errors": [...]}`. In a batch, valid events are stored even when others are rejected; each rejected event is listed in `errors` with its index and error code.

Events are processed asynchronously and usually appear in queries within 30 seconds.
