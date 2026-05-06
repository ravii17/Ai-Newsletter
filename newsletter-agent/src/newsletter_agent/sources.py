from __future__ import annotations

import datetime as dt
import json
from typing import Iterable, List

import feedparser
import requests

from .types import NewsItem


def _now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def fetch_rss(feed_url: str, source: str, limit: int = 10) -> List[NewsItem]:
    parsed = feedparser.parse(feed_url)
    items: List[NewsItem] = []
    for e in (parsed.entries or [])[:limit]:
        title = (getattr(e, "title", "") or "").strip()
        url = (getattr(e, "link", "") or "").strip()
        published = (getattr(e, "published", None) or getattr(e, "updated", None) or None)
        snippet = (getattr(e, "summary", None) or getattr(e, "description", None) or None)
        if not title or not url:
            continue
        items.append(NewsItem(title=title, url=url, source=source, published=published, snippet=snippet))
    return items


def fetch_hn_algolia(query: str, tags: str = "story", limit: int = 10) -> List[NewsItem]:
    """
    Public API (no key): https://hn.algolia.com/api
    """
    url = "https://hn.algolia.com/api/v1/search"
    params = {
        "query": query,
        "tags": tags,
        "hitsPerPage": limit,
        "restrictSearchableAttributes": "title",
    }
    r = requests.get(url, params=params, timeout=20)
    r.raise_for_status()
    data = r.json()
    items: List[NewsItem] = []
    for h in data.get("hits", [])[:limit]:
        title = (h.get("title") or "").strip()
        story_url = (h.get("url") or "").strip()
        if not story_url:
            # Fallback to HN item.
            object_id = h.get("objectID")
            if object_id:
                story_url = f"https://news.ycombinator.com/item?id={object_id}"
        created_at = h.get("created_at")
        if title and story_url:
            items.append(NewsItem(title=title, url=story_url, source="Hacker News", published=created_at))
    return items


def default_ai_agent_sources() -> List[NewsItem]:
    """
    Curated *public* sources that usually contain agent-related updates.
    """
    items: List[NewsItem] = []

    # RSS sources (no auth).
    rss = [
        ("https://openai.com/blog/rss.xml", "OpenAI Blog"),
        ("https://www.anthropic.com/news/rss.xml", "Anthropic News"),
        ("https://blog.google/technology/ai/rss/", "Google AI Blog"),
        ("https://www.deeplearning.ai/the-batch/rss/", "DeepLearning.AI - The Batch"),
        ("https://www.technologyreview.com/feed/", "MIT Technology Review"),
    ]
    for feed_url, source in rss:
        try:
            items.extend(fetch_rss(feed_url, source=source, limit=8))
        except Exception:
            # Best-effort; skip flaky feeds.
            continue

    # HN search for "agent" + "AI agents" in recent posts.
    for q in ["AI agents", "agentic", "autonomous agent", "LangGraph", "LangChain agents", "MCP"]:
        try:
            items.extend(fetch_hn_algolia(q, limit=6))
        except Exception:
            continue

    return items


def dedupe_items(items: Iterable[NewsItem]) -> List[NewsItem]:
    seen = set()
    out: List[NewsItem] = []
    for it in items:
        key = it.url.strip().lower()
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(it)
    return out

