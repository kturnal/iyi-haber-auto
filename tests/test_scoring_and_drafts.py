from __future__ import annotations

import unittest

from iyi_haber_auto.drafts import generate_draft
from iyi_haber_auto.scoring import ScoringContext, score_article


class ScoringAndDraftTests(unittest.TestCase):
    def test_positive_solution_article_scores_as_candidate(self) -> None:
        result = score_article(
            {
                "title": "New health program improves care for 500 children",
                "summary": "A public health initiative expanded treatment access and reported measurable improvement for children in the community.",
                "body": "The program combines treatment, education, and community support with transparent reporting.",
                "published_at": "2026-05-04T08:00:00+00:00",
            },
            ScoringContext(source_priority=80, country="TR", language="en", category="health"),
        )
        self.assertFalse(result.hard_reject)
        self.assertGreater(result.breakdown["solution_score"], 0.2)
        self.assertGreater(result.final_score, 45)

    def test_promotional_content_is_hard_rejected(self) -> None:
        result = score_article(
            {
                "title": "Limited offer brings miracle success to everyone",
                "summary": "This advertorial says buy now and claims an unbelievable miracle result without credible evidence or public data.",
                "body": "Sponsored promotional copy repeats the same sales message and offers a limited discount.",
                "published_at": "2026-05-04T08:00:00+00:00",
            },
            ScoringContext(source_priority=40, country="US", language="en", category="general"),
        )
        self.assertTrue(result.hard_reject)
        self.assertIn(result.rejection_reason, {"promotional_or_pr", "sensational_or_miracle_framing"})

    def test_crisis_roundup_title_is_hard_rejected(self) -> None:
        result = score_article(
            {
                "title": "World news in brief: declining health, rising attacks, and debt crisis",
                "summary": "A roundup mentions several urgent crises and attacks without a concrete constructive outcome.",
                "body": "The article is mainly a crisis digest about violence, debt, and health concerns rather than a solution-oriented development.",
                "published_at": "2026-05-04T08:00:00+00:00",
            },
            ScoringContext(source_priority=80, country="GLOBAL", language="en", category="public_good"),
        )
        self.assertTrue(result.hard_reject)
        self.assertEqual(result.rejection_reason, "crisis_or_tragedy_framing")

    def test_draft_contains_source_and_human_review_marker(self) -> None:
        draft = generate_draft(
            {
                "title": "Coastal recycling initiative cuts plastic waste by 35 percent",
                "summary": "A civic recycling initiative reduced plastic waste by 35 percent with public reporting and local community participation.",
                "source_name": "Sample Source",
                "original_url": "https://example.com/story",
                "category": "environment",
                "country": "TR",
                "language": "en",
                "final_score": 72.5,
            }
        )
        self.assertIn("Kaynak: Sample Source", draft.source_attribution)
        self.assertTrue(draft.quality_checks["human_review_required"])
        self.assertIn("#Turkiye", draft.hashtags)


if __name__ == "__main__":
    unittest.main()
