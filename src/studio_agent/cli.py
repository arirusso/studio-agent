"""The studio-agent command: one entry point, with a subcommand per task.

  studio-agent status              where things are, what's indexed, what's stale
  studio-agent index [--full]      bring the index up to date with the studio folder
  studio-agent ask "…" [--plain]   answer a question (the agent; --plain for plain RAG)
  studio-agent web                 the local web page, on http://localhost:5001
  studio-agent mcp                 the MCP server, for a chat app to start (not run by hand)
  studio-agent eval FILE [...]     score retrieval against a questions file

Every command takes --studio FOLDER to use a studio folder other than
~/Studio Agent (studio.py), for example a test studio.

pyproject.toml maps the command to main() below ([project.scripts]); installing
the package writes a small `studio-agent` script into the virtualenv's bin/
that imports this module and calls main(). `python -m studio_agent` does the
same (__main__.py).

Each subcommand is a function taking the parsed arguments. The heavy imports
(OpenAI, NumPy, Flask) happen inside them, so `studio-agent --help` is quick
and works without an API key.
"""
import argparse
import sys

from studio_agent.config import CHAT_MODELS, DEFAULT_CHAT_MODEL
from studio_agent import studio
from studio_agent.studio import ENV_VAR


def require_index():
    """Exit with what to do if there's no index; print a warning if it's stale."""
    from studio_agent.search import index_status, status_message

    status = index_status()
    if status is None:
        sys.exit(status_message(status))  # sys.exit with a string prints it and exits with status 1
    if warning := status_message(status):  # := assigns and tests in one go
        print(f"{warning}\n")


def require_a_source():
    """Exit with what to do if there are neither manuals nor a connection list.
    Either is enough for the agent; say which one it's missing, or if the index is stale."""
    from studio_agent.search import index_status, nothing_to_answer_from, status_message

    if message := nothing_to_answer_from():
        sys.exit(message)
    status = index_status()
    if status is None:
        print("(No manuals indexed yet: answering from the connection list.)\n")
    elif warning := status_message(status):
        print(f"{warning}\n")


def status(args):
    import yaml

    from studio_agent import connections
    from studio_agent.search import index_status, status_message
    from studio_agent.studio import NAMES_FILE, home, manuals_dir, scan, state_dir, unknown_names

    found, ignored = scan()
    print(f"Studio folder:  {home()}")
    print(f"Index and OCR:  {state_dir()}")

    if not manuals_dir().is_dir():
        print(f"\nNo Manuals folder yet. Create {manuals_dir()} and put PDFs in it.")
    else:
        print(f"\n{len(found)} manuals:")
        for device, path in found.items():
            print(f"  {device:20} {path.name}")
        for path in ignored:
            print(f"  (ignored)            {path.name}")
        for manual in unknown_names():
            print(f"  (no such manual)     {manual}, named in {NAMES_FILE}")
        print(f"\n{status_message(index_status()) or 'The index is up to date.'}")

    try:
        loaded = connections.load()
    except (ValueError, yaml.YAMLError) as e:  # a file that can't be read is worth saying so
        print(f"\nConnection list: can't read {connections.path()}: {e}")
        return
    if loaded is None:
        print(f"\nNo connection list yet. List how your gear is cabled in {connections.path()} "
              "(patchlist format).")
    else:
        devices, nets = loaded
        print(f"\nConnection list: {len(devices)} devices, {len(nets)} cables.")
        no_manual, uncabled = connections.coverage(devices, found)
        for title, names in (("No manual yet for:", no_manual),
                             ("Manuals for gear not in the list:", uncabled)):
            if names:
                print(f"  {title}")
                print("\n".join(f"    {n}" for n in names))


def index(args):
    from openai import OpenAI

    from studio_agent.config import index_dir
    from studio_agent.index import update_index
    from studio_agent.naming import name_new_manuals
    from studio_agent.studio import NAMES_FILE, manuals

    client = OpenAI()
    n = name_new_manuals(client)
    if n["named"]:
        print(f"named {len(n['named'])} new manuals in {NAMES_FILE} (about ${n['cost']:.4f}); "
              "fix a wrong name there and run index again")
    s = update_index(manuals(), index_dir(), client, full=args.full)
    print(f"kept {len(s['kept'])}, indexed {len(s['indexed'])}, removed {len(s['removed'])}")
    for label in ("indexed", "removed"):
        if s[label]:
            print(f"  {label}: {', '.join(s[label])}")
    print(f"{s['chunks']} chunks in the index")
    print(f"tokens billed: {s['tokens']:,}  (about ${s['tokens'] * 0.02 / 1_000_000:.4f} at $0.02 per million)")


def ask(args):
    if args.plain:  # plain RAG has only the manuals
        require_index()
        ask_plain(args)
        return
    require_a_source()
    from studio_agent.ask_agentic import MAX_TURNS, ask_agentic

    result = ask_agentic(args.question, args.model, log=print)
    if result["answer"] is None:
        print(f"\nStopped after {MAX_TURNS} turns without a final answer.")
    else:
        print(f"\n{result['answer']}")
    print(f"\n[{args.model}: {result['tokens_in']:,} in, {result['tokens_out']:,} out in total, "
          f"about ${result['cost']:.4f}]")


def ask_plain(args):
    from studio_agent.ask import ask as ask_rag
    from studio_agent.ask_agentic import cost
    from studio_agent.citation import location

    chunks, response = ask_rag(args.question, args.model)
    print("Retrieved:")
    for c in chunks:
        print(f"  {c['score']:.3f}  {c['device']} {location(c)}")
    print(f"\n{response.output_text}\n")
    u = response.usage
    print(f"[{args.model}: {u.input_tokens:,} in, {u.output_tokens:,} out "
          f"({u.output_tokens_details.reasoning_tokens} reasoning), "
          f"about ${cost(args.model, u.input_tokens, u.output_tokens):.4f}]")


def web(args):
    from studio_agent.web import PORT, app

    # 127.0.0.1: reachable from this machine only, not from the rest of the network.
    app.run(host="127.0.0.1", port=PORT)


def mcp(args):
    from studio_agent.mcp_server import server

    # stdio: the chat app talks to this process over stdin/stdout. Nothing else
    # may print to stdout from here on.
    server().run("stdio")


def eval_(args):  # eval is a Python built-in, so the trailing _ avoids shadowing it
    from studio_agent.eval import run

    run(args.questions, k=args.k, agent=args.agent, kind=args.kind)


def parser():
    p = argparse.ArgumentParser(prog="studio-agent", description="Answers about your studio gear, from its manuals.")
    # Each subparser stores its handler function as args.run (set_defaults), so
    # main() can call it without a chain of ifs, like a Thor command in Ruby.
    sub = p.add_subparsers(title="commands", required=True, metavar="COMMAND")
    # Options every command takes: each add_parser below gets them through
    # parents=[common], so they go after the command (studio-agent index --studio …).
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--studio", metavar="FOLDER",
                        help=f"use this studio folder instead of ~/Studio Agent (or set {ENV_VAR})")

    s = sub.add_parser("status", parents=[common], help="show the studio folder, its manuals and whether the index is up to date")
    s.set_defaults(run=status)

    s = sub.add_parser("index", parents=[common], help="bring the index up to date with the studio folder")
    s.add_argument("--full", action="store_true", help="rebuild everything (after changing extraction or chunking code)")
    s.set_defaults(run=index)

    s = sub.add_parser("ask", parents=[common], help="answer a question from the manuals")
    s.add_argument("question")
    s.add_argument("--model", choices=CHAT_MODELS, default=DEFAULT_CHAT_MODEL)
    s.add_argument("--plain", action="store_true", help="plain RAG (one search, one model call), for comparison")
    s.set_defaults(run=ask)

    s = sub.add_parser("web", parents=[common], help="start the local web page on http://localhost:5001")
    s.set_defaults(run=web)

    s = sub.add_parser("mcp", parents=[common], help="run the MCP server, for a chat app such as Claude Desktop to start")
    s.set_defaults(run=mcp)

    s = sub.add_parser("eval", parents=[common], help="score retrieval against a questions file (a developer tool)")
    s.add_argument("questions", help="a questions file, such as eval/questions.json")
    s.add_argument("-k", type=int, default=5, help="how many results count (plain search only)")
    s.add_argument("--agent", action="store_true", help="score the agent's searches instead (costs money)")
    s.add_argument("--kind", help="only questions of this kind, e.g. cross")
    s.set_defaults(run=eval_)
    return p


def main(argv=None):
    """Parse the command line (or argv, in tests) and run the chosen subcommand."""
    args = parser().parse_args(argv)
    if args.studio:
        studio.use(args.studio)
    args.run(args)
