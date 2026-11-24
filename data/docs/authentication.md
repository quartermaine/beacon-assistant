# Authentication

Every request to the Beacon API is authenticated with an API key sent as a bearer token:

```
Authorization: Bearer bk_live_7f3a...
```

## Key types

Beacon issues two kinds of keys:

- **Live keys** start with `bk_live_`. They read and write your real workspace data.
- **Test keys** start with `bk_test_`. Events sent with a test key go to an isolated sandbox. Sandbox data is deleted automatically after 7 days, and it never counts toward your monthly event quota.

## Scopes

Since API v3, every key has one or more scopes. A request that needs a scope the key does not have fails with `403 Forbidden` and error code `BCN-2002`.

| Scope | Allows |
|---|---|
| `events:write` | Sending events to the ingestion endpoints |
| `events:read` | Querying events and metrics |
| `exports:manage` | Creating and running data exports |
| `admin` | Managing keys, members, webhooks and billing |

Give each service the narrowest scope it needs. A web front end that only sends events should use an `events:write` key.

## Service accounts

On the Team and Enterprise plans you can create **service accounts**: keys that belong to the workspace instead of a person. They keep working when the employee who created them leaves. On the Free plan, every key belongs to a user.

## Rotating keys

To rotate a key without downtime:

1. Create a new key with the same scopes.
2. Deploy the new key to your services.
3. Revoke the old key in Settings → API keys.

Both keys are valid until you revoke the old one. Revocation takes effect within 60 seconds.

## Inactive keys

A key that has not been used for **90 days** is disabled automatically. Beacon emails the workspace admins 14 days before it disables a key. Requests with a disabled key fail with `401 Unauthorized` and error code `BCN-2003`. An admin can re-enable a disabled key from the console.
