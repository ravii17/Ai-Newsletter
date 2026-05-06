from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Optional


@dataclass
class LLMResult:
    text: str
    model: str
    used_llm: bool


def _extract_section(text: str, marker: str) -> str:
    if marker not in text:
        return text
    return text.split(marker, 1)[-1].strip()


def _simple_summarize(text: str, max_sentences: int = 3) -> str:
    """
    Lightweight fallback summarizer.
    If the prompt contains a "Content:" block, summarize that content instead of the instruction text.
    """
    text = _extract_section(text, "\nContent:\n")
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return ""
    sentences = re.split(r"(?<=[.!?])\s+", text)
    kept = []
    for s in sentences:
        s = s.strip()
        if len(s) < 40:
            continue
        kept.append(s)
        if len(kept) >= max_sentences:
            break
    return " ".join(kept) if kept else (text[:400] + ("…" if len(text) > 400 else ""))


def generate_text(prompt: str) -> LLMResult:
    """
    Best-effort LLM wrapper:
    - Uses OpenAI via langchain-openai when OPENAI_API_KEY is present
    - Otherwise returns a deterministic fallback “summary-like” output
    """
    api_key = os.getenv("OPENAI_API_KEY")
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    if api_key:
        try:
            from langchain_openai import ChatOpenAI

            llm = ChatOpenAI(model=model, temperature=0.2)
            msg = llm.invoke(prompt)
            return LLMResult(text=str(getattr(msg, "content", msg)), model=model, used_llm=True)
        except Exception as e:
            # If LLM call fails, fall back so the agent still completes.
            fallback = _simple_summarize(prompt, max_sentences=4)
            return LLMResult(
                text=fallback + f"\n\n(LLM unavailable; fell back to heuristic summarizer: {type(e).__name__})",
                model="fallback",
                used_llm=False,
            )

    # No key: use fallback with a couple task-aware heuristics.
    if "critical newsletter editor" in prompt.lower() and "Newsletter Markdown:" in prompt:
        md = _extract_section(prompt, "\nNewsletter Markdown:\n").strip()
        critique = "- Clarity: Keep intros short and scannable.\n- Consistency: Ensure each item has a concrete “why it matters”.\n- Tone: Avoid hype; state specifics.\n"
        return LLMResult(
            text=f"{critique}\n\nImproved version:\n\n{md}",
            model="fallback",
            used_llm=False,
        )

    return LLMResult(text=_simple_summarize(prompt, max_sentences=4), model="fallback", used_llm=False)

