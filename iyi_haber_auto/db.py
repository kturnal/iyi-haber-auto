from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Iterable

from .models import ReviewStatus, RunStatus, ScoreResult, SourceConfig, utc_now_iso


def connect(database_path: str | Path) -> sqlite3.Connection:
    path = Path(database_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS workflow_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_type TEXT NOT NULL,
            started_at TEXT NOT NULL,
            finished_at TEXT,
            status TEXT NOT NULL,
            message TEXT,
            metrics_json TEXT NOT NULL DEFAULT '{}'
        );

        CREATE TABLE IF NOT EXISTS source_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            workflow_run_id INTEGER NOT NULL REFERENCES workflow_runs(id) ON DELETE CASCADE,
            source_id TEXT NOT NULL,
            source_name TEXT NOT NULL,
            started_at TEXT NOT NULL,
            finished_at TEXT,
            status TEXT NOT NULL,
            fetched_count INTEGER NOT NULL DEFAULT 0,
            inserted_count INTEGER NOT NULL DEFAULT 0,
            duplicate_count INTEGER NOT NULL DEFAULT 0,
            failed_count INTEGER NOT NULL DEFAULT 0,
            message TEXT
        );

        CREATE TABLE IF NOT EXISTS articles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_id TEXT NOT NULL,
            source_name TEXT NOT NULL,
            country TEXT NOT NULL,
            language TEXT NOT NULL,
            category TEXT NOT NULL,
            original_url TEXT NOT NULL,
            canonical_url TEXT NOT NULL UNIQUE,
            title TEXT NOT NULL,
            summary TEXT NOT NULL DEFAULT '',
            body TEXT NOT NULL DEFAULT '',
            published_at TEXT,
            fetched_at TEXT NOT NULL,
            content_hash TEXT NOT NULL,
            duplicate_of_article_id INTEGER REFERENCES articles(id),
            duplicate_reason TEXT,
            extraction_status TEXT NOT NULL,
            raw_metadata_json TEXT NOT NULL DEFAULT '{}'
        );

        CREATE TABLE IF NOT EXISTS candidates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            article_id INTEGER NOT NULL UNIQUE REFERENCES articles(id) ON DELETE CASCADE,
            final_score REAL NOT NULL,
            score_breakdown_json TEXT NOT NULL,
            hard_reject INTEGER NOT NULL DEFAULT 0,
            rejection_reason TEXT,
            ai_rationale TEXT NOT NULL,
            rank_position INTEGER,
            review_status TEXT NOT NULL DEFAULT 'pending',
            review_note TEXT,
            reviewed_at TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS review_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            candidate_id INTEGER NOT NULL REFERENCES candidates(id) ON DELETE CASCADE,
            action TEXT NOT NULL,
            note TEXT,
            rejection_reason TEXT,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS drafts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            candidate_id INTEGER NOT NULL REFERENCES candidates(id) ON DELETE CASCADE,
            version INTEGER NOT NULL,
            summary TEXT NOT NULL,
            hook TEXT NOT NULL,
            caption TEXT NOT NULL,
            hashtags_json TEXT NOT NULL,
            category_label TEXT NOT NULL,
            visual_brief TEXT NOT NULL,
            source_attribution TEXT NOT NULL,
            quality_checks_json TEXT NOT NULL,
            editable_text TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'ready',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE(candidate_id, version)
        );

        CREATE TABLE IF NOT EXISTS generation_failures (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            candidate_id INTEGER REFERENCES candidates(id) ON DELETE SET NULL,
            failure_type TEXT NOT NULL,
            message TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_articles_source ON articles(source_id);
        CREATE INDEX IF NOT EXISTS idx_articles_content_hash ON articles(content_hash);
        CREATE INDEX IF NOT EXISTS idx_articles_published ON articles(published_at);
        CREATE INDEX IF NOT EXISTS idx_candidates_review ON candidates(review_status, hard_reject);
        CREATE INDEX IF NOT EXISTS idx_candidates_score ON candidates(final_score DESC);
        CREATE INDEX IF NOT EXISTS idx_drafts_candidate ON drafts(candidate_id, version);
        """
    )
    conn.commit()


def dumps_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def loads_json(value: str | None, default: Any = None) -> Any:
    if not value:
        return default
    return json.loads(value)


class Repository:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def create_workflow_run(self, run_type: str) -> int:
        cursor = self.conn.execute(
            """
            INSERT INTO workflow_runs (run_type, started_at, status)
            VALUES (?, ?, ?)
            """,
            (run_type, utc_now_iso(), RunStatus.RUNNING.value),
        )
        self.conn.commit()
        return int(cursor.lastrowid)

    def finish_workflow_run(
        self,
        run_id: int,
        status: RunStatus,
        metrics: dict[str, Any],
        message: str | None = None,
    ) -> None:
        self.conn.execute(
            """
            UPDATE workflow_runs
            SET finished_at = ?, status = ?, metrics_json = ?, message = ?
            WHERE id = ?
            """,
            (utc_now_iso(), status.value, dumps_json(metrics), message, run_id),
        )
        self.conn.commit()

    def create_source_run(self, workflow_run_id: int, source: SourceConfig) -> int:
        cursor = self.conn.execute(
            """
            INSERT INTO source_runs (
                workflow_run_id, source_id, source_name, started_at, status
            ) VALUES (?, ?, ?, ?, ?)
            """,
            (
                workflow_run_id,
                source.id,
                source.name,
                utc_now_iso(),
                RunStatus.RUNNING.value,
            ),
        )
        self.conn.commit()
        return int(cursor.lastrowid)

    def finish_source_run(
        self,
        source_run_id: int,
        status: RunStatus,
        fetched_count: int = 0,
        inserted_count: int = 0,
        duplicate_count: int = 0,
        failed_count: int = 0,
        message: str | None = None,
    ) -> None:
        self.conn.execute(
            """
            UPDATE source_runs
            SET finished_at = ?, status = ?, fetched_count = ?, inserted_count = ?,
                duplicate_count = ?, failed_count = ?, message = ?
            WHERE id = ?
            """,
            (
                utc_now_iso(),
                status.value,
                fetched_count,
                inserted_count,
                duplicate_count,
                failed_count,
                message,
                source_run_id,
            ),
        )
        self.conn.commit()

    def find_article_by_canonical_url(self, canonical_url: str) -> sqlite3.Row | None:
        return self.conn.execute(
            "SELECT * FROM articles WHERE canonical_url = ?",
            (canonical_url,),
        ).fetchone()

    def find_article_by_content_hash(self, content_hash: str) -> sqlite3.Row | None:
        if not content_hash:
            return None
        return self.conn.execute(
            """
            SELECT * FROM articles
            WHERE content_hash = ? AND duplicate_of_article_id IS NULL
            ORDER BY id ASC
            LIMIT 1
            """,
            (content_hash,),
        ).fetchone()

    def recent_article_texts(self, limit: int = 500) -> list[sqlite3.Row]:
        return list(
            self.conn.execute(
                """
                SELECT id, title, summary, body
                FROM articles
                WHERE duplicate_of_article_id IS NULL
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        )

    def list_articles_for_scoring(self, limit: int | None = None) -> list[sqlite3.Row]:
        sql = """
            SELECT *
            FROM articles
            WHERE duplicate_of_article_id IS NULL
            ORDER BY id DESC
        """
        params: tuple[Any, ...] = ()
        if limit is not None:
            sql += " LIMIT ?"
            params = (limit,)
        return list(self.conn.execute(sql, params).fetchall())

    def insert_article(
        self,
        *,
        source: SourceConfig,
        original_url: str,
        canonical_url: str,
        title: str,
        summary: str,
        body: str,
        published_at: str | None,
        content_hash: str,
        duplicate_of_article_id: int | None,
        duplicate_reason: str | None,
        extraction_status: str,
        raw_metadata: dict[str, Any],
    ) -> int:
        cursor = self.conn.execute(
            """
            INSERT INTO articles (
                source_id, source_name, country, language, category, original_url,
                canonical_url, title, summary, body, published_at, fetched_at,
                content_hash, duplicate_of_article_id, duplicate_reason,
                extraction_status, raw_metadata_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                source.id,
                source.name,
                source.country,
                source.language,
                source.category,
                original_url,
                canonical_url,
                title,
                summary,
                body,
                published_at,
                utc_now_iso(),
                content_hash,
                duplicate_of_article_id,
                duplicate_reason,
                extraction_status,
                dumps_json(raw_metadata),
            ),
        )
        self.conn.commit()
        return int(cursor.lastrowid)

    def upsert_candidate(self, article_id: int, score: ScoreResult) -> int:
        now = utc_now_iso()
        existing = self.conn.execute(
            "SELECT id FROM candidates WHERE article_id = ?",
            (article_id,),
        ).fetchone()
        if existing:
            candidate_id = int(existing["id"])
            self.conn.execute(
                """
                UPDATE candidates
                SET final_score = ?, score_breakdown_json = ?, hard_reject = ?,
                    rejection_reason = ?, ai_rationale = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    score.final_score,
                    dumps_json(score.breakdown),
                    int(score.hard_reject),
                    score.rejection_reason,
                    score.rationale,
                    now,
                    candidate_id,
                ),
            )
            self.conn.commit()
            return candidate_id

        cursor = self.conn.execute(
            """
            INSERT INTO candidates (
                article_id, final_score, score_breakdown_json, hard_reject,
                rejection_reason, ai_rationale, review_status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                article_id,
                score.final_score,
                dumps_json(score.breakdown),
                int(score.hard_reject),
                score.rejection_reason,
                score.rationale,
                ReviewStatus.REJECTED.value if score.hard_reject else ReviewStatus.PENDING.value,
                now,
                now,
            ),
        )
        self.conn.commit()
        return int(cursor.lastrowid)

    def update_rankings(self, top_n: int = 15) -> None:
        rows = self.conn.execute(
            """
            SELECT id
            FROM candidates
            WHERE hard_reject = 0
              AND review_status IN ('pending', 'needs_edit', 'approved')
            ORDER BY final_score DESC, id ASC
            """
        ).fetchall()
        self.conn.execute("UPDATE candidates SET rank_position = NULL")
        for index, row in enumerate(rows, start=1):
            rank = index if index <= top_n else None
            self.conn.execute(
                "UPDATE candidates SET rank_position = ?, updated_at = ? WHERE id = ?",
                (rank, utc_now_iso(), int(row["id"])),
            )
        self.conn.commit()

    def get_candidate(self, candidate_id: int) -> sqlite3.Row | None:
        return self.conn.execute(
            """
            SELECT
                candidates.*,
                articles.source_id,
                articles.source_name,
                articles.country,
                articles.language,
                articles.category,
                articles.original_url,
                articles.canonical_url,
                articles.title,
                articles.summary,
                articles.body,
                articles.published_at,
                articles.duplicate_of_article_id,
                articles.duplicate_reason
            FROM candidates
            JOIN articles ON articles.id = candidates.article_id
            WHERE candidates.id = ?
            """,
            (candidate_id,),
        ).fetchone()

    def list_candidates(
        self,
        statuses: Iterable[str] | None = None,
        include_rejected: bool = False,
        limit: int = 50,
    ) -> list[sqlite3.Row]:
        where = []
        params: list[Any] = []
        if statuses:
            status_values = list(statuses)
            where.append(f"candidates.review_status IN ({','.join('?' for _ in status_values)})")
            params.extend(status_values)
        if not include_rejected:
            where.append("candidates.hard_reject = 0")
        clause = "WHERE " + " AND ".join(where) if where else ""
        params.append(limit)
        return list(
            self.conn.execute(
                f"""
                SELECT
                    candidates.*,
                    articles.source_name,
                    articles.country,
                    articles.language,
                    articles.category,
                    articles.original_url,
                    articles.canonical_url,
                    articles.title,
                    articles.summary,
                    articles.body,
                    articles.published_at,
                    articles.duplicate_of_article_id,
                    articles.duplicate_reason
                FROM candidates
                JOIN articles ON articles.id = candidates.article_id
                {clause}
                ORDER BY
                    CASE WHEN candidates.rank_position IS NULL THEN 999999 ELSE candidates.rank_position END ASC,
                    candidates.final_score DESC,
                    candidates.id DESC
                LIMIT ?
                """,
                params,
            ).fetchall()
        )

    def record_review(
        self,
        candidate_id: int,
        status: ReviewStatus,
        note: str = "",
        rejection_reason: str = "",
    ) -> None:
        now = utc_now_iso()
        self.conn.execute(
            """
            UPDATE candidates
            SET review_status = ?, review_note = ?, rejection_reason = COALESCE(NULLIF(?, ''), rejection_reason),
                reviewed_at = ?, updated_at = ?
            WHERE id = ?
            """,
            (status.value, note, rejection_reason, now, now, candidate_id),
        )
        self.conn.execute(
            """
            INSERT INTO review_events (candidate_id, action, note, rejection_reason, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (candidate_id, status.value, note, rejection_reason, now),
        )
        self.conn.commit()

    def next_draft_version(self, candidate_id: int) -> int:
        row = self.conn.execute(
            "SELECT MAX(version) AS max_version FROM drafts WHERE candidate_id = ?",
            (candidate_id,),
        ).fetchone()
        return int(row["max_version"] or 0) + 1

    def insert_draft(self, candidate_id: int, draft: Any) -> int:
        version = self.next_draft_version(candidate_id)
        now = utc_now_iso()
        cursor = self.conn.execute(
            """
            INSERT INTO drafts (
                candidate_id, version, summary, hook, caption, hashtags_json,
                category_label, visual_brief, source_attribution, quality_checks_json,
                editable_text, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                candidate_id,
                version,
                draft.summary,
                draft.hook,
                draft.caption,
                dumps_json(draft.hashtags),
                draft.category_label,
                draft.visual_brief,
                draft.source_attribution,
                dumps_json(draft.quality_checks),
                draft.editable_text,
                now,
                now,
            ),
        )
        self.conn.execute(
            """
            UPDATE candidates
            SET review_status = ?, updated_at = ?
            WHERE id = ?
            """,
            (ReviewStatus.DRAFTED.value, now, candidate_id),
        )
        self.conn.commit()
        return int(cursor.lastrowid)

    def record_generation_failure(self, candidate_id: int | None, failure_type: str, message: str) -> None:
        self.conn.execute(
            """
            INSERT INTO generation_failures (candidate_id, failure_type, message, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (candidate_id, failure_type, message, utc_now_iso()),
        )
        self.conn.commit()

    def list_drafts(self, limit: int = 50) -> list[sqlite3.Row]:
        return list(
            self.conn.execute(
                """
                SELECT drafts.*, articles.title, articles.source_name, articles.original_url
                FROM drafts
                JOIN candidates ON candidates.id = drafts.candidate_id
                JOIN articles ON articles.id = candidates.article_id
                ORDER BY drafts.created_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        )

    def latest_metrics(self) -> dict[str, Any]:
        totals = self.conn.execute(
            """
            SELECT
                COUNT(*) AS article_count,
                SUM(CASE WHEN duplicate_of_article_id IS NOT NULL THEN 1 ELSE 0 END) AS duplicate_count
            FROM articles
            WHERE fetched_at >= datetime('now', '-1 day')
            """
        ).fetchone()
        candidates = self.conn.execute(
            """
            SELECT
                COUNT(*) AS candidate_count,
                SUM(CASE WHEN hard_reject = 1 THEN 1 ELSE 0 END) AS hard_reject_count,
                SUM(CASE WHEN review_status = 'approved' THEN 1 ELSE 0 END) AS approved_count,
                SUM(CASE WHEN review_status = 'rejected' THEN 1 ELSE 0 END) AS rejected_count,
                SUM(CASE WHEN review_status = 'drafted' THEN 1 ELSE 0 END) AS drafted_count
            FROM candidates
            WHERE created_at >= datetime('now', '-1 day')
            """
        ).fetchone()
        failures = self.conn.execute(
            """
            SELECT COUNT(*) AS generation_failures
            FROM generation_failures
            WHERE created_at >= datetime('now', '-1 day')
            """
        ).fetchone()
        latest_run = self.conn.execute(
            """
            SELECT *
            FROM workflow_runs
            ORDER BY id DESC
            LIMIT 1
            """
        ).fetchone()
        rejection_rows = self.conn.execute(
            """
            SELECT COALESCE(rejection_reason, 'unspecified') AS reason, COUNT(*) AS count
            FROM candidates
            WHERE review_status = 'rejected'
            GROUP BY COALESCE(rejection_reason, 'unspecified')
            ORDER BY count DESC
            LIMIT 10
            """
        ).fetchall()
        article_count = int(totals["article_count"] or 0)
        duplicate_count = int(totals["duplicate_count"] or 0)
        candidate_count = int(candidates["candidate_count"] or 0)
        approved_count = int(candidates["approved_count"] or 0)
        return {
            "articles_ingested_24h": article_count,
            "duplicates_24h": duplicate_count,
            "duplicate_rate_24h": duplicate_count / article_count if article_count else 0,
            "candidates_24h": candidate_count,
            "hard_rejects_24h": int(candidates["hard_reject_count"] or 0),
            "approved_24h": approved_count,
            "rejected_24h": int(candidates["rejected_count"] or 0),
            "drafts_24h": int(candidates["drafted_count"] or 0),
            "approval_rate_24h": approved_count / candidate_count if candidate_count else 0,
            "generation_failures_24h": int(failures["generation_failures"] or 0),
            "rejection_reasons": {row["reason"]: int(row["count"]) for row in rejection_rows},
            "latest_run": dict(latest_run) if latest_run else None,
        }
