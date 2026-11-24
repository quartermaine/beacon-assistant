# Webhooks

Webhooks push Beacon events to your own HTTPS endpoint as they happen, so you don't have to poll the API.

## Event types

| Event | Sent when |
|---|---|
| `alert.triggered` | An alert's condition becomes true |
| `alert.resolved` | A triggered alert's condition becomes false again |
| `export.completed` | A data export finishes writing files |
| `quota.warning` | The workspace reaches 80% or 100% of its monthly event volume |

## Endpoint limits

Each workspace can register a limited number of webhook endpoints: **1 on Free, 10 on Team and 50 on Enterprise**. Managing endpoints requires a key with the `admin` scope.

## Verifying signatures

Every delivery includes a `Beacon-Signature` header:

```
Beacon-Signature: t=1767225600,v1=5257a869e7ecebeda32affa62cdca3fa51cad7e77a0e56ff536d0ce8e108d8bd
```

To verify a delivery:

1. Take the timestamp `t` and the **raw** request body, exactly as received.
2. Compute an HMAC-SHA256 of the string `t.body` using your endpoint's signing secret.
3. Compare your result with `v1` using a constant-time comparison.
4. Reject the delivery if `t` is more than **5 minutes** old, to block replay attacks.

Each endpoint has its own signing secret, shown once when you create the endpoint.

## Delivery and retries

Your endpoint must answer with a `2xx` status within **10 seconds**. Anything else counts as a failure.

Failed deliveries are retried up to **8 times** with exponential backoff, spread over roughly 24 hours. After the eighth failed retry, Beacon disables the endpoint and emails the workspace admins. Deliveries can arrive more than once and out of order, so make your handler idempotent: every delivery carries a unique `id` field.
