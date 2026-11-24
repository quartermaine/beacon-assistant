# Data Exports

Exports copy your raw events to your own cloud storage, so you can join them with other data in your warehouse. Exports are available on the **Team and Enterprise** plans.

## Destinations

You can export to Amazon S3, Google Cloud Storage or Azure Blob Storage. Beacon needs write access to the bucket; for S3 that means the `s3:PutObject` permission on the target prefix.

## Format

Exports are written as **Parquet** files, partitioned by day (`date=YYYY-MM-DD/`). CSV export was deprecated in v3.1 and removed on 2026-10-01.

## Schedules

- **Scheduled exports** run once a day at **02:00 UTC** and export the previous day's events.
- **On-demand exports** run when you call `POST /v3/exports` with a date range, or use the CLI. They need the `exports:manage` scope.

When an export finishes, Beacon sends the `export.completed` webhook event.

## Ownership

Exported files belong to you. Beacon never deletes files from your bucket, even after the events expire from Beacon's own retention.
