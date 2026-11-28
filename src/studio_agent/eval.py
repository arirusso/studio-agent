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

With --agent, the agent answers each question instead (chat calls, so it
costs money and varies between runs). A need counts as met if any of the
agent's searches returned one of its pages; its "rank" is the number of the
search that first did.

Run (the questions file describes one studio, so it's an argument):
  studio-agent eval eval/questions.json                        # top 5, as plain RAG uses
  studio-agent eval eval/questions.json -k 10
  studio-agent eval eval/questions.json --agent --kind cross   # the agent, cross-device questions only
"""
import json
from pathlib import Path

from studio_agent.ask_agentic import ask_agentic
from studio_agent.citation import location
from studio_agent.search import search



def evaluate(q, k):
    """Search for one question and score the results against its needs."""
    labels = [f"{r['device']} {location(r)}" for r in search(q["question"], k=k)]
    # For each need, the rank (1-based) of the first result that meets it, or None.
    ranks = [
        next((i for i, label in enumerate(labels, 1) if label in need), None)
        for need in q["needs"]
    ]
    met = sum(r is not None for r in ranks)
    return {"labels": labels, "ranks": ranks, "hit": met > 0, "recall": met / len(ranks), "cost": 0}


def evaluate_agent(q):
    """Let the agent answer one question and score every search it made."""
    result = ask_agentic(q["question"])
    searches = [[f"{c['device']} {location(c)}" for c in s["results"]] for s in result["searches"]]
    # For each need, the number (1-based) of the first search that met it, or None.
    ranks = [
        next((i for i, labels in enumerate(searches, 1) if any(l in need for l in labels)), None)
        for need in q["needs"]
    ]
    met = sum(r is not None for r in ranks)
    labels = sorted({l for labels in searches for l in labels})  # every distinct page it saw
    return {"labels": labels, "ranks": ranks, "hit": met > 0, "recall": met / len(ranks),
            "cost": result["cost"], "searches": len(searches)}


def run(questions_file, k=5, agent=False, kind=None):
    """Score every question in questions_file (or only those of one kind) and print a report."""
    questions = json.loads(Path(questions_file).read_text())
    if kind:
        questions = [q for q in questions if q["kind"] == kind]
    unit = "search number" if agent else "rank"
    by_kind = {}  # kind -> list of results

    for q in questions:
        r = evaluate_agent(q) if agent else evaluate(q, k)
        by_kind.setdefault(q["kind"], []).append(r)  # setdefault: like Hash#fetch with a default that's also stored
        mark = "ok  " if r["recall"] == 1 else ("part" if r["hit"] else "MISS")
        ranks = ", ".join("-" if x is None else str(x) for x in r["ranks"])
        extra = f"  ({r['searches']} searches, ${r['cost']:.4f})" if agent else ""
        print(f"{mark}  {q['kind']:8}  {q['id']:26}  {unit} of each need: {ranks}{extra}")
        if r["recall"] < 1:
            print(f"      got: {', '.join(r['labels'])}")

    print(f"\n{'agent' if agent else f'plain search, top {k}'}")
    print(f"{'kind':10} {'n':>2}    hit  recall")
    everything = []
    for kind, rs in by_kind.items():
        everything += rs
        hit = sum(r["hit"] for r in rs) / len(rs)
        recall = sum(r["recall"] for r in rs) / len(rs)
        print(f"{kind:10} {len(rs):2}  {hit:5.0%}  {recall:6.0%}")
    hit = sum(r["hit"] for r in everything) / len(everything)
    recall = sum(r["recall"] for r in everything) / len(everything)
    print(f"{'all':10} {len(everything):2}  {hit:5.0%}  {recall:6.0%}")
    if agent:
        print(f"total cost about ${sum(r['cost'] for r in everything):.4f}")
