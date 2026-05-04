from __future__ import annotations

import sqlite3

from .models import ArticleInput
from .text import jaccard_similarity

NEAR_DUPLICATE_THRESHOLD = 0.82


def find_near_duplicate(
    article: ArticleInput,
    existing_articles: list[sqlite3.Row],
    threshold: float = NEAR_DUPLICATE_THRESHOLD,
) -> tuple[int | None, float]:
    target = _signature(article.title, article.summary, article.body)
    best_id: int | None = None
    best_score = 0.0
    for existing in existing_articles:
        candidate = _signature(existing["title"], existing["summary"], existing["body"])
        score = jaccard_similarity(target, candidate)
        if score > best_score:
            best_id = int(existing["id"])
            best_score = score
    if best_id is not None and best_score >= threshold:
        return best_id, best_score
    return None, best_score


def _signature(title: str, summary: str, body: str) -> str:
    return " ".join(part for part in [title, summary, body[:1000]] if part)
