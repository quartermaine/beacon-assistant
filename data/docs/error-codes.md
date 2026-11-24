# Error Codes

Every API error returns a JSON body with a stable `code`, a human-readable `message` and a `request_id`. Quote the `request_id` when you contact support.

```json
{"code": "BCN-1003", "message": "timestamp is outside the accepted window", "request_id": "req_8f2c1e"}
```

## Reference

| Code | HTTP | Meaning | What to do |
|---|---|---|---|
| `BCN-1001` | 400 | The body is not valid JSON | Fix the request body |
| `BCN-1002` | 400 | A required field is missing | Send `event`, `distinct_id` and `timestamp` |
| `BCN-1003` | 400 | The timestamp is outside the accepted window | Keep timestamps within 72 hours in the past and 5 minutes in the future |
| `BCN-1004` | 413 | The batch is too large | Send at most 500 events or 1 MB per batch |
| `BCN-2001` | 401 | The API key is invalid | Check the key and its prefix |
| `BCN-2002` | 403 | The key lacks the required scope | Create a key with the right scope |
| `BCN-2003` | 401 | The key has been disabled | Ask an admin to re-enable it |
| `BCN-4291` | 429 | Rate limit exceeded | Wait for `Retry-After` seconds, then retry |
| `BCN-4292` | 429 | Monthly event quota exceeded (Free plan) | Upgrade, or wait for next month |
| `BCN-5000` | 500 | Internal error | Retry with exponential backoff |
| `BCN-5031` | 503 | Scheduled maintenance | Retry after the maintenance window |

Errors in the `BCN-5xxx` range are safe to retry. Errors in the `BCN-1xxx` and `BCN-2xxx` ranges will fail again until you change the request or the key.
