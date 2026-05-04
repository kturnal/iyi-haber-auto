from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .models import SourceConfig


@dataclass(frozen=True)
class Settings:
    database_path: Path
    source_config_path: Path
    admin_token: str
    ai_provider: str
    top_candidates: int
    limit_per_source: int
    request_timeout_seconds: int


def load_dotenv(path: str | Path = ".env") -> None:
    env_path = Path(path)
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


def get_settings(env_path: str | Path = ".env") -> Settings:
    load_dotenv(env_path)
    return Settings(
        database_path=Path(os.getenv("IYI_HABER_DATABASE_PATH", "data/iyi_haber.sqlite3")),
        source_config_path=Path(os.getenv("IYI_HABER_SOURCE_CONFIG", "config/sources.json")),
        admin_token=os.getenv("IYI_HABER_ADMIN_TOKEN", ""),
        ai_provider=os.getenv("IYI_HABER_AI_PROVIDER", "heuristic"),
        top_candidates=int(os.getenv("IYI_HABER_TOP_CANDIDATES", "15")),
        limit_per_source=int(os.getenv("IYI_HABER_LIMIT_PER_SOURCE", "25")),
        request_timeout_seconds=int(os.getenv("IYI_HABER_REQUEST_TIMEOUT_SECONDS", "20")),
    )


def load_sources(path: str | Path) -> list[SourceConfig]:
    source_path = Path(path)
    raw = json.loads(source_path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError(f"{source_path} must contain a JSON array of sources")

    sources: list[SourceConfig] = []
    seen_ids: set[str] = set()
    for item in raw:
        if not isinstance(item, dict):
            raise ValueError("Each source entry must be an object")
        source = _source_from_dict(item)
        if source.id in seen_ids:
            raise ValueError(f"Duplicate source id: {source.id}")
        seen_ids.add(source.id)
        sources.append(source)
    return sources


def _source_from_dict(item: dict[str, Any]) -> SourceConfig:
    required = [
        "id",
        "name",
        "country",
        "language",
        "category",
        "feed_url",
        "homepage_url",
        "credibility_notes",
    ]
    missing = [key for key in required if not item.get(key)]
    if missing:
        raise ValueError(f"Source {item.get('id', '<unknown>')} is missing: {', '.join(missing)}")
    return SourceConfig(
        id=str(item["id"]),
        name=str(item["name"]),
        country=str(item["country"]).upper(),
        language=str(item["language"]).lower(),
        category=str(item["category"]).lower(),
        feed_url=str(item["feed_url"]),
        homepage_url=str(item["homepage_url"]),
        credibility_notes=str(item["credibility_notes"]),
        extraction_strategy=str(item.get("extraction_strategy", "rss_then_html")),
        enabled=bool(item.get("enabled", True)),
        priority=int(item.get("priority", 50)),
    )
