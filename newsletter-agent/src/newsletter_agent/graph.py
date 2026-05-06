from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from langgraph.graph import END, StateGraph

from .llm import generate_text
from .render import RenderedNewsletter, render_newsletter_markdown
from .scrape import safe_fetch_page_text
from .sources import default_ai_agent_sources, dedupe_items
from .types import Mode, NewsItem


@dataclass
class AgentState:
    goal: str
    mode: Mode = "autonomous"

    plan: Optional[str] = None
    raw_items: List[NewsItem] = field(default_factory=list)
    shortlisted: List[NewsItem] = field(default_factory=list)
    article_summaries: List[Dict[str, Any]] = field(default_factory=list)

    newsletter: Optional[RenderedNewsletter] = None
    critique: Optional[str] = None
    tool_log: List[str] = field(default_factory=list)


def _node_plan(state: AgentState) -> AgentState:
    state.tool_log.append("plan: generate plan (LLM)")
    prompt = f"""You are a newsletter-producing agent.
Goal: {state.goal}

Create a short multi-step plan with sections: Planning, Research, Writing, Review, Output.
Keep it concise and actionable.
"""
    state.plan = generate_text(prompt).text.strip()
    return state


def _node_research(state: AgentState) -> AgentState:
    state.tool_log.append("research: fetch RSS + HN Algolia (public APIs)")
    items = default_ai_agent_sources()
    items = dedupe_items(items)
    state.raw_items = items
    return state


def _node_shortlist(state: AgentState) -> AgentState:
    state.tool_log.append("shortlist: rank and pick top items (heuristic)")
    # Heuristic: prefer items with agent-ish keywords, then take top N.
    keywords = [
        "agent",
        "agentic",
        "autonomous",
        "tool",
        "workflow",
        "langgraph",
        "langchain",
        "mcp",
        "multi-agent",
    ]
    scored = []
    for it in state.raw_items:
        title = it.title.lower()
        score = sum(1 for k in keywords if k in title)
        scored.append((score, it))
    scored.sort(key=lambda x: x[0], reverse=True)
    # Keep a little extra for variety.
    state.shortlisted = [it for _, it in scored[:10]]
    return state


def _node_hitl_gate(state: AgentState) -> AgentState:
    # In HITL mode, we stop after shortlisting to let a human approve in UI/CLI.
    return state


def _node_summarize(state: AgentState) -> AgentState:
    state.tool_log.append("summarize: scrape pages + summarize (LLM/fallback)")
    summaries: List[Dict[str, Any]] = []
    for it in state.shortlisted[:7]:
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
            summary = f"{it.title} (from {it.source}). Worth a quick skim for agent-related updates or tooling context."
        summaries.append(
            {
                "title": it.title,
                "url": it.url,
                "source": it.source,
                "published": it.published,
                "summary": summary,
            }
        )
    state.article_summaries = summaries
    return state


def _node_write(state: AgentState) -> AgentState:
    state.tool_log.append("write: render newsletter (Markdown+HTML)")
    state.newsletter = render_newsletter_markdown(state.article_summaries[:7])
    return state


def _node_critique(state: AgentState) -> AgentState:
    state.tool_log.append("review: self-critique and rewrite (LLM/fallback)")
    assert state.newsletter is not None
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
{state.newsletter.markdown}
"""
    out = generate_text(prompt).text.strip()
    state.critique = out
    # Try to extract improved markdown after a divider; best-effort.
    improved = out
    for marker in ["Improved version:", "Improved Newsletter:", "Markdown:", "## Improved"]:
        if marker in out:
            improved = out.split(marker, 1)[-1].strip()
            break
    # Re-render HTML from improved markdown.
    # Keep subject stable.
    subject = state.newsletter.subject
    from markdown import markdown as md_to_html

    html_body = md_to_html(improved, output_format="html5")
    state.newsletter = RenderedNewsletter(
        subject=subject,
        markdown=improved,
        html=state.newsletter.html.split("<body>", 1)[0]
        + "<body>\n"
        + html_body
        + "\n  </body>\n</html>",
    )
    return state


def build_graph() -> Any:
    g = StateGraph(AgentState)
    g.add_node("plan", _node_plan)
    g.add_node("research", _node_research)
    g.add_node("shortlist", _node_shortlist)
    g.add_node("hitl_gate", _node_hitl_gate)
    g.add_node("summarize", _node_summarize)
    g.add_node("write", _node_write)
    g.add_node("critique", _node_critique)

    g.set_entry_point("plan")
    g.add_edge("plan", "research")
    g.add_edge("research", "shortlist")

    def route_after_shortlist(state: AgentState) -> str:
        return "hitl_gate" if state.mode == "hitl" else "summarize"

    g.add_conditional_edges("shortlist", route_after_shortlist, {"hitl_gate": "hitl_gate", "summarize": "summarize"})
    g.add_edge("hitl_gate", END)
    g.add_edge("summarize", "write")
    g.add_edge("write", "critique")
    g.add_edge("critique", END)

    return g.compile()

