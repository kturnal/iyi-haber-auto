from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .config import Settings, load_sources
from .db import Repository, connect, init_db
from .dedupe import find_near_duplicate
from .extract import extract_article_from_html
from .feeds import fetch_text, parse_feed
from .models import ArticleInput, RunStatus, SourceConfig
from .scoring import ScoringContext, score_article
from .text import compact_excerpt, content_hash, normalize_text


@dataclass
class SourceScanStats:
    fetched_count: int = 0
    inserted_count: int = 0
    duplicate_count: int = 0
    failed_count: int = 0
    messages: list[str] = field(default_factory=list)


def run_daily_scan(settings: Settings, limit_per_source: int | None = None, top_n: int | None = None) -> dict[str, Any]:
    sources = [source for source in load_sources(settings.source_config_path) if source.enabled]
    limit = limit_per_source or settings.limit_per_source
    candidate_limit = top_n or settings.top_candidates

    with connect(settings.database_path) as conn:
        init_db(conn)
        repo = Repository(conn)
        workflow_run_id = repo.create_workflow_run("daily_scan")
        aggregate = {
            "workflow_run_id": workflow_run_id,
            "sources_total": len(sources),
            "sources_success": 0,
            "sources_failed": 0,
            "articles_fetched": 0,
            "articles_inserted": 0,
            "duplicates": 0,
            "failures": 0,
            "candidates_created": 0,
            "top_candidate_limit": candidate_limit,
        }
        workflow_messages: list[str] = []

        for source in sources:
            source_run_id = repo.create_source_run(workflow_run_id, source)
            stats = SourceScanStats()
            try:
                stats = scan_source(repo, source, settings.request_timeout_seconds, limit)
                status = RunStatus.SUCCESS if stats.failed_count == 0 else RunStatus.PARTIAL
                repo.finish_source_run(
                    source_run_id,
                    status=status,
                    fetched_count=stats.fetched_count,
                    inserted_count=stats.inserted_count,
                    duplicate_count=stats.duplicate_count,
                    failed_count=stats.failed_count,
                    message="; ".join(stats.messages[:4]) or None,
                )
                aggregate["sources_success"] += 1
            except Exception as exc:  # noqa: BLE001 - logged into workflow run for operator review
                stats.failed_count += 1
                message = f"{source.id}: {type(exc).__name__}: {exc}"
                workflow_messages.append(message)
                repo.finish_source_run(
                    source_run_id,
                    status=RunStatus.FAILED,
                    failed_count=stats.failed_count,
                    message=message,
                )
                aggregate["sources_failed"] += 1

            aggregate["articles_fetched"] += stats.fetched_count
            aggregate["articles_inserted"] += stats.inserted_count
            aggregate["duplicates"] += stats.duplicate_count
            aggregate["failures"] += stats.failed_count

        repo.update_rankings(candidate_limit)
        created_row = conn.execute(
            """
            SELECT COUNT(*) AS count
            FROM candidates
            WHERE created_at >= (
                SELECT started_at FROM workflow_runs WHERE id = ?
            )
            """,
            (workflow_run_id,),
        ).fetchone()
        aggregate["candidates_created"] = int(created_row["count"] or 0)
        status = RunStatus.FAILED if aggregate["sources_success"] == 0 else (
            RunStatus.PARTIAL if aggregate["sources_failed"] or aggregate["failures"] else RunStatus.SUCCESS
        )
        repo.finish_workflow_run(
            workflow_run_id,
            status=status,
            metrics=aggregate,
            message="; ".join(workflow_messages[:5]) or None,
        )
        return aggregate


def rescore_candidates(settings: Settings, top_n: int | None = None, limit: int | None = None) -> dict[str, Any]:
    sources_by_id = {source.id: source for source in load_sources(settings.source_config_path)}
    candidate_limit = top_n or settings.top_candidates
    with connect(settings.database_path) as conn:
        init_db(conn)
        repo = Repository(conn)
        rows = repo.list_articles_for_scoring(limit=limit)
        rescored = 0
        hard_rejected = 0
        for row in rows:
            source = sources_by_id.get(row["source_id"])
            score = score_article(
                {
                    "title": row["title"],
                    "summary": row["summary"],
                    "body": row["body"],
                    "published_at": row["published_at"],
                },
                ScoringContext(
                    source_priority=source.priority if source else 50,
                    country=row["country"],
                    language=row["language"],
                    category=row["category"],
                    duplicate_reason=row["duplicate_reason"],
                ),
            )
            repo.upsert_candidate(int(row["id"]), score)
            rescored += 1
            hard_rejected += int(score.hard_reject)
        repo.update_rankings(candidate_limit)
        return {
            "articles_rescored": rescored,
            "hard_rejected": hard_rejected,
            "top_candidate_limit": candidate_limit,
        }


def scan_source(
    repo: Repository,
    source: SourceConfig,
    timeout_seconds: int,
    limit_per_source: int,
) -> SourceScanStats:
    stats = SourceScanStats()
    feed_text = fetch_text(source.feed_url, timeout_seconds=timeout_seconds)
    articles = parse_feed(feed_text, source)[:limit_per_source]
    stats.fetched_count = len(articles)

    for feed_article in articles:
        try:
            article = enrich_article(feed_article, source, timeout_seconds)
            duplicate_of, duplicate_reason = detect_duplicate(repo, article)
            if duplicate_reason == "canonical_url":
                stats.duplicate_count += 1
                continue
            article_hash = content_hash(article.title, article.summary, article.body)
            article_id = repo.insert_article(
                source=source,
                original_url=article.original_url,
                canonical_url=article.canonical_url,
                title=article.title,
                summary=article.summary,
                body=article.body,
                published_at=article.published_at,
                content_hash=article_hash,
                duplicate_of_article_id=duplicate_of,
                duplicate_reason=duplicate_reason,
                extraction_status="duplicate" if duplicate_of else "ok",
                raw_metadata=article.raw_metadata,
            )
            if duplicate_of:
                stats.duplicate_count += 1
                continue

            score = score_article(
                {
                    "title": article.title,
                    "summary": article.summary,
                    "body": article.body,
                    "published_at": article.published_at,
                },
                ScoringContext(
                    source_priority=source.priority,
                    country=source.country,
                    language=source.language,
                    category=source.category,
                    duplicate_reason=duplicate_reason,
                ),
            )
            repo.upsert_candidate(article_id, score)
            stats.inserted_count += 1
        except Exception as exc:  # noqa: BLE001 - continue source scan and log exact item failure
            stats.failed_count += 1
            stats.messages.append(f"{compact_excerpt(feed_article.title, 80)}: {type(exc).__name__}: {exc}")
    return stats


def enrich_article(article: ArticleInput, source: SourceConfig, timeout_seconds: int) -> ArticleInput:
    if source.extraction_strategy == "rss_only":
        return _normalize_article(article)
    if len(article.body) >= 500:
        return _normalize_article(article)
    try:
        html = fetch_text(article.original_url, timeout_seconds=timeout_seconds)
        extracted = extract_article_from_html(html)
    except Exception as exc:  # noqa: BLE001 - extraction fallback is acceptable for MVP ingestion
        article.raw_metadata["html_extraction_error"] = f"{type(exc).__name__}: {exc}"
        return _normalize_article(article)

    title = extracted["title"] or article.title
    summary = extracted["summary"] or article.summary
    body = extracted["body"] or article.body
    article.title = title
    article.summary = summary
    article.body = body
    article.raw_metadata["html_extracted"] = bool(body)
    return _normalize_article(article)


def detect_duplicate(repo: Repository, article: ArticleInput) -> tuple[int | None, str | None]:
    existing_url = repo.find_article_by_canonical_url(article.canonical_url)
    if existing_url:
        return int(existing_url["id"]), "canonical_url"

    article_hash = content_hash(article.title, article.summary, article.body)
    existing_hash = repo.find_article_by_content_hash(article_hash)
    if existing_hash:
        return int(existing_hash["id"]), "content_hash"

    near_id, near_score = find_near_duplicate(article, repo.recent_article_texts())
    if near_id:
        return near_id, f"near_duplicate:{near_score:.2f}"
    return None, None


def _normalize_article(article: ArticleInput) -> ArticleInput:
    article.title = normalize_text(article.title)
    article.summary = normalize_text(article.summary)
    article.body = normalize_text(article.body)
    article.original_url = normalize_text(article.original_url)
    return article
