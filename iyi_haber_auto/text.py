from __future__ import annotations

import hashlib
import html
import re
import unicodedata
from html.parser import HTMLParser
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

TRACKING_QUERY_PREFIXES = ("utm_",)
TRACKING_QUERY_KEYS = {
    "fbclid",
    "gclid",
    "mc_cid",
    "mc_eid",
    "igshid",
    "ref",
    "ref_src",
    "cmpid",
}


class _HTMLStripper(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        if data.strip():
            self.parts.append(data)

    def text(self) -> str:
        return normalize_text(" ".join(self.parts))


def strip_html(value: str) -> str:
    if not value:
        return ""
    parser = _HTMLStripper()
    parser.feed(html.unescape(value))
    return parser.text()


def normalize_text(value: str) -> str:
    value = html.unescape(value or "")
    value = unicodedata.normalize("NFKC", value)
    value = re.sub(r"\s+", " ", value)
    return value.strip()


def lowercase_for_match(value: str) -> str:
    return normalize_text(value).casefold()


def canonicalize_url(url: str) -> str:
    cleaned = normalize_text(url)
    if not cleaned:
        return ""
    parts = urlsplit(cleaned)
    scheme = (parts.scheme or "https").lower()
    netloc = parts.netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]
    path = re.sub(r"/{2,}", "/", parts.path or "/")
    if path != "/" and path.endswith("/"):
        path = path[:-1]

    query_items = []
    for key, value in parse_qsl(parts.query, keep_blank_values=False):
        key_lower = key.lower()
        if key_lower in TRACKING_QUERY_KEYS:
            continue
        if any(key_lower.startswith(prefix) for prefix in TRACKING_QUERY_PREFIXES):
            continue
        query_items.append((key, value))
    query = urlencode(sorted(query_items))
    return urlunsplit((scheme, netloc, path, query, ""))


def content_hash(*parts: str) -> str:
    normalized = "\n".join(normalize_text(part).casefold() for part in parts if part)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def token_set(value: str) -> set[str]:
    normalized = lowercase_for_match(value)
    tokens = re.findall(r"[\wçğıöşüÇĞİÖŞÜ]{3,}", normalized, flags=re.UNICODE)
    stopwords = {
        "the",
        "and",
        "for",
        "with",
        "from",
        "this",
        "that",
        "bir",
        "ile",
        "icin",
        "için",
        "olan",
        "daha",
        "sonra",
        "gibi",
        "yeni",
    }
    return {token for token in tokens if token not in stopwords}


def jaccard_similarity(left: str, right: str) -> float:
    left_tokens = token_set(left)
    right_tokens = token_set(right)
    if not left_tokens or not right_tokens:
        return 0.0
    return len(left_tokens & right_tokens) / len(left_tokens | right_tokens)


def compact_excerpt(value: str, max_chars: int = 280) -> str:
    text = normalize_text(value)
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 3].rsplit(" ", 1)[0] + "..."
