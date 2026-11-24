# Getting Started with Lumen Beacon

Lumen Beacon is the product analytics and event monitoring platform from Lumen Analytics. You send events from your apps and services, and Beacon turns them into dashboards, funnels and alerts.

## Create a workspace

Sign up at the Beacon console and create a workspace. A workspace holds your events, dashboards, alerts and API keys. Every workspace starts on the Free plan, and you can upgrade at any time from Settings → Billing.

When you create a workspace you choose its data region: **US** (us-east) or **EU** (Frankfurt). The region is fixed after creation. See *Security and Compliance* for details.

## Create an API key

Go to Settings → API keys and click **New key**. For sending events, the `events:write` scope is enough. Copy the key now: Beacon shows the full key only once.

## Send your first event

The quickest test is a single `curl` call:

```bash
curl -X POST https://api.beacon.lumen.dev/v3/events \
  -H "Authorization: Bearer $BEACON_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"event": "signup", "distinct_id": "user-42", "timestamp": "2026-09-01T12:00:00Z"}'
```

A `202 Accepted` response means the event was queued. Events usually appear in the **Live view** within about 30 seconds.

## Official SDKs

Beacon maintains SDKs for four languages:

| Language | Install |
|---|---|
| Python | `pip install lumen-beacon` |
| JavaScript / TypeScript | `npm install @lumen/beacon` |
| Go | `go get github.com/lumen-analytics/beacon-go` |
| Java | Maven artifact `dev.lumen:beacon-java` |

The SDKs batch events in memory and flush every 10 seconds or every 100 events, whichever comes first. They retry failed requests with exponential backoff.

## Next steps

- Read *Authentication* to choose the right key scopes.
- Read *Rate Limits* before you send production traffic.
- Set up *Alerts* to hear about problems before your users do.
