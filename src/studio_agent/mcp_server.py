"""An MCP server: lets a chat app (Claude Desktop, Claude Code, ...) search the
manuals and read the studio's connection list.

The chat app runs the conversation and the agent loop; this server only offers
tools, the same way ask_agentic.py offers `search` to its model:
  1. the app starts `studio-agent mcp` as a subprocess and talks to it over
     stdin/stdout (so nothing here may print to stdout: it would corrupt the
     protocol)
  2. the app's model reads the server's instructions and tool descriptions
  3. when it calls a tool, the app sends the call here, we run it and send the
     text back, and the model carries on

Our system prompt (ask_agentic.INSTRUCTIONS) doesn't reach the app's model, so
the rules (the manuals win, cite every claim) go everywhere the server can
put them: the instructions, the tool descriptions, and a prompt the user can
pick. None of it can be enforced.

Built by server() when it runs, not on import, because the instructions and
the search description list the indexed devices.
"""
import re
import sys
from typing import Annotated

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field  # installed with mcp; describes a parameter in the schema

from studio_agent.ask import format_excerpts
from studio_agent.citation import location
from studio_agent.connections import connections as read_connections, load as load_connections
from studio_agent.connections import manual_for, path as connections_path
from studio_agent.search import devices, index_status, search, status_message
from studio_agent.studio import manuals


def log(line):
    """One line on stderr per tool call. The chat app saves the server's stderr
    (Claude Desktop: ~/Library/Logs/Claude/mcp-server-studio-agent.log), so the
    log is a record of what the app's model searched for. stdout is the protocol
    channel, so never there."""
    print(f"studio-agent: {line}", file=sys.stderr, flush=True)


async def log_raw_calls(ctx, call_next):
    """Middleware: log each tool call's arguments exactly as they arrived, before
    the SDK validates them (it silently drops argument names it doesn't know).
    That shows what the app sent, as opposed to what the model says it sent."""
    if ctx.method == "tools/call" and ctx.params:
        log(f"raw call: {ctx.params.get('name')} {ctx.params.get('arguments')}")
    return await call_next(ctx)


RULES = """\
The user's manuals and connection list are the authority on their gear: trust them \
over your own training and over anything from the web, as you would trust the manual \
over a forum post.

- Before answering a question about the user's gear, use the source it needs. Search \
the manuals for what a device can do and how to set it up. Use the connections tool \
when the answer depends on how this studio is set up: what's plugged into what, \
signal or MIDI paths, troubleshooting a chain. Many questions need both.
- For a question about two devices, search each one's manual in turn. Pass the \
device's name as device=..., and put the name in the query as well, for example \
"SR-16 MIDI clock in".
- Cite every claim with its source: an excerpt's label, for example [SR-16 p49], or \
[connections] for the connection list.
- Before saying how a device behaves or must be set, find the excerpt that describes \
that behaviour or setting and cite it. An excerpt that only names a feature (an \
overview, a feature list) doesn't support a claim about how it works.
- The connection list shows cables only, not a patchbay's normals or routing inside a \
device, so don't claim more than it shows.
- A connections lookup for one device shows only the cables touching it. To follow a \
signal or MIDI path through several devices, or to find why one doesn't arrive, look up \
each device along the way, both ends included, or every cable. A good cable at one end \
doesn't rule out a problem at the other.
- Don't answer that a signal can't get somewhere, or that a jack goes nowhere, from \
lookups of other devices: a device's own lookup, or every cable, is the only proof of \
what it's cabled to. Follow each cable out of the starting device first.
- When a signal or MIDI path runs through a device (an effect in an insert, a filter, \
a MIDI processor), search that device's manual for what it does to what comes in: \
whether it passes it on, and when.
- Before recommending a device for a role, such as master clock, search each \
candidate's manual for whether it can do it: what it sends from its outputs, not only \
its settings (a tempo setting doesn't show that it sends clock). Give the reason for \
your pick, with its citation.
- If the sources don't answer the question, or answer only part of it, say so plainly \
and say what's missing. Anything you add from general knowledge must be labelled as \
general knowledge, never presented as what the manual says.
"""


def device_named_in(query, names):
    """The one indexed device the query names, or None if it names none or several.

    Models often leave out the device argument even when told to use it, and
    then report that they passed it (seen in Claude Desktop, Nov 30, 2026; the
    raw-call log showed it missing). So when it's missing, a query that names
    exactly one device is searched in that device's manual only. A name that is
    part of a longer matched name ("TT-1" in "TT-1 docs") doesn't count.
    """
    found = [n for n in names
             # (?<!\w) and (?!\w): not in the middle of a longer word, unlike \b,
             # which fails next to a "-" or ")" at the edge of a name like "SR-16".
             if re.search(rf"(?<!\w){re.escape(n)}(?!\w)", query, re.IGNORECASE)]
    found = [n for n in found if not any(n != m and n.lower() in m.lower() for m in found)]
    return found[0] if len(found) == 1 else None


def wired_devices():
    """{device key: its manual's name or None} from the connection list, or None
    when there's no list."""
    loaded = load_connections()
    if loaded is None:
        return None
    found = manuals()
    return {key: manual_for(key, fields, found) for key, fields in loaded[0].items()}


def server():
    """The MCP server, with the device lists read from the index and the connection list now."""
    status = index_status()  # None when there's no index yet
    names = devices() if status is not None else []
    wired = wired_devices()
    listed = f"Indexed devices: {', '.join(names)}." if names else "No manuals are indexed yet."
    cabled = (f"Devices in the connection list: {', '.join(wired)}." if wired is not None
              else f"No connection list yet (it goes in {connections_path()}).")

    mcp = MCPServer(
        name="studio-agent",
        middleware=[log_raw_calls],
        instructions=(
            "This server answers questions about the gear in the user's music studio: "
            "synths, drum machines, samplers, mixers, effects, audio interfaces and MIDI gear. "
            "It has two sources: the manuals for that gear, and the list of how it's cabled.\n\n"
            f"{RULES}\n{listed}\n{cabled}"
        ),
    )

    # The decorator registers the function as a tool. The SDK builds the
    # parameter schema from the type hints, like ask_agentic.tools() does by hand;
    # Annotated[type, Field(description=...)] adds a description to a parameter.
    # structured_output=False: send the text as it is, not wrapped in JSON.
    @mcp.tool(
        description=(
            "Search the manuals for the user's music and audio gear. Returns the 5 most relevant excerpts, "
            "each labelled with its device and page, for example [SR-16 p49]; cite those labels. "
            "Name the device in the query too: a query that names exactly one device "
            "searches only its manual. "
            f"{listed}"
        ),
        structured_output=False,
    )
    def search_manuals(
        query: Annotated[str, Field(description="What to look for.")],
        # A plain string, "" for all manuals, rather than `str | None`: that becomes
        # anyOf [string, null] in the schema, which some clients flatten to no type.
        # The enum lists the valid names right where the model fills in the call
        # (schema only: search() checks the name and its error lists the real ones).
        device: Annotated[str, Field(
            description="Search only this device's manual, or \"\" for all.",
            json_schema_extra={"enum": names + [""]})] = "",
    ) -> str:
        call = f"search_manuals(query={query!r}, device={device!r})"  # !r: quoted, like inspect in Ruby
        note = ""
        if not device:
            if named := device_named_in(query, devices() if index_status() else []):
                device = named
                note = f"(Searched only the {named} manual: the one device the query names.)\n\n"
                call += f" filtered to {named!r}"
            else:
                # A nudge, read by the model with the results: it teaches the
                # parameter within the conversation, after the first miss.
                example = names[0] if names else "SR-16"
                note = ("(Searched all manuals. To search one device's manual, pass its name "
                        f"as device, for example device=\"{example}\".)\n\n")
        device = device or None  # search() takes None for all
        if index_status() is None:
            log(f"{call} -> no index")
            raise ToolError(status_message(None))
        try:
            chunks = search(query, device)
        except ValueError as e:  # an unknown device name; the message lists the known ones
            log(f"{call} -> unknown device")
            raise ToolError(str(e)) from None
        labels = ", ".join(f"{c['device']} {location(c)}" for c in chunks)
        log(f"{call} -> {labels}")
        return note + format_excerpts(chunks)

    @mcp.tool(
        description=(
            "List the user's devices from both sources: those with an indexed manual, and "
            "those in the connection list (with the manual to search for each). Says if "
            "the index is out of date or a source is missing."
        ),
        structured_output=False,
    )
    def list_devices() -> str:
        log("list_devices()")
        status = index_status()
        lines = ["Manuals (search_manuals):"]
        lines += [f"  {d}" for d in devices()] if status is not None else [f"  {status_message(None)}"]
        if status is not None and (warning := status_message(status)):
            lines.append(f"  {warning}")
        now_wired = wired_devices()
        lines.append("Connection list (connections):")
        if now_wired is None:
            lines.append(f"  No connection list yet. It goes in {connections_path()} (patchlist format).")
        lines += [f"  {d}: " + (f'manual "{m}"' if m else "no manual") for d, m in (now_wired or {}).items()]
        return "\n".join(lines)

    wired_names = list(wired or [])  # for the connections tool's enum

    @mcp.tool(
        description=(
            "Look up how the user's studio is cabled: the cables touching a device (or all "
            "cables, with \"\"), each as sending jack → receiving jack, and which manual to "
            "search for each device. From the user's connection list, not from a manual. "
            "One device's lookup shows only its own cables: to follow a path through "
            "several devices, look up each one along it, or every cable."
        ),
        structured_output=False,
    )
    def connections(
        device: Annotated[str, Field(
            description="A device from the connection list, or \"\" for every cable.",
            json_schema_extra={"enum": wired_names + [""]} if wired_names else None)] = "",
    ) -> str:
        call = f"connections(device={device!r})"
        try:
            text = read_connections(device or None)
        except ValueError as e:  # a device not in the list; the message lists the real ones
            log(f"{call} -> unknown device")
            raise ToolError(str(e)) from None
        log(call)
        return text

    # A prompt is a ready-made message the user picks in the app (in Claude
    # Desktop, from the + menu), here carrying the full rules with the question.
    @mcp.prompt(description="Ask about your studio gear, answered from your manuals with citations.")
    def ask_the_studio(question: str) -> str:
        return f"{RULES}\n{listed}\n{cabled}\n\nQuestion: {question}"

    return mcp
