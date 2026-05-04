from __future__ import annotations

import email.utils
import ssl
import urllib.request
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

from .models import ArticleInput, SourceConfig
from .text import canonicalize_url, normalize_text, strip_html

USER_AGENT = "iyi-haber-auto/0.1 (+local editorial MVP)"


def fetch_text(url: str, timeout_seconds: int = 20) -> str:
    if url.startswith("file://"):
        return Path(url.removeprefix("file://")).read_text(encoding="utf-8")
    if "://" not in url:
        return Path(url).read_text(encoding="utf-8")

    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    context = ssl.create_default_context()
    with urllib.request.urlopen(request, timeout=timeout_seconds, context=context) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        return response.read().decode(charset, errors="replace")


def parse_feed(xml_text: str, source: SourceConfig) -> list[ArticleInput]:
    root = ET.fromstring(xml_text)
    root_name = _local_name(root.tag)
    if root_name == "rss" or root.find("./channel") is not None:
        return _parse_rss(root, source)
    if root_name == "feed":
        return _parse_atom(root, source)
    raise ValueError("Unsupported feed format")


def _parse_rss(root: ET.Element, source: SourceConfig) -> list[ArticleInput]:
    channel = root.find("./channel")
    if channel is None:
        channel = root
    items = channel.findall("./item")
    articles: list[ArticleInput] = []
    for item in items:
        link = _child_text(item, "link") or _child_text(item, "guid")
        title = _child_text(item, "title")
        if not link or not title:
            continue
        summary = _child_text(item, "description")
        content = _child_text(item, "encoded") or _child_text(item, "content")
        published_at = parse_datetime(_child_text(item, "pubDate") or _child_text(item, "date"))
        canonical = canonicalize_url(urljoin(source.homepage_url, link))
        articles.append(
            ArticleInput(
                source=source,
                original_url=urljoin(source.homepage_url, link),
                canonical_url=canonical,
                title=normalize_text(title),
                summary=strip_html(summary),
                body=strip_html(content),
                published_at=published_at,
                raw_metadata={"feed_type": "rss", "guid": _child_text(item, "guid")},
            )
        )
    return articles


def _parse_atom(root: ET.Element, source: SourceConfig) -> list[ArticleInput]:
    articles: list[ArticleInput] = []
    for entry in _children(root, "entry"):
        link = _atom_link(entry)
        title = _child_text(entry, "title")
        if not link or not title:
            continue
        summary = _child_text(entry, "summary")
        content = _child_text(entry, "content")
        published_at = parse_datetime(_child_text(entry, "published") or _child_text(entry, "updated"))
        canonical = canonicalize_url(urljoin(source.homepage_url, link))
        articles.append(
            ArticleInput(
                source=source,
                original_url=urljoin(source.homepage_url, link),
                canonical_url=canonical,
                title=normalize_text(title),
                summary=strip_html(summary),
                body=strip_html(content),
                published_at=published_at,
                raw_metadata={"feed_type": "atom", "id": _child_text(entry, "id")},
            )
        )
    return articles


def parse_datetime(value: str | None) -> str | None:
    if not value:
        return None
    value = normalize_text(value)
    try:
        parsed = email.utils.parsedate_to_datetime(value)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=UTC)
        return parsed.astimezone(UTC).replace(microsecond=0).isoformat()
    except (TypeError, ValueError):
        pass

    for candidate in (value, value.replace("Z", "+00:00")):
        try:
            parsed = datetime.fromisoformat(candidate)
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=UTC)
            return parsed.astimezone(UTC).replace(microsecond=0).isoformat()
        except ValueError:
            continue
    return None


def _child_text(element: ET.Element, local_name: str) -> str:
    for child in list(element):
        if _local_name(child.tag) == local_name:
            return normalize_text(child.text or "")
    return ""


def _children(element: ET.Element, local_name: str) -> list[ET.Element]:
    return [child for child in list(element) if _local_name(child.tag) == local_name]


def _atom_link(entry: ET.Element) -> str:
    fallback = ""
    for child in list(entry):
        if _local_name(child.tag) != "link":
            continue
        href = child.attrib.get("href", "")
        rel = child.attrib.get("rel", "alternate")
        if href and rel == "alternate":
            return href
        if href and not fallback:
            fallback = href
    return fallback


def _local_name(tag: str) -> str:
    if "}" in tag:
        return tag.rsplit("}", 1)[1]
    return tag


def article_to_dict(article: ArticleInput) -> dict[str, Any]:
    return {
        "source_id": article.source.id,
        "original_url": article.original_url,
        "canonical_url": article.canonical_url,
        "title": article.title,
        "summary": article.summary,
        "body": article.body,
        "published_at": article.published_at,
        "raw_metadata": article.raw_metadata,
    }
