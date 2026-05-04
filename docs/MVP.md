    # MVP Guidance

## Project Summary

This project is an AI-assisted editorial system that discovers, ranks, reviews, and prepares positive, solution-oriented news from Turkey for Instagram publishing.

The purpose is to counter hopelessness created by constant negative media exposure by showing that credible, meaningful, and inspiring progress is also happening in the world — especially in Turkey.

This is not a fully autonomous content farm.
This is a human-in-the-loop content workflow.

Core principle:

> We do not sell hope; we highlight evidence-based progress.

---

## MVP Goal

Build a minimum viable system that:

1. scans selected Turkish news sources every day,
2. extracts and processes new articles,
3. identifies constructive / positive / solution-oriented stories,
4. ranks the best candidates using a scoring system,
5. presents them for human approval,
6. generates Instagram-ready post drafts for approved items.

The MVP does not need full end-to-end automation on day one.
Reliability, editorial quality, and maintainability matter more than full automation.

---

## Problem Statement

Most media environments heavily amplify crisis, outrage, and despair.
As a result, people can start believing that meaningful improvement is impossible.

This project aims to surface overlooked but real examples of:
- social progress,
- innovation,
- environmental improvement,
- community action,
- public good,
- science and education wins,
- humane and hopeful developments.

The aim is not naive optimism.
The aim is credible visibility for progress.

---

## Target Audience

Primary audience:
- Turkish-speaking people
- people overwhelmed by constant negative news
- people looking for credible reminders that change is possible
- people who appreciate grounded, meaningful, non-cringe hopeful content

Secondary audience:
- socially conscious Instagram users
- people interested in environmental, civic, educational, and innovative progress
- people who want shareable but trustworthy uplifting news

---

## MVP Scope

### In Scope

- Daily scanning of predefined Turkish news sources
- Article ingestion and normalization
- Article content extraction
- Duplicate and near-duplicate removal
- AI-assisted classification
- Multi-factor scoring and ranking
- Human review / approval workflow
- Draft generation for Instagram content
- Storage of article, score, review, and publishing metadata
- Logging of workflow runs and key failures

### Out of Scope for MVP

- Full multi-platform publishing
- Autonomous posting without human review
- Deep personalisation per audience segment
- Video generation pipeline
- Advanced analytics dashboard
- Full-scale trend prediction
- Global news coverage outside Turkey
- High-volume scraping across hundreds of sources
- Complex CMS on day one

---

## MVP Success Criteria

The MVP is successful if it can:

- reliably collect fresh candidate articles each day,
- identify a small set of genuinely good candidates,
- reduce irrelevant or misleading articles,
- support fast human review,
- produce high-quality Instagram-ready drafts,
- be run and maintained by one person without major operational burden.

Operationally, the MVP should allow a person to review and approve content in a short daily session.

---

## Content Definition: What Counts as “Good News”

A good candidate article should contain at least one of the following:

- a real solution to a real problem,
- measurable social or environmental improvement,
- a meaningful innovation with positive public impact,
- a community initiative with credible outcomes,
- an educational, scientific, or health-related improvement,
- an encouraging development that reflects real progress rather than empty sentiment.

The project prefers:
- concrete outcomes,
- evidence,
- credibility,
- relevance,
- constructive developments.

The project rejects:
- empty motivational content,
- soft PR disguised as journalism,
- manipulative positivity,
- tragedy framed as a “happy ending” without substance,
- unverifiable miracle claims,
- low-value viral fluff.

---

## Editorial Principles

Content must be:

- credible,
- humane,
- accessible,
- grounded,
- emotionally intelligent,
- inspiring without exaggeration,
- hopeful without denial,
- simple without being shallow.

Content must never be:

- clickbait,
- cheesy,
- patronising,
- manipulative,
- politically propagandistic,
- misleading,
- falsely certain,
- source-less or weakly sourced.

The tone should feel like:
“Here is something real and worth noticing.”
not
“Everything is amazing!”

---

## Human-in-the-Loop Requirement

No post should be published automatically in the MVP.

Every post must pass human review before publication.

Human review should be able to:
- approve,
- reject,
- request edits,
- revise caption and framing,
- check source credibility,
- verify that the article is genuinely aligned with the project mission.

This is a critical quality-control mechanism, not a temporary inconvenience.

---

## MVP Workflow

### Step 1 — Source Scan
The system scans selected Turkish news sources on a schedule.

### Step 2 — Extraction
For each article, the system extracts:
- title
- URL
- source
- publication date
- summary if available
- article body if extractable

### Step 3 — Normalization
Normalize text, timestamps, source metadata, and categories.

### Step 4 — Deduplication
Remove exact duplicates and near-duplicates.

### Step 5 — Filtering
Reject obviously irrelevant items before scoring.

### Step 6 — Classification and Scoring
Assess whether the article is a strong candidate for this platform and compute a weighted score.

### Step 7 — Ranking
Sort candidates by final score.

### Step 8 — Review Queue
Present top candidates to a human reviewer.

### Step 9 — Draft Generation
For approved items, generate:
- short summary
- Instagram hook
- caption draft
- hashtags
- category label
- visual brief
- source attribution

### Step 10 — Publish Preparation
Prepare assets and metadata for Instagram publishing.

---

## Scoring Model

The MVP ranking model should include these dimensions:

- positivity_score
- solution_score
- impact_score
- credibility_score
- novelty_score
- shareability_score
- turkey_relevance_score

The score should be interpretable.
The system must preserve score breakdowns for later analysis.

Suggested MVP weighting:

- positivity_score: 0.20
- solution_score: 0.25
- impact_score: 0.20
- credibility_score: 0.20
- novelty_score: 0.05
- shareability_score: 0.05
- turkey_relevance_score: 0.05

These weights can be revised after observing real-world results.

---

## Hard Rejection Rules

The system should hard-reject or heavily penalise content that is:

- based on unverifiable claims,
- clearly sensationalist,
- mostly promotional or PR-driven,
- misleadingly framed as positive,
- built on weak sourcing,
- not meaningful enough to deserve editorial attention,
- emotionally exploitative,
- politically manipulative,
- stale or already covered repeatedly without new substance.

---

## Source Strategy for MVP

Start with a small number of sources.

Ideal MVP source count:
- 10 to 20 Turkish sources

Prefer sources that are:
- reputable,
- frequently updated,
- structured enough for extraction,
- diverse in focus,
- likely to contain social, civic, educational, environmental, scientific, or local-progress stories.

Do not try to cover the entire Turkish web in MVP v1.

---

## Technical Philosophy

The MVP should be:

- modular,
- simple,
- testable,
- observable,
- easy to operate,
- easy to revise.

Avoid:
- unnecessary complexity,
- premature multi-service architecture,
- vague AI chains without clear outputs,
- black-box scoring without traceability.

The system should allow future upgrades without forcing them now.

---

## Proposed Architecture Direction

- n8n for orchestration
- backend service for ingestion, extraction, classification, scoring, and content generation
- relational database for article and workflow data
- configuration-driven source management
- human review layer before publishing
- publishing integration added incrementally

---

## What to Optimise for in MVP

Optimise for:

- content quality,
- trustworthiness,
- low operational friction,
- explainable scoring,
- editorial control,
- fast iteration.

Do not optimise for:
- maximum automation,
- maximum posting volume,
- broadest possible source coverage,
- flashy AI behaviour.

---

## MVP Deliverables

The MVP should include:

- source configuration
- ingestion pipeline
- extraction pipeline
- deduplication logic
- filtering logic
- scoring engine
- review queue
- content draft generator
- database schema
- environment configuration
- test coverage for critical logic
- documentation for setup and operation

---

## Suggested Initial Metrics

Track at least:

- number of articles ingested per day
- number of valid candidates after filtering
- number of top-ranked candidates
- approval rate
- rejection reasons
- duplicate rate
- generation failures
- publication count
- average review time

These metrics will help improve both source quality and scoring quality.

---

## Non-Negotiables

The following are non-negotiable in MVP:

- human approval before publishing
- source attribution
- rejection of manipulative positivity
- explainable scoring breakdown
- modular code structure
- logs for workflow runs and failures
- ability to revise the scoring model later

---

## Future Expansion Ideas

Not part of MVP, but relevant later:

- multi-platform publishing
- carousel generation
- visual asset automation
- newsletter version
- English/Turkish bilingual versions
- category-based content series
- city-based or theme-based content clusters
- audience analytics and performance feedback loop

---

## Final Product Standard

The product should feel like a credible editorial assistant for meaningful, uplifting news.

It should help a human curator answer this question every day:

> “Among all the noise, what genuinely good and important thing happened today that people deserve to know?”
