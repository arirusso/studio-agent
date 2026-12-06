# How it works

For the curious. To use studio-agent, [the guide](guide.md) is all you need. For the code, see [CONTRIBUTING](../CONTRIBUTING.md).

## Reading in the manuals

`studio-agent index` does four things:

1. **Name:** for each new manual, ask the model which device it's for, from the file name, the first pages and the devices in the connection list. The answer becomes the manual's name in `manual-names.yaml`, unless the file's own name already says it.
2. **Extract:** read the text of each manual, one PDF page at a time (or one file at a time, for a folder of Markdown; a long file is split at its headings). Scans are run through OCR first.
3. **Chunk:** split the text into pieces of about 500 tokens (roughly 375 words), each tagged with its device and page.
4. **Embed:** turn each piece into a vector, a list of numbers that captures what it's about, with OpenAI's embedding model. The vectors are stored on your machine.

A search turns the query into a vector the same way and returns the five pages whose pieces are closest to it.

## Answering

A model gets two tools:

- `search(query, device)` searches the manuals, optionally just one device's.
- `connections(device)` reads the connection list.

It decides which to call and with what, reads the results, and calls again until it can answer, citing each claim as `[device page]` or `[connections]`. The model never runs a tool itself: it asks for a call, and the program runs it and sends back the result.

From a chat app, the app's model does this. studio-agent also has its own agent, used mostly for testing: it does the same on OpenAI's models, in at most 10 turns, from the terminal and its web page.

## Watching it work

In the terminal, `ask` prints each turn (one call to the model) and each search:

```text
$ studio-agent ask "Can the BeatStep Pro drive the SR-16's tempo?"
turn 1: 372 in, 35 out
  search({"query":"MIDI clock tempo receive external clock …","device":"SR-16"}) -> SR-16 p49, SR-16 p61, …
turn 2: 2,206 in, 38 out
  search({"query":"MIDI clock output send clock sync …","device":"BeatStep Pro"}) -> BeatStep Pro p49, …
turn 3: 3,796 in, 223 out

Yes. Set the BeatStep Pro to Internal sync (INT lit); …

[gpt-6-luna: 6,374 in, 296 out in total, about $0.0008]
```

The input grows every turn because the model remembers nothing between calls: each turn sends the whole conversation so far, search results included.

## The simple version

`ask --plain` is plain RAG (retrieval-augmented generation): one search with your question as it is, then one model call with the top five pages. It's there for comparison. It does fine with a question about one device, and badly with one that spans two, since a single search tends to find only one of them.

## How well it works

`test-studio/` is a small studio in this repository: manuals that are free to share, and a connection list. Its questions, with the pages and facts each answer needs, measure studio-agent's own agent, run many times over. Some questions are held out and never used to tune it, so they show how it does on questions it wasn't shaped around. See its [README](../test-studio/README.md).

Answers from chat apps aren't measured yet: a different model runs the loop there.

## Known limits, in detail

- **Tables:** a table with drawn lines is read row by row. One without is read column by column, so a row's cells end up apart.
- **Scans:** OCR can miss words or put lines out of order. Before a PDF is indexed, studio-agent checks how many of its words are real ones, to tell a good text layer from a bad one. That check uses the system's word list, `/usr/share/dict/words`.
- **Page numbers** are the PDF's, not the printed ones, which often differ by a few pages.
- **Cabling:** studio-agent sees each cable and, for a patchbay, which two jacks each point's normal joins. It can't tell whether a front-panel cord breaks a normal, or how a device routes signal inside. Comments in the file are dropped when it's read.
