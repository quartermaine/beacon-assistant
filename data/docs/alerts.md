# Alerts

Alerts watch a metric and notify you when it crosses a line.

## Alert types

- **Threshold alerts** fire when a metric goes above or below a fixed value, for example "checkout errors > 50 in 5 minutes".
- **Anomaly alerts** learn a metric's normal daily and weekly pattern over 14 days, then fire when the metric leaves its expected range.

Anomaly alerts need at least 14 days of history before they become active.

## Evaluation frequency

Alert conditions are evaluated every **5 minutes on Free** and **every minute on Team and Enterprise**.

## Notification channels

| Channel | Plans |
|---|---|
| Email | All plans |
| Slack | All plans |
| Webhook (`alert.triggered`, `alert.resolved`) | All plans |
| PagerDuty | Enterprise only |

## How many alerts you can create

Free workspaces can have up to 3 alerts, Team workspaces up to 100, and Enterprise workspaces have no limit.

## Muting

You can mute an alert for 1 hour, 1 day or until you unmute it. Muted alerts are still evaluated, and their history is kept, but no notifications are sent.
