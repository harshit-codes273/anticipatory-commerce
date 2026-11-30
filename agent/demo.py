"""Interactive word-by-word demo for our Anticipatory Commerce agent.

Usage:
    python agent/demo.py
    python agent/demo.py "black running shoes size nine under two thousand"
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from agent import Agent
from evaluate import Tools
from search import load_catalogue


def main():
    if len(sys.argv) > 1:
        text = " ".join(sys.argv[1:])
    else:
        text = input("Enter shopping request: ").strip()

    if not text:
        print("No request entered.")
        return

    words = text.split()
    tools = Tools()
    agent = Agent(tools)
    agent.start("demo-0001")

    catalogue_by_id = {p["product_id"]: p for p in load_catalogue()}

    print(f"\nRequest ({len(words)} words): {text}\n")
    print(f"{'#':>2}  {'Word':<15} {'Action':<14} {'Conf':>4}  {'Searches':>8}  Parsed Filters")
    print("-" * 90)

    committed = None
    for i, word in enumerate(words, 1):
        out = agent.observe(word) or {}
        filters = out.get("filters") or {}
        active = {k: v for k, v in filters.items() if v is not None}
        conf = out.get("confidence", 0.0)
        if out.get("commit"):
            committed = out["commit"]
            action = f"COMMIT {committed}"
        else:
            action = "WAIT"
        print(f"{i:>2}  {word:<15} {action:<14} {conf:>4.2f}  {tools.searches:>8}  {active}")

    final_id = agent.finish() or committed
    print("-" * 90)
    print(f"Status           : {agent.status}")
    print(f"Total searches   : {tools.searches}")
    if agent.typo_fixes:
        fixes_str = ", ".join(f"{src} -> {dst}" for src, dst in agent.typo_fixes)
        print(f"Typo corrections : {fixes_str}")
    if agent.unknown_constraints:
        print(f"Unrecognized     : {', '.join(agent.unknown_constraints)}")

    if agent.status == "not understood":
        print(f"Reason           : {agent.no_match_reason}")
    elif agent.status == "no exact match":
        print(f"Reason           : {agent.no_match_reason}")
        if agent.alternatives:
            print("Closest alternatives (not auto-selected):")
            for idx, alt in enumerate(agent.alternatives, 1):
                p = alt["product"]
                diffs = ", ".join(alt["diffs"])
                print(
                    f"  {idx}. {p['product_id']} | {p['title']} | {p['brand']} | {p['colour']} | "
                    f"size {p['size'] or 'N/A'} | Rs. {p['price']}  [{diffs}]"
                )
        else:
            print("No reasonable alternatives found in this category. Which filter would you like to change?")
    elif agent.status == "several matches":
        print(f"Follow-up        : {agent.follow_up_question}")
        if final_id in catalogue_by_id:
            p = catalogue_by_id[final_id]
            print(
                f"Top match so far : {final_id} | {p['title']} | {p['brand']} | {p['colour']} | "
                f"size {p['size'] or 'N/A'} | Rs. {p['price']}"
            )
    else:
        print(f"Final product_id : {final_id}")
        if final_id in catalogue_by_id:
            p = catalogue_by_id[final_id]
            print(
                f"Product details  : {p['title']} | {p['brand']} | {p['colour']} | "
                f"size {p['size'] or 'N/A'} | Rs. {p['price']}"
            )


if __name__ == "__main__":
    main()
