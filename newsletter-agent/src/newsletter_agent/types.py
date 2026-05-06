from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Optional


Mode = Literal["autonomous", "hitl"]


@dataclass
class NewsItem:
    title: str
    url: str
    source: str
    published: Optional[str] = None
    snippet: Optional[str] = None

