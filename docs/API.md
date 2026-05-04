# Local API

The local dashboard exposes a small JSON/form API. If `IYI_HABER_ADMIN_TOKEN` is set, pass `Authorization: Bearer <token>` or `?token=<token>`.

## `POST /api/scan`

Runs the daily scan and returns workflow metrics.

## `GET /api/candidates`

Returns reviewable candidates with score breakdowns, rationale, source metadata, and URLs.

## `POST /api/candidates/{candidate_id}/review`

Accepts form or JSON fields:

- `action`: `approve`, `reject`, or `needs_edit`
- `note`: optional admin note
- `rejection_reason`: optional reason when rejecting

## `POST /api/candidates/{candidate_id}/draft`

Accepts optional `framing_note` and stores a new versioned Instagram draft. The candidate must already be approved.

## `GET /api/metrics/daily`

Returns 24-hour operating metrics and latest workflow run metadata.
