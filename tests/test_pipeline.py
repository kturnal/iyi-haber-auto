from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from iyi_haber_auto.config import Settings
from iyi_haber_auto.db import Repository, connect, init_db
from iyi_haber_auto.pipeline import run_daily_scan


class PipelineTests(unittest.TestCase):
    def test_scan_to_rank_caps_top_15(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            feed_path = temp_path / "feed.xml"
            source_path = temp_path / "sources.json"
            db_path = temp_path / "test.sqlite3"
            feed_path.write_text(_feed_with_items(18), encoding="utf-8")
            source_path.write_text(
                json.dumps(
                    [
                        {
                            "id": "fixture",
                            "name": "Fixture Source",
                            "country": "TR",
                            "language": "en",
                            "category": "education",
                            "feed_url": f"file://{feed_path}",
                            "homepage_url": "https://example.com",
                            "credibility_notes": "Fixture source",
                            "extraction_strategy": "rss_only",
                            "enabled": True,
                            "priority": 80,
                        }
                    ]
                ),
                encoding="utf-8",
            )
            settings = Settings(
                database_path=db_path,
                source_config_path=source_path,
                admin_token="",
                ai_provider="heuristic",
                top_candidates=15,
                limit_per_source=25,
                request_timeout_seconds=5,
            )
            metrics = run_daily_scan(settings)
            self.assertEqual(metrics["articles_fetched"], 18)
            self.assertGreaterEqual(metrics["articles_inserted"], 15)
            with connect(db_path) as conn:
                init_db(conn)
                repo = Repository(conn)
                candidates = repo.list_candidates(limit=50)
                ranked = [row for row in candidates if row["rank_position"] is not None]
                self.assertEqual(len(candidates), metrics["articles_inserted"])
                self.assertEqual(len(ranked), 15)


def _feed_with_items(count: int) -> str:
    topic_words = [
        "science labs",
        "rural clinics",
        "solar roofs",
        "library access",
        "water restoration",
        "teacher training",
        "robotics mentoring",
        "wetland recovery",
        "public transport",
        "food rescue",
        "women cooperatives",
        "clean energy",
        "museum learning",
        "mental health",
        "seed banking",
        "earthquake safety",
        "green schools",
        "digital inclusion",
    ]
    items = []
    for index in range(count):
        topic = topic_words[index % len(topic_words)]
        items.append(
            f"""
            <item>
              <title>Community {topic} program improves access for {100 + index} people</title>
              <link>https://example.com/story-{index}</link>
              <guid>story-{index}</guid>
              <pubDate>Mon, 04 May 2026 08:{index:02d}:00 GMT</pubDate>
              <description>The {topic} initiative delivered a practical solution with measurable outcomes, local participation, transparent public reporting, and documented improvement for families.</description>
            </item>
            """
        )
    return f"""<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel>{''.join(items)}</channel></rss>"""


if __name__ == "__main__":
    unittest.main()
