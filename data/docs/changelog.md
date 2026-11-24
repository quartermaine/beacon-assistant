# Changelog

## v3.2 (2026-07-14)

- The Team plan API rate limit was raised from 300 to **600 requests per minute**.
- Failed webhook deliveries are now retried up to **8 times** (previously 5).
- New `quota.warning` webhook event at 80% and 100% of the monthly event volume.

## v3.1 (2026-04-02)

- New: Parquet exports, partitioned by day.
- CSV exports are deprecated and will be removed on 2026-10-01.
- The CLI gained `--output yaml`.

## v3.0 (2026-01-20)

- API v3 is generally available at `https://api.beacon.lumen.dev/v3`.
- API keys now carry scopes (`events:write`, `events:read`, `exports:manage`, `admin`). Keys created before v3 were migrated with all scopes.
- API v2 is deprecated and will be shut down on **2026-12-31**. Migrate to v3 before then.
- Anomaly alerts are generally available.
