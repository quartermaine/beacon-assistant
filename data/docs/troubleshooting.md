# Troubleshooting

## My events don't show up

Work through these checks in order:

1. **Wait 30 seconds.** Ingestion is asynchronous.
2. **Check the key prefix.** Events sent with a `bk_test_` key go to the sandbox, not to your live workspace.
3. **Check the timestamp.** Events more than 72 hours old or more than 5 minutes in the future are rejected with `BCN-1003`. A wrong timezone is the most common cause.
4. **Read the response body.** A `202` response can still list rejected events in its `errors` array.

## 401 or 403?

A `401` means Beacon doesn't accept the key at all: it is wrong (`BCN-2001`) or disabled (`BCN-2003`). A `403` means the key is valid but lacks the scope the endpoint needs (`BCN-2002`).

## I keep getting 429s

Check the `X-Beacon-RateLimit-Remaining` header to see how close you are to the limit, and the `Retry-After` header to see how long to wait. Move from single-event calls to the batch endpoint: one batch of up to 500 events counts as one request.

## Webhook signatures never match

- Compute the HMAC over the **raw** body. Parsing and re-serializing the JSON changes whitespace and key order, and breaks the signature.
- Check your server clock. Deliveries older than 5 minutes should be rejected, so a skewed clock makes every signature look stale.
- Use the signing secret of the right endpoint: each endpoint has its own.

## My export failed

Most export failures are permissions problems. For S3, the role Beacon uses needs `s3:PutObject` on the destination prefix. The export's error message in the console names the missing permission.
