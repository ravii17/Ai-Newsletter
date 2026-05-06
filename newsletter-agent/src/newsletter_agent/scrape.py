from __future__ import annotations

import re
from typing import Optional

import requests
from bs4 import BeautifulSoup


def _clean_text(s: str) -> str:
    s = re.sub(r"\s+", " ", s or "").strip()
    return s


def fetch_page_text(url: str, timeout_s: int = 20, max_chars: int = 9000) -> str:
    """
    Best-effort page text extraction.
    """
    headers = {
        "User-Agent": "NewsletterAgent/1.0 (educational; +https://example.invalid)",
        "Accept": "text/html,application/xhtml+xml",
    }
    r = requests.get(url, headers=headers, timeout=timeout_s)
    r.raise_for_status()
    html = r.text
    soup = BeautifulSoup(html, "html.parser")

    for tag in soup(["script", "style", "noscript", "svg"]):
        tag.extract()

    # Prefer content-bearing containers to avoid nav/footer noise.
    if "news.ycombinator.com" in url:
        title = soup.select_one(".titleline a")
        comm = soup.select_one(".commtext")
        parts = []
        if title:
            parts.append(title.get_text(" ", strip=True))
        if comm:
            parts.append(comm.get_text(" ", strip=True))
        text = _clean_text(" ".join(parts)) if parts else _clean_text(soup.get_text(" "))
    else:
        container = soup.find("article") or soup.find("main") or soup.find(id="content")
        if container is None:
            container = soup.find("body") or soup
        text = _clean_text(container.get_text(" "))

    # If extraction is too short, fall back to meta description.
    if len(text) < 200:
        meta = soup.find("meta", attrs={"name": "description"}) or soup.find("meta", property="og:description")
        if meta and meta.get("content"):
            text = _clean_text(meta["content"])

    if len(text) > max_chars:
        text = text[:max_chars] + "…"
    return text


def safe_fetch_page_text(url: str) -> Optional[str]:
    try:
        return fetch_page_text(url)
    except Exception:
        return None

