# Iyi Haber Auto

Iyi Haber Auto is a local-first MVP for discovering, ranking, reviewing, and preparing credible positive news drafts for Instagram. It is intentionally human-in-the-loop: the system can scan and rank candidates, but posts are not published automatically.

## What Is Implemented

- Config-driven Turkish and global RSS source scanning.
- SQLite persistence for sources, articles, candidates, reviews, drafts, workflow runs, and generation failures.
- Article normalization, URL canonicalization, exact duplicate detection, and near-duplicate detection.
- Explainable scoring with the MVP dimensions from `docs/MVP.md`.
- Hard rejection rules for low-quality, promotional, sensational, weakly sourced, or manipulative content.
- Lightweight admin dashboard and JSON APIs for review, rejection, edit requests, and draft generation.
- Instagram-ready draft preparation with hook, caption, hashtags, visual brief, source attribution, versioning, and tone checks.
- Daily metrics and an example n8n workflow.

## Quick Start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
cp .env.example .env
iyi-haber init-db
iyi-haber scan --limit-per-source 5
iyi-haber serve --port 8000
```

Open `http://127.0.0.1:8000` to review candidates.

## Common Commands

```bash
# Initialize or migrate the SQLite schema
iyi-haber init-db

# Scan configured sources, score new articles, and rank the top 15
iyi-haber scan

# Show daily operating metrics
iyi-haber metrics

# Recompute scores after editing scoring rules
iyi-haber rescore

# Generate a draft for an approved candidate
iyi-haber draft --candidate-id 1

# Start the local admin dashboard/API
iyi-haber serve --host 127.0.0.1 --port 8000
```

## Configuration

Sources live in `config/sources.json`. Add or disable sources without changing code.

Important environment variables:

- `IYI_HABER_DATABASE_PATH`: SQLite database path. Defaults to `data/iyi_haber.sqlite3`.
- `IYI_HABER_SOURCE_CONFIG`: source config path. Defaults to `config/sources.json`.
- `IYI_HABER_ADMIN_TOKEN`: optional bearer/query token for the admin dashboard and API.
- `IYI_HABER_AI_PROVIDER`: currently defaults to deterministic `heuristic`.
- `IYI_HABER_TOP_CANDIDATES`: daily candidate cap. Defaults to `15`.
- `IYI_HABER_LIMIT_PER_SOURCE`: scan cap per source. Defaults to `25`.

## MVP Boundary

The MVP prepares approved, editable Instagram drafts. One-click Instagram publishing is intentionally deferred until after the review workflow is stable and account/API requirements are confirmed.
