"""Retrieval eval: does search() put the right pages in its top results?

For each question in eval/questions.json:
  1. search(question): the same single search plain RAG makes; no chat model
  2. label each result the way citations do, e.g. "SR-16 p49" or "MIDIHub clock"
  3. check each "need" (a fact the answer needs, met by any of its listed pages)

Scores, per question and per kind:
  hit@k     at least one need met in the top k
  recall@k  share of needs met (below 100% when a cross-device question
            finds one manual and not the other)

The gold pages may be incomplete: a page that answers the question but isn't
listed counts as a miss. So scores are a lower bound. When a miss shows up,
read what came back, and add any page that does answer it to questions.json.

Run:
  .venv/bin/python eval.py          # top 5, as plain RAG uses
  .venv/bin/python eval.py -k 10
"""
import argparse
import json
from pathlib import Path

from citation import location
from search import search

QUESTIONS_FILE = Path(__file__).parent / "eval" / "questions.json"


def evaluate(q, k):
    """Search for one question and score the results against its needs."""
    labels = [f"{r['device']} {location(r)}" for r in search(q["question"], k=k)]
    # For each need, the rank (1-based) of the first result that meets it, or None.
    ranks = [
        next((i for i, label in enumerate(labels, 1) if label in need), None)
        for need in q["needs"]
    ]
    met = sum(r is not None for r in ranks)
    return {"labels": labels, "ranks": ranks, "hit": met > 0, "recall": met / len(ranks)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Score search() against the eval questions.")
    parser.add_argument("-k", type=int, default=5, help="how many results count")
    args = parser.parse_args()

    questions = json.loads(QUESTIONS_FILE.read_text())
    by_kind = {}  # kind -> list of results

    for q in questions:
        r = evaluate(q, args.k)
        by_kind.setdefault(q["kind"], []).append(r)  # setdefault: like Hash#fetch with a default that's also stored
        mark = "ok  " if r["recall"] == 1 else ("part" if r["hit"] else "MISS")
        ranks = ", ".join("-" if x is None else str(x) for x in r["ranks"])
        print(f"{mark}  {q['kind']:8}  {q['id']:26}  rank of each need: {ranks}")
        if r["recall"] < 1:
            print(f"      got: {', '.join(r['labels'])}")

    print(f"\n{'kind':10} {'n':>2}  hit@{args.k}  recall@{args.k}")
    everything = []
    for kind, rs in by_kind.items():
        everything += rs
        hit = sum(r["hit"] for r in rs) / len(rs)
        recall = sum(r["recall"] for r in rs) / len(rs)
        print(f"{kind:10} {len(rs):2}  {hit:5.0%}  {recall:8.0%}")
    hit = sum(r["hit"] for r in everything) / len(everything)
    recall = sum(r["recall"] for r in everything) / len(everything)
    print(f"{'all':10} {len(everything):2}  {hit:5.0%}  {recall:8.0%}")
