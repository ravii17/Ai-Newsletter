from __future__ import annotations

import argparse
import json
import sys

from .runner import run_newsletter_agent


def main(argv: list[str] | None = None) -> int:
    try:
        # Avoid UnicodeEncodeError on Windows terminals.
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    p = argparse.ArgumentParser(description="Run the autonomous Newsletter Agent")
    p.add_argument("--goal", required=True, help="Plain English goal for the agent")
    p.add_argument("--mode", choices=["autonomous", "hitl"], default="autonomous")
    p.add_argument(
        "--select",
        nargs="*",
        default=None,
        help="(HITL continuation) list of URLs selected by human",
    )
    args = p.parse_args(argv)

    result = run_newsletter_agent(args.goal, mode=args.mode, selected_urls=args.select)

    # Simulated send: print subject + first lines of body
    if result.get("status") == "needs_human_selection":
        if result.get("plan"):
            print("\n=== Plan ===\n")
            print(result["plan"])
        if result.get("tool_log"):
            print("\n=== Tool Use (log) ===\n")
            for t in result["tool_log"]:
                print("-", t)
        print("HITL: Please pick 5-7 items (URLs) and rerun with --select ...\n")
        for i, c in enumerate(result["candidates"], 1):
            print(f"{i}. {c['title']}\n   {c['url']}\n   ({c['source']})\n")
        return 0

    print("\n=== Simulated Send ===")
    if result.get("plan"):
        print("\n=== Plan ===\n")
        print(result["plan"])
    if result.get("tool_log"):
        print("\n=== Tool Use (log) ===\n")
        for t in result["tool_log"]:
            print("-", t)
    print("Subject:", result["subject"])
    print("\n--- Markdown Body (preview) ---\n")
    print(result["markdown"][:2000] + ("\n\n... (truncated) ..." if len(result["markdown"]) > 2000 else ""))
    print("\nSaved:", json.dumps(result["saved"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

