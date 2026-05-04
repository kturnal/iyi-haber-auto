# Operations Guide

## Daily Workflow

1. Run `iyi-haber scan` or trigger the n8n workflow.
2. Open the dashboard with `iyi-haber serve --port 8000`.
3. Review the ranked queue from the top down.
4. Open the source article for any candidate that looks publishable.
5. Approve, reject, or mark as needs edit.
6. Generate drafts only for approved or editorially promising items.
7. Edit the draft text before manually publishing it to Instagram.

## Review Rules

- Do not publish without human review.
- Keep source attribution in the caption or visual workflow.
- Reject manipulative positivity, miracle framing, weak sourcing, and PR-like stories.
- Prefer concrete outcomes, measurable impact, community action, science, education, health, environment, and public-good stories.
- Treat Turkey relevance as an editorial priority, not a requirement for every global story.

## Local Scheduling Options

The MVP includes `ops/n8n/daily_scan_workflow.json`, which posts to the local dashboard API. Run the web server before enabling that workflow:

```bash
iyi-haber serve --host 127.0.0.1 --port 8000
```

For a simpler local cron setup:

```cron
0 8 * * * cd /Users/kaganbatuker/iyi-haber-auto && . .venv/bin/activate && iyi-haber scan >> logs/daily_scan.log 2>&1
```

## Metrics To Watch

- `articles_ingested_24h`: confirms source coverage.
- `duplicates_24h` and `duplicate_rate_24h`: shows syndication/repetition.
- `candidates_24h`: confirms scoring is producing a review queue.
- `approval_rate_24h`: helps tune sources and scoring.
- `generation_failures_24h`: should usually be zero for heuristic drafts.
- `rejection_reasons`: helps tighten hard rejection rules and source quality.

Use:

```bash
iyi-haber metrics
```

## Common Failures

- Feed URL fails: disable or replace the source in `config/sources.json`.
- Article extraction is thin: change `extraction_strategy` to `rss_only` or keep it as a low-score candidate.
- Too much PR/fluff: lower the source `priority` and add rejection terms in `iyi_haber_auto/scoring.py`.
- Too few candidates: raise `IYI_HABER_LIMIT_PER_SOURCE`, add better sources, or tune scoring terms.

After editing scoring rules, run:

```bash
iyi-haber rescore
```
