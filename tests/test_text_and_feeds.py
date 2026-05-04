from __future__ import annotations

import unittest
from pathlib import Path

from iyi_haber_auto.feeds import parse_datetime, parse_feed
from iyi_haber_auto.models import SourceConfig
from iyi_haber_auto.text import canonicalize_url, jaccard_similarity, strip_html


class TextAndFeedTests(unittest.TestCase):
    def test_canonicalize_url_removes_tracking(self) -> None:
        self.assertEqual(
            canonicalize_url("HTTPS://www.Example.com/news/story/?utm_source=x&b=2&a=1#frag"),
            "https://example.com/news/story?a=1&b=2",
        )

    def test_jaccard_similarity_detects_overlap(self) -> None:
        left = "education project improves science access for students"
        right = "science education project improves access for many students"
        self.assertGreater(jaccard_similarity(left, right), 0.55)

    def test_strip_html(self) -> None:
        self.assertEqual(strip_html("<p>Hello <strong>world</strong></p>"), "Hello world")

    def test_parse_feed_fixture(self) -> None:
        source = SourceConfig(
            id="sample",
            name="Sample",
            country="TR",
            language="en",
            category="education",
            feed_url="file://unused",
            homepage_url="https://example.com",
            credibility_notes="Fixture",
        )
        xml_text = Path("tests/fixtures/sample_feed.xml").read_text(encoding="utf-8")
        articles = parse_feed(xml_text, source)
        self.assertEqual(len(articles), 2)
        self.assertEqual(articles[0].canonical_url, "https://example.com/story-a")
        self.assertEqual(parse_datetime("Mon, 04 May 2026 08:00:00 GMT"), "2026-05-04T08:00:00+00:00")


if __name__ == "__main__":
    unittest.main()
