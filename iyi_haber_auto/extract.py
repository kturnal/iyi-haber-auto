from __future__ import annotations

from html.parser import HTMLParser

from .text import compact_excerpt, normalize_text


class ArticleHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.skip_depth = 0
        self.title_parts: list[str] = []
        self.h1_parts: list[str] = []
        self.meta_description = ""
        self.body_parts: list[str] = []
        self._current_tag = ""
        self._inside_article = False
        self._article_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_dict = {key.lower(): value or "" for key, value in attrs}
        tag = tag.lower()
        if tag in {"script", "style", "noscript", "svg", "nav", "footer", "header", "aside"}:
            self.skip_depth += 1
            return
        if tag == "meta":
            name = attrs_dict.get("name", "").lower()
            prop = attrs_dict.get("property", "").lower()
            if name == "description" or prop == "og:description":
                self.meta_description = normalize_text(attrs_dict.get("content", ""))
        if tag == "article":
            self._inside_article = True
            self._article_depth += 1
        self._current_tag = tag

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if self.skip_depth and tag in {"script", "style", "noscript", "svg", "nav", "footer", "header", "aside"}:
            self.skip_depth -= 1
            return
        if tag == "article" and self._article_depth:
            self._article_depth -= 1
            self._inside_article = self._article_depth > 0
        self._current_tag = ""

    def handle_data(self, data: str) -> None:
        if self.skip_depth:
            return
        text = normalize_text(data)
        if not text:
            return
        if self._current_tag == "title":
            self.title_parts.append(text)
        elif self._current_tag == "h1":
            self.h1_parts.append(text)
        elif self._current_tag in {"p", "li"}:
            self.body_parts.append(text)
        elif self._inside_article and len(text) > 80:
            self.body_parts.append(text)


def extract_article_from_html(html: str) -> dict[str, str]:
    parser = ArticleHTMLParser()
    parser.feed(html)
    title = normalize_text(" ".join(parser.h1_parts) or " ".join(parser.title_parts))
    body = normalize_text(" ".join(_dedupe_parts(parser.body_parts)))
    summary = parser.meta_description or compact_excerpt(body, 240)
    return {
        "title": title,
        "summary": summary,
        "body": body,
    }


def _dedupe_parts(parts: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for part in parts:
        normalized = normalize_text(part)
        key = normalized.casefold()
        if len(normalized) < 25 or key in seen:
            continue
        seen.add(key)
        result.append(normalized)
    return result
