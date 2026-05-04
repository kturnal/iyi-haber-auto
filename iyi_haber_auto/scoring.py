from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from .models import ScoreResult
from .text import lowercase_for_match, normalize_text

SCORE_WEIGHTS = {
    "positivity_score": 0.20,
    "solution_score": 0.25,
    "impact_score": 0.20,
    "credibility_score": 0.20,
    "novelty_score": 0.05,
    "shareability_score": 0.05,
    "turkey_relevance_score": 0.05,
}

POSITIVE_TERMS = {
    "progress",
    "improvement",
    "improved",
    "success",
    "başarı",
    "basari",
    "iyileş",
    "iyiles",
    "geliş",
    "gelis",
    "kazandı",
    "kazandi",
    "arttı",
    "artti",
    "rekor",
    "ödül",
    "odul",
    "umut",
    "hope",
    "benefit",
    "win",
}

SOLUTION_TERMS = {
    "solution",
    "çözüm",
    "cozum",
    "model",
    "initiative",
    "girişim",
    "girisim",
    "program",
    "pilot",
    "uygulama",
    "project",
    "proje",
    "restoration",
    "restorasyon",
    "recycling",
    "geri dönüşüm",
    "yenilenebilir",
    "sürdürülebilir",
    "surdurulebilir",
    "treatment",
    "tedavi",
}

IMPACT_TERMS = {
    "people",
    "children",
    "students",
    "kadın",
    "kadin",
    "çocuk",
    "cocuk",
    "öğrenci",
    "ogrenci",
    "community",
    "toplum",
    "village",
    "köy",
    "koy",
    "city",
    "şehir",
    "sehir",
    "environment",
    "çevre",
    "cevre",
    "health",
    "sağlık",
    "saglik",
    "education",
    "eğitim",
    "egitim",
    "science",
    "bilim",
}

PROMO_TERMS = {
    "sponsorlu",
    "advertorial",
    "reklam",
    "kampanya fırsatı",
    "kampanya firsati",
    "indirim",
    "satın al",
    "satin al",
    "buy now",
    "limited offer",
}

SENSATIONAL_TERMS = {
    "şok",
    "sok",
    "inanılmaz",
    "inanilmaz",
    "mucize",
    "miracle",
    "you won't believe",
    "duyanlar şaşkına döndü",
    "saskina dondu",
    "skandal",
}

WEAK_CLAIM_TERMS = {
    "kanıt yok",
    "kanit yok",
    "iddia edildi",
    "allegedly",
    "unverified",
    "claim goes viral",
    "viral oldu",
}

POLITICAL_MANIPULATION_TERMS = {
    "hain",
    "traitor",
    "propaganda",
    "zafer ilan etti",
    "victory over enemies",
}

CRISIS_TITLE_TERMS = {
    "attack",
    "attacks",
    "debt crisis",
    "declining health",
    "death",
    "dead",
    "killed",
    "violence",
    "war",
    "saldırı",
    "saldiri",
    "kriz",
    "borç",
    "borc",
    "hayatını kaybetti",
    "hayatini kaybetti",
}

CONSTRUCTIVE_TITLE_TERMS = {
    "cuts",
    "reduces",
    "improves",
    "restores",
    "recovers",
    "solution",
    "çözüm",
    "cozum",
    "iyileştir",
    "iyilestir",
    "azalttı",
    "azaltti",
    "geliştir",
    "gelistir",
}


@dataclass(frozen=True)
class ScoringContext:
    source_priority: int = 50
    country: str = ""
    language: str = ""
    category: str = ""
    duplicate_reason: str | None = None


def score_article(article: dict[str, Any], context: ScoringContext) -> ScoreResult:
    title = normalize_text(str(article.get("title", "")))
    summary = normalize_text(str(article.get("summary", "")))
    body = normalize_text(str(article.get("body", "")))
    text = lowercase_for_match(" ".join([title, summary, body]))

    rejection_reason = hard_rejection_reason(title, summary, body)
    breakdown = {
        "positivity_score": _keyword_score(text, POSITIVE_TERMS, base=0.20),
        "solution_score": _keyword_score(text, SOLUTION_TERMS, base=0.15),
        "impact_score": _impact_score(text),
        "credibility_score": _credibility_score(context.source_priority, title, summary, body, article.get("published_at")),
        "novelty_score": 0.15 if context.duplicate_reason else 0.75,
        "shareability_score": _shareability_score(title, summary),
        "turkey_relevance_score": _turkey_relevance_score(text, context.country),
    }
    final_score = sum(breakdown[key] * weight for key, weight in SCORE_WEIGHTS.items()) * 100
    hard_reject = rejection_reason is not None
    if hard_reject:
        final_score = min(final_score, 30.0)

    rationale_bits = [
        f"positivity={breakdown['positivity_score']:.2f}",
        f"solution={breakdown['solution_score']:.2f}",
        f"impact={breakdown['impact_score']:.2f}",
        f"credibility={breakdown['credibility_score']:.2f}",
    ]
    if rejection_reason:
        rationale_bits.append(f"hard_reject={rejection_reason}")
    elif final_score >= 65:
        rationale_bits.append("strong editorial candidate")
    elif final_score >= 45:
        rationale_bits.append("possible candidate, needs human judgment")
    else:
        rationale_bits.append("weak fit for the account mission")

    return ScoreResult(
        final_score=round(final_score, 2),
        breakdown={key: round(value, 3) for key, value in breakdown.items()},
        hard_reject=hard_reject,
        rejection_reason=rejection_reason,
        rationale="; ".join(rationale_bits),
    )


def hard_rejection_reason(title: str, summary: str, body: str) -> str | None:
    title_text = lowercase_for_match(title)
    text = lowercase_for_match(" ".join([title, summary, body[:1200]]))
    if len(normalize_text(title)) < 8:
        return "missing_title"
    if len(normalize_text(summary + " " + body)) < 80:
        return "insufficient_content"
    if _contains_any(title_text, CRISIS_TITLE_TERMS) and not _contains_any(title_text, CONSTRUCTIVE_TITLE_TERMS):
        return "crisis_or_tragedy_framing"
    if _contains_any(text, PROMO_TERMS):
        return "promotional_or_pr"
    if _contains_any(text, SENSATIONAL_TERMS):
        return "sensational_or_miracle_framing"
    if _contains_any(text, WEAK_CLAIM_TERMS):
        return "weak_or_unverified_claim"
    if _contains_any(text, POLITICAL_MANIPULATION_TERMS):
        return "politically_manipulative"
    return None


def _keyword_score(text: str, terms: set[str], base: float = 0.0) -> float:
    matches = sum(1 for term in terms if term in text)
    return min(1.0, base + matches * 0.16)


def _impact_score(text: str) -> float:
    matches = sum(1 for term in IMPACT_TERMS if term in text)
    number_bonus = 0.22 if re.search(r"\b\d{2,}([.,]\d+)?\b|%\s?\d+|\d+\s?%", text) else 0.0
    return min(1.0, 0.18 + matches * 0.12 + number_bonus)


def _credibility_score(
    source_priority: int,
    title: str,
    summary: str,
    body: str,
    published_at: Any,
) -> float:
    priority_component = min(1.0, max(0.0, source_priority / 100))
    content_component = 0.0
    if title:
        content_component += 0.15
    if summary:
        content_component += 0.15
    if len(body) >= 400:
        content_component += 0.20
    if published_at:
        content_component += 0.10
    return min(1.0, 0.20 + priority_component * 0.45 + content_component)


def _shareability_score(title: str, summary: str) -> float:
    title_len = len(title)
    length_score = 0.45 if 45 <= title_len <= 115 else 0.25
    summary_score = 0.25 if 80 <= len(summary) <= 280 else 0.10
    clarity_bonus = 0.15 if not title.endswith("?") else 0.0
    return min(1.0, length_score + summary_score + clarity_bonus)


def _turkey_relevance_score(text: str, country: str) -> float:
    if country.upper() == "TR":
        return 1.0
    terms = {"turkey", "turkiye", "türkiye", "turkish", "istanbul", "ankara", "izmir"}
    return 0.75 if _contains_any(text, terms) else 0.15


def _contains_any(text: str, terms: set[str]) -> bool:
    return any(term in text for term in terms)
