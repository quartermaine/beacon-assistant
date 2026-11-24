# Rate Limits

Beacon limits how fast each API key can call the API, so that one noisy client cannot slow down everyone else. Limits apply per API key, not per workspace.

## Limits by plan

The **request limit** applies to every endpoint, measured over a sliding one-minute window:

| Plan | Requests per minute | Ingestion events per second |
|---|---|---|
| Free | 60 | 50 |
| Team | 600 | 1,000 |
| Enterprise | 3,000 | 10,000 |

A call to the batch endpoint counts as one request, no matter how many events it carries. Ingestion is also limited by **events per second**, counted across all keys in the workspace.

### Bursts

Short bursts are allowed: a key may briefly send up to twice its per-minute rate, for at most 10 seconds, before requests are rejected.

## Rate limit headers

Every API response includes three headers:

- `X-Beacon-RateLimit-Limit`: the key's limit per minute.
- `X-Beacon-RateLimit-Remaining`: requests left in the current window.
- `X-Beacon-RateLimit-Reset`: seconds until the window has fully reset.

## When you hit the limit

A rejected request returns `429 Too Many Requests` with error code `BCN-4291`. The response always carries a `Retry-After` header with the number of seconds to wait before you retry. Wait at least that long; retrying sooner extends the penalty.

Our SDKs handle `429` responses for you. If you call the API directly, use exponential backoff with jitter and honour `Retry-After`.

## Raising your limit

Enterprise customers can ask their account manager for higher limits. On other plans, the fastest way to get more headroom is to batch events: one batch request can carry up to 500 events.
