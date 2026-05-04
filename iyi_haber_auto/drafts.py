from __future__ import annotations

from typing import Any

from .models import DraftResult
from .text import compact_excerpt, normalize_text


CATEGORY_LABELS = {
    "science": "Bilim ve yenilik",
    "environment": "Cevre",
    "civic": "Sivil toplum",
    "education": "Egitim",
    "health": "Saglik",
    "solutions": "Cozum odakli haber",
    "public_good": "Kamusal fayda",
    "general": "Iyi haber",
}


def generate_draft(candidate: dict[str, Any], framing_note: str = "") -> DraftResult:
    title = normalize_text(str(candidate.get("title", "")))
    summary_source = normalize_text(str(candidate.get("summary", "")) or str(candidate.get("body", "")))
    summary = compact_excerpt(summary_source, 260)
    category = normalize_text(str(candidate.get("category", "general"))).lower()
    category_label = CATEGORY_LABELS.get(category, CATEGORY_LABELS["general"])
    source_name = normalize_text(str(candidate.get("source_name", "")))
    url = normalize_text(str(candidate.get("original_url", "")))
    score = float(candidate.get("final_score", 0))
    note = normalize_text(framing_note or str(candidate.get("review_note", "")))

    hook = _make_hook(title, category_label, candidate.get("country", ""))
    hashtags = _hashtags(category, candidate.get("country", ""), candidate.get("language", ""))
    source_attribution = f"Kaynak: {source_name} - {url}" if url else f"Kaynak: {source_name}"
    caption_parts = [
        hook,
        "",
        summary,
    ]
    if note:
        caption_parts.extend(["", f"Editor notu: {note}"])
    caption_parts.extend(
        [
            "",
            "Bu paylasim, kaynakli ve insan onayli iyi haber secimi icin hazirlanmis bir taslaktir.",
            source_attribution,
            "",
            " ".join(hashtags),
        ]
    )
    caption = "\n".join(caption_parts)
    visual_brief = _visual_brief(title, category_label, source_name)
    quality_checks = {
        "has_source_attribution": bool(source_name and url),
        "non_clickbait_hook": not hook.endswith("!"),
        "grounded_summary": len(summary) >= 60,
        "human_review_required": True,
        "score_available": score > 0,
    }
    editable_text = "\n\n".join(
        [
            f"Hook:\n{hook}",
            f"Caption:\n{caption}",
            f"Visual brief:\n{visual_brief}",
            source_attribution,
        ]
    )
    return DraftResult(
        summary=summary,
        hook=hook,
        caption=caption,
        hashtags=hashtags,
        category_label=category_label,
        visual_brief=visual_brief,
        source_attribution=source_attribution,
        quality_checks=quality_checks,
        editable_text=editable_text,
    )


def _make_hook(title: str, category_label: str, country: str) -> str:
    place = "Turkiye'den" if str(country).upper() == "TR" else "Dunyadan"
    cleaned = title.rstrip(". ")
    return f"{place} dikkat cekici bir {category_label.lower()} gelismesi: {cleaned}"


def _hashtags(category: str, country: str, language: str) -> list[str]:
    base = ["#iyiHaber", "#umutDegilKanit", "#cozumOdakli"]
    category_tags = {
        "science": "#bilim",
        "environment": "#cevre",
        "civic": "#siviltoplum",
        "education": "#egitim",
        "health": "#saglik",
        "solutions": "#cozum",
        "public_good": "#kamusalfayda",
    }
    if category in category_tags:
        base.append(category_tags[category])
    if str(country).upper() == "TR":
        base.append("#Turkiye")
    elif str(language).lower() == "en":
        base.append("#goodNews")
    return base[:6]


def _visual_brief(title: str, category_label: str, source_name: str) -> str:
    return (
        "Create a clean Instagram post visual with a calm editorial style. "
        f"Theme: {category_label}. Main idea: {title}. "
        f"Include small source attribution to {source_name}. Avoid sensational or cheesy imagery."
    )
