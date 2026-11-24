# Data Retention and Deletion

## How long raw events are kept

| Plan | Raw event retention |
|---|---|
| Free | 30 days |
| Team | 13 months |
| Enterprise | Configurable, from 1 to 7 years |

Raw events older than the retention period are deleted every night. **Aggregated daily metrics** (counts, sums and unique users per day) are kept for as long as the workspace exists, so long-term dashboards keep working after raw events expire.

## Deleting a user's data

To honour a deletion request, for example under GDPR Article 17, call:

```
DELETE /v3/users/{distinct_id}
```

The key needs the `admin` scope. Beacon removes the user's raw events and profile within **30 days** and sends a confirmation email to the workspace owner when it is done.

## Deleting a workspace

When an owner deletes a workspace, it enters a **14-day grace period** during which it can be restored. After that, all data is purged. Backups are encrypted, and they are purged within 35 days of the workspace's deletion.
