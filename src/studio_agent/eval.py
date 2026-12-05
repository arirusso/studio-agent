"""The eval: does search() put the right pages in its top results? With
--agent, are the agent's searches and answers right?

For each question in eval/questions.json:
  1. search(question): the same single search plain RAG makes; no chat model
  2. label each result the way citations do, e.g. "SR-16 p49" or "MIDIHub clock"
  3. check each "need" (a fact the answer needs, met by any of its listed pages)

Scores, per question and per kind:
  hit@k     at least one need met in the top k
  recall@k  share of needs met (below 100% when a cross-device question
            finds one manual and not the other)

A need may be ["connections"]: a fact from the connection list, not a manual.
Plain search can't look anything up, so it always misses one; that's true, and
such questions get their own kind ("wiring") so the other rows don't move.

The gold pages may be incomplete: a page that answers the question but isn't
listed counts as a miss. So scores are a lower bound. When a miss shows up,
read what came back, and add any page that does answer it to questions.json.

With --agent, the agent answers each question instead (chat calls, so it
costs money and varies between runs). A need counts as met if any of the
agent's searches returned one of its pages; its "rank" is the number of the
search that first did. A ["connections"] need is met if the agent called
connections at all, shown as rank "c". Its answer is then checked too (check_answer()):
  cites   for each need, the answer cites at least one of its pages ([connections]
          for a connections need); a lower bound, like recall, since a right
          citation to an unlisted page fails
  says    each regex in the question's "checks": {"says": [...]} must match
  never   no regex in "checks": {"never": [...]} may match. Aim it at the
          wrong claim, not a word: "5-pin MIDI out" is wrong for the
          BeatStep Pro, but "a 1/8\" to 5-pin adapter" is right.
  answered  only when the loop hit its turn cap with no answer: it fails, with
          every cites and says check, in place of the never checks.
A failed check prints the answer, since the check itself may be what's wrong.

Run (the questions file describes one studio, so it's an argument):
  studio-agent eval eval/questions.json                        # top 5, as plain RAG uses
  studio-agent eval eval/questions.json -k 10
  studio-agent eval eval/questions.json --agent --kind cross   # the agent, cross-device questions only
"""
import json
import re
import textwrap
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


def citations(answer):
    """Every label the answer cites. "[SR-16 p49]" gives "SR-16 p49"; a group
    like "[SR-16 p49, p61]" gives both, the bare "p61" taking the device before
    it; a range like "[XR10 p65–66]" gives each page in it. "[connections]"
    gives "connections", the connection list."""
    found = set()
    for group in re.findall(r"\[([^\]]+)\]", answer):
        device = None
        for part in re.split(r"\s*[,;]\s*", group.strip()):
            if part.lower() == "connections":
                found.add("connections")
                continue
            if " " in part:  # "Fireface 802 p23": the device is everything before the last word
                device, place = part.rsplit(" ", 1)
            elif device:
                place = part
            else:
                continue
            if m := re.fullmatch(r"p(\d+)[–-]p?(\d+)", place):  # a range, en dash or hyphen
                first, last = int(m[1]), int(m[2])
                found |= {f"{device} p{n}" for n in range(first, min(last, first + 10) + 1)}
            else:
                found.add(f"{device} {place}")
    return found


def same_label(label):
    """A label in a form that ignores how it was written: a model sometimes cites
    a Markdown page by its heading ("[MIDIpal Debugging apps]", even
    "[MIDIpal *Debugging apps: MIDI monitor*]") instead of its name
    ("[MIDIpal debugging-apps]"). A reader finds the page either way, so the
    check accepts both: case, punctuation and anything after a colon are ignored."""
    return re.sub(r"[^a-z0-9]+", "-", label.split(":")[0].lower()).strip("-")


ANSWERED = "answered (not stopped by the turn cap)"


def check_answer(answer, q):
    """Check one answer. Returns a list of (check, passed) pairs, in the order
    cites (one per need), says, never. An answer of None (the loop hit its turn
    cap) fails every cites and says check, and one "answered" check in place of
    the never checks: no claim was made, so none was wrong, but it mustn't
    score as a pass either. The gate counts a turn cap apart from never
    failures (decided Dec 5, 2026)."""
    checks = q.get("checks", {})
    # Models often write a curly apostrophe ("don’t"), a minus sign ("−10 dBV")
    # and Markdown bold ("**Main Left** output"); straighten the first, make the
    # second a hyphen and drop the third, so a pattern only has to spell "don't",
    # "-10 dBV" and "main left output".
    text = (answer or "").replace("’", "'").replace("−", "-").replace("**", "")
    cited = citations(text)
    # re.I: ignore case; re.S: let . match a newline, since answers span lines.
    found = lambda pattern: re.search(pattern, text, re.I | re.S) is not None
    cited = {same_label(c) for c in cited}
    results = [(f"cites one of {', '.join(need)}", bool(cited & {same_label(n) for n in need}))
               for need in q["needs"]]
    results += [(f"says /{p}/", found(p)) for p in checks.get("says", [])]
    if answer is None:
        return [(check, False) for check, _ in results] + [(ANSWERED, False)]
    results += [(f"never /{p}/", not found(p)) for p in checks.get("never", [])]
    return results


def evaluate_agent(q):
    """Let the agent answer one question; score every search it made, then the answer."""
    result = ask_agentic(q["question"])
    searches = [[f"{c['device']} {location(c)}" for c in s["results"]] for s in result["searches"]]
    # For each need, the number (1-based) of the first search that met it, or None;
    # "c" for a connections need the agent met by calling connections.
    def rank(need):
        if "connections" in need and result["lookups"]:
            return "c"
        return next((i for i, labels in enumerate(searches, 1) if any(l in need for l in labels)), None)
    ranks = [rank(need) for need in q["needs"]]
    met = sum(r is not None for r in ranks)
    labels = sorted({l for labels in searches for l in labels})  # every distinct page it saw
    checks = check_answer(result["answer"], q)
    return {"labels": labels, "ranks": ranks, "hit": met > 0, "recall": met / len(ranks),
            "cost": result["cost"], "searches": len(searches),
            # connections calls: counted so the report shows whether the cable
            # list is used, and whether it crowds out searches of the manuals
            "lookups": len(result["lookups"]),
            "answer": result["answer"], "checks": checks,
            "passed": sum(ok for _, ok in checks) / len(checks)}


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
        extra = ""
        if agent:
            passed = sum(ok for _, ok in r["checks"])
            extra = (f"  ({r['searches']} searches, {r['lookups']} lookups, ${r['cost']:.4f}; "
                     f"answer {passed}/{len(r['checks'])})")
        print(f"{mark}  {q['kind']:8}  {q['id']:26}  {unit} of each need: {ranks}{extra}")
        if r["recall"] < 1:
            print(f"      got: {', '.join(r['labels'])}")
        if agent and r["passed"] < 1:
            for check, ok in r["checks"]:
                if not ok:
                    print(f"      failed: {check}")
            print(textwrap.indent(r["answer"] or "(no answer: the loop hit its turn cap)", "      | "))

    def row(name, rs):
        """One line of the summary: the mean of each score over results rs."""
        mean = lambda key: sum(r[key] for r in rs) / len(rs)
        line = f"{name:10} {len(rs):2}  {mean('hit'):5.0%}  {mean('recall'):6.0%}"
        return line + (f"  {mean('passed'):6.0%}" if agent else "")

    print(f"\n{'agent' if agent else f'plain search, top {k}'}")
    print(f"{'kind':10} {'n':>2}    hit  recall" + ("  answer" if agent else ""))
    for kind, rs in by_kind.items():
        print(row(kind, rs))
    print(row("all", [r for rs in by_kind.values() for r in rs]))
    if agent:
        everything = [r for rs in by_kind.values() for r in rs]
        print(f"total cost about ${sum(r['cost'] for r in everything):.4f}")
