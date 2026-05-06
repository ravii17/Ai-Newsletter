from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import List

from jinja2 import Template
from markdown import markdown as md_to_html


@dataclass
class RenderedNewsletter:
    subject: str
    markdown: str
    html: str


NEWSLETTER_MD_TEMPLATE = """\
# Weekly AI Agents Newsletter

**Edition:** {{ edition_date }}

Hi! Here are this week's most relevant updates in AI agents and agentic workflows.

{% for a in articles %}
## {{ loop.index }}. {{ a.title }}

- **Source:** {{ a.source }}
- **Link:** {{ a.url }}
- **Why it matters:** {{ a.summary }}
{% endfor %}

---

If you'd like fewer engineering details and more product implications, reply with: **"more product"**.
"""


def render_newsletter_markdown(articles: List[dict]) -> RenderedNewsletter:
    edition_date = dt.datetime.now().strftime("%Y-%m-%d")
    subject = f"Weekly AI Agents Newsletter - {edition_date}"
    md = Template(NEWSLETTER_MD_TEMPLATE).render(edition_date=edition_date, articles=articles)
    html_body = md_to_html(md, output_format="html5")
    # Wrap in minimal email-friendly HTML.
    html = f"""<!doctype html>
<html>
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>{subject}</title>
    <style>
      body {{ font-family: Arial, sans-serif; line-height: 1.5; color: #111; }}
      a {{ color: #0b57d0; }}
      h1 {{ font-size: 22px; }}
      h2 {{ font-size: 18px; margin-top: 18px; }}
      hr {{ border: 0; border-top: 1px solid #ddd; margin: 18px 0; }}
    </style>
  </head>
  <body>
    {html_body}
  </body>
</html>"""
    return RenderedNewsletter(subject=subject, markdown=md, html=html)

