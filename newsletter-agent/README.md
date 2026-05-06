# Newsletter Agent (Mini Autonomous AI Agent)

This project implements a small **autonomous “Newsletter Agent”** using **LangGraph**.

Given a goal like:

> "Create a weekly newsletter on latest AI agent news and send it to our subscribers."

…the agent will autonomously:

- Plan what to do
- Research latest AI agent news (public sources: RSS + Hacker News Algolia search)
- Summarize the top 5–7 items
- Generate a clean newsletter (Markdown + HTML)
- Self-critique and improve the newsletter
- Simulate sending (saves files to `outputs/` and prints subject/body)

It supports two modes:

- **Fully Autonomous**: runs end-to-end without stopping.
- **Human-in-the-Loop**: pauses after research and shows proposed items, then continues.

## Setup

```bash
cd "E:\Project\Intership Assignment\newsletter-agent"
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pip install -e .
```

### LLM configuration (optional but recommended)

By default the agent will try to use OpenAI if `OPENAI_API_KEY` is set.
If no API key is configured, it falls back to a lightweight local summarizer so you can still run the demo.

Copy `.env.example` to `.env`:

```bash
copy .env.example .env
OPENAI_API_KEY=...
OPENAI_MODEL=gpt-4o-mini
```

## Run (CLI)

```bash
python -m newsletter_agent.cli --goal "Create a weekly newsletter on latest AI agent news and send it to our subscribers." --mode autonomous
```

Human-in-the-loop:

```bash
python -m newsletter_agent.cli --goal "Create a weekly newsletter on latest AI agent news and send it to our subscribers." --mode hitl
```

## Run (UI)

```bash
streamlit run app.py
```

## Output

Generated files are saved to:

- `outputs/newsletter_<timestamp>.md`
- `outputs/newsletter_<timestamp>.html`

