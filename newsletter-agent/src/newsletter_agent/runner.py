from __future__ import annotations

import datetime as dt
from dataclasses import asdict
from pathlib import Path
from typing import Dict, List, Optional

from .graph import build_graph
from .render import RenderedNewsletter, render_newsletter_markdown
from .scrape import safe_fetch_page_text
from .llm import generate_text
from .types import Mode, NewsItem


def _ts_slug() -> str:
    return dt.datetime.now().strftime("%Y%m%d_%H%M%S")


def _outputs_dir() -> Path:
    here = Path(__file__).resolve()
    proj = here.parents[2]  # .../newsletter-agent/src/newsletter_agent -> .../newsletter-agent
    out = proj / "outputs"
    out.mkdir(parents=True, exist_ok=True)
    return out


def _save_newsletter(nl: RenderedNewsletter) -> Dict[str, str]:
    out = _outputs_dir()
    slug = _ts_slug()
    md_path = out / f"newsletter_{slug}.md"
    html_path = out / f"newsletter_{slug}.html"
    md_path.write_text(nl.markdown, encoding="utf-8")
    html_path.write_text(nl.html, encoding="utf-8")
    return {"markdown_path": str(md_path), "html_path": str(html_path)}


def _summarize_items(shortlisted: List[NewsItem]) -> List[Dict]:
    summaries: List[Dict] = []
    for it in shortlisted[:7]:
        page_text = safe_fetch_page_text(it.url)
        context = page_text or it.snippet or f"(No page text available) Title: {it.title}"
        prompt = f"""Summarize this article for a weekly AI agents newsletter.
Return 2-3 sentences under 70 words. Focus on what's new and why it matters.

Title: {it.title}
Source: {it.source}
URL: {it.url}

Content:
{context}
"""
        summary = generate_text(prompt).text.strip()
        if not summary:
            summary = f"{it.title} (from {it.source}). Worth a skim for agent-related updates."
        summaries.append(
            {
                "title": it.title,
                "url": it.url,
                "source": it.source,
                "published": it.published,
                "summary": summary,
            }
        )
    return summaries


def _critique_and_improve(nl: RenderedNewsletter) -> RenderedNewsletter:
    prompt = f"""You are a critical newsletter editor.
Review the newsletter for:
- clarity, concision, correctness (no overclaims)
- consistent tone
- avoids repetition
- each item has a concrete "why it matters"

Return:
1) A short critique (bullets)
2) Then an improved version of the newsletter in Markdown, rewriting as needed.

Newsletter Markdown:
{nl.markdown}
"""
    out = generate_text(prompt).text.strip()
    improved = out
    for marker in ["Improved version:", "Improved Newsletter:", "Markdown:", "## Improved"]:
        if marker in out:
            improved = out.split(marker, 1)[-1].strip()
            break

    # Re-render HTML from improved markdown.
    from markdown import markdown as md_to_html

    html_body = md_to_html(improved, output_format="html5")
    html = nl.html.split("<body>", 1)[0] + "<body>\n" + html_body + "\n  </body>\n</html>"
    return RenderedNewsletter(subject=nl.subject, markdown=improved, html=html)


def run_newsletter_agent(
    goal: str,
    *,
    mode: Mode = "autonomous",
    selected_urls: Optional[List[str]] = None,
) -> Dict:
    """
    One-call end-to-end runner.

    - mode="autonomous": runs planning -> research -> writing -> review -> output
    - mode="hitl": if selected_urls is None, stops after research+shortlist and returns candidate items.
      If selected_urls is provided, continues using those items and finishes the newsletter.
    """
    app = build_graph()

    # First pass: plan/research/shortlist (and potentially full run if autonomous).
    state_in = {"goal": goal, "mode": mode}
    final_state = app.invoke(state_in)

    plan = final_state.get("plan")
    shortlisted: List[NewsItem] = final_state.get("shortlisted") or []
    newsletter: RenderedNewsletter | None = final_state.get("newsletter")
    tool_log = final_state.get("tool_log") or []

    # HITL: if graph stopped at shortlist, allow human to pick items and continue.
    if mode == "hitl" and selected_urls is None:
        return {
            "mode": mode,
            "goal": goal,
            "plan": plan,
            "status": "needs_human_selection",
            "candidates": [asdict(it) for it in shortlisted],
            "tool_log": tool_log,
        }

    # If HITL continuation, rebuild shortlisted from selection.
    if mode == "hitl" and selected_urls is not None:
        selected_set = {u.strip().lower() for u in selected_urls if u.strip()}
        if not selected_set:
            raise ValueError("selected_urls must contain at least one URL in HITL continuation.")
        chosen = [it for it in shortlisted if it.url.strip().lower() in selected_set]
        if not chosen:
            # If selection doesn't match shortlist, treat selected_urls as raw items with unknown titles.
            chosen = [NewsItem(title=u, url=u, source="Selected", published=None, snippet=None) for u in selected_urls]
        article_summaries = _summarize_items(chosen)
        newsletter = render_newsletter_markdown(article_summaries)
        newsletter = _critique_and_improve(newsletter)

    # Autonomous run already produced newsletter; ensure critique step ran.
    if newsletter is None:
        # This can happen if the graph ended early; build a minimal newsletter.
        article_summaries = final_state.get("article_summaries") or _summarize_items(shortlisted)
        newsletter = render_newsletter_markdown(article_summaries)
        newsletter = _critique_and_improve(newsletter)

    paths = _save_newsletter(newsletter)

    return {
        "mode": mode,
        "goal": goal,
        "plan": plan,
        "subject": newsletter.subject,
        "markdown": newsletter.markdown,
        "html": newsletter.html,
        "saved": paths,
        "status": "sent_simulated",
        "tool_log": tool_log,
    }

