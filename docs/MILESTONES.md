# MVP Milestones And GitHub Issue Breakdown

## Milestone 1: Product Foundation

- Define source config schema for Turkish and global sources.
- Define SQLite data contracts for articles, scores, reviews, drafts, run logs, and generation failures.
- Add environment conventions through `.env.example`.
- Document setup and daily operation in `README.md` and `docs/OPERATIONS.md`.

## Milestone 2: Source Scanning And Ingestion

- Implement feed-based source ingestion.
- Add URL canonicalization, source attribution, timestamp parsing, language, country, and category tagging.
- Persist workflow and source run outcomes.
- Log source-level and item-level failures.

## Milestone 3: Extraction, Normalization, And Deduplication

- Extract RSS metadata and enrich article content with lightweight HTML extraction.
- Normalize text and timestamps.
- Detect exact URL duplicates, content-hash duplicates, and near duplicates.
- Cover duplicate behavior with fixture tests.

## Milestone 4: Filtering, Classification, And Scoring

- Implement hard rejection rules.
- Implement explainable scoring dimensions from `docs/MVP.md`.
- Store score breakdowns and rationale.
- Rank reviewable candidates and cap the top queue at 15.

## Milestone 5: Admin Review Queue

- Provide a local dashboard for ranked candidates.
- Support approve, reject, needs-edit, notes, and rejection reasons.
- Expose JSON APIs for candidates, review actions, scans, and metrics.

## Milestone 6: Instagram Draft Generation And Publish Prep

- Generate hook, summary, caption, hashtags, category label, visual brief, source attribution, and editable text.
- Version drafts.
- Store quality checks and generation failures.

## Milestone 7: Operations, Metrics, And MVP Release

- Add daily metrics.
- Add seed source config with Turkish and global coverage.
- Add n8n workflow example.
- Add unit and integration-style tests for the MVP path.

## Deferred Milestone: One-Click Instagram Publishing

- Integrate Instagram Graph API or a publishing provider.
- Add account authentication, media upload, status tracking, retry state, duplicate-publish safeguards, and final human approval.
