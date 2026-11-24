# Billing

## Billing cycle

Team plans are billed monthly or annually in advance. Usage above the included event volume (overage) is calculated at the end of each month and added to the next invoice.

Adding a seat mid-cycle is prorated: you pay only for the rest of the current period. Removing a seat takes effect at the start of the next period.

## Payment methods

Team plans are paid by credit or debit card (Visa, Mastercard, American Express). Enterprise customers can also pay by bank transfer against an invoice, with net-30 terms.

## Quota warnings

Beacon emails the workspace owners and admins when the workspace reaches **80%** and **100%** of its monthly event volume. The same thresholds fire the `quota.warning` webhook event.

On the Free plan, ingestion stops at 100%. On Team, ingestion continues and the extra events are billed as overage.

## Changing plans

- **Upgrading** takes effect immediately. You are charged a prorated amount for the rest of the period.
- **Downgrading** takes effect at the end of the current billing period. If you downgrade to Free, data older than 30 days is deleted after the switch.
- **Cancelling** stops renewal; the workspace stays on its current plan until the end of the period, then moves to Free.

## Refunds

Monthly plans are not refunded for partial months. Annual plans can be refunded in full within 30 days of purchase.
