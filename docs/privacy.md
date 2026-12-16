# Privacy

TenantTrack NYC is built to collect as little as possible.

## What we store

- **Nothing** for address lookups. Addresses are sent to NYC Geoclient to find the building and are not saved.
- **Alert contact only** (an email address), the building ID, and language, when a tenant subscribes to alerts.
- **Public violation status** for subscribed buildings (violation ID, status, description from NYC Open Data), so the daily job can tell what changed. This is public data and not linked to a person.

## Saved on your device (offline use)

- The app's service worker keeps the last 10 report, letter, and home pages you opened, in your browser only, so they open without a connection. Nothing extra is sent to us.
- A letter page that includes your name or apartment is never saved.
- Clearing site data in the browser (or uninstalling the app) removes them.

## What we never store

- Names, apartment numbers, or letter contents. Letters are drafted in the browser session and the tenant copies them.
- Accounts, passwords, or tracking cookies.

## Deletion

Every alert email, including the welcome email sent on sign-up, has a one-tap unsubscribe link. Unsubscribing **deletes** the contact, not just deactivates it.

## Third parties

- NYC Open Data and Geoclient (public city APIs)
- LLM provider: receives the question and violation data only, never contact info
- Email provider (SMTP): receives the email address and the alert text only to send alerts

## Security

- HTTPS only
- Secrets kept in environment variables, never in the repo
- Inputs validated (BIN, BBL, field lengths) before use in queries
