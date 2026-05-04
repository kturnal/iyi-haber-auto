from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from iyi_haber_auto.db import Repository, connect, init_db
from iyi_haber_auto.drafts import generate_draft
from iyi_haber_auto.models import ReviewStatus, SourceConfig
from iyi_haber_auto.scoring import ScoringContext, score_article
from iyi_haber_auto.text import content_hash


class RepositoryWorkflowTests(unittest.TestCase):
    def test_review_and_draft_workflow(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "test.sqlite3"
            with connect(db_path) as conn:
                init_db(conn)
                repo = Repository(conn)
                source = SourceConfig(
                    id="sample",
                    name="Sample Source",
                    country="TR",
                    language="en",
                    category="environment",
                    feed_url="file://unused",
                    homepage_url="https://example.com",
                    credibility_notes="Fixture",
                    priority=80,
                )
                title = "Coastal recycling initiative cuts plastic waste by 35 percent"
                summary = "A civic recycling initiative reduced plastic waste by 35 percent with public reporting and community participation."
                article_id = repo.insert_article(
                    source=source,
                    original_url="https://example.com/story",
                    canonical_url="https://example.com/story",
                    title=title,
                    summary=summary,
                    body=summary * 5,
                    published_at="2026-05-04T08:00:00+00:00",
                    content_hash=content_hash(title, summary),
                    duplicate_of_article_id=None,
                    duplicate_reason=None,
                    extraction_status="ok",
                    raw_metadata={},
                )
                score = score_article(
                    {"title": title, "summary": summary, "body": summary * 5, "published_at": "2026-05-04T08:00:00+00:00"},
                    ScoringContext(source_priority=80, country="TR", language="en", category="environment"),
                )
                candidate_id = repo.upsert_candidate(article_id, score)
                repo.record_review(candidate_id, ReviewStatus.APPROVED, note="Good fit")
                candidate = repo.get_candidate(candidate_id)
                self.assertEqual(candidate["review_status"], ReviewStatus.APPROVED.value)
                draft_id = repo.insert_draft(candidate_id, generate_draft(dict(candidate)))
                self.assertEqual(draft_id, 1)
                drafts = repo.list_drafts()
                self.assertEqual(len(drafts), 1)
                self.assertEqual(repo.latest_metrics()["drafts_24h"], 1)


if __name__ == "__main__":
    unittest.main()
